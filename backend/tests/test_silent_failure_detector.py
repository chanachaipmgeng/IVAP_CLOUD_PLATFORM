"""Silent failure detector publishes on the pipeline-status WebSocket channel."""

from app.services.redis_service import PIPELINE_STATUS_CHANNEL


def test_silent_failure_uses_pipeline_status_ws_channel():
    from app.tasks import silent_failure_detector as sfd

    assert sfd.PIPELINE_STATUS_CHANNEL == PIPELINE_STATUS_CHANNEL
    assert PIPELINE_STATUS_CHANNEL == "ai_vision:pipeline_status_updates"
