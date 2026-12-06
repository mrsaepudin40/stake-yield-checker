---
name: stake-yield-checker
description: Check whether staking a token is worth it — the nominal APR against the token's own inflation (the real yield), the lockup and unstake delay against the holder's horizon, the entry and exit fees against the expected yield, and the slashing, custody, and audit risk of the venue — with a STAKE NOW, STAKE WITH CARE, or DO NOT STAKE verdict. No network, no API key.
summary: Read a staking snapshot against inflation, lockup, horizon, and fees, score it 0 to 100, and say plainly whether to stake now, stake with care, or not stake at all.
version: 1.0.0
tags:
  - staking
  - yield
  - APR
  - APY
  - inflation
  - lockup
  - unstake
  - validator
  - slashing
  - crypto
  - onchain
  - BSC
  - EVM
keywords:
  - is staking worth it
  - check staking APR before staking
  - real yield after inflation
  - staking lockup vs horizon
  - unstake delay check
  - staking fees break even
  - slashing risk check
use_cases:
  - Decide whether to stake a token or hold it unstaked
  - Tell a real yield from an APR that is all inflation
  - Stop a stake whose lockup runs past the time the funds are needed
  - Weigh entry and exit fees against the yield over the holding horizon
  - Compare native, liquid, DeFi, and exchange staking on the same score
docs_url: https://github.com/mrsaepudin40/stake-yield-checker
---

# Stake Yield Checker

Check whether staking a token is worth it: the nominal
APR against the token's own inflation (the real yield),
the lockup and unstake delay against the holder's
horizon, the entry and exit fees against the expected
yield, and the slashing, custody, and audit risk of the
venue — scored 0 to 100, with a verdict of STAKE NOW,
STAKE WITH CARE, or DO NOT STAKE.

Use this skill when the user asks whether to stake a
token, whether a high APR is real or just inflation,
whether a lockup is safe for their horizon, whether the
fees to enter and exit are worth the yield, or which
staking venue (native, liquid, DeFi, exchange) is the
safer pick.

