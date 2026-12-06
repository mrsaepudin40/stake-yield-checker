#!/usr/bin/env python3
"""Stake Yield Checker.

Score whether staking a token is worth it, from a supplied staking
snapshot: the nominal APR against the token's own inflation (the
real yield), the lockup and unstake delay against the holder's
horizon, the fees to enter and exit against the expected yield,
and the slashing, custody, and audit risk of the venue.

Reads one JSON snapshot, writes one JSON report, prints the verdict.
Standard library only. No network calls, no API key.

Usage:
    python3 scripts/check.py --input snapshot.json --output report.json
"""

import argparse
import json
import sys

REQUIRED_FIELDS = [
    "token",
    "chain",
    "staking_type",
    "apr_pct",
    "token_inflation_pct",
    "reward_token_same",
    "lockup_days",
    "unstake_delay_days",
    "holder_horizon_days",
    "stake_amount_usd",
    "min_stake_usd",
    "stake_fee_usd",
    "unstake_fee_usd",
    "slashing_risk",
    "audited",
]

VALID_STAKING_TYPES = ("native", "liquid", "defi", "exchange")
VALID_SLASHING = ("none", "low", "medium", "high")


def fail(message):
    print("ERROR: " + message, file=sys.stderr)
    sys.exit(2)


def check(snapshot):
    for field in REQUIRED_FIELDS:
        if field not in snapshot:
            fail("missing required field: " + field)
    for field in (
        "apr_pct",
        "token_inflation_pct",
        "lockup_days",
        "unstake_delay_days",
        "holder_horizon_days",
        "stake_amount_usd",
        "min_stake_usd",
        "stake_fee_usd",
        "unstake_fee_usd",
    ):
        value = snapshot[field]
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            fail("field %s must be a number" % field)
        if value < 0:
            fail("field %s must not be negative" % field)
    for field in ("token", "chain"):
        if not isinstance(snapshot[field], str) or not snapshot[field]:
            fail("field %s must be a non-empty string" % field)
    if snapshot["staking_type"] not in VALID_STAKING_TYPES:
        fail("staking_type must be one of: " + ", ".join(VALID_STAKING_TYPES))
    if snapshot["slashing_risk"] not in VALID_SLASHING:
        fail("slashing_risk must be one of: " + ", ".join(VALID_SLASHING))
    if not isinstance(snapshot["reward_token_same"], bool):
        fail("reward_token_same must be true or false")
    if not isinstance(snapshot["audited"], bool):
        fail("audited must be true or false")
    if snapshot["holder_horizon_days"] <= 0:
        fail("holder_horizon_days must be above 0")
    if snapshot["stake_amount_usd"] <= 0:
        fail("stake_amount_usd must be above 0")
    uptime = snapshot.get("validator_uptime_pct")
    if uptime is not None:
        if not isinstance(uptime, (int, float)) or isinstance(uptime, bool):
            fail("validator_uptime_pct must be a number or null")
        if uptime < 0 or uptime > 100:
            fail("validator_uptime_pct must be between 0 and 100")

    apr = snapshot["apr_pct"]
    inflation = snapshot["token_inflation_pct"]
    same_token = snapshot["reward_token_same"]
    lockup = snapshot["lockup_days"]
    unstake_delay = snapshot["unstake_delay_days"]
    horizon = snapshot["holder_horizon_days"]
    stake = snapshot["stake_amount_usd"]
    min_stake = snapshot["min_stake_usd"]
    fee_in = snapshot["stake_fee_usd"]
    fee_out = snapshot["unstake_fee_usd"]
    slashing = snapshot["slashing_risk"]
    audited = snapshot["audited"]
    staking_type = snapshot["staking_type"]

    # Real yield: when rewards are paid in the same token, the token's
    # own inflation dilutes them one-for-one. When rewards are paid in
    # a different token, the APR is taken at face value and the reward
    # token's own value is flagged as unknown instead.
    if same_token:
        real_yield_pct = apr - inflation
    else:
        real_yield_pct = apr

    total_fees = fee_in + fee_out
    daily_yield_usd = stake * real_yield_pct / 100.0 / 365.0
    if real_yield_pct > 0:
        expected_yield_usd = daily_yield_usd * horizon
        breakeven_days = total_fees / daily_yield_usd if daily_yield_usd > 0 else None
    else:
        expected_yield_usd = daily_yield_usd * horizon
        breakeven_days = None

    score = 100
    flags = []
    green_flags = []
    unknown_facts = []
    hard_blockers = []

    def deduct(weight, code, reason):
        nonlocal score
        score -= weight
        flags.append({"code": code, "deduction": weight, "reason": reason})

    # --- Hard blockers -------------------------------------------------
    if same_token and real_yield_pct <= 0:
        hard_blockers.append(
            "Real yield is {:.2f}% (APR {:.2f}% minus {:.2f}% token "
            "inflation) — staking loses value in token terms. Do not "
            "stake it.".format(real_yield_pct, apr, inflation)
        )
    if lockup > horizon:
        hard_blockers.append(
            "Lockup is {:.0f} days but your horizon is only {:.0f} days "
            "— the funds stay locked past the time you need them. Do "
            "not stake it.".format(lockup, horizon)
        )
    if stake < min_stake:
        hard_blockers.append(
            "Stake is ${:.2f} but the minimum stake is ${:.2f} — below "
            "the minimum. Do not stake it.".format(stake, min_stake)
        )
    if real_yield_pct > 0 and total_fees >= expected_yield_usd:
        hard_blockers.append(
            "Fees to enter and exit (${:.2f}) are at least the whole "
            "expected yield over your horizon (${:.2f}) — staking "
            "never breaks even. Do not stake it.".format(
                total_fees, expected_yield_usd
            )
        )

    # --- Real yield -----------------------------------------------------
    if same_token:
        yield_desc = (
            "Real yield {:.2f}% (APR {:.2f}% minus {:.2f}% "
            "inflation)".format(real_yield_pct, apr, inflation)
        )
    else:
        yield_desc = (
            "APR {:.2f}% at face value (rewards in a different "
            "token — its own inflation not scored)".format(apr)
        )
    if real_yield_pct >= 10:
        green_flags.append(
            yield_desc + " — comfortably above inflation."
        )
    elif real_yield_pct >= 5:
        green_flags.append(yield_desc + " — beats inflation.")
    elif real_yield_pct >= 3:
        deduct(
            5,
            "real_yield_thin",
            yield_desc + " — only just above inflation; most of "
            "the APR is dilution.",
        )
    elif real_yield_pct >= 1:
        deduct(
            15,
            "real_yield_low",
            yield_desc + " — barely above holding the token "
            "unstaked.",
        )
    else:
        deduct(
            25,
            "real_yield_tiny",
            yield_desc + " — the APR is almost all inflation.",
        )
    if not same_token:
        deduct(
            5,
            "reward_token_differs",
            "Rewards are paid in a different token than the one "
            "staked — the reward's own price is not scored here.",
        )
        unknown_facts.append(
            "reward_token_same is false — the reward token's price "
            "and inflation were not scored; the real yield above "
            "uses the APR at face value."
        )

    # --- Lockup vs horizon ----------------------------------------------
    if lockup == 0:
        green_flags.append("No lockup — funds stay flexible.")
    elif lockup > horizon * 0.5:
        deduct(
            15,
            "lockup_long",
            "Lockup {:.0f} days is more than half of your {:.0f}-day "
            "horizon — most of your holding time is locked.".format(
                lockup, horizon
            ),
        )
    elif lockup > horizon * 0.25:
        deduct(
            10,
            "lockup_medium",
            "Lockup {:.0f} days is over a quarter of your {:.0f}-day "
            "horizon.".format(lockup, horizon),
        )
    else:
        deduct(
            5,
            "lockup_short",
            "Lockup {:.0f} days is a small part of your {:.0f}-day "
            "horizon.".format(lockup, horizon),
        )

    # --- Unstake delay ---------------------------------------------------
    if unstake_delay == 0:
        green_flags.append("No unstake delay — exit is instant.")
    elif unstake_delay > 21:
        deduct(
            15,
            "unstake_delay_long",
            "Unstake delay {:.0f} days — over three weeks to get the "
            "funds back after unstaking.".format(unstake_delay),
        )
    elif unstake_delay > 7:
        deduct(
            10,
            "unstake_delay_medium",
            "Unstake delay {:.0f} days — more than a week to exit.".format(
                unstake_delay
            ),
        )
    else:
        deduct(
            5,
            "unstake_delay_short",
            "Unstake delay {:.0f} days — a short wait to exit.".format(
                unstake_delay
            ),
        )

    # --- Slashing risk ----------------------------------------------------
    if slashing == "none":
        green_flags.append("No slashing risk on this venue.")
    elif slashing == "low":
        deduct(
            5,
            "slashing_low",
            "Slashing risk is low — a small part of the stake can "
            "still be cut for validator faults.",
        )
    elif slashing == "medium":
        deduct(
            15,
            "slashing_medium",
            "Slashing risk is medium — a validator fault can cut a "
            "real share of the stake.",
        )
    else:
        deduct(
            25,
            "slashing_high",
            "Slashing risk is high — a validator fault can cut a "
            "large share of the stake.",
        )

    # --- Venue type -------------------------------------------------------
    if staking_type == "defi":
        deduct(
            10,
            "defi_extra_risk",
            "DeFi staking adds smart-contract and impermanent-loss "
            "risk on top of the staking itself — neither is scored "
            "in the numbers above.",
        )
        unknown_facts.append(
            "staking_type is defi — impermanent loss and the farm "
            "contract's own risk were not scored."
        )
    elif staking_type == "exchange":
        deduct(
            10,
            "exchange_custodial_risk",
            "Exchange staking is custodial — the tokens sit with "
            "the exchange, not in your wallet.",
        )

    # --- Audit -------------------------------------------------------------
    if audited:
        green_flags.append("Staking contract or venue is audited.")
    else:
        deduct(
            15,
            "not_audited",
            "Staking contract or venue is not audited — the code "
            "has no independent review.",
        )

    # --- Break-even on fees ------------------------------------------------
    if breakeven_days is None:
        unknown_facts.append(
            "No positive real yield — break-even on entry and exit "
            "fees never happens."
        )
    elif breakeven_days <= 7:
        green_flags.append(
            "Entry and exit fees (${:.2f}) break even in {:.1f} days "
            "of yield.".format(total_fees, breakeven_days)
        )
    elif breakeven_days <= 30:
        deduct(
            5,
            "breakeven_weeks",
            "Entry and exit fees (${:.2f}) take {:.1f} days of yield "
            "to break even.".format(total_fees, breakeven_days),
        )
    elif breakeven_days <= 90:
        deduct(
            10,
            "breakeven_months",
            "Entry and exit fees (${:.2f}) take {:.1f} days of yield "
            "to break even — over a month of the reward.".format(
                total_fees, breakeven_days
            ),
        )
    else:
        deduct(
            15,
            "breakeven_long",
            "Entry and exit fees (${:.2f}) take {:.1f} days of yield "
            "to break even — most of a quarter of the reward.".format(
                total_fees, breakeven_days
            ),
        )

    # --- Validator uptime ---------------------------------------------------
    if uptime is None:
        unknown_facts.append(
            "validator_uptime_pct not given — validator reliability "
            "was not scored."
        )
    elif uptime >= 99:
        green_flags.append(
            "Validator uptime {:.2f}% — reliable.".format(uptime)
        )
    elif uptime >= 95:
        deduct(
            10,
            "uptime_mediocre",
            "Validator uptime {:.2f}% — below 99%, missed rewards "
            "add up.".format(uptime),
        )
    else:
        deduct(
            20,
            "uptime_poor",
            "Validator uptime {:.2f}% — well below 99%, a large "
            "share of the reward is missed.".format(uptime),
        )

    score = max(0, min(100, score))

    # --- Verdict ---------------------------------------------------------
    if hard_blockers:
        verdict = "DO NOT STAKE"
    elif score >= 90:
        verdict = "STAKE NOW"
    elif score >= 60:
        verdict = "STAKE WITH CARE"
    else:
        verdict = "DO NOT STAKE"

    if same_token:
        yield_part = "APR {:.2f}%, real yield {:.2f}%".format(apr, real_yield_pct)
    else:
        yield_part = "APR {:.2f}% at face value".format(apr)
    summary = (
        "{token} on {chain} ({stype}): {yield_part}, "
        "lockup {lock:.0f}d, unstake {unstake:.0f}d, "
        "fees ${fees:.2f} on ${stake:.2f} staked"
    ).format(
        token=snapshot["token"],
        chain=snapshot["chain"],
        stype=staking_type,
        yield_part=yield_part,
        lock=lockup,
        unstake=unstake_delay,
        fees=total_fees,
        stake=stake,
    )

    return {
        "token": snapshot["token"],
        "chain": snapshot["chain"],
        "staking_type": staking_type,
        "apr_pct": apr,
        "token_inflation_pct": inflation,
        "real_yield_pct": round(real_yield_pct, 2),
        "reward_token_same": same_token,
        "lockup_days": lockup,
        "unstake_delay_days": unstake_delay,
        "holder_horizon_days": horizon,
        "stake_amount_usd": stake,
        "min_stake_usd": min_stake,
        "total_fees_usd": round(total_fees, 4),
        "expected_yield_usd": round(expected_yield_usd, 4),
        "breakeven_days": round(breakeven_days, 1) if breakeven_days is not None else None,
        "slashing_risk": slashing,
        "audited": audited,
        "validator_uptime_pct": uptime,
        "score": score,
        "verdict": verdict,
        "hard_blockers": hard_blockers,
        "flags": flags,
        "green_flags": green_flags,
        "unknown_facts": unknown_facts,
        "summary": summary,
    }


