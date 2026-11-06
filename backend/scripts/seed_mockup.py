"""
Seed script to populate ALL tables with realistic mockup data.
All records are linked with proper foreign keys.

Usage:
    cd backend
    python -m scripts.seed_mockup

Creates:
  - 1 Superadmin
  - 2 Companies + CompanySettings (ai_default_config includes face_threshold)
  - 2 Company Admins (1 per company)
  - 4 Regular Users (2 per company)
  - 6 Locations (3 per company)
  - 8 Cameras (4 per company, mixed protocols)
  - AI Models: ทุกน้ำหนัก (`.pt`/`.pth`/`.onnx`/`.engine`) ที่มีจริงใต้ `../models/` สร้าง 1 แถว/ไฟล์; รายชื่อ **catalog** มอบ label งามเมื่อ `fname` ตรง; ไม่มีบน disc = ไม่ seed (UI กรองแถวที่ไม่มีไฟล์)
  - 8 Pipelines (4 per company; includes running face_recognition pipeline)
  - 24+ Events (incl. face_recognition samples for Events UI)
"""

import asyncio
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.models.event import Event
from app.models.setting import CompanySetting
from app.models.tenant import Company, Location
from app.models.user import User, UserRole
from app.models.vision import AIModel, Camera, Pipeline

DEFAULT_PASSWORD = hash_password("password123")

# Repo root …/AI_VISION/models — same folder Docker mounts as /app/models_store on the worker
_REPO_MODELS_DIR = Path(__file__).resolve().parent.parent.parent / "models"
_MODEL_WEIGHT_SUFFIXES = frozenset({".pt", ".pth", ".onnx", ".engine"})


def _list_repo_model_weight_filenames() -> set[str]:
    if not _REPO_MODELS_DIR.is_dir():
        return set()
    return {
        p.name
        for p in _REPO_MODELS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in _MODEL_WEIGHT_SUFFIXES
    }


def _models_store_path(filename: str) -> str:
    return f"/app/models_store/{filename}"


# (display_name, model_type, filename_under_models/, version, config) — YOLO rows are seeded only if filename exists on disk
_YOLO_MODEL_CATALOG: list[tuple[str, str, str, str, dict]] = [
    (
        "PPE Compliance Model",
        "yolov8",
        "ppe_detection.pt",
        "2.1",
        {"classes": ["helmet", "vest", "gloves"]},
    ),
    (
        "Smoking Detection (IVAP)",
        "yolov8",
        "smoking_detection.pt",
        "1.0",
        {"classes": ["smoking", "cigarette"]},
    ),
    (
        "Smoke Detection (IVAP)",
        "yolov8",
        "smoke_detection.pt",
        "1.0",
        {"classes": ["smoke"]},
    ),
    (
        "Fall Detection (IVAP)",
        "yolov8",
        "fall_detection.pt",
        "1.0",
        {"classes": ["fall", "person_fall"]},
    ),
    ("YOLOv8 Person Detector", "yolov8", "yolov8n.pt", "8.0", {"classes": ["person"]}),
    (
        "Intrusion Detection v3",
        "yolov8",
        "yolov8s.pt",
        "3.0",
        {"classes": ["person", "vehicle"]},
    ),
]


def _yolo_seed_rows_for_repo(
    existing: set[str],
) -> list[tuple[str, str, str, str, dict]]:
    """Catalog ก่อน (สวย) แล้วต่อด้วยไฟล์ใน `models/` ที่ยังไม่อยู่ใน catalog."""
    rows: list[tuple[str, str, str, str, dict]] = []
    used: set[str] = set()
    for name, mtype, fname, ver, cfg in _YOLO_MODEL_CATALOG:
        if fname in existing:
            rows.append((name, mtype, _models_store_path(fname), ver, cfg))
            used.add(fname)
    for fname in sorted(existing - used):
        suf = Path(fname).suffix.lower()
        if suf in _MODEL_WEIGHT_SUFFIXES:
            label = Path(fname).stem.replace("_", " ").replace("-", " ").title()
            rows.append(
                (
                    f"{label} ({fname})",
                    "yolov8",
                    _models_store_path(fname),
                    "1.0",
                    {"source_file": fname},
                )
            )
    return rows


