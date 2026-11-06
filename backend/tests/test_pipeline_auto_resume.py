"""Auto-resume monitor: dead-worker pipelines get re-enqueued, healthy or
recently-started ones are left alone, and repeated failures end in "error"."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.pipeline_run_log import PipelineRunLog
from app.models.tenant import Company
from app.models.vision import AIModel, Camera, Pipeline
from app.services.pipeline_health_service import (
    HEARTBEAT_KEY,
    RESUME_ATTEMPTS_KEY,
    RESUME_MAX_ATTEMPTS,
    check_and_resume_stalled_pipelines,
)
from app.services.redis_service import TASK_QUEUE_KEY
from tests.conftest import _fake_redis


async def _seed_running_pipeline(db, *, started_seconds_ago: int = 600):
    company = Company(
        id=uuid4(), name=f"Resume {uuid4().hex[:6]}", slug=f"resume-{uuid4().hex[:6]}"
    )
    db.add(company)
    await db.flush()
    camera = Camera(
        id=uuid4(),
        company_id=company.id,
        name="cam",
        stream_url="rtsp://cam.example/stream",
        protocol="rtsp",
    )
    model = AIModel(id=uuid4(), company_id=company.id, name="m", model_type="yolo")
    db.add_all([camera, model])
    await db.flush()
    pipeline = Pipeline(
        id=uuid4(),
        company_id=company.id,
        camera_id=camera.id,
        model_id=model.id,
        status="running",
        is_active=True,
        last_started_at=datetime.now(UTC) - timedelta(seconds=started_seconds_ago),
    )
    db.add(pipeline)
    await db.commit()
    return pipeline


def _queued_pipeline_ids() -> list[str]:
    queue = _fake_redis._data.get(TASK_QUEUE_KEY, [])
    out = []
    for raw in queue:
        payload = json.loads(raw.decode() if isinstance(raw, bytes) else raw)
        out.append(payload["pipeline_id"])
    return out


@pytest.mark.asyncio
async def test_dead_pipeline_is_reenqueued(db_session):
    pipeline = await _seed_running_pipeline(db_session)

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {str(pipeline.id): "resumed"}
    assert str(pipeline.id) in _queued_pipeline_ids()

    log = (
        (
            await db_session.execute(
                select(PipelineRunLog).where(PipelineRunLog.pipeline_id == pipeline.id)
            )
        )
        .scalars()
        .all()
    )
    assert [entry.action for entry in log] == ["auto_resume"]

    # The re-enqueued payload matches a normal start payload shape.
    payload = json.loads(
        (_fake_redis._data[TASK_QUEUE_KEY][-1]).decode()
        if isinstance(_fake_redis._data[TASK_QUEUE_KEY][-1], bytes)
        else _fake_redis._data[TASK_QUEUE_KEY][-1]
    )
    assert payload["action"] == "start"
    assert payload["camera_stream_url"] == "rtsp://cam.example/stream"
    assert payload["ai_config"]["target_fps"] == 12


@pytest.mark.asyncio
async def test_healthy_pipeline_left_alone(db_session):
    pipeline = await _seed_running_pipeline(db_session)
    _fake_redis._data[HEARTBEAT_KEY.format(pid=str(pipeline.id))] = "1"

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {}
    assert str(pipeline.id) not in _queued_pipeline_ids()


@pytest.mark.asyncio
async def test_recently_started_pipeline_gets_grace(db_session):
    pipeline = await _seed_running_pipeline(db_session, started_seconds_ago=5)

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {}
    assert str(pipeline.id) not in _queued_pipeline_ids()


@pytest.mark.asyncio
async def test_gives_up_after_max_attempts(db_session):
    pipeline = await _seed_running_pipeline(db_session)
    _fake_redis._data[RESUME_ATTEMPTS_KEY.format(pid=str(pipeline.id))] = str(
        RESUME_MAX_ATTEMPTS
    )

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {str(pipeline.id): "gave_up"}
    assert str(pipeline.id) not in _queued_pipeline_ids()

    await db_session.refresh(pipeline)
    assert pipeline.status == "error"
    assert pipeline.is_active is False
    assert "Auto-resume gave up" in (pipeline.last_error_message or "")

    log = (
        (
            await db_session.execute(
                select(PipelineRunLog).where(PipelineRunLog.pipeline_id == pipeline.id)
            )
        )
        .scalars()
        .all()
    )
    assert [entry.action for entry in log] == ["auto_resume_giveup"]


@pytest.mark.asyncio
async def test_skips_resume_when_user_stopped(db_session):
    """If status flips away from running before enqueue, do not fight user stop."""
    from sqlalchemy import update

    pipeline = await _seed_running_pipeline(db_session)

    class _Redis:
        async def get(self, key):
            # Heartbeat miss → resume path; flip status before the re-check.
            # Stamp last_stopped_at so a concurrent user-stop is inside the
            # stopping grace window (not force-stopped as a stuck row).
            await db_session.execute(
                update(Pipeline)
                .where(Pipeline.id == pipeline.id)
                .values(
                    status="stopping",
                    is_active=False,
                    last_stopped_at=datetime.now(UTC),
                )
            )
            await db_session.commit()
            return None

        async def incr(self, key):
            return await _fake_redis.incr(key)

        async def expire(self, key, seconds):
            return True

        async def rpush(self, key, value):
            raise AssertionError("must not enqueue after user stop")

        async def publish(self, *a, **k):
            return 1

    actions = await check_and_resume_stalled_pipelines(db_session, _Redis())
    # Depending on whether commit expires the ORM row, we either skip the
    # stopping grace window or hit the fresh-status re-check — never resume.
    assert actions.get(str(pipeline.id)) in (None, "skipped_status_changed")
    assert str(pipeline.id) not in _queued_pipeline_ids()


async def _seed_pipeline(
    db, *, status: str, started_ago: int = 600, stopped_ago: int | None = None
):
    company = Company(
        id=uuid4(), name=f"Resume {uuid4().hex[:6]}", slug=f"resume-{uuid4().hex[:6]}"
    )
    db.add(company)
    await db.flush()
    camera = Camera(
        id=uuid4(),
        company_id=company.id,
        name="cam",
        stream_url="rtsp://cam.example/stream",
        protocol="rtsp",
    )
    model = AIModel(id=uuid4(), company_id=company.id, name="m", model_type="yolo")
    db.add_all([camera, model])
    await db.flush()
    now = datetime.now(UTC)
    pipeline = Pipeline(
        id=uuid4(),
        company_id=company.id,
        camera_id=camera.id,
        model_id=model.id,
        status=status,
        is_active=status in ("running", "starting"),
        last_started_at=now - timedelta(seconds=started_ago),
        last_stopped_at=(
            now - timedelta(seconds=stopped_ago) if stopped_ago is not None else None
        ),
    )
    db.add(pipeline)
    await db.commit()
    return pipeline


@pytest.mark.asyncio
async def test_stuck_stopping_is_force_stopped(db_session):
    pipeline = await _seed_pipeline(
        db_session, status="stopping", started_ago=600, stopped_ago=120
    )

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {str(pipeline.id): "force_stopped"}
    await db_session.refresh(pipeline)
    assert pipeline.status == "stopped"
    assert pipeline.is_active is False
    log = (
        (
            await db_session.execute(
                select(PipelineRunLog).where(PipelineRunLog.pipeline_id == pipeline.id)
            )
        )
        .scalars()
        .all()
    )
    assert [entry.action for entry in log] == ["stop_force"]


@pytest.mark.asyncio
async def test_stuck_stopping_within_grace_left_alone(db_session):
    pipeline = await _seed_pipeline(
        db_session, status="stopping", started_ago=600, stopped_ago=10
    )

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert str(pipeline.id) not in actions
    await db_session.refresh(pipeline)
    assert pipeline.status == "stopping"


@pytest.mark.asyncio
async def test_stuck_starting_is_reenqueued(db_session):
    pipeline = await _seed_pipeline(db_session, status="starting", started_ago=600)

    actions = await check_and_resume_stalled_pipelines(db_session, _fake_redis)

    assert actions == {str(pipeline.id): "resumed"}
    assert str(pipeline.id) in _queued_pipeline_ids()
    await db_session.refresh(pipeline)
    assert pipeline.status == "starting"
