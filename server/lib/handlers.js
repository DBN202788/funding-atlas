// One function per web address. Everything external arrives through deps, so tests can use stand-ins.
import { MAX_QUESTION_CHARS } from "./advisor.js";
import { DraftProblem, readDraft } from "./coach.js";
import { applyEvent, cancelSubscriptions, createCheckout, createPortal, isActive } from "./billing.js";
import { DataUnavailable } from "./data.js";
import { HttpError, json, monthKey, readJson, requireUser } from "./http.js";

const questionLimit = (config, membership) => isActive(membership) ? config.memberQuestions : config.freeQuestions;

/** Who is signed in, their plan, and how many questions they've used this month. */
export async function me(request, deps) {
  const user = await requireUser(request, deps);
  const membership = await deps.db.membership(user.id);
  return json({
    email: user.email,
    member: isActive(membership),
    status: membership?.status || "none",
    periodEnd: membership?.current_period_end || null,
    cancelAtPeriodEnd: Boolean(membership?.cancel_at_period_end),
    canManageBilling: Boolean(membership?.stripe_customer_id),
    questionsUsed: await deps.db.questionsUsed(user.id, monthKey()),
    questionLimit: questionLimit(deps.config, membership),
    memberQuestions: deps.config.memberQuestions,
    advisorProvider: deps.config.provider,
    paymentsOpen: deps.config.paymentsOpen,
    paymentsMode: deps.config.paymentsMode,
  });
}

const BEGIN_REFUSALS = { user_limit: 403, busy: 429, budget_reached: 503 };

async function readData(load) {
  try {
    return await load();
  } catch (error) {
    if (error instanceof DataUnavailable) throw new HttpError(503, "data_unavailable");
    throw error;
  }
}

/** Counts one use against the person's limit, then streams the run as one JSON object per line. */
async function streamRun(request, deps, user, run, answer) {
  const { config, db } = deps;
  const membership = await db.membership(user.id);
  const limit = questionLimit(config, membership);
  const month = monthKey();
  const begun = await db.advisorBegin(user.id, month, limit, config.monthlyBudgetMicros, config.questionReserveMicros);
  if (begun.result !== "ok") throw new HttpError(BEGIN_REFUSALS[begun.result] || 500, begun.result, { limit, member: isActive(membership) });

  const encoder = new TextEncoder();
  const abort = new AbortController();
  request.signal?.addEventListener("abort", () => abort.abort(), { once: true });
  let open = true, finished;
  const done = new Promise(resolve => { finished = resolve; });
  deps.keepAlive?.(done);
  const stream = new ReadableStream({
    async start(controller) {
      const emit = event => {
        if (!open) return;
        try {
          controller.enqueue(encoder.encode(JSON.stringify(event) + "\n"));
        } catch {
          open = false;
        }
      };
      let outcome = { status: "failed", code: "server_error", costMicros: 0, toolCalls: 0, model: config.model, tokens: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 } };
      try {
        outcome = await run({ signal: abort.signal, emit });
      } catch (error) {
        console.error("advisor failed", error.name, error.message);
      }
      try {
        await db.advisorFinish(begun.runId, outcome);
      } catch (error) {
        // The reserve stays counted, which errs toward spending less.
        console.error("could not record advisor usage", error.message);
      }
      if (outcome.status === "answered") {
        const used = await db.questionsUsed(user.id, month).catch(() => null);
        emit({ type: "done", ...answer(outcome), questionsUsed: used, questionLimit: limit });
      } else if (outcome.status !== "stopped") {
        emit({ type: "error", code: outcome.code || "server_error" });
      }
      finished();
      if (open) controller.close();
    },
    cancel() {
      open = false;
      abort.abort();
    },
  });
  return new Response(stream, { headers: { "content-type": "application/x-ndjson", "cache-control": "no-store", "x-accel-buffering": "no" } });
}

