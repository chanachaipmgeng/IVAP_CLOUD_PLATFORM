from worker.worker_activity import (
    face_enroll_job_enter,
    face_enroll_job_exit,
    ml_background_jobs,
    playground_job_enter,
    playground_job_exit,
)


def test_ml_background_counters_round_trip():
    assert ml_background_jobs() == {"face_enroll": 0, "playground": 0}
    face_enroll_job_enter()
    face_enroll_job_enter()
    assert ml_background_jobs()["face_enroll"] == 2
    face_enroll_job_exit()
    assert ml_background_jobs()["face_enroll"] == 1
    face_enroll_job_exit()
    playground_job_enter()
    assert ml_background_jobs() == {"face_enroll": 0, "playground": 1}
    playground_job_exit()
    assert ml_background_jobs() == {"face_enroll": 0, "playground": 0}
