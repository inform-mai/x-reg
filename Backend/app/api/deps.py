import logging
from fastapi import Depends
from sqlalchemy.orm import Session

from app.db.models import User
from app.db.repo import UserRepo
from app.db.session import get_session
from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


def get_current_user(
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> User:
    logger.debug(f"Resolving current user for email: {settings.dev_user_email}")
    user = UserRepo(db).get_or_create_dev_user(
        email=settings.dev_user_email,
        full_name=settings.dev_user_full_name,
    )
    logger.debug(f"Current user resolved successfully: ID={user.id}, Name='{user.full_name}'")
    return user
