"""Event end-to-end latency metric (detection → API delivery)."""

from datetime import UTC, datetime, timedelta

from app.services.event_consumer import (
    _E2E_LATENCY_SANITY_CAP_SECONDS,
    _observe_e2e_latency,
    event_e2e_latency,
)


def _count(event_type: str) -> float:
    """Observation count for one event_type label (0 if the series is absent)."""
    for metric in event_e2e_latency.collect():
        for sample in metric.samples:
            if (
                sample.name.endswith("_count")
                and sample.labels.get("event_type") == event_type
            ):
                return sample.value
    return 0.0


def _sum(event_type: str) -> float:
    for metric in event_e2e_latency.collect():
        for sample in metric.samples:
            if (
                sample.name.endswith("_sum")
                and sample.labels.get("event_type") == event_type
            ):
                return sample.value
    return 0.0


def test_records_positive_latency():
    et = "e2e-live"
    before = _count(et)
    ts = (datetime.now(UTC) - timedelta(seconds=2)).isoformat()
    _observe_e2e_latency({"timestamp": ts}, et)
    assert _count(et) == before + 1
    assert _sum(et) >= 1.5  # ~2s elapsed


def test_naive_timestamp_treated_as_utc():
    et = "e2e-naive"
    before = _count(et)
    ts = (datetime.now(UTC) - timedelta(seconds=1)).replace(tzinfo=None).isoformat()
    _observe_e2e_latency({"timestamp": ts}, et)
    assert _count(et) == before + 1


def test_missing_or_bad_timestamp_is_ignored():
    et = "e2e-bad"
    before = _count(et)
    _observe_e2e_latency({}, et)
    _observe_e2e_latency({"timestamp": None}, et)
    _observe_e2e_latency({"timestamp": "not-a-date"}, et)
    assert _count(et) == before


def test_negative_and_backlog_deltas_dropped():
    et = "e2e-skew"
    before = _count(et)
    # Future timestamp (clock skew) → negative delta → dropped.
    future = (datetime.now(UTC) + timedelta(seconds=30)).isoformat()
    _observe_e2e_latency({"timestamp": future}, et)
    # Older than the sanity cap (backlog/replay) → dropped.
    stale = (
        datetime.now(UTC) - timedelta(seconds=_E2E_LATENCY_SANITY_CAP_SECONDS + 60)
    ).isoformat()
    _observe_e2e_latency({"timestamp": stale}, et)
    assert _count(et) == before


def test_blank_event_type_falls_back_to_detection():
    before = _count("detection")
    ts = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
    _observe_e2e_latency({"timestamp": ts}, "")
    assert _count("detection") == before + 1


def test_wiring_live_measures_dlq_does_not():
    """Live consume defaults to measuring; the DLQ replay caller opts out so
    stale replays can't skew the metric."""
    import inspect

    import app.services.event_consumer as ec

    # Default is measure-on for the live paths.
    assert (
        inspect.signature(ec._try_persist_and_notify)
        .parameters["measure_latency"]
        .default
        is True
    )

    # The DLQ retry loop passes measure_latency=False.
    dlq_src = inspect.getsource(ec.consume_events_dlq)
    assert "measure_latency=False" in dlq_src

    # The live batch path calls the observer.
    batch_src = inspect.getsource(ec._try_persist_and_notify_batch)
    assert "_observe_e2e_latency(" in batch_src
