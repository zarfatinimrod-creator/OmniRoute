# Shop bot - an Israel-market dropshipping bot, proven before money is spent

Design, 2026-11-29, APPROVED by the owner on 2026-11-29 (answer א). Owner: Nimrod (Hebrew speaker, not a programmer, approves anything that costs money or goes
out in his name). The first build is Stage 1 only (section 7a).

The fact base behind every number here is the verified recon of 2026-11-29 (three web researchers and one editor
who re-checked each figure). Its sources are listed in section 12. A fact marked [unverified] below must be read by
a human before the stage that relies on it.

## 1. Intent and why

Nimrod saw a TikTok advert (by the tool vendor itself) claiming that Claude found a product, built a Shopify store,
connected a supplier, made adverts and launched paid campaigns overnight. He wants a second bot, separate from the
AI trader, that runs this kind of online store, for extra income without much of his own time.

His rule for it, in his words: "בלי לסכן כסף עדין לראות שזה עובד ואז כסף אני לא רוצה לבזבז סתם". First see that it
works, then spend money; never waste money. This is the same principle as the trader's paper money: proof first,
money after, and only on his word.

He chose:
- a combination of a zero-cost "paper store" and a real store with no advertising budget (organic posts only);
- the Israeli market, in Hebrew.

## 2. Goals, non-goals, anti-goals

Goals:
1. Stage 1 (paper store, 0 ILS): measure, honestly and in advance-registered terms, whether the bot picks products
   that become hits more often than random picks from the same pool.
2. Stage 2 (real store, no ad budget): only after Stage 1 passes its gate and Nimrod says yes. Measure whether real
   Israeli customers buy from organic posts, at near-zero cost.
3. Stage 3 (small paid ads): only after Stage 2 passes its gate and Nimrod approves a capped budget.
4. Every stage reports to Nimrod in short Hebrew: what was picked, what happened, what it cost, and the gate result.

Non-goals:
- No paid advertising, no paid tools and no paid image or video generation in Stage 1.
- No automatic posting, spending or ordering. The bot prepares; Nimrod approves and sends.
- No markets outside Israel; no English store.

Anti-goals (a failure even if it "works"):
- Money spent before the gate of its stage passed.
- A legal problem: selling a restricted product, a wrong price display, a missed refund duty, an unregistered
  business.
- Scraping that breaks a site's terms, or anything that gets an account of Nimrod's banned.
- A message, post or order going out in Nimrod's name without his explicit approval.
- Reporting a result that is luck as if it were skill (no control group, a moved goalpost, a single good week).

## 3. Constraints

From Nimrod's standing rules (`ai-trader/CLAUDE.md`, carried over):
- Claude never creates accounts, never types passwords, verification codes or payment details. He signs in himself.
- Never commit secrets. The repository is public: no account id, token, store login, address, phone, email or
  customer data in any tracked file. Keys only in environment variables or the environment's network secrets.
- One question per message to Nimrod, with options (א/ב/ג) and a recommendation, in short plain Hebrew.
- `git stash` is banned. Agents and models: Fable 5.2 builds and creates, Opus 5.5 reviews and checks, every model
  set by its full id. One independent adversarial review per unit that ships.
- Evidence discipline: every number in a report cites its file or URL; never present an estimate as a measurement.

From the law and the platforms (fact base, sections A-F):
- Business: an exempt dealer (עוסק פטור) is opened online for free; the 2026 turnover ceiling is 122,833 ILS of
  gross sales. National Insurance as self-employed applies past its activity thresholds (about 265 ILS/month
  minimum) [unverified, gov.il unreachable].
- Personal-import VAT exemption: USD 75 per package since 1.6.2026 (it changed three times in 2026). Whether
  shipping counts toward the 75 is contradictory between sources. Design rule: keep product plus shipping under
  USD 75 per order.
- Consumer Protection Law: distance-selling disclosures (s.14ג(א)); a Hebrew written document by delivery
  (s.14ג(ב)); cancellation within 14 days (s.14ג(ג)); 4 months for disabled people, citizens 65+ and new
  immigrants when the deal included a conversation with the seller (s.14ג1); refund within 14 days, cancellation
  fee at most 5% or 100 ILS (s.14ה); any shown price is the total price in shekels including VAT (s.17א-17ד).
- Standards Law s.9 bans selling products covered by an official standard unless they comply; personal imports
  are exempt only when no licensed professional is needed, and never for food, vehicles or medical products.
  Whether the selling ban reaches a dropship store is open: a lawyer must answer before Stage 2.
