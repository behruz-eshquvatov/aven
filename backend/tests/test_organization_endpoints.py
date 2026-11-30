import uuid
from datetime import UTC

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


@pytest.mark.asyncio
async def test_organization_search_and_dropdown(async_client: AsyncClient):
    db = db_manager.get_database()
    suffix = uuid.uuid4().hex[:6]
    org_name_1 = f"Oxford Learning {suffix}"
    org_name_2 = f"Cambridge Center {suffix}"

    from datetime import datetime

    now = datetime.now(UTC)
    # Insert test organizations directly
    await db["organizations"].insert_many(
        [
            {
                "name": org_name_1,
                "normalizedName": org_name_1.lower(),
                "status": "active",
                "createdAt": now,
            },
            {
                "name": org_name_2,
                "normalizedName": org_name_2.lower(),
                "status": "active",
                "createdAt": now,
            },
        ]
    )

    # Search query
    res = await async_client.get(f"/api/v1/organizations/search?q={suffix}")
    assert res.status_code == 200
    data = res.json()
    assert "organizations" in data
    matching = [o for o in data["organizations"] if org_name_1 in o["name"]]
    assert len(matching) == 1
    assert matching[0]["name"] == org_name_1
    assert "_id" in matching[0]

    # Search with empty query returns list
    res_empty = await async_client.get("/api/v1/organizations/search")
    assert res_empty.status_code == 200
    assert len(res_empty.json()["organizations"]) >= 2


@pytest.mark.asyncio
async def test_organization_creation_and_platform_admin_authorization(
    async_client: AsyncClient,
):
    student_token = create_access_token("usr_student", "stu@example.com", "student")
    admin_token = create_access_token("usr_admin", "admin@platform.com", "platform_admin")

    unique_org = f"Global IELTS Hub {uuid.uuid4().hex[:6]}"

    # Unauthenticated -> 401
    unauth = await async_client.post(
        "/api/v1/organizations",
        json={"name": unique_org},
    )
    assert unauth.status_code == 401

    # Student unauthorized -> 403
    forbidden = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"name": unique_org},
    )
    assert forbidden.status_code == 403

    # Platform Admin -> 201 Created
    created = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": unique_org},
    )
    assert created.status_code == 201
    org_data = created.json()["organization"]
    assert org_data["name"] == unique_org
    assert org_data["status"] == "active"
    assert org_data["id"]

    # Duplicate name rejection -> 409
    duplicate = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": unique_org.lower()},
    )
    assert duplicate.status_code == 409


@pytest.mark.asyncio
async def test_multi_tenancy_single_user_multiple_roles(async_client: AsyncClient):
    """
    Demonstrates core architectural requirement:
    A single user can belong to multiple organizations with different roles
    (e.g., teacher in Org A, student in Org B).
    """
    admin_token = create_access_token("usr_platform", "admin@ielts.com", "platform_admin")

    # 1. Create Org A and Org B
    org_a_res = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"Academy Alpha {uuid.uuid4().hex[:6]}"},
    )
    org_a_id = org_a_res.json()["organization"]["id"]

    org_b_res = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"Institute Beta {uuid.uuid4().hex[:6]}"},
    )
    org_b_id = org_b_res.json()["organization"]["id"]

    # 2. Register user
    user_email = f"multiuser_{uuid.uuid4().hex[:6]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Multi Role User",
            "email": user_email,
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "role": "student",
        },
    )
    user_id = reg.json()["user"]["id"]
    user_token = reg.json()["accessToken"]

    # 3. Assign user as TEACHER in Org A
    assign_a = await async_client.post(
        f"/api/v1/organizations/{org_a_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"user_id": user_id, "role": "teacher"},
    )
    assert assign_a.status_code == 200

    # 4. Assign user as STUDENT in Org B
    assign_b = await async_client.post(
        f"/api/v1/organizations/{org_b_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"user_id": user_id, "role": "student"},
    )
    assert assign_b.status_code == 200

    # 5. User checks my-memberships
    my_mems = await async_client.get(
        "/api/v1/organizations/my-memberships",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert my_mems.status_code == 200
    mems = my_mems.json()["memberships"]
    assert len(mems) == 2

    roles_by_org = {m["organization_id"]: m["role"] for m in mems}
    assert roles_by_org[org_a_id] == "teacher"
    assert roles_by_org[org_b_id] == "student"


@pytest.mark.asyncio
async def test_tenant_access_control_and_invitations(async_client: AsyncClient):
    admin_token = create_access_token("usr_platform", "admin@ielts.com", "platform_admin")

    # 1. Create Organization
    org_res = await async_client.post(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": f"Delta IELTS School {uuid.uuid4().hex[:6]}"},
    )
    org_id = org_res.json()["organization"]["id"]

    # 2. Register Org Manager
    manager_email = f"manager_{uuid.uuid4().hex[:6]}@example.com"
    reg_mgr = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Delta Manager",
            "email": manager_email,
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "role": "organization_admin",
        },
    )
    mgr_id = reg_mgr.json()["user"]["id"]
    mgr_token = reg_mgr.json()["accessToken"]

    # Assign manager as organization_admin in Delta School
    await async_client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"user_id": mgr_id, "role": "organization_admin"},
    )

    # 3. Manager creates an invitation
    invitee_email = f"invitee_{uuid.uuid4().hex[:6]}@example.com"
    invite_res = await async_client.post(
        f"/api/v1/organizations/{org_id}/invitations",
        headers={"Authorization": f"Bearer {mgr_token}"},
        json={"email": invitee_email, "role": "student"},
    )
    assert invite_res.status_code == 201
    invite_data = invite_res.json()
    raw_token = invite_data["invitation_token"]
    assert raw_token is not None

    # 4. Invitee registers account
    reg_invitee = await async_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Invited Student",
            "email": invitee_email,
            "password": "Password123!",
            "confirmPassword": "Password123!",
            "role": "student",
        },
    )
    invitee_token = reg_invitee.json()["accessToken"]

    # 5. Invitee accepts invitation
    accept_res = await async_client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {invitee_token}"},
        json={"token": raw_token},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["membership"]["role"] == "student"
    assert accept_res.json()["membership"]["organization_id"] == org_id

    # 6. Re-accepting already accepted invitation fails
    re_accept = await async_client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {invitee_token}"},
        json={"token": raw_token},
    )
    assert re_accept.status_code == 400

    # 7. Foreign user unauthorized access check
    foreign_token = create_access_token("usr_foreign", "foreign@other.com", "student")
    foreign_get = await async_client.get(
        f"/api/v1/organizations/{org_id}",
        headers={"Authorization": f"Bearer {foreign_token}"},
    )
    assert foreign_get.status_code == 403