async def seed_mockup() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with factory() as db:
        existing = await db.execute(select(Company))
        if existing.scalars().first():
            print("Mockup data already exists. Skipping.")
            await engine.dispose()
            return

        # ── 1. Superadmin ──
        superadmin = User(
            id=uuid4(),
            email="admin@ivap.io",
            hashed_password=DEFAULT_PASSWORD,
            full_name="Platform Superadmin",
            role=UserRole.SUPERADMIN.value,
            company_id=None,
        )
        db.add(superadmin)
        print("  Superadmin: admin@ivap.io / password123")

        # ── 2. Companies ──
        companies_data = [
            {
                "name": "Acme Manufacturing",
                "slug": "acme-mfg",
                "description": "Smart factory with 50+ CCTV cameras",
            },
            {
                "name": "Vision Security Co.",
                "slug": "vision-sec",
                "description": "Security monitoring service provider",
            },
        ]
        companies = []
        for cd in companies_data:
            c = Company(
                id=uuid4(),
                name=cd["name"],
                slug=cd["slug"],
                description=cd["description"],
            )
            db.add(c)
            companies.append(c)
        print(f"  Companies: {len(companies)}")

        # ── 3. Company Settings ──
        for c in companies:
            cs = CompanySetting(
                id=uuid4(),
                company_id=c.id,
                line_notify_token=f"LINE_TOKEN_{c.slug.upper().replace('-', '_')}",
                webhook_url=f"https://hooks.example.com/{c.slug}/alerts",
                notification_enabled=True,
                notification_channels={"line": True, "webhook": True, "email": False},
                ai_default_config={
                    "confidence_threshold": 0.5,
                    "nms_threshold": 0.4,
                    "face_threshold": 0.55,
                },
            )
            db.add(cs)
        print(f"  Company Settings: {len(companies)}")

        # ── 4. Users (Admins + Regular) ──
        users_per_company = []
        for i, c in enumerate(companies):
            admin = User(
                id=uuid4(),
                company_id=c.id,
                email=f"admin@{c.slug.replace('-', '')}.com",
                hashed_password=DEFAULT_PASSWORD,
                full_name=f"{c.name} Admin",
                role=UserRole.COMPANY_ADMIN.value,
            )
            db.add(admin)

            regular_users = []
            for j in range(2):
                u = User(
                    id=uuid4(),
                    company_id=c.id,
                    email=f"user{j + 1}@{c.slug.replace('-', '')}.com",
                    hashed_password=DEFAULT_PASSWORD,
                    full_name=f"Operator {j + 1} ({c.name})",
                    role=UserRole.USER.value,
                )
                db.add(u)
                regular_users.append(u)

            users_per_company.append({"admin": admin, "users": regular_users})
        print(
            f"  Users: {1 + len(companies) * 3} (1 superadmin + {len(companies)} admins + {len(companies) * 2} users)"
        )

        # ── 5. Locations ──
        location_templates = [
            [
                ("Main Factory", "123 Industrial Rd, Bangkok"),
                ("Warehouse A", "456 Storage Lane"),
                ("Office Building", "789 Business Park"),
            ],
            [
                ("HQ Office", "100 Security Blvd"),
                ("Data Center", "200 Tech Park"),
                ("Client Site Alpha", "300 Client Rd"),
            ],
        ]
        locations_per_company = []
        for i, c in enumerate(companies):
            locs = []
            for name, addr in location_templates[i]:
                loc = Location(id=uuid4(), company_id=c.id, name=name, address=addr)
                db.add(loc)
                locs.append(loc)
            locations_per_company.append(locs)
        print(f"  Locations: {sum(len(l) for l in locations_per_company)}")

        # ── 6. Cameras ──
        camera_templates = [
            [
                (
                    "Gate Camera 1",
                    "rtsp://192.168.1.101:554/stream1",
                    "rtsp",
                    "Main entrance gate",
                ),
                (
                    "Factory Floor Cam",
                    "rtsp://192.168.1.102:554/stream1",
                    "rtsp",
                    "Production line monitoring",
                ),
                (
                    "Parking Lot",
                    "rtmp://streaming.local/parking",
                    "rtmp",
                    "Outdoor parking area",
                ),
                (
                    "Office Lobby",
                    "http://192.168.1.200/live/stream.m3u8",
                    "http",
                    "Reception area",
                ),
            ],
            [
                (
                    "Front Door",
                    "rtsp://10.0.0.11:554/ch1",
                    "rtsp",
                    "Client building entrance",
                ),
                (
                    "Server Room",
                    "rtsp://10.0.0.12:554/ch1",
                    "rtsp",
                    "24/7 server room monitoring",
                ),
                (
                    "Perimeter North",
                    "rtsp://10.0.0.13:554/ch1",
                    "rtsp",
                    "Northern fence line",
                ),
                (
                    "Loading Dock",
                    "rtmp://stream.vsec.com/dock",
                    "rtmp",
                    "Delivery area",
                ),
            ],
        ]
        cameras_per_company = []
        for i, c in enumerate(companies):
            cams = []
            locs = locations_per_company[i]
            for j, (name, url, proto, desc) in enumerate(camera_templates[i]):
                cam = Camera(
                    id=uuid4(),
                    company_id=c.id,
                    location_id=locs[j % len(locs)].id,
                    name=name,
                    stream_url=url,
                    protocol=proto,
                    description=desc,
                )
                db.add(cam)
                cams.append(cam)
            cameras_per_company.append(cams)
        print(f"  Cameras: {sum(len(c) for c in cameras_per_company)}")

        # ── 7. AI Models ──
        # file_path สำหรับ YOLO: เฉพาะไฟล์ที่มีจริงใน repo ../models (mount worker → /app/models_store)
        existing_weights = _list_repo_model_weight_filenames()
        yolo_rows = _yolo_seed_rows_for_repo(existing_weights)
        if existing_weights:
            print(
                f"  Models dir: {_REPO_MODELS_DIR} — weights: {', '.join(sorted(existing_weights))}"
            )
        else:
            print(
                f"  Models dir: {_REPO_MODELS_DIR} — (no weight files yet; only InsightFace rows will have runnable paths)"
            )

        insight_row = (
            "InsightFace Recognizer",
            "insightface",
            "buffalo_l",
            "1.0",
            {"det_size": [640, 640]},
        )
        models_per_company = []
        for c in companies:
            mdls = []
            for name, mtype, path, ver, cfg in yolo_rows + [insight_row]:
                m = AIModel(
                    id=uuid4(),
                    company_id=c.id,
                    name=name,
                    model_type=mtype,
                    file_path=path,
                    version=ver,
                    config=cfg,
                )
                db.add(m)
                mdls.append(m)
            models_per_company.append(mdls)
        print(f"  AI Models: {sum(len(m) for m in models_per_company)}")

        # ── 8. Pipelines ──
        pipelines_per_company = []
        for i, c in enumerate(companies):
            cams = cameras_per_company[i]
            mdls = models_per_company[i]
            pipes = []
            yolo_mdls = [m for m in mdls if m.model_type == "yolov8"]
            face_model = next(
                (
                    m
                    for m in mdls
                    if m.model_type in ("insightface", "face_recognition", "face")
                ),
                None,
            )

            if yolo_mdls:
                primary = yolo_mdls[0]
                secondary = yolo_mdls[1] if len(yolo_mdls) > 1 else yolo_mdls[0]

                p1 = Pipeline(
                    id=uuid4(),
                    company_id=cams[0].company_id,
                    camera_id=cams[0].id,
                    model_id=primary.id,
                    ai_config={
                        "models": [
                            {
                                "algorithm_code": "person_detection",
                                "model_type": "yolov8",
                                "confidence": 0.6,
                            },
                            {
                                "algorithm_code": "safety_helmet",
                                "model_type": "yolov8",
                                "confidence": 0.7,
                                "condition": "run_only_if_person_detected",
                            },
                        ],
                        "target_fps": 15,
                    },
                    status="running",
                    is_active=True,
                )
                db.add(p1)
                pipes.append(p1)

                p2_models: list[dict] = []
                smoke_p = (
                    _models_store_path("smoke_detection.pt")
                    if "smoke_detection.pt" in existing_weights
                    else None
                )
                fire_demo_path = None
                for fname in (
                    "ppe_detection.pt",
                    "fall_detection.pt",
                    "smoking_detection.pt",
                ):
                    if fname in existing_weights:
                        fire_demo_path = _models_store_path(fname)
                        break
                if fire_demo_path and fire_demo_path != smoke_p:
                    p2_models.append(
                        {
                            "algorithm_code": "fire_alarm",
                            "model_type": "yolov8",
                            "model_path": fire_demo_path,
                            "confidence": 0.4,
                            "interval_frames": 30,
                        }
                    )
                if smoke_p:
                    p2_models.append(
                        {
                            "algorithm_code": "smoke_alarm",
                            "model_type": "yolov8",
                            "model_path": smoke_p,
                            "confidence": 0.4,
                            "interval_frames": 30,
                        }
                    )
                if not p2_models:
                    p2_models.append(
                        {
                            "algorithm_code": "smoke_alarm",
                            "model_type": "yolov8",
                            "model_path": primary.file_path,
                            "confidence": 0.4,
                            "interval_frames": 30,
                        }
                    )

                p2 = Pipeline(
                    id=uuid4(),
                    company_id=cams[1].company_id,
                    camera_id=cams[1].id,
                    model_id=primary.id,
                    ai_config={"models": p2_models, "target_fps": 10},
                    status="running",
                    is_active=True,
                )
                db.add(p2)
                pipes.append(p2)

                p3 = Pipeline(
                    id=uuid4(),
                    company_id=cams[2].company_id,
                    camera_id=cams[2].id,
                    model_id=secondary.id,
                    ai_config={"confidence_threshold": 0.5, "target_fps": 5},
                    status="stopped",
                    is_active=False,
                )
                db.add(p3)
                pipes.append(p3)
            else:
                print(
                    f"  WARNING: company {c.name!r} has no YOLO weights under {_REPO_MODELS_DIR} — "
                    "skipping mock YOLO pipelines (add .pt files and re-seed)."
                )

            if face_model is not None:
                p_face = Pipeline(
                    id=uuid4(),
                    company_id=cams[3].company_id,
                    camera_id=cams[3].id,
                    model_id=face_model.id,
                    ai_config={
                        "models": [
                            {
                                "algorithm_code": "face_capture",
                                "model_type": "insightface",
                                "confidence": 0.5,
                            },
                        ],
                        "face_threshold": 0.6,
                        "target_fps": 8,
                    },
                    status="running",
                    is_active=True,
                )
                db.add(p_face)
                pipes.append(p_face)

            pipelines_per_company.append(pipes)
        print(f"  Pipelines: {sum(len(p) for p in pipelines_per_company)}")

        # ── 9. Events ──
        event_types = [
            "yolov8_detection",
            "fire_alarm",
            "smoke_alarm",
            "safety_helmet",
            "pedestrian_intrusion",
            "fall_detection",
            "smoking_detected",
            "face_recognition",
        ]
        statuses = ["pending", "pending", "pending", "handled", "dismissed"]
        now = datetime.now(UTC)
        total_events = 0

        for i, c in enumerate(companies):
            pipes = pipelines_per_company[i]
            admin_user = users_per_company[i]["admin"]

            for j in range(10):
                pipe = random.choice(pipes)
                evt_type = random.choice(event_types)
                conf = round(random.uniform(0.4, 0.98), 3)
                status = random.choice(statuses)
                created = now - timedelta(hours=random.randint(1, 168))

                evt = Event(
                    id=uuid4(),
                    pipeline_id=pipe.id,
                    company_id=c.id,
                    event_type=evt_type,
                    payload={
                        "detections": [
                            {
                                "bbox": [
                                    random.randint(50, 200),
                                    random.randint(50, 200),
                                    random.randint(300, 500),
                                    random.randint(300, 500),
                                ],
                                "confidence": conf,
                                "label": evt_type.replace("_", " "),
                                "class_id": 0,
                            }
                        ],
                        "frame_number": random.randint(100, 10000),
                    },
                    snapshot_url=f"/snapshots/{pipe.id}_{uuid4().hex[:8]}.jpg",
                    clip_url=f"/clips/{pipe.id}_{uuid4().hex[:8]}.mp4"
                    if j % 3 == 0
                    else None,
                    confidence=conf,
                    status=status,
                    handled_by=admin_user.id if status == "handled" else None,
                    handled_at=created + timedelta(minutes=random.randint(5, 60))
                    if status == "handled"
                    else None,
                )
                evt.created_at = created
                db.add(evt)
                total_events += 1

            # Face recognition demo rows (Events → Face tab, dashboards)
            face_pipe = pipes[-1]
            demo_user_name = users_per_company[i]["users"][0].full_name
            for known in (True, False):
                label = f"face:{demo_user_name}" if known else "face:Unknown"
                fe = Event(
                    id=uuid4(),
                    pipeline_id=face_pipe.id,
                    company_id=c.id,
                    event_type="face_recognition",
                    payload={
                        "detections": [
                            {
                                "bbox": [120, 80, 280, 320],
                                "confidence": 0.91 if known else 0.72,
                                "label": label,
                                "algorithm_code": "face_capture",
                                "matched_user": demo_user_name if known else None,
                            },
                        ],
                        "frame_number": 1200 + i,
                    },
                    snapshot_url=f"/snapshots/{face_pipe.id}_face_{uuid4().hex[:6]}.jpg",
                    clip_url=None,
                    confidence=0.91 if known else 0.72,
                    status="pending",
                    handled_by=None,
                    handled_at=None,
                )
                fe.created_at = now - timedelta(hours=2 + i)
                db.add(fe)
                total_events += 1

        print(f"  Events: {total_events}")

        await db.commit()

    await engine.dispose()

    print()
    print("=" * 55)
    print("  Mockup data seeded successfully!")
    print("=" * 55)
    print()
    print("  Login credentials:")
    print("    Superadmin:    admin@ivap.io / password123")
    print("    Company Admin: admin@acmemfg.com / password123")
    print("    Company Admin: admin@visionsec.com / password123")
    print("    Regular User:  user1@acmemfg.com / password123")
    print()


if __name__ == "__main__":
    asyncio.run(seed_mockup())
