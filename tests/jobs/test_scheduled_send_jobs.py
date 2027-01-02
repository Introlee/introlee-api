from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.jobs import send_founder_replies, send_scheduled
from tests.jobs.test_job_locks import Redis


@pytest.mark.parametrize("module", [send_scheduled, send_founder_replies])
async def test_send_dispatch_uses_a_fresh_job_id_for_every_tick(monkeypatch, module) -> None:
    user = uuid4()
    calls = []

    async def users_due(db):
        return [user]

    class Queue:
        async def enqueue_job(self, *args, **kwargs):
            calls.append((args, kwargs))
            return object()

    service = getattr(module, "outreach_scheduling", None) or module.reply_schedule
    monkeypatch.setattr(service, "users_due", users_due)
    monkeypatch.setattr(module, "get_arq_pool", Queue)
    assert await module.fan_out(None) == 1
    assert await module.fan_out(None) == 1
    assert calls[0][1]["_job_id"] != calls[1][1]["_job_id"]
    assert str(user) in calls[0][1]["_job_id"]


@pytest.mark.parametrize("module", [send_scheduled, send_founder_replies])
async def test_duplicate_send_worker_never_opens_a_second_session(monkeypatch, module) -> None:
    user = uuid4()
    redis = Redis()
    attempts = []
    name = "send_user_due_job" if module is send_scheduled else "send_founder_reply_job"
    key = f"scheduled-send:{name}:{user}"
    redis.values[key] = "other-live-worker"

    @asynccontextmanager
    async def session():
        attempts.append(True)
        yield SimpleNamespace()

    monkeypatch.setattr(module, "async_session_factory", session)
    assert await getattr(module, name)({"redis": redis}, str(user)) is False
    assert attempts == []


async def test_reusing_worker_context_does_not_reuse_another_jobs_report() -> None:
    from arq import cron

    from app.jobs import scheduled

    async def first(ctx):
        scheduled.report_job(ctx, error_code="source_unavailable", failed=1)

    async def second(ctx):
        return {"queued": 2}

    jobs = [cron(first), cron(second)]
    scheduled.configure(
        jobs,
        service="inroad-api",
        queue="test",
        settings=SimpleNamespace(),
        descriptions={
            first.__qualname__: ("First job", "Exercise a handled failure."),
            second.__qualname__: ("Second job", "Exercise a later healthy job."),
        },
    )
    ctx = {"redis": Redis()}
    await jobs[0].coroutine(ctx)
    assert ctx["scheduled_outcome"] == "failed"
    ctx["scheduled_lock_skipped"] = True
    await jobs[1].coroutine(ctx)
    assert ctx["scheduled_outcome"] == "succeeded"
    assert ctx["scheduled_error_code"] is None
    assert ctx["scheduled_counts"] == {"queued": 2}
    assert "scheduled_lock_skipped" not in ctx


async def test_the_same_cron_cannot_overlap_across_worker_queues() -> None:
    from arq import cron

    from app.jobs import scheduled

    entered, release = asyncio.Event(), asyncio.Event()
    calls = []

    async def work(ctx):
        calls.append(True)
        entered.set()
        if len(calls) == 1:
            await release.wait()

    first, second = cron(work), cron(work)
    for queue, item in (("old-queue", first), ("new-queue", second)):
        scheduled.configure(
            [item],
            service="inroad-api",
            queue=queue,
            settings=SimpleNamespace(),
            descriptions={
                work.__qualname__: ("Find waiting work", "Test an overlapping deployment.")
            },
        )
    redis = Redis()
    task = asyncio.create_task(first.coroutine({"redis": redis}))
    await entered.wait()
    try:
        later = {"redis": redis}
        await second.coroutine(later)
        assert calls == [True]
        assert later["scheduled_lock_skipped"] is True
    finally:
        release.set()
        await task