/** Answers one question. Sends text, reset and status lines, then done or error. */
export async function advisor(request, deps) {
  const user = await requireUser(request, deps);
  if (!deps.ask) throw new HttpError(503, "advisor_not_configured");
  const body = await readJson(request);
  const question = typeof body.question === "string" ? body.question.trim() : "";
  if (!question) throw new HttpError(400, "question_required");
  if (question.length > MAX_QUESTION_CHARS) throw new HttpError(413, "question_too_long", { limit: MAX_QUESTION_CHARS });
  await readData(() => deps.store.records());
  return streamRun(request, deps, user, tools => deps.ask({ question, history: body.history, ...tools }), o => ({ text: o.text, truncated: o.truncated }));
}

/** Reviews one draft application. Sends status lines, then done with the review, or error. */
export async function review(request, deps) {
  const user = await requireUser(request, deps);
  if (!deps.review) throw new HttpError(503, "advisor_not_configured");
  const body = await readJson(request);
  const [guides] = await readData(() => Promise.all([deps.store.coach(), deps.store.records(), deps.store.requirements()]));
  let draft;
  try {
    draft = readDraft(body, guides);
  } catch (error) {
    if (error instanceof DraftProblem) throw new HttpError(error.code === "draft_too_long" ? 413 : 400, error.code, error.details);
    throw error;
  }
  return streamRun(request, deps, user, tools => deps.review({ draft, ...tools }), o => o.payload);
}

export async function checkout(request, deps) {
  const user = await requireUser(request, deps);
  if (!deps.stripe || !deps.config.paymentsOpen) throw new HttpError(403, "payments_not_open");
  const result = await createCheckout(deps, user);
  if (result.alreadyMember) throw new HttpError(409, "already_member");
  return json({ url: result.url });
}

export async function portal(request, deps) {
  const user = await requireUser(request, deps);
  if (!deps.stripe) throw new HttpError(403, "payments_not_open");
  const result = await createPortal(deps, user);
  if (!result) throw new HttpError(404, "no_billing_account");
  return json(result);
}

/** Only accepts events signed by Stripe. An error reply makes Stripe send the event again. */
export async function stripeWebhook(request, deps) {
  if (!deps.stripe || !deps.config.stripeWebhookSecret) throw new HttpError(503, "payments_not_configured");
  const raw = await request.text();
  let event;
  try {
    event = await deps.stripe.webhooks.constructEventAsync(raw, request.headers.get("stripe-signature") || "", deps.config.stripeWebhookSecret);
  } catch {
    throw new HttpError(400, "bad_signature");
  }
  await applyEvent(deps, event);
  return json({ received: true });
}

/** Deletes the person's account and saved work, after stopping any future charges. */
export async function deleteAccount(request, deps) {
  const user = await requireUser(request, deps);
  const body = await readJson(request);
  if (body.confirm !== "DELETE") throw new HttpError(400, "confirmation_required");
  await cancelSubscriptions(deps, user.id);
  await deps.db.deleteUser(user.id);
  return json({ deleted: true });
}

/** The test site on this server's own address always shows member features. The public site stays as set. */
export async function siteConfig(request, deps) {
  const response = await (deps.fetchImpl || fetch)(`${deps.config.dataUrl}/site-config.json`);
  if (!response.ok) throw new HttpError(502, "site_config_unavailable");
  // The membership page shows the real monthly allowances, so they can't drift from what the server enforces.
  return json({ ...(await response.json()), previewOnly: false, questionLimits: { free: deps.config.freeQuestions, member: deps.config.memberQuestions } });
}

/** For checking a setup. Says which parts have settings, and never shows the settings. */
export async function health(request, deps) {
  return json({
    signIn: Boolean(deps.auth),
    database: Boolean(deps.db),
    advisor: Boolean(deps.ask),
    advisorProvider: deps.config.provider,
    payments: Boolean(deps.stripe),
    webhook: Boolean(deps.config.stripeWebhookSecret),
    paymentsOpen: deps.config.paymentsOpen,
    paymentsMode: deps.config.paymentsMode,
    model: deps.config.model,
  });
}
