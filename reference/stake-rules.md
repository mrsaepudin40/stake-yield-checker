# Stake yield rules

How a staking snapshot is scored: the schema, the deduction
weights, the hard blockers, and the verdict bands. The
checker (`scripts/check.py`) implements exactly these
rules.

## Snapshot schema

One JSON object. Required: `token`, `chain`,
`staking_type`, `apr_pct`, `token_inflation_pct`,
`reward_token_same`, `lockup_days`,
`unstake_delay_days`, `holder_horizon_days`,
`stake_amount_usd`, `min_stake_usd`, `stake_fee_usd`,
`unstake_fee_usd`, `slashing_risk`, `audited`. Optional:
`as_of`, `validator_uptime_pct` (`null` when unknown).

The score starts at 100 and deductions subtract from it,
floored at 0. The real yield is the nominal APR minus the
staked token's own annual inflation — but only when the
rewards are paid in the same token that is staked. When
rewards are paid in a different token, the APR is taken at
face value and the reward token's own price and inflation
are listed as unknown, because they cannot be scored from
this snapshot:

`real_yield_pct = apr_pct − token_inflation_pct` (same reward token)
`real_yield_pct = apr_pct` (different reward token, face value)

The expected yield over the holder's horizon and the
break-even time on the entry and exit fees are computed
from the snapshot itself:

`daily_yield_usd = stake_amount_usd × real_yield_pct / 100 / 365`
`expected_yield_usd = daily_yield_usd × holder_horizon_days`
`breakeven_days = (stake_fee_usd + unstake_fee_usd) / daily_yield_usd`

| Field | Type | Meaning |
| --- | --- | --- |
| `token` | string | Token being staked, e.g. `BNB` |
| `chain` | string | Chain the staking is on, e.g. `BSC` |
| `staking_type` | string | One of `native`, `liquid`, `defi`, `exchange` |
| `apr_pct` | number (>= 0) | Nominal APR in percent, as advertised |
| `token_inflation_pct` | number (>= 0) | Annual inflation/emission of the staked token, in percent |
| `reward_token_same` | boolean | `true` when rewards are paid in the staked token itself |
| `lockup_days` | number (>= 0) | Days the stake is locked; `0` means flexible |
| `unstake_delay_days` | number (>= 0) | Days to get the funds back after unstaking; `0` means instant |
| `holder_horizon_days` | number (> 0) | How long the user plans to hold, in days |
| `stake_amount_usd` | number (> 0) | Amount being staked, in USD |
| `min_stake_usd` | number (>= 0) | Minimum stake the venue requires, in USD |
| `stake_fee_usd` | number (>= 0) | Fee to enter the stake (gas + any entry fee), in USD |
| `unstake_fee_usd` | number (>= 0) | Fee to exit the stake (gas + any exit fee), in USD |
| `slashing_risk` | string | One of `none`, `low`, `medium`, `high` |
| `audited` | boolean | `true` when the staking contract or venue is audited |
| `as_of` | string | Date the snapshot was taken, e.g. `2026-12-06` |
| `validator_uptime_pct` | number (0–100) or `null` | Validator uptime in percent, `null` when unknown |

## Hard blockers

Any one of these ends the check at DO NOT STAKE, whatever
the score:

1. **Real yield is zero or negative** — `real_yield_pct <= 0`
   when rewards are paid in the same token. Inflation eats
   the whole APR; staking loses value in token terms.
2. **Lockup is longer than the horizon** — `lockup_days >
   holder_horizon_days`. The funds stay locked past the
   time the user needs them.
3. **Stake is below the minimum** — `stake_amount_usd <
   min_stake_usd`. The venue will not accept the stake.
4. **Fees never break even** — `stake_fee_usd +
   unstake_fee_usd >= expected_yield_usd` over the horizon
   (only when the real yield is positive). Staking loses
   money even if everything else is perfect.

## Deduction weights

