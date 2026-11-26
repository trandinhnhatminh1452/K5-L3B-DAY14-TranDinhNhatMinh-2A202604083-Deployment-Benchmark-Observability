"""
Production AI Agent — Part 6 Final Project
"""
import os
import time
import json
import logging
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.config import settings
from app.auth import verify_api_key
from app.rate_limiter import check_rate_limit
from app.cost_guard import check_budget, record_cost
from app.redis_client import redis_healthy
from utils.mock_llm import ask as llm_ask


# ──────────────────────────────────────────────────────────
# Tiêu chí 10: Structured logging (mỗi dòng log là 1 JSON hợp lệ)
# ──────────────────────────────────────────────────────────
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "lvl": record.levelname,
            "msg": record.getMessage(),
            "logger": record.name,
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            log_obj.update(record.extra_fields)
        return json.dumps(log_obj, ensure_ascii=False)


# Cấu hình root logger
handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[handler])
logger = logging.getLogger("app")
logger.setLevel(logging.INFO)

# Biến theo dõi in-flight requests và trạng thái server
_in_flight_requests = 0
_is_shutting_down = False


# ──────────────────────────────────────────────────────────
# Tiêu chí 11: Graceful shutdown qua lifespan
# ──────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _is_shutting_down
    logger.info("Application starting up...", extra={"extra_fields": {"event": "startup"}})
    yield
    _is_shutting_down = True
    logger.info("Graceful shutdown initiated...", extra={"extra_fields": {"event": "shutdown_start"}})
    # Chờ các requests đang chạy dở hoàn tất (tối đa 10s)
    timeout = 10
    elapsed = 0
    while _in_flight_requests > 0 and elapsed < timeout:
        time.sleep(0.5)
        elapsed += 0.5
    logger.info("Application shutdown complete.", extra={"extra_fields": {"event": "shutdown_complete"}})


app = FastAPI(title="Production AI Agent", lifespan=lifespan)


@app.middleware("http")
async def track_and_log_requests(request: Request, call_next):
    global _in_flight_requests
    if _is_shutting_down:
        return Response(content='{"detail":"Server shutting down"}', status_code=503, media_type="application/json")

    _in_flight_requests += 1
    start_time = time.time()
    try:
        response = await call_next(request)
        ms = round((time.time() - start_time) * 1000, 2)
        logger.info(
            f"{request.method} {request.url.path} {response.status_code}",
            extra={"extra_fields": {
                "event": "request",
                "path": request.url.path,
                "status": response.status_code,
                "ms": ms,
            }},
        )
        return response
    finally:
        _in_flight_requests -= 1


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    user_id: Optional[str] = None


# ──────────────────────────────────────────────────────────
# Tiêu chí 4: GET /health — liveness probe luôn trả 200 khi process còn chạy
# ──────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.environment}


# ──────────────────────────────────────────────────────────
# Tiêu chí 5: GET /ready — readiness probe: 200 khi sẵn sàng, 503 khi Redis mất kết nối
# ──────────────────────────────────────────────────────────
@app.get("/ready")
def ready():
    if _is_shutting_down:
        raise HTTPException(status_code=503, detail="Server shutting down")
    if not redis_healthy():
        raise HTTPException(status_code=503, detail="Redis connection failed")
    return {"ready": True, "in_flight_requests": _in_flight_requests}


# ──────────────────────────────────────────────────────────
# Tiêu chí 6, 7, 8: POST /ask có Auth + Rate Limit + Cost Guard
# ──────────────────────────────────────────────────────────
@app.post("/ask")
def ask(
    body: AskRequest,
    api_key: str = Depends(verify_api_key),
):
    # Tiêu chí 7: Rate limit theo API key
    check_rate_limit(api_key)

    # Tiêu chí 8: Cost guard trước khi gọi LLM
    check_budget()

    # Gọi LLM (mock)
    answer = llm_ask(body.question)

    # Ghi nhận chi phí token sau khi gọi LLM
    input_tokens = len(body.question.split()) * 2
    output_tokens = len(answer.split()) * 2
    cost = record_cost(input_tokens, output_tokens)

    return {
        "question": body.question,
        "answer": answer,
        "cost": cost,
    }
