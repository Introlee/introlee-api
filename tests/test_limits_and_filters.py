"""Tests for the shared journey limits endpoint and SearchFilters schema.
Pure unit tests: no database, no network."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.journeys.shared.limits import (
    PER_JOURNEY_MAX,
    USER_FACING_MAX,
    JourneyLimits,
    current_limits,
)
from app.journeys.shared.search_filters import CompanySize, SearchFilters, Seniority
from app.main import app


class TestJourneyLimits:
    def test_every_journey_within_global_cap(self) -> None:
        for key, cap in PER_JOURNEY_MAX.items():
            assert cap <= USER_FACING_MAX, key

    def test_current_limits_returns_each_field(self) -> None:
        limits = current_limits()
        assert isinstance(limits, JourneyLimits)
        assert limits.meet_people == PER_JOURNEY_MAX["meet_people"]
        assert limits.founder_customers == PER_JOURNEY_MAX["founder_customers"]
        assert limits.job_seeker == PER_JOURNEY_MAX["job_seeker"]
        assert limits.industry_explore == PER_JOURNEY_MAX["industry_explore"]


class TestLimitsEndpoint:
    def test_get_limits_returns_current_values(self) -> None:
        client = TestClient(app)
        response = client.get("/api/limits")
        assert response.status_code == 200
        body = response.json()
        assert body == {
            "meet_people": PER_JOURNEY_MAX["meet_people"],
            "founder_customers": PER_JOURNEY_MAX["founder_customers"],
            "job_seeker": PER_JOURNEY_MAX["job_seeker"],
            "industry_explore": PER_JOURNEY_MAX["industry_explore"],
        }


class TestSearchFilters:
    def test_empty_by_default(self) -> None:
        assert SearchFilters().is_empty()

    def test_parses_each_field(self) -> None:
        filters = SearchFilters(
            locations=["San Francisco"],
            industries=["software"],
            company_sizes=[CompanySize.M],
            seniority=[Seniority.SENIOR],
            posted_within_days=7,
        )
        assert not filters.is_empty()
        assert filters.posted_within_days == 7

    def test_rejects_email(self) -> None:
        with pytest.raises(ValidationError):
            SearchFilters(locations=["ping@example.com"])

    def test_rejects_unknown_field(self) -> None:
        with pytest.raises(ValidationError):
            SearchFilters.model_validate({"madeup": 1})

    def test_rejects_posted_too_large(self) -> None:
        with pytest.raises(ValidationError):
            SearchFilters(posted_within_days=10_000)
