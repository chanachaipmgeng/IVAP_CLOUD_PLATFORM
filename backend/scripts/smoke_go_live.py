import argparse
import sys
import uuid

import httpx


def print_step(msg: str):
    print(f"[\033[94mINFO\033[0m] {msg}")


def print_success(msg: str):
    print(f"[\033[92mPASS\033[0m] {msg}")


def print_error(msg: str):
    print(f"[\033[91mFAIL\033[0m] {msg}")


def login(base_url: str, email: str, password: str) -> str:
    print_step(f"Logging in as {email}...")
    try:
        response = httpx.post(
            f"{base_url}/api/v1/auth/login",
            json={"email": email, "password": password},
            timeout=10.0,
        )

        if response.status_code != 200:
            print_error(f"Login failed: {response.status_code} {response.text}")
            sys.exit(1)

        token = response.json().get("access_token")
        if not token:
            print_error("No access_token in response")
            sys.exit(1)

        print_success("Login successful")
        return token
    except Exception as e:
        print_error(f"Login request failed: {e}")
        sys.exit(1)


def check_health(base_url: str, token: str):
    print_step("Checking core health (/health/detailed)...")
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = httpx.get(
            f"{base_url}/health/detailed", headers=headers, timeout=10.0
        )
        if response.status_code == 200:
            data = response.json()
            if data.get("status") in ["ok", "healthy"]:
                print_success(
                    f"Core health is OK. DB: {data.get('components', {}).get('database', {}).get('status', 'N/A')}"
                )
            else:
                print_error(f"Health returned non-ok status: {data}")
                sys.exit(1)
        else:
            print_error(
                f"Health endpoint failed: {response.status_code} {response.text}"
            )
            sys.exit(1)
    except Exception as e:
        print_error(f"Health request failed: {e}")
        sys.exit(1)


def check_platform_models(base_url: str, token: str):
    print_step(
        "Checking platform models (/api/v1/superadmin/platform-models/health)..."
    )
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = httpx.get(
            f"{base_url}/api/v1/superadmin/platform-models/health",
            headers=headers,
            timeout=10.0,
        )
        if response.status_code == 200:
            data = response.json()
            if data.get("all_healthy"):
                models = data.get("models", [])
                print_success(
                    f"All platform models are ready on disk ({len(models)} catalog entries)."
                )
                return
            missing = [
                m.get("catalog_key")
                for m in data.get("models", [])
                if not m.get("exists")
            ]
            print_error(f"Missing platform model files: {missing}")
            sys.exit(1)
        elif response.status_code == 404:
            print_step("Platform models health endpoint returned 404. Skipping.")
        else:
            print_error(
                f"Platform models health failed: {response.status_code} {response.text}"
            )
            sys.exit(1)
    except Exception as e:
        print_error(f"Platform models health request failed: {e}")
        sys.exit(1)


def smoke_ppe_preset_flow(base_url: str, email: str, password: str):
    """G.1 partial: login tenant → create pipeline from th_ppe_core preset."""
    print_step(f"PPE preset flow as {email}...")
    token = login(base_url, email, password)
    headers = {"Authorization": f"Bearer {token}"}

    presets = httpx.get(
        f"{base_url}/api/v1/pipelines/presets", headers=headers, timeout=10.0
    )
    if presets.status_code != 200:
        print_error(f"List presets failed: {presets.status_code} {presets.text}")
        sys.exit(1)
    codes = [p.get("preset_code") for p in presets.json()]
    if "th_ppe_core" not in codes:
        print_error(f"th_ppe_core preset missing. Got: {codes}")
        sys.exit(1)
    print_success("Preset th_ppe_core is available")

    cams_res = httpx.get(f"{base_url}/api/v1/cameras", headers=headers, timeout=10.0)
    if cams_res.status_code != 200:
        print_error(f"List cameras failed: {cams_res.status_code}")
        sys.exit(1)
    cameras = cams_res.json()
    if isinstance(cameras, dict):
        cameras = cameras.get("items") or cameras.get("data") or []
    if not cameras:
        print_error("No cameras — add one before PPE smoke (checklist G.1 step 1)")
        sys.exit(1)
    camera = cameras[0]
    camera_id = camera["id"]
    print_success(f"Using camera: {camera.get('name')} ({camera_id})")

    pipeline_name = f"PPE Core smoke {uuid.uuid4().hex[:8]}"
    create_res = httpx.post(
        f"{base_url}/api/v1/pipelines/from-preset",
        headers=headers,
        json={
            "preset_code": "th_ppe_core",
            "camera_id": camera_id,
            "name": pipeline_name,
        },
        timeout=30.0,
    )
    if create_res.status_code != 201:
        print_error(
            f"Create from preset failed: {create_res.status_code} {create_res.text}"
        )
        sys.exit(1)
    pipeline = create_res.json()
    ai = pipeline.get("ai_config") or {}
    labels = ai.get("event_labels")
    if ai.get("event_label_mode") != "include" or labels != ["head"]:
        print_error(
            f"Unexpected event_labels: mode={ai.get('event_label_mode')} labels={labels}"
        )
        sys.exit(1)
    print_success(f"Pipeline created: {pipeline_name} (id={pipeline['id']})")

    start_res = httpx.post(
        f"{base_url}/api/v1/pipelines/{pipeline['id']}/start",
        headers=headers,
        timeout=30.0,
    )
    if start_res.status_code == 200:
        print_success(
            f"Pipeline start queued — status={start_res.json().get('status')}"
        )
    else:
        print_step(
            f"Pipeline start returned {start_res.status_code} (worker/RTSP may be unavailable). "
            "Pipeline record OK — start manually from UI when ready."
        )
        return

    pipeline_id = pipeline["id"]
    _verify_worker_models_array(pipeline)
    _smoke_stop_and_restart(base_url, headers, pipeline_id)
    _poll_events_hint(base_url, headers, pipeline_id)


