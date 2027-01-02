"""User-visible search limits, read by the web client once per session so
the UI can say "Showing the top N matches" without hard-coding the number.

This is a code constant until the billing/credits system takes over (see
app/billing/). At that point a per-user entitlement replaces the constant
and only this module changes; the four journeys stay as they are."""

from __future__ import annotations

from pydantic import BaseModel

USER_FACING_MAX = 10

PER_JOURNEY_MAX: dict[str, int] = {
    "meet_people": 10,
    "founder_customers": 10,
    "job_seeker": 10,
    "industry_explore": 10,
}


class JourneyLimits(BaseModel):
    """Per-journey caps the UI reads."""

    meet_people: int
    founder_customers: int
    job_seeker: int
    industry_explore: int


def current_limits() -> JourneyLimits:
    return JourneyLimits(
        meet_people=PER_JOURNEY_MAX["meet_people"],
        founder_customers=PER_JOURNEY_MAX["founder_customers"],
        job_seeker=PER_JOURNEY_MAX["job_seeker"],
        industry_explore=PER_JOURNEY_MAX["industry_explore"],
    )
