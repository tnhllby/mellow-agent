"""Health endpoints. Liveness must not depend on SQLite, Gemini or the music library."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from mellow import __version__

router = APIRouter(prefix="/health", tags=["health"])


class LiveResponse(BaseModel):
    status: Literal["alive"]
    service: Literal["mellow-api"]
    version: str


@router.get("/live")
async def live() -> LiveResponse:
    return LiveResponse(status="alive", service="mellow-api", version=__version__)
