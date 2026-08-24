from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse

from app.api.dependencies import get_url_service
from app.services.url_service import URLExpiredError, URLNotFoundError, URLService


router = APIRouter(tags=["redirect"])


@router.get("/{short_code}", status_code=302)
def redirect_short_url(
    short_code: str,
    service: URLService = Depends(get_url_service),
):
    try:
        entity = service.resolve_url(short_code)
    except URLNotFoundError:
        raise HTTPException(status_code=404, detail="Short URL not found.")
    except URLExpiredError:
        raise HTTPException(status_code=410, detail="Short URL has expired.")

    return RedirectResponse(url=entity.original_url, status_code=302)