- Output VAT on dropship sales to Israelis is open (possible double VAT on baskets over USD 75): a CPA must answer
  before Stage 2.
- Shopify Payments is not available in Israel; an Israeli gateway (for example Grow) is needed and requires a
  registered business. Shopify charges a 2% third-party gateway fee on the Basic plan.
- TikTok: a public auto-post audit is unlikely to pass for a private store tool; the upload ("inbox") route sends a
  draft that Nimrod completes and publishes himself. Instagram Content Publishing works for his own professional
  account with Standard Access (no App Review), at most 50 API posts a day (design limit).
- AliExpress terms (clause 3.2(j), effective 26.9.2026) forbid copying its directories and listings: reads stay
  small, manual-style and within robots.txt (`/w/` search pages and `/item/` pages are not disallowed;
  `/search/*`, `/api/*` are).

## 4. Approaches considered

1. **Paper store only.** Weekly picks graded against random controls on public data. Cost 0. Proves picking skill,
   not that a store sells.
2. **Real store with organic posts only.** Real sales signal at near-zero cost. Needs registration, a gateway, a
   lawyer/CPA answer, customer service.
3. **Showcase only.** A sample store and advert for one product, no measurement. Fast to see, proves nothing.

Market: Israel in Hebrew (chosen) vs the US in English (bigger market and data, but English customer service,
heavier competition, and payments that are harder from Israel).

**Chosen by Nimrod: 1 then 2, staged, Israel in Hebrew.** Showcase work appears inside Stage 1 as the plan the bot
writes for each pick, never as the goal.

## 5. Stage 1 - the paper store (0 ILS)

Runs weekly, in a cloud session like the trader, as scheduled tasks. No accounts, no money.

**5.0 A pilot first (2 weeks, not counted)**
Before anything is frozen, a 2-week pilot runs the cycle without counting toward the gate. It answers three
questions: (1) can the AliExpress "sold" floors and the Zap readings be taken from the cloud session within the
terms, reliably, every week; (2) what is the controls' real hit rate under each reading of condition (b) in 5.2;
(3) how many products the filtered pool really holds per week. If the pilot shows that the "sold" floors cannot be
read reliably within the terms, Nimrod opens a free AliExpress affiliate (Open Platform) account himself, and the
bot reads sales volume through the official API instead (his decision of 2026-11-29). That volume field is a
different number from the page's "sold" floor, so condition (a) of 5.2 is then restated on it before the freeze. The pilot's result sets the frozen numbers in 5.3
(the reading of (b) and the sample size). The controller sets them and shows them to Nimrod before the first
counted week; after that they do not move.

**5.1 The weekly cycle**
1. **Candidates.** Gather candidates from public sources: AliExpress search pages (`/w/` only, a few pages a week,
   within robots.txt and the terms), the Zap public MCP server (`https://mcp.zap.co.il/claude/mcp`, read-only,
   no sign-in: Israeli offers, stores and price history) and Google Trends Israel. TikTok Creative Center is read
   by Nimrod or the bot only if Israel is in its region list [unverified].
2. **Filter.** Drop anything whose planned margin after all Stage 2 fees is under 30% at a price of at most 2.5x
   the landed cost (a product that cannot be sold at a profit is not a fair pick). Drop anything on the exclusion list until a lawyer clears it: food and supplements; cosmetics and
   skin products; medical-like items; mains-powered electrical goods; chargers and power banks; toys and children's
   products; wireless gadgets and drones; weapon-like items. Drop anything whose landed cost (product plus shipping
   to Israel) is USD 75 or more.
3. **Pick and control.** The picker is Claude's judgement in the shop session, on Opus (`claude-opus-5-5`, the
   model rule's "everything else"), driven by one prompt file kept in the repository. Each pick records the model id
   and the prompt file's hash. A prompt change restarts the count from zero; a week run on another model (a usage
   fallback) is tagged and reported separately, and the gate is read with and without it. The picker picks N
   products it judges most likely to become hits (N = 15-20 a week). From
   the same filtered pool, a seeded random draw takes N controls, stratified by starting "sold" band (<1K / 1K-10K /
   10K+) and price band. Picks and controls are written to the journal before any outcome exists, with the day-0
   reading of every signal.