Do NOT use it to check whether claiming a reward is
worth the gas (that is the claim-cost-checker's job), to
check a token unlock (that is the token-unlock-checker's
job — it prices the unlock against the market), or to
check a swap quote (that is the swap-quote-checker's
job). This skill answers one question only: is staking
*this* token, on *this* venue, for *this* long, worth
it. A STAKE NOW verdict is not a promise the APR will
hold: APRs move, validators miss blocks, and facts the
snapshot does not list cannot be scored.

## What this skill does NOT do

This skill never stakes, unstakes, delegates, approves,
or pays anything on its own. Every state-changing action
— staking, unstaking, claiming rewards — needs the
user's explicit instruction for that exact token, venue,
amount, and time. A check report is not an instruction
to stake. A DO NOT STAKE verdict is not an instruction
to sell the token.

It never fetches the APR, the inflation, or a validator's
uptime itself and never checks a chain on its own. The
facts in the snapshot — the advertised APR, the token's
emission schedule, the lockup and unstake delay from the
venue's own docs, the fees from the wallet — are gathered
by the agent; the checker only scores the facts in the
input file. It never picks a validator or a venue for the
user: it only scores the ones in the snapshot.

## Requirements

Python 3, a terminal, and read and write access to the working
files. No network calls, no API key, nothing to install. The
checker is `scripts/check.py`, standard library only,
self-contained. The staking facts in the input are gathered by
the agent from the venue's docs, the token's emission
schedule, and the wallet; the checker only does the scoring
on the numbers in the input file.

## Workflow

### 1. Gather the staking snapshot

Ask for the token, the chain, and the staking venue, then
read the staking facts — the advertised APR, the token's
annual inflation, whether rewards are paid in the same
token, the lockup and unstake delay, how long the user
plans to hold, the amount and the venue minimum, the
entry and exit fees, the slashing risk, and whether the
venue is audited — and build one JSON object in the
format in `reference/stake-rules.md`:

- `token`, `chain`: the token and the chain, e.g. `BNB`
  on `BSC`.
- `staking_type`: `native` (validator delegation),
  `liquid` (liquid staking token), `defi` (farm or pool),
  or `exchange` (custodial earn).
- `apr_pct`, `token_inflation_pct`: the advertised APR
  and the token's annual inflation, in percent.
- `reward_token_same`: `true` when rewards are paid in
  the staked token itself, `false` when they are paid in
  a different token.
- `lockup_days`, `unstake_delay_days`: days locked and
  days to get funds back after unstaking; `0` means none.
- `holder_horizon_days`: how long the user plans to hold,
  in days.
- `stake_amount_usd`, `min_stake_usd`: the amount being
  staked and the venue minimum, in USD.
- `stake_fee_usd`, `unstake_fee_usd`: the fees to enter
  and exit (gas plus any venue fee), in USD.
- `slashing_risk`: `none`, `low`, `medium`, or `high`.
- `audited`: `true` when the staking contract or venue is
  audited.
- `validator_uptime_pct`: the validator's uptime, or
  omit it when unknown.

A missing fact scores as no deduction — never as met — and
is listed in the report under `unknown_facts`. When the user
has no real snapshot yet, offer
`examples/sample-stake-now.json` as a test first, and say
clearly that it is invented sample data, not a real stake.

Refuse a snapshot that is not JSON, or that lacks `token`,
`chain`, `staking_type`, `apr_pct`, `token_inflation_pct`,
`reward_token_same`, `lockup_days`, `unstake_delay_days`,
`holder_horizon_days`, `stake_amount_usd`, `min_stake_usd`,
`stake_fee_usd`, `unstake_fee_usd`, `slashing_risk`, or
`audited`. Never invent an APR, an inflation rate, a
lockup, a fee, or a validator uptime.

### 2. Run the checker

Run the checker from the skill folder. It writes a check
report and prints the verdict.

```bash
python3 scripts/check.py --input snapshot.json --output report.json
```

The checker reads only the input file given on the command
line. It makes no network calls and reads no other file. If
it exits with an error, report the error exactly and do not
hand-write a check report to replace it.

### 3. Present the check and get the go-ahead

Report the check before any stake:

- The verdict: STAKE NOW, STAKE WITH CARE, or DO NOT
  STAKE, with the score.
- Every hard blocker, when there is one: real yield zero
  or negative, lockup longer than the horizon, stake
  below the minimum, or fees that never break even.
- Every flag, with its deduction and reason, so the user
  sees exactly what is wrong with staking now — and, for
  STAKE WITH CARE, what to watch (the lockup, the delay,
  the fee, or the risk).
- The green flags, when there are any, so the user sees
  what checked out.
- The unknown facts, when there are any, so the user knows
  which numbers were not scored and must be verified
  before staking.

A DO NOT STAKE verdict means do not stake that token on
that venue for that horizon — a lockup longer than the
horizon cannot be fixed by a higher APR. A STAKE WITH
CARE verdict means the stake is workable: mind the flag
it names, then re-check the fresh APR and fees before
staking. A STAKE NOW verdict still means re-check the APR
right before staking — APRs move between the check and
the transaction. Get the user's explicit go-ahead before
any stake, even for a report that says STAKE NOW.

### 4. Stake and verify

After the user's explicit instruction to stake, stake only
the token, venue, and amount the user named. Then read the
chain back and confirm the stake landed. When the
transaction reverts or fails, stop, report the reason,
and do not retry by changing the inputs. Never mark a
stake received from the attempt alone.

## Files

- `SKILL.md` — this workflow.
- `scripts/check.py` — the complete checker in dependency-free
  Python 3. Run it as shown above. It takes `--input` and
  `--output`.
- `reference/stake-rules.md` — the snapshot schema, the
  deduction weights, the hard blockers, and the verdict
  bands.
- `examples/sample-stake-now.json` — an invented BNB
  liquid stake on BSC: APR 6%, inflation 1%, real yield
  5%, no lockup, no unstake delay, $1,000 staked, $0.50
  fees. Its check report is in
  `examples/sample-report-stake-now.json`.
- `examples/sample-stake-care.json` — an invented CAKE
  native stake on BSC: APR 18%, inflation 8%, real yield
  10%, 14-day lockup on a 180-day horizon, 7-day unstake
  delay, $1,000 staked, $2.00 fees. Its check report is
  in `examples/sample-report-stake-care.json`.
- `examples/sample-do-not-stake.json` — an invented MOON
  exchange stake on BSC: APR 40% in a different reward
  token, 180-day lockup on a 90-day horizon, 21-day
  unstake delay, $500 staked, high slashing, unaudited,
  custodial. Its check report is in
  `examples/sample-report-do-not-stake.json`.

## Provenance

Built from proven on-chain practice: never trust an APR
until the token's own inflation is subtracted from it;
never lock funds past the time they are needed; never
pay entry and exit fees that the yield cannot repay
inside the holding horizon; and never let a big APR
hide a slashing, custody, or unaudited-contract risk.
The rules come from real experience: staking rewards
that shrank in token terms because emission outran the
APR, long unbonding delays that trapped funds during a
drop, and high-APR venues whose rewards arrived in a
different token whose price fell faster than the yield.
