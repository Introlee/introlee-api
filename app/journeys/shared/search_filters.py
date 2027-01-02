"""SearchFilters: the fields a user may set when a pipeline's search begins.

One schema for every journey (meet people, founder customers, job seeker,
industry explore). The web client passes the same shape regardless of
journey; each journey's service forwards only the fields it uses, so an
unused field is ignored without error. This mirrors the same schema in
introlee-sourcing's `app/pipelines/shared/filters.py`."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_LOCATIONS = 6
MAX_INDUSTRIES = 6
MAX_SIZES = 6
MAX_SENIORITIES = 6
MAX_CHARS = 80
MAX_POSTED_WITHIN_DAYS = 365


class CompanySize(StrEnum):
    XS = "1-10"
    S = "11-50"
    M = "51-200"
    L = "201-500"
    XL = "501-1000"
    XXL = "1001+"


class Seniority(StrEnum):
    IC = "ic"
    SENIOR = "senior"
    LEAD = "lead"
    MANAGER = "manager"
    DIRECTOR = "director"
    VP = "vp"
    C_LEVEL = "c_level"
    FOUNDER = "founder"


def _clean_strings(values: list[str], *, max_len: int) -> list[str]:
    kept: list[str] = []
    for value in values:
        text = " ".join(str(value).split())
        if not text:
            continue
        if "@" in text or "://" in text:
            raise ValueError("must not hold an email address or a link")
        if len(text) > MAX_CHARS:
            raise ValueError(f"each entry must be at most {MAX_CHARS} characters")
        if text.lower() not in (k.lower() for k in kept):
            kept.append(text)
        if len(kept) >= max_len:
            break
    return kept


class SearchFilters(BaseModel):
    """User-set search filters, sent on the Start screen. Every field is
    optional; an empty SearchFilters() means "no filter applied"."""

    model_config = ConfigDict(extra="forbid")

    locations: list[str] = Field(default_factory=list, max_length=MAX_LOCATIONS)
    industries: list[str] = Field(default_factory=list, max_length=MAX_INDUSTRIES)
    company_sizes: list[CompanySize] = Field(default_factory=list, max_length=MAX_SIZES)
    seniority: list[Seniority] = Field(default_factory=list, max_length=MAX_SENIORITIES)
    posted_within_days: int | None = Field(default=None, ge=1, le=MAX_POSTED_WITHIN_DAYS)

    @field_validator("locations", "industries")
    @classmethod
    def _strings(cls, values: list[str]) -> list[str]:
        return _clean_strings(values, max_len=max(MAX_LOCATIONS, MAX_INDUSTRIES))

    def is_empty(self) -> bool:
        return (
            not self.locations
            and not self.industries
            and not self.company_sizes
            and not self.seniority
            and self.posted_within_days is None
        )


EMPTY_FILTERS = SearchFilters()
