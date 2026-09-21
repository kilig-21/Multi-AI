import logging

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import request_context_middleware

settings = get_settings()
logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(title="多智能体开发平台 API", version="0.1.0")
app.middleware("http")(request_context_middleware)
register_error_handlers(app)
app.include_router(api_router, prefix="/api")
