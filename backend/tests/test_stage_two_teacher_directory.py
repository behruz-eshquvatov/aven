from datetime import UTC, datetime, timedelta
from uuid import uuid4

from bson import ObjectId
from httpx import AsyncClient

from app.core.security import create_access_token
from app.infrastructure.database import db_manager

PATH = "/api/v1/teacher/students"


def _headers(user: str, role: str, organization: ObjectId) -> dict[str, str]:
    token = create_access_token(user, f"{user}@test.com", role, str(organization))
    return {"Authorization": f"Bearer {token}"}


async def test_teacher_directory_filters_scopes_and_aggregates_student_progress(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    org, other_org, class_id, second_class, foreign_class, archived_class = (
        ObjectId() for _ in range(6)
    )
    reader, writer, dormant, foreign, disabled, removed, archived = (ObjectId() for _ in range(7))
    teacher = f"teacher-{uuid4().hex}"
    now = datetime.now(UTC).replace(microsecond=0)
    await db["classes"].insert_many(
        [
            {
                "_id": room,
                "teacherId": owner,
                "organizationId": tenant,
                "name": title,
                "status": status,
            }
            for room, owner, tenant, title, status in [
                (class_id, teacher, org, "IELTS 2", "active"),
                (second_class, teacher, org, "IELTS 10", "active"),
                (foreign_class, teacher, other_org, "External", "active"),
                (archived_class, teacher, org, "Archived", "archived"),
            ]
        ]
    )
    await db["users"].insert_many(
        [
            {
                "_id": student,
                "role": "student",
                "email": f"{student}@test.com",
                "fullName": name,
                "organization_id": tenant,
                "is_active": active,
            }
            for student, name, tenant, active in [
                (reader, "Learner 2", org, True),
                (writer, "Learner 10", org, True),
                (dormant, "Quiet", org, True),
                (foreign, "Foreign", other_org, True),
                (disabled, "Disabled", org, False),
                (removed, "Removed", org, True),
                (archived, "Archived", org, True),
            ]
        ]
    )
    await db["class_memberships"].insert_many(
        [
            {"classId": room, "teacherId": teacher, "studentId": str(student), "status": status}
            for room, student, status in [
                (class_id, reader, "active"),
                (second_class, reader, "active"),
                (class_id, writer, "active"),
                (class_id, dormant, "active"),
                (class_id, foreign, "active"),
                (foreign_class, foreign, "active"),
                (class_id, removed, "removed"),
                (class_id, disabled, "active"),
                (archived_class, archived, "active"),
            ]
        ]
    )
    await db["student_task_attempts"].insert_many(
        [
            {
                "studentUserId": reader,
                "status": "completed",
                "taskType": "reading",
                "submittedAt": now - timedelta(days=1),
                "score": {"band": 6.5, "incorrectCount": 3},
                "totalTimeSpentSeconds": 240,
                "payload": {
                    "submission": {
                        "evaluation": {"incorrectItems": [{"blockType": "matching_headings"}] * 3}
                    }
                },
            },
            {
                "studentUserId": str(reader),
                "status": "completed",
                "taskType": "reading",
                "submittedAt": now - timedelta(days=3),
                "score": {"band": 7},
                "totalTimeSpentSeconds": 360,
            },
            {
                "studentUserId": str(reader),
                "status": "in_progress",
                "taskType": "reading",
                "submittedAt": now,
                "score": {"band": 9},
            },
            {
                "studentUserId": str(writer),
                "status": "completed",
                "taskType": "writing_task1",
                "submittedAt": now - timedelta(days=18),
                "score": {"band": 5},
                "totalTimeSpentSeconds": 900,
            },
            {
                "studentUserId": str(foreign),
                "status": "completed",
                "taskType": "reading",
                "score": {"band": 9},
            },
        ]
    )
    await db["student_unit_progress"].insert_one(
        {
            "studentUserId": str(reader),
            "unitId": str(ObjectId()),
            "status": "completed",
            "attemptsCount": 2,
            "completedAt": now,
        }
    )
    await db["writing_task1_analyses"].insert_one(
        {
            "studentUserId": str(writer),
            "status": "completed",
            "diagnosis": {"grammarIssues": ["one", "two"]},
            "criteriaScores": {"grammaticalRangeAccuracy": 4, "lexicalResource": 6},
        }
    )

    headers = _headers(teacher, "teacher", org)
    response = await async_client.get(PATH, headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert [row["studentId"] for row in payload["students"]] == [
        str(reader),
        str(writer),
        str(dormant),
    ]
    reading, writing, quiet = payload["students"]
    assert {row["classId"] for row in reading["classes"]} == {str(class_id), str(second_class)}
    assert reading["averageScore"] == 6.8
    assert reading["weakestArea"] == "Matching Headings"
    assert reading["weakestAreaCount"] == 3
    assert reading["lastActivityAt"] == now.isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )
    assert reading["status"] == "active"
    assert reading["completedUnitsCount"] == 1
    assert reading["summaryMetrics"] == {
        "scoredAttemptsCount": 2,
        "unitAttemptsCount": 2,
        "totalTimeSpentSeconds": 600,
    }
    assert writing["weakestArea"] == "Writing Grammar Accuracy"
    assert writing["weakestAreaCount"] == 3
    assert writing["status"] == quiet["status"] == "no recent activity"
    assert quiet["averageScore"] == 0
    summary = payload["summary"]
    assert summary["statusCount"] == {"active": 1, "norecentactivity": 2}
    assert summary["lowestScore"] == {"value": 0, "studentCount": 1}
    assert summary["highestScore"] == {"value": 6.8, "studentCount": 1}
    assert summary["averageScore"] == 3.9

    results = await async_client.get(
        PATH, headers=headers, params={"search": " grammar ", "page": 20, "limit": 1}
    )
    assert results.json()["summary"] == summary
    assert [row["studentId"] for row in results.json()["students"]] == [str(writer)]
    assert results.json()["pagination"] == {"page": 1, "limit": 1, "total": 1, "totalPages": 1}
    scoped = await async_client.get(PATH, headers=headers, params={"classId": str(second_class)})
    assert scoped.json()["summary"]["totalStudents"] == 1
    assert scoped.json()["students"][0]["classes"] == [
        {"classId": str(second_class), "name": "IELTS 10"}
    ]
    sorted_rows = await async_client.get(
        PATH, headers=headers, params={"sortBy": "score", "sortDirection": "asc", "limit": 2}
    )
    assert [row["studentId"] for row in sorted_rows.json()["students"]] == [
        str(dormant),
        str(writer),
    ]
    for inaccessible in (foreign_class, archived_class, ObjectId()):
        denied = await async_client.get(
            PATH, headers=headers, params={"classId": str(inaccessible)}
        )
        assert denied.status_code == 200
        assert denied.json()["students"] == []
    assert (
        await async_client.get(PATH, headers=_headers(str(reader), "student", org))
    ).status_code == 403
    assert (await async_client.get(PATH)).status_code == 401


async def test_teacher_directory_attempts_preserve_legacy_history_and_bind_detail_to_student(
    async_client: AsyncClient,
):
    db = db_manager.get_database()
    tenant, room, student, peer, outsider, first, latest, writing, analysis, fallback, missing = (
        ObjectId() for _ in range(11)
    )
    teacher = f"teacher-{uuid4().hex}"
    now = datetime.now(UTC).replace(microsecond=123000)
    await db["classes"].insert_one(
        {"_id": room, "teacherId": teacher, "organizationId": tenant, "status": "active"}
    )
    await db["users"].insert_many(
        [
            {
                "_id": user,
                "email": f"{user}@example.com",
                "fullName": name,
                "organizationId": tenant,
                "role": "student",
                "isActive": True,
            }
            for user, name in [
                (student, "Review Student"),
                (peer, "Classroom Peer"),
                (outsider, "Removed Student"),
            ]
        ]
    )
    await db["class_memberships"].insert_many(
        [
            {"classId": room, "teacherId": teacher, "studentId": str(user), "status": status}
            for user, status in [(student, "active"), (peer, "active"), (outsider, "removed")]
        ]
    )
    read = {
        "taskType": "reading",
        "taskRefId": f"book/{student}",
        "sourceType": "reading_full",
        "status": "completed",
    }
    evaluation = {
        "totalQuestions": 40,
        "correctCount": 30,
        "incorrectItems": [
            {
                "questionNumber": 3,
                "questionFamily": "matching",
                "studentAnswer": "X",
                "acceptedAnswers": ["Y"],
            }
        ],
    }
    await db["student_task_attempts"].insert_many(
        [
            {
                "_id": first,
                "studentUserId": student,
                **read,
                "submittedAt": now - timedelta(minutes=1),
                "score": {"correctCount": 30, "totalQuestions": 40},
                "payload": {"evaluation": evaluation},
            },
            {
                "_id": latest,
                "studentUserId": str(student),
                **read,
                "submittedAt": now,
                "score": {"band": 7.5},
                "taskLabel": "Latest Reading",
                "attemptNumber": 2,
            },
            {
                "_id": writing,
                "studentUserId": str(student),
                "taskType": "writing_task1",
                "taskRefId": str(ObjectId()),
                "sourceType": "writing_task1_extra",
                "status": "completed",
                "submittedAt": now - timedelta(minutes=2),
                "score": {"percentage": 71.6},
                "sourceRefs": {"writingTask1AnalysisId": str(analysis)},
            },
            {
                "_id": fallback,
                "studentUserId": str(student),
                "taskType": "reading",
                "taskLabel": "Archive Attempt",
                "status": "in_progress",
                "payload": {"evaluation": evaluation, "unrelatedMetadata": "excluded"},
            },
            *(
                {
                    "studentUserId": str(student),
                    "taskType": "listening",
                    "taskRefId": f"old-{index}",
                    "status": "completed",
                    "submittedAt": now - timedelta(days=index),
                }
                for index in range(1, 101)
            ),
        ]
    )
    await db["writing_task1_analyses"].insert_one(
        {
            "_id": analysis,
            "studentUserId": str(student),
            "status": "completed",
            "overallBand": 6.5,
            "summary": "Feedback from the saved analysis",
            "criteriaScores": {"taskAchievement": 6},
        }
    )
    await db["examination_attempts"].insert_one({"_id": f"native-{peer}", "studentId": str(peer)})
    headers = _headers(teacher, "teacher", tenant)
    path = f"{PATH}/{student}/attempts"
    response = await async_client.get(path, headers=headers)
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["studentName"] == "Review Student"
    assert payload["studentEmail"] == f"{student}@example.com"
    assert payload["count"] == 100
    assert [row["id"] for row in payload["attempts"][:3]] == [str(latest), str(first), str(writing)]
    assert [row["scoreDisplay"] for row in payload["attempts"][:4]] == [
        "7.5 band",
        "30/40",
        "72%",
        "Completed",
    ]
    assert payload["attempts"][1]["attemptNumber"] == 1
    assert payload["attempts"][2]["taskLabel"] == "Writing Task1"

    earlier = await async_client.get(f"{path}/{first}", headers=headers)
    assert earlier.status_code == 200, earlier.text
    detail = earlier.json()
    assert detail["latestAttempt"]["attemptId"] == str(latest)
    assert detail["activeAttemptRef"]["attemptId"] == str(first)
    assert detail["activeAttempt"]["attemptId"] == str(first)
    assert detail["detailSummary"]["evaluation"]["incorrectItems"][0]["acceptedAnswers"] == ["Y"]
    assert detail["detailSummary"]["weakAreas"] == [{"label": "Matching", "incorrectCount": 1}]

    written = await async_client.get(f"{path}/{writing}", headers=headers)
    assert written.status_code == 200
    assert (
        written.json()["activeAttempt"]["writingAnalysis"]["summary"]
        == "Feedback from the saved analysis"
    )
    await db["writing_task1_analyses"].update_one(
        {"_id": analysis}, {"$set": {"studentUserId": str(peer)}}
    )
    mismatch = await async_client.get(f"{path}/{writing}", headers=headers)
    assert mismatch.status_code == 200
    assert mismatch.json()["activeAttempt"]["writingAnalysis"] is None

    archived = await async_client.get(f"{path}/{fallback}", headers=headers)
    assert archived.status_code == 200
    assert archived.json()["activeAttempt"]["_id"] == str(fallback)
    assert archived.json()["activeAttempt"]["payload"] == {"evaluation": evaluation}
    assert archived.json()["task"] == {"taskType": "reading", "title": "Archive Attempt"}

    assert (await async_client.get(f"{path}/{missing}", headers=headers)).status_code == 404
    assert (
        await async_client.get(f"{PATH}/{peer}/attempts/{first}", headers=headers)
    ).status_code == 404
    assert (await async_client.get(f"{path}/native-{peer}", headers=headers)).status_code == 404
    assert (
        await async_client.get(f"{PATH}/{outsider}/attempts", headers=headers)
    ).status_code == 403
    assert (
        await async_client.get(path, headers=_headers(teacher, "teacher", ObjectId()))
    ).status_code == 403
    assert (
        await async_client.get(path, headers=_headers(str(student), "student", tenant))
    ).status_code == 403
