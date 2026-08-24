from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.url import URLMapping


class URLRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        *,
        short_code: str,
        original_url: str,
        expires_at=None,
        description: str = None,  # Added new description parameter
    ) -> URLMapping:
        entity = URLMapping(
            short_code=short_code,
            original_url=original_url,
            expires_at=expires_at,
            description=description,  # Set the description in the entity
        )
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def get_by_code(self, short_code: str) -> URLMapping | None:
        statement = select(URLMapping).where(URLMapping.short_code == short_code)
        return self.db.scalar(statement)

    def increment_clicks(self, entity: URLMapping) -> URLMapping:
        entity.click_count += 1
        self.db.add(entity)
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def delete(self, entity: URLMapping) -> None:
        self.db.delete(entity)
        self.db.commit()

    def disable_url(self, url_id: int) -> None:
        statement = update(URLMapping).where(URLMapping.id == url_id).values(is_disabled=True)
        self.db.execute(statement)
        self.db.commit()
