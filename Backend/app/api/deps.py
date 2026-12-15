import logging
from fastapi import Depends, Header
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.models import User
from app.db.session import get_session
from app.config import Settings, get_settings
from app.services.errors import ForbiddenError

logger = logging.getLogger(__name__)


def get_current_user(
    db: Session = Depends(get_session),
    authorization: str | None = Header(default=None),
) -> User:
    if not authorization:
        raise ForbiddenError("Token not provided")

    parts = authorization.split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise ForbiddenError("Invalid token format")

    token = parts[1]

    user = db.scalar(select(User).where(User.session_token == token))
    if not user:
        raise ForbiddenError("Invalid token")

    if not user.is_active:
        raise ForbiddenError("User is deactivated")

    return user
