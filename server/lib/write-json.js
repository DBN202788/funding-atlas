// Gets one structured reply from Claude. gemini.js has the same thing for Gemini.
import Anthropic from "@anthropic-ai/sdk";
import { errorCode, FALLBACK_BETA } from "./advisor.js";
import { unfinishedCostMicros, usageCostMicros } from "./pricing.js";

const ATTEMPTS = 2;

export const emptyResult = model => ({ status: "failed", code: null, json: null, costMicros: 0, toolCalls: 0, model, tokens: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 } });

export function parseObject(text) {
  try {
    const value = JSON.parse(text);
    return value && typeof value === "object" && !Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

export async function writeWithClaude({ client, config, system, prompt, schema, signal, onText = () => {} }) {
  const timeout = AbortSignal.timeout(config.timeoutMs);
  const combined = signal ? AbortSignal.any([signal, timeout]) : timeout;
  const result = emptyResult(config.model);
  for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
    const stream = client.beta.messages.stream({
      model: config.model,
      max_tokens: config.reviewMaxTokens,
      betas: [FALLBACK_BETA],
      fallbacks: "default",
      output_config: { effort: config.effort, format: { type: "json_schema", schema } },
      system,
      messages: [{ role: "user", content: prompt }],
    }, { signal: combined });
    stream.on("text", (_, soFar) => onText(soFar));
    let message;
    try {
      message = await stream.finalMessage();
    } catch (error) {
      const unfinished = stream.currentMessage;
      if (unfinished) result.costMicros += unfinishedCostMicros(unfinished.usage, unfinished.model, config.reviewMaxTokens);
      if (error instanceof Anthropic.APIUserAbortError || combined.aborted) {
        if (signal?.aborted) result.status = "stopped";
        else result.code = "timeout";
        return result;
      }
      result.code = errorCode(error);
      console.error("coach API error", error.status || error.name, error.requestID || "");
      return result;
    }
    result.costMicros += usageCostMicros(message.usage, message.model);
    result.model = message.model || result.model;
    result.tokens.input += message.usage?.input_tokens || 0;
    result.tokens.output += message.usage?.output_tokens || 0;
    result.tokens.cacheRead += message.usage?.cache_read_input_tokens || 0;
    result.tokens.cacheWrite += message.usage?.cache_creation_input_tokens || 0;

    if (message.stop_reason === "refusal") return { ...result, status: "refused", code: "refused" };
    if (message.stop_reason === "max_tokens") return { ...result, code: "review_too_long" };
    // After a fallback, only what the second model wrote is a whole reply.
    const lastSwitch = message.content.map(b => b.type).lastIndexOf("fallback");
    const json = message.stop_reason === "end_turn" ? parseObject(message.content.slice(lastSwitch + 1).filter(b => b.type === "text").map(b => b.text).join("")) : null;
    if (json) return { ...result, status: "answered", json };
    // Anything else, such as schema_enforcement_failed, isn't usable. Asking once more can work.
    console.error("coach reply unusable", message.stop_reason);
    if (result.costMicros >= config.questionReserveMicros / 2) break;
  }
  return { ...result, code: "provider_error" };
}
