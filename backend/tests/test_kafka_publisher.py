"""Unit tests for the worker Kafka publisher (Phase F3).

Mocks the producer — no real broker. Covers the enable flag, the disabled no-op
path, topic routing, and error-swallowing.
"""

import pytest

from worker import kafka_publisher as kp


def test_is_enabled_flag(monkeypatch):
    monkeypatch.delenv("ENABLE_KAFKA_BROKER", raising=False)
    assert kp.is_enabled() is False
    monkeypatch.setenv("ENABLE_KAFKA_BROKER", "1")
    assert kp.is_enabled() is True


@pytest.mark.asyncio
async def test_publish_event_noop_when_disabled(monkeypatch):
    async def _no_producer():
        return None

    monkeypatch.setattr(kp, "_get_producer", _no_producer)
    # Must return cleanly without a broker.
    await kp.publish_event({"event": "x"})


@pytest.mark.asyncio
async def test_publish_routes_to_correct_topics(monkeypatch):
    calls = []

    class FakeProducer:
        async def send_and_wait(self, topic, value=None):
            calls.append((topic, value))

    async def _producer():
        return FakeProducer()

    monkeypatch.setattr(kp, "_get_producer", _producer)
    await kp.publish_event({"e": 1})
    await kp.publish_pipeline_status({"s": 2})
    assert calls == [
        (kp.TOPIC_EVENTS, {"e": 1}),
        (kp.TOPIC_PIPELINE_STATUS, {"s": 2}),
    ]


@pytest.mark.asyncio
async def test_publish_event_swallows_producer_errors(monkeypatch):
    class BoomProducer:
        async def send_and_wait(self, *a, **k):
            raise RuntimeError("broker down")

    async def _producer():
        return BoomProducer()

    monkeypatch.setattr(kp, "_get_producer", _producer)
    # A broker failure must not propagate into the pipeline hot loop.
    await kp.publish_event({"e": 1})
