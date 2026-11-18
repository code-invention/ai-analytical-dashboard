"""Widget spec validation endpoint (AIAD-146, REQ-024)."""

from fastapi import APIRouter, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from aiad.dashboards.spec import WidgetSpec

router = APIRouter(tags=["dashboards"])


@router.post("/api/widgets/validate", status_code=status.HTTP_204_NO_CONTENT)
async def validate_widget(spec: WidgetSpec) -> Response:
    # FastAPI validates the body; reaching here means the spec is valid. Nothing is saved.
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def problem_details_handler(request: Request, exc: Exception) -> JSONResponse:
    """RFC 9457 body for a rejected request. Error inputs are left out: they may hold user data."""
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    errors = [
        {"loc": [str(p) for p in e["loc"]], "msg": e["msg"], "type": e["type"]}
        for e in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Request validation failed",
            "status": 422,
            "detail": "The request body failed validation.",
            "instance": request.url.path,
            "errors": errors,
        },
    )
