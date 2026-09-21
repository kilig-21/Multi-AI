from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import database_is_ready

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def live(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, str]:
    return {
        "status": "ok",
        "service": "api",
        "execution_mode": settings.model_execution_mode,
    }


@router.get("/ready")
async def ready() -> dict[str, str]:
    if not await database_is_ready():
        raise AppError(503, "DATABASE_UNAVAILABLE", "数据库当前不可用")
    return {"status": "ready"}