4. **The plan for each pick** (the showcase work, text only in Stage 1). To spare the usage limit the whole
   account shares with the trader, only the top 5 picks of a week get the full plan below; the others get one line
   (product, landed cost, price, margin). If the usage limit is near, the shop session skips the full plans and
   keeps only the picks, controls and readings:
   - product, supplier link and supplier rating;
   - landed cost in USD and ILS; a sale price in ILS; margin after the Stage 2 fees (Shopify 2% gateway fee, the
     gateway's rate and its VAT), on an exempt dealer's basis: an exempt dealer charges no VAT on sales, so the
     shown price is the final price; a check that the order stays under USD 75;
   - AliExpress's own price to Israel for the same item, recorded beside the planned price, so every report shows
     the premium a customer would pay over buying it there himself;
   - expected delivery time to Israel (recent median 10 days, range 5-17, war shock up to 60);
   - a Hebrew product page draft with the legal disclosures and the 14-day cancellation text;
   - three organic video scripts (hook, shots, Hebrew voice-over, captions) and a post caption.
5. **Grade at day 28.** Re-read the same signals for every pick and control.

**5.2 The hit definition (registered before the first outcome is seen)**

A product is a HIT at day 28 when both:
- (a) its AliExpress "sold" floor is at least 2x the day-0 floor (with a day-0 base of at least 100), or rose by at
  least 1,000; and
- (b) Zap shows the product or a close equivalent with more offers or stores than at day 0.

Google Trends Israel is recorded as context only (most niche items read 0). Every pull is stored with its date
and source. AliExpress counts are global and rounded floors, so a hit is evidence of demand, not proof of Israeli
demand: reports say so.

**5.3 The Stage 1 gate (registered after the pilot, then frozen)**
- The sample size per group is set from the pilot's control hit rate, for 80% power to detect a 2x edge, and capped
  at 12 counted weeks. The design's starting figure was 62 per group; a builder's simulation showed that 62 detects a
  3x edge about 83% of the time but a 2x edge only about 38-51% of the time, which is why the pilot sets it.
- The gate is checked once, at the first week both groups reach the frozen size, never week by week until it
  passes.
- The picks' hit rate is at least double the controls' rate, and the difference is significant by Fisher's exact
  test at alpha 0.05 (one-sided, picks better).
- No goalpost moves: the definition, the gate and the pool rules above are frozen once the first week is
  journaled. A change starts a new count from zero.
- Pass: the bot proposes Stage 2 to Nimrod in one message with the result and the Stage 2 costs. Fail: the bot
  reports it plainly, and the project stops or returns to design on his word.

## 6. Stage 2 - a real store, no advertising budget

Starts only after the Stage 1 gate passes and Nimrod says yes. Near-zero, not zero: Shopify offers "3 days free,
then $1/month for 3 months" (Basic is $39/month after that, as seen from a US connection [unverified from
Israel]), and an Israeli gateway costs about 59 ILS/month plus a per-sale rate (Grow's two fee pages disagree:
0.75%, or 0.6% plus 0.4% for Shopify; get a written quote).

**Nimrod does, before the first sale** (the bot gives him a checklist and drafts every form):
1. Open an exempt dealer file (online, free).
2. Get a CPA answer on output VAT for dropship sales to Israelis, and a lawyer answer on the Standards Law selling
   ban and product liability for the chosen products.
3. Open the Shopify store, the gateway account, DSers (free plan) and the supplier account, and pay each supplier
   order himself.
4. Set up his Instagram professional account and a Meta developer app (Standard Access), and the TikTok upload
   route.

**The bot does:**
- builds the store through the official Shopify connector (Hebrew, right-to-left theme; product pages with the
  disclosures, total prices in shekels including VAT, the 14-day cancellation and refund policy, delivery times);
- lists only products that passed Stage 1 as hits or ranked highest, and that a lawyer cleared;
- makes organic posts (images and short videos it can make at no cost, scripts, captions) and sends each to
  Nimrod for approval; TikTok drafts go to his inbox for him to publish; Instagram posts go out only after his
  explicit yes in chat;
- drafts customer replies (delivery status, cancellations, refunds) for him to send; avoids sales chat, since a
  sales conversation extends the cancellation right to 4 months for some customers;
- tracks orders, delivery times, cancellations, refunds and chargebacks.

**The Stage 2 gate (registered now):** over 60 days with at least 30 approved posts:
- pass: at least 10 paid orders, refunds and cancellations under 20% of orders, no chargeback lost, margin
  positive after all fees;
- stop: 0 orders after 30 posts, or a chargeback rate above 1%, or any legal problem.
Pass: the bot proposes Stage 3 with a capped budget. Stop: report and close the store on his word.

## 7. Stage 3 - small paid ads

