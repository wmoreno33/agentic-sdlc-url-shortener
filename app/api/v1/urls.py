from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.dependencies import get_url_service
from app.domain.schemas import CreateURLRequest, CreateURLResponse, URLStatsResponse
from app.services.url_service import URLNotFoundError, URLService


router = APIRouter(prefix="/api/v1/urls", tags=["urls"])


@router.post("", response_model=CreateURLResponse, status_code=status.HTTP_201_CREATED)
def create_url(
    payload: CreateURLRequest,
    service: URLService = Depends(get_url_service),
):
    entity = service.create_url(
        original_url=str(payload.url),
        expires_at=payload.expires_at,
        description=payload.description if hasattr(payload, 'description') else None  # Handle optional description
    )

    return CreateURLResponse(
        short_code=entity.short_code,
        short_url=service.build_short_url(entity.short_code),
        original_url=entity.original_url,
        created_at=entity.created_at,
        expires_at=entity.expires_at,
    )


@router.get("/{short_code}/stats", response_model=URLStatsResponse)
def get_stats(
    short_code: str,
    service: URLService = Depends(get_url_service),
):
    try:
        entity = service.get_stats(short_code)
    except URLNotFoundError:
        raise HTTPException(status_code=404, detail="Short URL not found.")

    return entity


@router.delete("/{short_code}", status_code=status.HTTP_204_NO_CONTENT)
def delete_url(
    short_code: str,
    service: URLService = Depends(get_url_service),
):
    try:
        service.delete_url(short_code)
    except URLNotFoundError:
        raise HTTPException(status_code=404, detail="Short URL not found.")

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{short_code}/disable", status_code=status.HTTP_204_NO_CONTENT)
def disable_url(
    short_code: str,
    service: URLService = Depends(get_url_service),
):
    try:
        service.disable_url(short_code)
    except URLNotFoundError:
        raise HTTPException(status_code=404, detail="Short URL not found.")

    return Response(status_code=status.HTTP_204_NO_CONTENT)
