"""GET /api/limits: how many results each journey's search returns.

The web client reads it once per session so screens can say "Showing the
top N matches" without hard-coding the number. Billing/credits (see
app/billing/) will replace the constant with a per-user entitlement; only
app/journeys/shared/limits.py will change then."""

from __future__ import annotations

from fastapi import APIRouter

from app.journeys.shared.limits import JourneyLimits, current_limits

router = APIRouter(tags=["meta"])


@router.get("/api/limits", response_model=JourneyLimits)
async def get_limits() -> JourneyLimits:
    return current_limits()