def main():
    parser = argparse.ArgumentParser(description="Stake Yield Checker")
    parser.add_argument("--input", required=True, help="input snapshot JSON")
    parser.add_argument("--output", required=True, help="output report JSON")
    args = parser.parse_args()

    try:
        with open(args.input, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        fail("cannot read input: %s" % exc)
    if not isinstance(snapshot, dict):
        fail("input must be a JSON object")

    report = check(snapshot)

    try:
        with open(args.output, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    except OSError as exc:
        fail("cannot write output: %s" % exc)

    print(
        "{token} on {chain} ({stype}): {score}/100 — {verdict}".format(
            token=report["token"],
            chain=report["chain"],
            stype=report["staking_type"],
            score=report["score"],
            verdict=report["verdict"],
        )
    )
    print(report["summary"])
    for blocker in report["hard_blockers"]:
        print("HARD BLOCKER: " + blocker)
    for flag in report["flags"]:
        print(
            "-{deduction} [{code}] {reason}".format(
                deduction=flag["deduction"],
                code=flag["code"],
                reason=flag["reason"],
            )
        )
    for green in report["green_flags"]:
        print("OK: " + green)
    for unknown in report["unknown_facts"]:
        print("UNKNOWN: " + unknown)


if __name__ == "__main__":
    main()
