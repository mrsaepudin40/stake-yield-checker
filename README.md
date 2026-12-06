# Stake Yield Checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py)
[![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/stake-rules.md)

Check whether staking a token is worth it — the nominal
APR against the token's own inflation (the real yield),
the lockup and unstake delay against the holder's
horizon, the entry and exit fees against the expected
yield, and the slashing, custody, and audit risk of the
venue — scored 0 to 100, with a **STAKE NOW**,
**STAKE WITH CARE**, or **DO NOT STAKE** verdict.

No network calls. No API key. Python 3 standard library only.

## Quick start

```bash
python3 scripts/check.py --input snapshot.json --output report.json
```

Example output:

```
MOON on BSC (exchange): 0/100 — DO NOT STAKE
MOON on BSC (exchange): APR 40.00% at face value, lockup 180d, unstake 21d, fees $10.00 on $500.00 staked
HARD BLOCKER: Lockup is 180 days but your horizon is only 90 days — the funds stay locked past the time you need them. Do not stake it.
-25 [slashing_high] Slashing risk is high — a validator fault can cut a large share of the stake.
-20 [uptime_poor] Validator uptime 92.00% — well below 99%, a large share of the reward is missed.
-15 [lockup_long] Lockup 180 days is more than half of your 90-day horizon — most of your holding time is locked.
```

## How it works

1. Gather the staking facts (advertised APR, token
   inflation, reward token, lockup and unstake delay,
   holding horizon, amount and minimum, entry and exit
   fees, slashing risk, audit status) into one JSON
   snapshot — see `reference/stake-rules.md` for the
   schema.
2. Run `scripts/check.py` on the snapshot. It scores the
   stake and writes a JSON report.
3. Read the verdict before any stake: **STAKE NOW**
   (90–100), **STAKE WITH CARE** (60–89), or
   **DO NOT STAKE** (0–59, or any hard blocker).

Hard blockers — any one ends the check at DO NOT STAKE:

- Real yield is zero or negative (inflation eats the APR)
- Lockup is longer than the holding horizon
- Stake is below the venue minimum
- Entry and exit fees never break even inside the horizon

Deductions — score starts at 100:

| Deduction | Flag |
| --- | --- |
| −25 / −15 / −5 | Real yield under 1% / 1–3% / 3–5% |
| −15 / −10 / −5 | Lockup over half / over a quarter / any of the horizon |
| −15 / −10 / −5 | Unstake delay over 21d / 8–21d / 1–7d |
| −25 / −15 / −5 | Slashing risk high / medium / low |
| −15 | Venue not audited |
| −15 / −10 / −5 | Fees take over 90d / 31–90d / 8–30d of yield to break even |
| −20 / −10 | Validator uptime under 95% / 95–99% |
| −10 | DeFi staking (extra contract + impermanent-loss risk) |
| −10 | Exchange staking (custodial) |
| −5 | Rewards paid in a different token |

## Examples

- `examples/sample-stake-now.json` — BNB liquid stake on
  BSC: APR 6%, inflation 1%, real yield 5%, no lockup,
  no unstake delay, $1,000 staked, $0.50 fees breaking
  even in 3.7 days →
  **95/100, STAKE NOW**. Report:
  `examples/sample-report-stake-now.json`.
- `examples/sample-stake-care.json` — CAKE native stake
  on BSC: APR 18%, inflation 8%, real yield 10%, 14-day
  lockup on a 180-day horizon, 7-day unstake delay,
  $1,000 staked, $2.00 fees →
  **80/100, STAKE WITH CARE**. Report:
  `examples/sample-report-stake-care.json`.
- `examples/sample-do-not-stake.json` — MOON exchange
  stake on BSC: APR 40% in a different reward token,
  180-day lockup on a 90-day horizon, 21-day unstake
  delay, $500 staked, high slashing, unaudited, custodial,
  uptime 92% → **0/100, DO NOT STAKE**. Report:
  `examples/sample-report-do-not-stake.json`.

## What it does NOT do

It never stakes, unstakes, or pays anything. It never
fetches an APR, an inflation rate, or a validator's
uptime — the snapshot is gathered by the agent from the
venue's docs, the token's emission schedule, and the
wallet. See `SKILL.md` for the full workflow.
