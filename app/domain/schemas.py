from datetime import UTC, datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    HttpUrl,
    field_validator,
)


class CreateURLRequest(BaseModel):
    url: HttpUrl
    expires_at: datetime | None = None

    @field_validator(
        "expires_at"
    )
    @classmethod
    def validate_expiration(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None:
            return value

        if value.tzinfo is None:
            value = value.replace(
                tzinfo=UTC
            )

        if value <= datetime.now(UTC):
            raise ValueError(
                "expires_at must be in the future"
            )

        return value


class CreateURLResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: datetime
    expires_at: datetime | None

    model_config = ConfigDict(
        from_attributes=True
    )


class URLStatsResponse(BaseModel):
    short_code: str
    original_url: str
    click_count: int
    created_at: datetime
    expires_at: datetime | None

    model_config = ConfigDict(
        from_attributes=True
    )