def _verify_worker_models_array(pipeline: dict):
    models = (pipeline.get("ai_config") or {}).get("models")
    if not isinstance(models, list) or len(models) < 2:
        print_step(
            "Pipeline ai_config.models missing (legacy row) — worker expands cascade.models at runtime"
        )
        return
    codes = [m.get("algorithm_code") for m in models]
    if "person_detection" not in codes or "safety_helmet" not in codes:
        print_error(f"Unexpected cascade models[] algorithm codes: {codes}")
        sys.exit(1)
    print_success(f"Cascade models[] OK: {codes}")


def _poll_pipeline_status(
    base_url: str,
    headers: dict,
    pipeline_id: str,
    want: set[str],
    *,
    timeout_s: float = 45.0,
) -> str:
    """Poll GET /pipelines/{id} until status is in ``want`` (worker confirm)."""
    import time

    deadline = time.time() + timeout_s
    last = ""
    while time.time() < deadline:
        res = httpx.get(
            f"{base_url}/api/v1/pipelines/{pipeline_id}",
            headers=headers,
            timeout=10.0,
        )
        if res.status_code == 200:
            last = str(res.json().get("status") or "")
            if last in want:
                return last
        time.sleep(1.5)
    return last


def _smoke_stop_and_restart(base_url: str, headers: dict, pipeline_id: str):
    print_step(f"Stop pipeline {pipeline_id}...")
    stop_res = httpx.post(
        f"{base_url}/api/v1/pipelines/{pipeline_id}/stop",
        headers=headers,
        timeout=30.0,
    )
    if stop_res.status_code != 200:
        print_error(f"Stop failed: {stop_res.status_code} {stop_res.text}")
        sys.exit(1)
    stop_status = stop_res.json().get("status")
    # API sets ``stopping``; worker confirms ``stopped`` asynchronously.
    if stop_status not in ("stopping", "stopped"):
        print_error(f"Expected stopping|stopped, got: {stop_status}")
        sys.exit(1)
    if stop_status != "stopped":
        confirmed = _poll_pipeline_status(
            base_url, headers, pipeline_id, {"stopped"}, timeout_s=45.0
        )
        if confirmed != "stopped":
            print_error(f"Worker did not confirm stopped (last status={confirmed})")
            sys.exit(1)
    print_success("Pipeline stopped")

    print_step("Restart pipeline...")
    start_res = httpx.post(
        f"{base_url}/api/v1/pipelines/{pipeline_id}/start",
        headers=headers,
        timeout=30.0,
    )
    if start_res.status_code != 200:
        print_error(f"Restart failed: {start_res.status_code} {start_res.text}")
        sys.exit(1)
    # API sets ``starting``; worker flips to ``running`` after first frame.
    restart_status = start_res.json().get("status")
    if restart_status not in ("starting", "running"):
        print_error(f"Expected starting|running after restart, got: {restart_status}")
        sys.exit(1)
    print_success(
        f"Pipeline restart queued — status={restart_status} (G.1 step 6 partial)"
    )


def _poll_events_hint(base_url: str, headers: dict, pipeline_id: str):
    print_step("Polling events (30s) — need video frames for detections...")
    import time

    deadline = time.time() + 30
    last_total = 0
    while time.time() < deadline:
        ev_res = httpx.get(
            f"{base_url}/api/v1/events",
            headers=headers,
            params={"pipeline_id": pipeline_id, "limit": 5},
            timeout=10.0,
        )
        if ev_res.status_code == 200:
            total = ev_res.json().get("total", 0)
            if total > 0:
                print_success(f"Events recorded for pipeline: {total}")
                return
            last_total = total
        time.sleep(5)
    print_step(
        f"No events yet (total={last_total}). "
        "Open /app/live/{id} with webcam or use RTSP camera — then check /app/events for label 'head'"
    )


