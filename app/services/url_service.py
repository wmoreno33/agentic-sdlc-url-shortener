import secrets
import string
from datetime import UTC, datetime

from app.models.url import URLMapping
from app.repositories.url_repository import URLRepository


class URLNotFoundError(Exception):
    pass


class URLExpiredError(Exception):
    pass


class URLDisabledError(Exception):
    pass


class URLService:
    ALPHABET = string.ascii_letters + string.digits

    def __init__(
        self,
        repository: URLRepository,
        *,
        base_url: str,
        code_length: int = 7,
        max_generation_attempts: int = 10,
    ):
        self.repository = repository
        self.base_url = base_url.rstrip("/")
        self.code_length = code_length
        self.max_generation_attempts = max_generation_attempts

    def _generate_code(self) -> str:
        return "".join(secrets.choice(self.ALPHABET) for _ in range(self.code_length))

    def _generate_unique_code(self) -> str:
        for _ in range(self.max_generation_attempts):
            code = self._generate_code()
            if self.repository.get_by_code(code) is None:
                return code
        raise RuntimeError("Unable to generate a unique short code.")

    def create_url(self, original_url: str, expires_at=None, description: str = None) -> URLMapping:
        short_code = self._generate_unique_code()
        return self.repository.create(
            short_code=short_code,
            original_url=original_url,
            expires_at=expires_at,
            description=description,
        )

    def build_short_url(self, short_code: str) -> str:
        return f"{self.base_url}/{short_code}"

    def get_active_url(self, short_code: str) -> URLMapping:
        entity = self.repository.get_by_code(short_code)
        if entity is None:
            raise URLNotFoundError(short_code)

        if entity.is_disabled:  # Updated to use is_disabled
            raise URLDisabledError(short_code)

        if entity.expires_at and entity.expires_at <= datetime.now(UTC).replace(tzinfo=None):
            raise URLExpiredError(short_code)

        return entity

    def resolve_url(self, short_code: str):
        entity = self.repository.get_by_code(short_code)
        if entity is None:
            raise URLNotFoundError(short_code)
        if entity.is_disabled:  # Check if the URL is disabled
            return 410  # HTTP 410 Gone
        if entity.expires_at and entity.expires_at <= datetime.now(UTC).replace(tzinfo=None):
            raise URLExpiredError(short_code)
        return self.increment_clicks(entity)  # Proceed to resolve if not disabled

    def increment_clicks(self, entity: URLMapping):
        return self.repository.increment_clicks(entity)

    def get_stats(self, short_code: str) -> URLMapping:
        entity = self.repository.get_by_code(short_code)
        if entity is None:
            raise URLNotFoundError(short_code)
        return entity

    def delete_url(self, short_code: str) -> None:
        entity = self.repository.get_by_code(short_code)
        if entity is None:
            raise URLNotFoundError(short_code)
        self.repository.delete(entity)

    def disable_url(self, short_code: str) -> None:
        entity = self.repository.get_by_code(short_code)
        if entity is None:
            raise URLNotFoundError(short_code)
        self.repository.disable(entity)
