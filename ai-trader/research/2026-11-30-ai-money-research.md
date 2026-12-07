# AI trading bots and making money with Claude: overnight research, 2026-11-30

The owner asked on 2026-11-29 at 23:56 (Israel time) for research on YouTube "AI trading bot" videos and on ways to make
money through Claude, with recommendations by 06:00. This note keeps the public, non-personal part of the result. The
personal plan (his own tax, bank and spending steps) went to him directly and is not in this repository.

## How it was done

- 20 research agents, one angle each. The YouTube angles covered Claude trading bots, AI trading experiments, prediction
  markets, crypto bots, options and day trading, and making money with Claude. The other angles covered independent
  evidence on LLM traders, open-source trading repos, forum results, services, apps, freelance AI work, content,
  e-commerce, competitions, fast money in Israel, scams, Israeli law and tax, what Anthropic's products include, and
  Israeli creators.
- 282 distinct videos and episodes were reviewed: 257 YouTube videos, 15 podcast episodes and 10 transcript or summary
  pages. YouTube watch pages sit behind a bot check from the cloud. The check was never got round, so videos were judged
  from search results, descriptions, public transcripts and the material they link to.
- The 193 raw ideas were merged into 32. Each of the 16 strongest ideas was checked by three separate agents: an
  evidence skeptic, an Israeli law and tax check, and an economics and fit check. Each of the other 16 got one combined
  check, for 64 checks in all. A completeness critic then sent 6 more agents to research what the scouts had missed.
  Two independent synthesizers wrote plans, and a judge reconciled them against the evidence.

## What the AI trading bot videos actually show

- Of the 282 videos, 64 titles carried an income or return figure. Only 3 had revenue checked by a third party, all of
  them micro-SaaS videos and none about trading. No trading-profit claim came with a broker statement.
- The real-money tests with full numbers are mostly losses:
  - **Alpha Arena Season 1** ($10,000 of real money per model, crypto perpetuals, 18.10-03.11.2025): Qwen3 Max +22.31%,
    DeepSeek V3.1 +4.89%, Claude Sonnet 4.5 -42.01% (other recaps say -30.8%), Gemini 2.5 Pro -45.6%, Grok 4 -57.9%,
    GPT-5 -58.7%. These figures come from TradeRank's archived snapshot; alphaarena.ai refused every request, so they are
    unverified at the source.
  - **Alpha Arena Season 1.5** (US stocks): about 6 of 32 accounts ended positive.
  - **HKU live FX test** ($100,000 each, 6 weeks): best +9.85%, Claude Opus 4.6 -5.99% over 1,000+ trades.
  - **A study with no look-ahead** (arXiv 2611.19530, 91 runs) found no significant alpha. Market and style exposure
    explained a median 78% of returns.
- The creators reliably earn from their viewers, not from the trading method: courses or paid communities (in at least
  21 videos), their own platform or broker (15), affiliate links (12) and sponsors (8).
- The one LLM use with positive out-of-sample evidence is the design this bot already has. Rules pick and size the
  trades, and the LLM may only veto or shrink them: Anic et al. 2025, out-of-sample Sharpe 0.79 to 1.06 at 2 bps.
  Even so, the evidence is weak (significant only at the 10% level).

## What not to do (evidence-graded)

1. Do not let an LLM trade real money, and do not take the bot live before its 6-month forward gate and the owner's word.
2. Do not buy AI trading bots, signal groups or copy-trading. The CFTC's AI-bot advisory cites Mirror Trading
   International: over $1.7B in bitcoin taken from 23,000+ people.
3. Do not run "Claude arbitrage bot" code from videos, and never paste a seed phrase. Fake tutorials drained 274.6 ETH
   (about $517,000) from 224 victims (crypto.news, TRM Labs).
4. Do not bet on Polymarket or Kalshi from Israel. Gambling law makes the participant liable (Penal Law s.226), and about
   84% of Polymarket wallets are unprofitable.
5. Do not sell trading signals or bot subscriptions in Israel without an ISA licence. An engineer whose robot traded
   clients' accounts was convicted, and the District Court upheld it on 11.10.2026.
6. No day trading, scalping bots, leveraged crypto, prop-firm challenges or 0DTE options. 97% of persistent Brazilian
   day traders lost money. A Claude scalping bot that backtested at 1,968% made about $15 on 4 live trades.
7. No AI content farms. One experiment's 2,000 AI articles earned 1,381 clicks in 16 months.
8. No cold email, SMS or WhatsApp to Israelis without consent: up to 1,000 ILS damages per message (Communications Law
   s.30A).

## Ideas that held up, for an Israeli resident (non-personal)

Nothing in the research makes fast recurring money. The fast money is one-off:
- **Income-tax refund (Form 135)** for up to 6 years back, for salaried people who were over-withheld. Tax year 2020
  closes on 31.12.2026. The Tax Authority's own figure is about 3,600-4,000 ILS per successful request. Filing yourself
  is free; refund firms take 15-25%.
- **Selling unused belongings** with Claude-written Hebrew listings. Occasional sales of personal belongings are outside
  capital-gains tax (Ordinance s.88). The amount is modelled, not measured.
- **Stopping money leaks**: recurring charges, expensive debt against the money-market yield, the electricity supplier,
  the mobile plan. Small but certain.
- **Bank joining grants**: real, but conditioned on a salary credit, and paid months later.

The durable bets are slow:
- A Hebrew Claude service: sessions or set-up packages sold to people the seller already knows, with a 14-day demand
  test before anything is built. Evidence is weak: no source measures how many contacts actually pay.
- The job lever: AI-skill roles and raises. The PwC 2026 AI Jobs Barometer finds a 62% premium on job ads that ask for
  AI skills. That is a comparison of ads, not a measured raise.

## Candidates for the paper trading bot (forward-only, frozen parameters untouched)

All of these are report-only. They read the forward record and change no decision, weight or frozen parameter. They go
to the backlog only on the owner's word, and each still goes through the unit suite and the quant-critic.

| Candidate | What it adds | Backlog status (2026-11-30) |
|---|---|---|
| Forward gate tracker with uncertainty | Days elapsed of the 6 months; excess return against SPY and against the matched mix after costs; a seeded block-bootstrap range; P(Sharpe > SPY) against the 0.8 bar; a rolling decay flag | New |
| After-tax, after-FX gate column and an Israeli tax ledger, with a trade-count monitor | 25% on real realized gains, an ILS basis per lot, the FX spread; a count of trades a year (a high count can make gains business income) | New (the turnover cap is item 7) |
| Scorecard of Claude's veto and shrink value against the shadow book | 20-day excess return of vetoed or shrunk names against passed names, and the veto precision | Items 4, 21, 83 |
| Forward control books | Log-only ledgers: the matched SPY/T-bill mix, SMA(50/200), random same-sector picks, QQQ, BTC and a BTC/cash mix | Partly (items 5, 74) |
| Cost realism | Forward P&L at 0/2/5/10/15/30 bp a side and the break-even cost | Items 6, 69 |
| Tamper evidence | Anchor the journal hash chain outside git, and pin the frozen config with a test | New |
