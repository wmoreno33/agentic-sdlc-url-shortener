from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.repositories.url_repository import URLRepository
from app.services.url_service import URLService


def get_url_service(db: Session = Depends(get_db)) -> URLService:
    return URLService(
        URLRepository(db),
        base_url=settings.base_url,
    )