Only after the Stage 2 gate passes and Nimrod approves a written budget cap (for example 300 ILS for 14 days) and a
written kill rule (for example stop when cost per order exceeds margin per order after 100 ILS of spend). The bot
prepares campaigns; he approves and pays. Out of scope for the first build.

## 7a. Scope of the first build

Stage 1 only: the pilot, the weekly cycle, the journals, the day-28 grading, the gate report and the weekly Hebrew
summary. Stage 2 tooling (the store build, post drafting, order tracking, storage outside the repository) is
designed in detail and built only after the Stage 1 gate passes and Nimrod says yes, so no effort or money goes into
a stage that may never come.

## 8. Where it lives and how it runs

- **Code and state:** a new folder `shop-bot/` in this repository, beside `ai-trader/` (the same arrangement).
  Python, like the trader; tests with `unittest`. State in `shop-bot/state/` (journals of picks, controls,
  readings, grades), reports in `shop-bot/reports/`, logs in `shop-bot/logs/` with the eight Hebrew headings.
  The repository is public: customer data, store logins and addresses never enter it; once Stage 2 starts,
  operational data moves to storage outside the repository that Nimrod controls.
- **Runs:** scheduled tasks in a cloud session of its own (not the trader session), for example Sunday 10:00
  Israel (picks and controls) and a daily light read for the day-28 grades. Nimrod creates the session; the
  controller creates the scheduled tasks on his word.
- **Reports:** a weekly Hebrew summary (picks of the week, grades that matured, running hit rates for picks and
  controls, progress toward the gate). No push notifications at night (23:00-08:00 Israel).

## 9. Decided by Nimrod

- A separate bot from the trader.
- No money until it is shown to work; never waste money.
- Stages 1 and 2 combined (paper first, then organic real store), Israel, Hebrew.
- If AliExpress pages cannot be read within the terms, he opens a free AliExpress affiliate account for the official
  API (answer א of 2026-11-29).

## 10. The controller's calls (he can override any of them)

- The hit definition, the control design and both gates in sections 5.2, 5.3 and 6, chosen so a lucky week cannot
  pass.
- The exclusion list in 5.1.2, until a lawyer clears categories.
- `shop-bot/` in this repository, Python, `unittest`, the trader's working rules.
- Text-only plans in Stage 1 (no paid generation); free tools only.
- No sales chat in Stage 2.

- A 2-week uncounted pilot before the freeze; the sample size set from it, capped at 12 counted weeks; the gate read
  once.
- The picker is Claude on Opus with one versioned prompt file; prompt changes restart the count; fallback weeks are
  tagged.
- Full plans for the top 5 picks a week only; the first build is Stage 1 only.
- Margin on an exempt dealer's basis, a 30% minimum margin at no more than 2.5x landed cost, and AliExpress's own
  Israeli price shown beside every planned price.

## 11. Left to the builder

- The exact way to read AliExpress `/w/` pages and the Zap MCP within their limits, and how to parse them.
- The journal file formats, the seeded random draw, the Fisher test code, the report layout.
- The scheduled-task prompts for the shop session.

## 12. Open risks (from the fact base)

1. Output VAT on dropship sales to Israelis is unresolved (CPA or a tax pre-ruling).
2. Customs may treat the parcels as commercial imports, removing both the VAT and the standards exemptions.
3. The Standards Law selling ban and product liability may reach the store (lawyer).
4. The USD 75 ceiling changed three times in 2026; whether shipping counts is contradictory.
5. Israelis are loyal to AliExpress itself (the most visited retail site in Israel, 9.43M visits in October 2026),
   which offers free 15-day returns: a Hebrew store must earn its margin over a site customers already use.
6. Organic reach is falling (TikTok views -31% year on year); small accounts average about 1,500-2,500 views per
   video. An illustrative estimate is 4-10 orders a month at best.
7. AliExpress terms and endpoint behaviour (login redirects, 503) limit automated reads; the Zap MCP is untested.
8. War or security shocks pushed China delivery to about 60 days in March 2026, which drives "item not received"
   disputes.

Sources: the fact base of 2026-11-29 (kept with the controller's notes), including help.shopify.com,
shopify.com/pricing, grow.business, dsers.com/pricing, apps.shopify.com, developers.facebook.com,
developers.tiktok.com, parcelsapp.com (China-Israel delivery times), he.wikisource.org (Consumer Protection Law,
Standards Law), bizportal.co.il, gadgety.co.il, ynetnews.com, globes.co.il, aliexpress.com/robots.txt and its terms,
zap.co.il/llms.txt, datareportal.com, metricool.com, littledata.io, semrush.com.
