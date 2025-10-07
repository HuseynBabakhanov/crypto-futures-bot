# Intraday Manual Workflow Playbook

This playbook outlines the daily cycle around the alert-only futures bot.

## 1. Pre-market (30 min)
- Run `python scripts/manual_watchlist.py --update-config` to refresh the liquid watchlist.
- Review the generated `data/manual_watchlist.json`; copy highlighted pairs into Wataga.
- Mark macro/coin-specific events (listings, unlocks, maintenance) for each active symbol.
- Update support/resistance and key liquidity pools on the 1h/4h charts.

## 2. Session checklist (per trade idea)
- Confirm manual alert summary flags in Telegram (price, volume, order flow, volatility).
- Validate order-book imbalance on Wataga and tape (hidden blocks, liquidity vacuum).
- Calculate position size: `size = (equity * risk%)/(entry - stop)` and cross-check with bot output.
- Record intent in `data/trading_journal_template.csv` before entering the order.
- Execute only if reward/risk ? configured threshold and risk flags are clear.

## 3. Active management
- Trail stop to structure after +1R; partials at +2R per plan.
- Pause after max consecutive losses (default 4) for the configured cooldown minutes.
- Note any unexpected alerts (false signals, latency) for post-session review.

## 4. Post-session (20 min)
- Export fills/PnL from the exchange; reconcile with the journal.
- Tag each trade outcome (playbook, emotions, improvements).
- Adjust alert thresholds or blacklist pairs that produced noise in the session.
- Archive the day’s watchlist snapshot for future reference.

## 5. Weekly maintenance
- Stress-test alert thresholds on historical data (at least 2 volatile days).
- Review win-rate and expectancy by setup from the journal.
- Update `manual_workflow` settings in `config.json` if capital, risk tolerance, or session hours change.

Keep everything in ASCII so scripts remain portable and version control friendly.
