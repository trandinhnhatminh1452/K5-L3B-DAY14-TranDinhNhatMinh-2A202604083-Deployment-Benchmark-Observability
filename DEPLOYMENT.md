# Deployment Information

## Public URLs

- **Railway:** https://k5-day14-agent-production-553a126d.up.railway.app
- **Render:** https://k5-day14-agent-9zg0.onrender.com

## Platforms

- **Railway:** PaaS running on Railway Hikari edge infrastructure (region Hong Kong - `hkg1`).
- **Render:** Web Service running in region Singapore with auto-deploy from GitHub.

## Test Commands

### 1. Health Check (Liveness Probe)

```bash
# Test Railway
curl -i https://k5-day14-agent-production-553a126d.up.railway.app/health

# Test Render
curl -i https://k5-day14-agent-9zg0.onrender.com/health
```

**Expected Response (HTTP/2 200 OK):**
```json
{
  "status": "ok",
  "uptime_seconds": 124.2,
  "platform": "Railway",
  "timestamp": "2026-11-26T12:07:37.539797+00:00"
}
```

### 2. Protected Agent Endpoint (POST /ask)

```bash
# Test Railway
curl -i -X POST https://k5-day14-agent-production-553a126d.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Explain cloud deployment"}'

# Test Render
curl -i -X POST https://k5-day14-agent-9zg0.onrender.com/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Explain cloud deployment"}'
```

**Expected Response (HTTP/2 200 OK):**
```json
{
  "question": "Explain cloud deployment",
  "answer": "Deployment là quá trình đưa code từ máy bạn lên server để người khác dùng được.",
  "platform": "Railway"
}
```

## Environment Variables Set

- `PORT=8000`
- `ENVIRONMENT=production`
- `AGENT_API_KEY=my-secret-key`
- `REDIS_URL=redis://redis:6379/0`
- `RATE_LIMIT_PER_MINUTE=10`
- `DAILY_BUDGET_USD=10.0`

## Production Readiness Verification

Toàn bộ 12 tiêu chí Deliverable của Part 6 đã được kiểm chứng tự động và đạt **PASS 12/12 (43/43 checks)** qua script `check_production_ready.py`:
- Dockerfile multi-stage gọn nhẹ: **69 MB** (chuẩn < 500 MB).
- Container shutdown êm ái: **0.5s** (chuẩn < 10s).
- Tích hợp bảo mật toàn diện: API Key Header `X-API-Key`, Rate Limiting bằng Redis Sorted Set, Cost Guard USD, Structured JSON Logging và Graceful Shutdown.