Score starts at 100 (higher = more worth staking),
floored at 0. Weights subtract.

| Weight | Flag | Condition |
| --- | --- | --- |
| −25 | `real_yield_tiny` | Real yield under 1% |
| −15 | `real_yield_low` | Real yield 1–3% |
| −5 | `real_yield_thin` | Real yield 3–5% |
| −5 | `reward_token_differs` | Rewards paid in a different token |
| −15 | `lockup_long` | Lockup over half the horizon |
| −10 | `lockup_medium` | Lockup over a quarter of the horizon |
| −5 | `lockup_short` | Any lockup at all, under a quarter of the horizon |
| −15 | `unstake_delay_long` | Unstake delay over 21 days |
| −10 | `unstake_delay_medium` | Unstake delay 8–21 days |
| −5 | `unstake_delay_short` | Unstake delay 1–7 days |
| −25 | `slashing_high` | Slashing risk high |
| −15 | `slashing_medium` | Slashing risk medium |
| −5 | `slashing_low` | Slashing risk low |
| −10 | `defi_extra_risk` | DeFi staking (extra contract + impermanent-loss risk) |
| −10 | `exchange_custodial_risk` | Exchange staking (custodial) |
| −15 | `not_audited` | Staking contract or venue not audited |
| −15 | `breakeven_long` | Fees take over 90 days of yield to break even |
| −10 | `breakeven_months` | Fees take 31–90 days of yield to break even |
| −5 | `breakeven_weeks` | Fees take 8–30 days of yield to break even |
| −20 | `uptime_poor` | Validator uptime under 95% |
| −10 | `uptime_mediocre` | Validator uptime 95–99% |

Green flags (no weight, shown for what checked out):
real yield 5% or more; no lockup; no unstake delay; no
slashing risk; audited venue; fees break even within 7
days of yield; validator uptime 99% or more.

Unknown facts (not scored, listed so the user knows what
was not verified): rewards in a different token (its
price and inflation not scored); DeFi staking
(impermanent loss and farm-contract risk not scored);
validator uptime not given; no positive real yield
(break-even never happens).

## Verdict bands

| Score | Verdict | Meaning |
| --- | --- | --- |
| 90–100 | STAKE NOW | Real yield beats inflation with room to spare, exit is quick, and the fees break even in days |
| 60–89 | STAKE WITH CARE | Worth staking, but one or more costs bite — a lockup, a delay, a fee, or a risk to watch |
| 0–59 | DO NOT STAKE | The yield does not survive inflation, the lockup, the fees, or the risk — hold unstaked instead |
| any hard blocker | DO NOT STAKE | Regardless of score |

## Worked examples

- **BNB liquid staking** (sample-stake-now): APR 6%,
  inflation 1%, real yield 5%, no lockup, no unstake
  delay, $1,000 staked, $0.50 fees breaking even in 3.7
  days, audited, low slashing, uptime 99.9% — only −5
  slashing, **95/100, STAKE NOW**.
- **CAKE native staking** (sample-stake-care): APR 18%,
  inflation 8%, real yield 10%, 14-day lockup on a
  180-day horizon, 7-day unstake delay, $1,000 staked,
  $2.00 fees breaking even in 7.3 days, audited, low
  slashing, uptime 99.5% — −5 lockup, −5 unstake delay,
  −5 slashing, −5 break-even, **80/100, STAKE WITH CARE**.
- **MOON exchange staking** (sample-do-not-stake): APR
  40% in a different reward token, 180-day lockup on a
  90-day horizon, 21-day unstake delay, $500 staked, $10
  fees, high slashing, unaudited, custodial, uptime 92% —
  −5 reward token, −15 lockup, −10 unstake delay, −25
  slashing, −10 custodial, −15 not audited, −5
  break-even, −20 uptime, **0/100, DO NOT STAKE**, with 1
  hard blocker (lockup longer than the horizon).
