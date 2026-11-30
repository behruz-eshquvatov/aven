from bson import ObjectId
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from pymongo.asynchronous.database import AsyncDatabase

from app.core.dependencies import AuthenticatedUser, get_current_user, get_db, require_roles
from app.modules.classrooms.public import ClassroomNotFoundException, ClassroomService
from app.modules.enrollment.public import EnrollmentService
from app.modules.identity.public import IdentityService
from app.modules.notifications.application.class_messages import (
    ClassMessageRejected,
    ClassMessageResult,
    SendClassMessage,
)
from app.modules.notifications.application.inbox import NotificationInbox, NotificationInboxService
from app.modules.notifications.infrastructure.repository import PyMongoNotificationRepository

router = APIRouter(tags=["Notifications"])


class NotificationMessage(BaseModel):
    message: str


class ClassMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = ""


@router.get(
    "/student/notifications",
    dependencies=[Depends(require_roles("student"))],
    response_model=NotificationInbox,
)
@router.get(
    "/teacher/notifications",
    dependencies=[Depends(require_roles("teacher"))],
    response_model=NotificationInbox,
)
async def list_notifications(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
) -> NotificationInbox:
    """List the signed-in user's most recent notifications."""
    return await NotificationInboxService(PyMongoNotificationRepository(db)).list_inbox(
        current_user.id
    )


@router.patch(
    "/student/notifications/{notification_id}/read",
    dependencies=[Depends(require_roles("student"))],
    response_model=NotificationMessage,
)
@router.patch(
    "/teacher/notifications/{notification_id}/read",
    dependencies=[Depends(require_roles("teacher"))],
    response_model=NotificationMessage,
)
async def mark_notification_read(
    notification_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncDatabase = Depends(get_db),
) -> NotificationMessage | JSONResponse:
    """Mark a notification read within the signed-in user's inbox."""
    notification_id = notification_id.strip()
    if not ObjectId.is_valid(notification_id):
        return JSONResponse(status_code=400, content={"message": "Invalid notification id."})
    service = NotificationInboxService(PyMongoNotificationRepository(db))
    if not await service.mark_as_read(current_user.id, notification_id):
        return JSONResponse(status_code=404, content={"message": "Notification not found."})
    return NotificationMessage(message="Notification marked as read.")


@router.post("/teacher/classes/{class_id}/message", response_model=ClassMessageResult)
async def send_class_message(
    class_id: str,
    payload: ClassMessageRequest,
    current_user: AuthenticatedUser = Depends(require_roles("teacher")),
    db: AsyncDatabase = Depends(get_db),
) -> ClassMessageResult | JSONResponse:
    """Send an in-app notification to active students in the teacher's classroom."""
    use_case = SendClassMessage(
        ClassroomService(db),
        EnrollmentService(db),
        IdentityService(db),
        PyMongoNotificationRepository(db),
    )
    try:
        return await use_case.execute(
            class_id, current_user.id, current_user.organization_id, payload.message
        )
    except ClassroomNotFoundException:
        return JSONResponse(status_code=404, content={"message": "Class not found."})
    except ClassMessageRejected as exc:
        return JSONResponse(status_code=400, content={"message": str(exc)})
