"""Seed the v0 default user profile for APP_USER_ID.

Profile is a "risky long-term Roth IRA" shape per ADR 011 rev 5 conversations:
- rt=8 (high tolerance — material individual-name tilt over broad ETFs)
- horizon=long (preserves broad-ETF anchor at high rt)
- themes: user-expressed convictions (multiplicative tilt on top of system priors)

Idempotent: existing profiles are left untouched. Re-run by deleting the
user_profiles row first if you want to reset.
"""

from __future__ import annotations

import argparse
from uuid import UUID

from portfolio_intel.config import get_settings
from portfolio_intel.db.repositories import user_profiles as profile_repo


DEFAULT_PROFILE = {
    "risk_tolerance": 8,
    "time_horizon": "long",
    "max_single_position_pct": 25.0,
    "max_etf_position_pct": 50.0,
    "max_sector_pct": 40.0,
    "max_industry_pct": 30.0,
    "themes": {
        "ai/tech": 1.0,
        "semis": 1.0,
        "quantum": 1.5,
        "space": 1.3,
        "nuclear": 1.3,
        "sports": 1.0,
    },
    "constraints": [],
    "rebalance_preferences": {"cadence": "annual", "drift_threshold_pp": 5.0},
    "alert_preferences": {"telegram": True, "min_severity": "medium"},
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing profile (prior state is snapshotted to user_profile_history).",
    )
    args = parser.parse_args()

    s = get_settings()
    if not s.app_user_id:
        raise SystemExit("APP_USER_ID not set in .env")
    user_id = UUID(s.app_user_id)

    existing = profile_repo.get_profile(user_id)
    if existing and not args.force:
        print(f"Profile already exists for {user_id} — leaving as-is. Pass --force to overwrite.")
        for k in (
            "risk_tolerance",
            "time_horizon",
            "max_single_position_pct",
            "max_etf_position_pct",
            "max_sector_pct",
            "themes",
        ):
            print(f"  {k}: {existing.get(k)}")
        return

    reason = "reseed_default_profile_rev5" if existing else "seed_default_profile"
    profile_repo.upsert_profile(user_id, DEFAULT_PROFILE, reason=reason)
    verb = "Reseeded" if existing else "Seeded"
    print(f"{verb} default profile for {user_id}:")
    for k, v in DEFAULT_PROFILE.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