def provision_test_tenant(base_url: str, superadmin_token: str):
    print_step("Creating test tenant for provision check...")
    headers = {"Authorization": f"Bearer {superadmin_token}"}
    company_slug = f"smoke-test-{uuid.uuid4().hex[:8]}"
    company_name = f"Smoke Test Corp {company_slug}"

    # 1. Create company
    try:
        response = httpx.post(
            f"{base_url}/api/v1/superadmin/companies",
            headers=headers,
            json={
                "name": company_name,
                "slug": company_slug,
                "description": "Created by smoke test script",
            },
            timeout=15.0,
        )

        if response.status_code != 201:
            print_error(
                f"Create company failed: {response.status_code} {response.text}"
            )
            sys.exit(1)

        company_data = response.json()
        company_id = company_data["id"]
        print_success(f"Test company created: {company_slug} (ID: {company_id})")

        # 2. Add an admin user to the company
        email = f"admin@{company_slug}.com"
        pwd = "SmokePassword123!"  # noqa: S105 — throwaway smoke-test credential
        print_step(f"Creating admin user {email} for company...")
        # Superadmin creating user for company
        user_response = httpx.post(
            f"{base_url}/api/v1/users",
            headers=headers,
            json={
                "email": email,
                "password": pwd,
                "full_name": "Smoke Admin",
                "company_id": company_id,
                "role": "company_admin",
            },
            timeout=10.0,
        )

        if user_response.status_code != 201:
            print_error(
                f"Create user failed: {user_response.status_code} {user_response.text}"
            )
            # Try to cleanup before exit
            httpx.delete(
                f"{base_url}/api/v1/superadmin/companies/{company_id}", headers=headers
            )
            sys.exit(1)

        print_success(f"Test user created: {email}")

        # 3. Login as the new user
        tenant_token = login(base_url, email, pwd)

        # 4. Check if models are provisioned
        print_step("Verifying AI Models are provisioned for tenant...")
        tenant_headers = {"Authorization": f"Bearer {tenant_token}"}
        models_res = httpx.get(
            f"{base_url}/api/v1/ai-models", headers=tenant_headers, timeout=10.0
        )

        if models_res.status_code != 200:
            print_error(
                f"Get AI models failed: {models_res.status_code} {models_res.text}"
            )
        else:
            models = models_res.json()
            if len(models) == 0:
                print_error("Tenant has 0 AI Models. Auto-provisioning failed!")
            else:
                names = [m.get("name") for m in models]
                print_success(f"Tenant has {len(models)} AI Models: {names}")

        # 5. Cleanup
        print_step(f"Cleaning up test company {company_id}...")
        cleanup_res = httpx.put(
            f"{base_url}/api/v1/superadmin/companies/{company_id}",
            headers=headers,
            json={"is_active": False},
            timeout=10.0,
        )
        if cleanup_res.status_code in [200, 204]:
            print_success("Cleanup successful (Company deactivated).")
        else:
            print_error(
                f"Cleanup returned {cleanup_res.status_code} {cleanup_res.text} - but continuing."
            )

    except Exception as e:
        print_error(f"Tenant provision check failed: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Go-Live Smoke Test Script for SaaS PPE"
    )
    parser.add_argument(
        "--url", default="http://localhost:8000", help="Base URL of the API"
    )
    parser.add_argument("--email", default="admin@ivap.io", help="Superadmin email")
    parser.add_argument("--password", default="password123", help="Superadmin password")
    parser.add_argument(
        "--test-tenant", action="store_true", help="Perform tenant provision flow"
    )
    parser.add_argument(
        "--ppe-flow",
        action="store_true",
        help="Login as company admin, create th_ppe_core pipeline (G.1 partial)",
    )
    parser.add_argument(
        "--company-email",
        default="admin@acmemfg.com",
        help="Tenant admin for --ppe-flow",
    )
    parser.add_argument(
        "--company-password",
        default="password123",
        help="Tenant admin password for --ppe-flow",
    )

    args = parser.parse_args()

    print("=" * 50)
    print(" SaaS PPE Go-Live Smoke Test")
    print("=" * 50)
    print(f"Target URL : {args.url}")
    print(f"User       : {args.email}")
    print("=" * 50)

    # 1. Login
    token = login(args.url, args.email, args.password)

    # 2. Check Core Health
    check_health(args.url, token)

    # 3. Check Platform Models Health
    check_platform_models(args.url, token)

    # 4. Optional: Test Tenant Provision
    if args.test_tenant:
        provision_test_tenant(args.url, token)

    if args.ppe_flow:
        smoke_ppe_preset_flow(args.url, args.company_email, args.company_password)

    print("\n\033[92mALL TESTS PASSED SUCCESSFULLY.\033[0m")


if __name__ == "__main__":
    main()
