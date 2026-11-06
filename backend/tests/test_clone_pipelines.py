from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.models.user import User
from app.models.vision import AIModel, Pipeline
from tests.conftest import get_auth_headers


@pytest.mark.asyncio
async def test_clone_pipelines_from_template(
    client: AsyncClient,
    superadmin_user: User,
    db_session,
    test_company,
):
    # 1. Create a template company
    from app.models.tenant import Company

    template_company = Company(
        id=uuid4(),
        name="Template Company",
        slug="template-company",
        plan_tier="ppe_starter",
    )
    db_session.add(template_company)
    await db_session.commit()

    # 2. Add an AI Model to the template company
    tpl_model = AIModel(
        id=uuid4(),
        name="Template Face Model",
        company_id=template_company.id,
        model_type="face_recognition",
        file_path="insightface/model.pt",
    )
    db_session.add(tpl_model)

    # 3. Add an AI Model to the target company (test_company) with the SAME file path
    target_model = AIModel(
        id=uuid4(),
        name="Target Face Model",
        company_id=test_company.id,
        model_type="face_recognition",
        file_path="insightface/model.pt",
    )
    db_session.add(target_model)
    await db_session.commit()

    # 4. Add cameras to the template company
    from app.models.vision import Camera

    c1 = Camera(
        id=uuid4(),
        company_id=template_company.id,
        name="Template Entry Camera",
        stream_url="rtsp://10.0.0.1/stream",
        is_active=True,
    )
    c2 = Camera(
        id=uuid4(),
        company_id=template_company.id,
        name="Template Exit Camera",
        stream_url="rtsp://10.0.0.2/stream",
        is_active=True,
    )
    db_session.add_all([c1, c2])
    await db_session.commit()

    # 4.5 Add pipelines to the template company
    p1 = Pipeline(
        id=uuid4(),
        name="Entry Gate Pipeline",
        company_id=template_company.id,
        camera_id=c1.id,
        model_id=tpl_model.id,
        status="running",
        ai_config={"threshold": 0.8},
    )
    p2 = Pipeline(
        id=uuid4(),
        name="Exit Gate Pipeline",
        company_id=template_company.id,
        camera_id=c2.id,
        model_id=tpl_model.id,
        status="stopped",
        ai_config={"threshold": 0.5},
    )
    db_session.add_all([p1, p2])
    await db_session.commit()

    # 5. Call the API to clone
    payload = {"template_company_id": str(template_company.id)}
    headers = get_auth_headers(superadmin_user)
    response = await client.post(
        f"/api/v1/superadmin/companies/{test_company.id}/clone-from-template",
        headers=headers,
        json=payload,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["cloned_count"] == 2

    # 6. Verify cloned pipelines in DB
    from sqlalchemy import select

    stmt = select(Pipeline).where(Pipeline.company_id == test_company.id)
    result = await db_session.execute(stmt)
    cloned_pipelines = result.scalars().all()
    assert len(cloned_pipelines) == 2

    # Verify cloned cameras
    stmt_c = select(Camera).where(Camera.company_id == test_company.id)
    result_c = await db_session.execute(stmt_c)
    cloned_cameras = result_c.scalars().all()
    assert len(cloned_cameras) == 2
    assert cloned_cameras[0].is_active is False

    # Sort by name to check assertions easily
    cloned_pipelines.sort(key=lambda p: p.name)
    assert cloned_pipelines[0].name == "Entry Gate Pipeline (Clone)"
    assert cloned_pipelines[0].model_id == target_model.id  # Model mapped correctly
    assert cloned_pipelines[0].status == "draft"  # Forced to draft
    assert cloned_pipelines[0].camera_id is not None
    assert cloned_pipelines[0].ai_config == {"threshold": 0.8}

    assert cloned_pipelines[1].name == "Exit Gate Pipeline (Clone)"
    assert cloned_pipelines[1].model_id == target_model.id
    assert cloned_pipelines[1].status == "draft"
