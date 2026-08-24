from datetime import UTC, datetime, timedelta

import pytest

from app.repositories.url_repository import URLRepository
from app.services.url_service import URLExpiredError, URLNotFoundError, URLService


def make_service(db_session):
    return URLService(
        URLRepository(db_session),
        base_url="http://testserver",
    )


def test_create_url(db_session):
    service = make_service(db_session)

    entity = service.create_url("https://example.com")

    assert entity.id is not None
    assert len(entity.short_code) == 7
    assert entity.original_url == "https://example.com"
    assert entity.click_count == 0


def test_resolve_url_increments_click_count(db_session):
    service = make_service(db_session)
    entity = service.create_url("https://example.com")

    resolved = service.resolve_url(entity.short_code)

    assert resolved.original_url == "https://example.com"
    assert resolved.click_count == 1


def test_missing_url_raises(db_session):
    service = make_service(db_session)

    with pytest.raises(URLNotFoundError):
        service.get_stats("missing")


def test_expired_url_raises(db_session):
    service = make_service(db_session)
    entity = service.create_url(
        "https://example.com",
        expires_at=datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1),
    )

    with pytest.raises(URLExpiredError):
        service.resolve_url(entity.short_code)
