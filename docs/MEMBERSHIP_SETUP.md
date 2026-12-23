# Turning on accounts, the advisor and paid memberships

The code is built and tested, but it stays hidden until these steps are done. Until then, the public site works as it does today.

**You do the sign-ups and enter every password, card, bank detail and secret key yourself.** Never paste a secret key into a chat, an email or a file in this project.

## What each service does and costs

Prices were checked on November 5, 2026. Confirm them when you sign up.

| Service | What it does | Cost |
|---|---|---|
| [Vercel](https://vercel.com/pricing) | Runs the server | The free plan is for personal, non-commercial use, so paid memberships need Pro at $20 a month, which includes a $20 usage credit |
| [Supabase](https://supabase.com/pricing) | Sign-in, member records, saved drafts | A free plan is available for testing, but third-party guides say free projects pause after about a week without activity. Reports put Pro at $25 a month. Confirm on the pricing page |
| [Resend](https://resend.com/pricing) or another email service | Sends sign-in emails | Check its pricing. Supabase's built-in email is limited to [2 messages an hour, to your own team only](https://supabase.com/docs/guides/auth/auth-smtp), so real users need this |
| [Anthropic](https://console.anthropic.com) | Advisor answers | Pay per use. Measure this in step 5 |
| [Stripe](https://stripe.com/pricing) | Payments | No monthly fee on pay-as-you-go. 2.9% + 30¢ per US card payment, plus 0.7% for subscriptions |

## Step 1: Supabase

1. Create a project at [supabase.com](https://supabase.com).
2. Open **SQL Editor**, paste the contents of `server/supabase/schema.sql`, and run it once.
3. Under **Authentication > URL Configuration**, set **Site URL** to `https://dbn202788.github.io/funding-atlas/` and add the same address to **Redirect URLs**.
4. Under **Authentication > Emails > SMTP Settings**, connect your email service. You can skip this for your first test, which can only send to your own team's addresses.
5. Under **Project Settings > API**, find the project URL, the public key and the secret key. You'll use them in steps 3 and 4.
6. Free projects pause after about a week without use, and sign-in stops working until you choose **Restore project** in the dashboard. A paid plan doesn't pause.

### Sign-in methods

The site offers each method that's turned on in Supabase, under **Authentication > Sign In / Providers**:

- **Email and password:** on by default. With **Confirm email** on, new accounts need an email, so they hit the same email limit as sign-in links until custom SMTP is set up.
- **Email link:** works without a password, but needs email too.
- **Google:** needs no email from Supabase. In [Google Cloud Console](https://console.cloud.google.com/apis/credentials), create an OAuth client ID of type **Web application**. Add `https://YOUR-PROJECT.supabase.co/auth/v1/callback` as an authorized redirect URI, then paste its client ID and secret into Supabase's Google provider. While Google's consent screen is in **Testing**, only the Google accounts you list as test users can sign in.

## Step 2: The AI service

### While testing: Google Gemini's free tier

1. Create a key at [Google AI Studio](https://aistudio.google.com/api-keys).
2. In Vercel, add it as a **Secret** named `GEMINI_API_KEY`, then redeploy.

Know these limits of [Google's free tier](https://aistudio.google.com/docs/terms):

- **Privacy:** Google may use what's sent to improve its products, and people may review it. Testers shouldn't enter private or personal details, and it isn't suitable for real members.
- **Who can use it:** it's for people 18 or older, and the free tier can't serve people in the EEA, Switzerland or the UK.
- **Limits:** [free-tier limits](https://aistudio.google.com/rate-limit) apply per project, and a busy test can hit them.
- **Costs shown:** the atlas records estimates at Google's paid rate. Nothing is charged, and these numbers won't predict what Claude costs.

### Before launch: Anthropic

Claude and ChatGPT subscriptions don't pay for API use, so a Console account with credit is needed. To switch, follow the steps below. No code changes are needed.

1. Create an account at [console.anthropic.com](https://console.anthropic.com) and add a small amount of credit.
2. **Set a monthly spend limit in the Console.** This is your backstop in case anything in this project goes wrong.
3. Create an API key for this project.
4. In Vercel, under **Settings > Environment Variables**, add the key as a **Secret** named `ANTHROPIC_API_KEY`, and change `ADVISOR_PROVIDER` to `anthropic`. Never paste the key into a chat or a file in this repository.
5. Redeploy, open `/api/health` to check the service has changed, then ask the advisor one question and review one draft.

## Step 3: Vercel

1. Create an account at [vercel.com](https://vercel.com), and import the `DBN202788/funding-atlas` repository.
2. Set **Root Directory** to `server`.
3. Under **Settings > Environment Variables**, add the values listed in `server/.env.example`. Leave the Stripe values out for now.
4. Deploy, then open `https://YOUR-PROJECT.vercel.app/api/health`. It shows which parts are set up, and never shows keys.

Use Vercel's free plan only while testing. Move to Pro before charging anyone.

## Step 4: Connect the website

Tell me the Vercel address, the Supabase project URL and the Supabase **public** key, and I'll put them in `web/data/site-config.json`. The public key is meant to be visible, because the database's access rules protect the data. Never share the secret key.

While `previewOnly` is `true` in that file, the public site looks the same as before. The **Sign in** button and the **Ask the advisor** button appear only in a browser that has opened the site with `?preview=1` at the end of the address. People sign in on `signin.html`, and members work in `app.html`, which has the advisor, saved drafts, and account and billing. Set `previewOnly` to `false` when you're ready for everyone to see them.

## Step 5: Measure the real cost

Do this before choosing a price. It spends a small amount of real money.

1. Create a file named `server/.env` containing `ANTHROPIC_API_KEY=` and your key. Git ignores this file.
2. Run:

```bash
cd server && npm run measure-cost
```

It asks six typical questions and prints the cost of each. To compare settings, add `ADVISOR_MODEL` or `ADVISOR_EFFORT` to the same file. After launch, the `advisor_cost_by_month` view in Supabase shows real averages, and it never stores question text.

To measure the application coach, and test its advice on past Florida applications with their outcomes hidden, run:

```bash
cd server && npm run test-coach
```

It reviews six applications twice each: as filed, then with one answer made vague and one removed. It prints how often the coach noticed, how much suggested wording was held back, and the cost of a review. It stops at $5. It also writes `server/coach-check.md`. Give that to someone with grant experience to judge, and open `server/coach-check-outcomes.md` only afterwards.

**Before real members use the coach, switch to a paid AI service.** Their drafts are private, and Google may review what's sent to its free tier.

Use those numbers to set `MEMBER_QUESTIONS_PER_MONTH`, `FREE_QUESTIONS_PER_MONTH`, `MONTHLY_BUDGET_USD` and your price.

## Step 6: Stripe in test mode

1. Create an account at [stripe.com](https://stripe.com). Stay in **test mode**, where no real money moves.
2. Create a product with a monthly price, and copy its price ID into Vercel as `STRIPE_PRICE_ID`.
3. Copy the test secret key into Vercel as `STRIPE_SECRET_KEY`.
4. Under **Developers > Webhooks**, add `https://YOUR-PROJECT.vercel.app/api/stripe-webhook`, with these events:
   - `checkout.session.completed`
   - `customer.subscription.created`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
   - `customer.subscription.paused`
   - `customer.subscription.resumed`
5. Copy the webhook's signing secret into Vercel as `STRIPE_WEBHOOK_SECRET`.
6. Under **Settings > Billing > Customer portal**, turn on the portal, including card updates and cancellation.
7. Redeploy on Vercel, then subscribe using [Stripe's test card](https://docs.stripe.com/testing). Check that you become a member, that cancelling in Manage billing works, and that a failed test card doesn't give access.

## Step 7: Before charging real money

These are for you to decide, ideally with a qualified professional:

- [ ] Terms of service, privacy policy and refund policy. Drafts are in `web/legal/`. See "Publishing the legal pages" below. The upgrade button won't appear in live mode without them.
- [ ] The advisor runs on Anthropic, not Google's free tier. The privacy policy says that questions and drafts go to Anthropic, so it would be wrong until you switch.
- [ ] Sales tax. If you need it, set up Stripe Tax and set `STRIPE_AUTOMATIC_TAX=yes`.
- [ ] Whether the "Legislative Funding Atlas" name is available.
- [ ] A support email address shown on the site.
- [ ] Your final price and limits, based on step 5.

To go live, create the same product in Stripe's live mode with its own webhook, replace the three Stripe values with the live ones, and set `ALLOW_LIVE_PAYMENTS=yes`. A live key does nothing until that last setting is on.

### Publishing the legal pages

The drafts describe how the code works today, but they aren't legal advice, and nobody qualified has reviewed them yet.

1. Read them on your computer. Run `python -I pipeline/site.py --drafts`, then open `terms.html`, `privacy.html` and `refunds.html` on the test site.
2. Have a qualified professional review them. Ask about these choices in particular:
   - A full refund within 14 days of the first payment, and for a renewal nobody has used.
   - No refund when someone deletes their account partway through a period.
   - The limit on what you're responsible for, and which state's law applies.
   - Accounts only for people 18 and over.
   - Automatic renewal. Some states have rules about how it's shown at checkout and how people cancel.
3. Fill in `web/legal/details.json`: your legal or business name, mailing address, support email, state and start date. All of these will be public. The site won't publish a page with one missing.
4. In Stripe's customer portal settings, set cancellation to the end of the billing period, because the refund policy promises that.
5. In `web/data/site-config.json`, set `termsUrl` to `terms.html`, `privacyUrl` to `privacy.html` and `refundUrl` to `refunds.html`. All three go on together.

If you change what the site stores, or which AI service it uses, update the privacy policy first.

## Spending limits in the code

- **Each person:** a monthly question limit, set by plan.
- **Everyone together:** `MONTHLY_BUDGET_USD` stops all advisor questions when reached. Money is set aside before each question, so simultaneous questions can't overrun it.
- **Each question:** at most 6 steps and 4 minutes. The advisor must answer once half of `QUESTION_RESERVE_USD` is spent.
- **Each application review:** counts as one question. A draft can be up to 30,000 characters.
- **Your backstop:** the spend limit you set in the Anthropic Console.

A question that the server loses track of, such as during a crash, keeps its full reserve counted until the month ends. That can stop the advisor slightly early, but it can't overspend.

## Trying it without any accounts

This runs everything on your computer with stand-ins for sign-in email, Stripe and the AI model:

```bash
python -I pipeline/site.py
```

```bash
cd server && npm install && npm run test-site
```

Then open `http://localhost:8767`. The sign-in link is at `http://localhost:8767/dev/last-link`.

## What has and hasn't been tested

**Tested on this computer:** the database rules in a real Postgres, the advisor with the real Anthropic library against a stand-in, the Stripe signature check with the real Stripe library, and the full flow in a browser.

**Tested with a stand-in, not a real AI model:** the application coach. Its safeguards are tested, but the quality of its advice isn't. Run `npm run test-coach` to judge that.

**Not tested until the accounts exist:** real AI answers and their cost, Supabase's own services, real Stripe pages and webhooks, and running on Vercel. Test each of these in steps 3 to 6.
