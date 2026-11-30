from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager


async def test_class_message_only_creates_notifications_for_owned_active_class_members(
    async_client: AsyncClient,
):
    suffix = uuid4().hex
    teacher_id = f"teacher-{suffix}"
    class_id = ObjectId()
    active_student = ObjectId()
    removed, other_teacher = f"removed-{suffix}", f"other-teacher-{suffix}"
    db = db_manager.get_database()
    await db["users"].insert_one(
        {
            "_id": teacher_id,
            "role": "teacher",
            "email": f"{teacher_id}@test.com",
            "fullName": "Test Teacher",
        }
    )
    await db["classes"].insert_one(
        {"_id": class_id, "teacherId": teacher_id, "name": "Test class", "status": "active"}
    )
    await db["class_memberships"].insert_many(
        [
            {
                "classId": class_id,
                "studentId": str(active_student),
                "teacherId": teacher_id,
                "status": "active",
            },
            {
                "classId": str(class_id),
                "studentId": active_student,
                "teacherId": teacher_id,
                "status": "active",
            },
            {
                "classId": class_id,
                "studentId": removed,
                "teacherId": teacher_id,
                "status": "removed",
            },
            {
                "classId": class_id,
                "studentId": other_teacher,
                "teacherId": "foreign",
                "status": "active",
            },
        ]
    )
    endpoint = f"/api/v1/teacher/classes/{class_id}/message"
    token = create_access_token(teacher_id, f"{teacher_id}@test.com", "teacher")
    headers = {"Authorization": f"Bearer {token}"}
    stranger = create_access_token(f"other-{suffix}", f"other-{suffix}@test.com", "teacher")
    denied = await async_client.post(
        endpoint, headers={"Authorization": f"Bearer {stranger}"}, json={"message": "Test"}
    )
    assert denied.status_code == 404
    invalid = await async_client.post(endpoint, headers=headers, json={"message": "   "})
    assert invalid.status_code == 400
    assert await db["notifications"].count_documents({"data.classId": str(class_id)}) == 0

    sent = await async_client.post(
        endpoint, headers=headers, json={"message": "  Assigned practice  "}
    )
    assert sent.status_code == 200
    assert sent.json() == {"message": "Class message sent.", "recipientsCount": 1}
    items = await db["notifications"].find({"data.classId": str(class_id)}).to_list()
    assert len(items) == 1
    note = items[0]
    assert note["recipientId"] == str(active_student)
    assert note["type"] == "class_message"
    assert note["title"] == "Message from Test Teacher"
    assert note["message"] == "Assigned practice"
    assert note["read"] is False
    assert note["data"] == {
        "classId": str(class_id),
        "className": "Test class",
        "teacherId": teacher_id,
        "teacherName": "Test Teacher",
    }
