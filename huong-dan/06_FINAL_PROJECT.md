# Part 6 Hoàn thiện production agent từng bước

Part 6 chiếm 60/120 điểm thô. Hoàn thiện các TODO ngay trong `06-lab-complete/`, giữ nguyên script chấm và đạt `PASS 12/12` khi chạy đầy đủ có Docker. Sau đó deploy chính agent này ở Part 3.

Đây là trình tự sửa và tự kiểm tra từng phần. Các đoạn code là mẫu cho phần tương ứng; ghép vào file hiện có, giữ các model và xử lý lỗi cần thiết. Quy ước chính thức nằm trong [README Part 6](../06-lab-complete/README.md).

## Bước 1 Chạy kiểm tra ban đầu

Trong WSL2 đã kích hoạt venv:

```bash
cd "$LAB_ROOT/06-lab-complete"
python -m pip install -r requirements.txt
python -c 'import os; assert os.name == "posix"; print("WSL Python OK")'
python check_production_ready.py --static-only
```

Ghi lại các mục chưa đạt để sửa theo thứ tự dưới đây. `--static-only` giúp tìm thiếu sót file và cấu hình; không thay thế bản chấm đầy đủ.

## Bước 2 Hoàn thiện config và file môi trường

Sửa `app/config.py`: thay giá trị cố định bằng biến môi trường, chuyển đúng kiểu số. Có thể giữ dataclass và dùng `field(default_factory=...)`:

```python
import os
from dataclasses import dataclass, field

@dataclass
class Settings:
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    agent_api_key: str = field(default_factory=lambda: os.getenv("AGENT_API_KEY", ""))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    rate_limit_per_minute: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "10")))
    daily_budget_usd: float = field(default_factory=lambda: float(os.getenv("DAILY_BUDGET_USD", "1")))

settings = Settings()
```

Giữ một biến `settings` dùng chung, không tạo thêm một bản với giá trị hardcode trong file khác. Kiểm tra PORT hợp lệ, rate limit dương và budget không âm; khi cấu hình sai phải có lỗi rõ ràng.

Bổ sung `.env.example` gồm `PORT`, `ENVIRONMENT`, `AGENT_API_KEY`, `REDIS_URL`, `RATE_LIMIT_PER_MINUTE`, `DAILY_BUDGET_USD`. Chỉ dùng placeholder cho secret. Chép thành `.env` để chạy local rồi tự đặt key ở file riêng này.

File `.env` không tự trở thành biến môi trường chỉ vì tồn tại. Khi chạy app bằng CLI, dùng `--env-file .env`; khi dùng Compose, khai báo `env_file`. Docker image không được chứa `.env`.

## Bước 3 Thêm health và client Redis

Trong `app/main.py`, thêm `GET /health` trả JSON và 200, không gọi Redis.

Trong `app/redis_client.py`, tạo client từ `settings.redis_url`. Chỉ tạo client lúc import; không gọi `ping()` ngay lúc import, vì app phải khởi động được khi Redis vắng mặt. Đặt timeout kết nối và đọc ngắn để `/ready` không treo lâu.

Hàm `redis_healthy()` gọi `ping()` trong `try`, trả `False` khi gặp lỗi Redis. Thêm `GET /ready` trong main: `True` thì 200; `False` thì `HTTPException(503, ...)`.

Điều kiện cần đạt: Redis hỏng không làm `/health` hỏng theo; `/ready` phản ánh được Redis chưa sẵn sàng.

## Bước 4 Hoàn thiện API key

Trong `app/auth.py`, dùng `APIKeyHeader(name="X-API-Key", auto_error=False)` để header vắng không tự thành lỗi khác. Hàm `verify_api_key` phải nhận giá trị từ `Security(...)`, kiểm tra thiếu/sai key và cấu hình key rỗng, rồi trả 401 nếu không hợp lệ.

```python
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from .config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    if not settings.agent_api_key or api_key != settings.agent_api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return api_key
```

Trong main, thêm `key: str = Depends(verify_api_key)` vào endpoint `/ask`. Không ghi key vào log. Bản Part 6 bắt buộc thiếu và sai key đều 401.

## Bước 5 Hoàn thiện rate limiter trong Redis

Sửa `app/rate_limiter.py`, giữ giao diện `check_rate_limit(key: str) -> None` và triển khai cửa sổ trượt 60 giây:

1. Dùng Redis sorted set riêng cho từng API key; có thể dùng hash của key trong tên Redis để tránh lộ key thô.
2. Lấy thời gian hiện tại, xóa timestamp đã nằm ngoài cửa sổ.
3. Đếm request còn lại bằng `ZCARD`.
4. Nếu đã đạt giới hạn, trả 429 và `Retry-After`.
5. Nếu còn chỗ, `ZADD` timestamp với member duy nhất, rồi đặt TTL.

Không dùng một timestamp làm cả member: hai request đồng thời có thể trùng nhau và bị đếm thiếu. Dùng member có UUID. Đưa thao tác xóa → đếm → quyết định → thêm vào **một Lua script Redis** để nhiều worker không cùng vượt kiểm tra rồi đều được thêm.

Không xóa sorted set khi khởi động agent. Script chấm restart agent để kiểm tra rate limit còn hiệu lực. Không fallback sang dict RAM nếu Redis lỗi; trả lỗi dịch vụ rõ ràng.

## Bước 6 Hoàn thiện cost guard trong Redis

Sửa `app/cost_guard.py`, giữ hai hàm:

| Hàm | Cần làm |
|---|---|
| `check_budget()` | Đọc tổng chi phí kỳ hiện tại; nếu đã bằng hoặc vượt budget thì trả 402 |
| `record_cost(input_tokens, output_tokens)` | Tính chi phí request, cộng nguyên tử bằng `INCRBYFLOAT`, trả chi phí request |

Dùng giá mô phỏng `PRICE_INPUT_PER_1K`, `PRICE_OUTPUT_PER_1K` đã có:

```text
cost = input_tokens / 1000 × PRICE_INPUT_PER_1K
     + output_tokens / 1000 × PRICE_OUTPUT_PER_1K
```

Key chứa ngày UTC nếu dùng ngân sách ngày, hoặc tháng nếu dùng ngân sách tháng; đặt TTL phù hợp. Dùng cùng kỳ trong cả hai hàm. Không làm tròn chi phí quá sớm thành 0: script chấm dùng budget rất nhỏ để kiểm tra.

Mock Part 6 chỉ trả chuỗi, không trả usage. Ước lượng token nhất quán, chẳng hạn `max(1, len(text) // 4)` cho input và output; đây là ước lượng phục vụ lab.

## Bước 7 Nối các bước vào ask và giữ validation

Trong `app/main.py`, giữ `AskRequest` với độ dài câu hỏi từ 1 đến 2000. Thứ tự xử lý:

```text
Xác thực API key
→ check_rate_limit(key)
→ check_budget()
→ llm_ask(body.question)
→ ước lượng input/output tokens
→ record_cost(...)
→ trả JSON question và answer
```

Không thay `HTTPException` 401/429/402 thành 500 bằng một `except Exception` bao ngoài. Lỗi Redis hoặc upstream cần thông báo gọn, không trả stack trace, secret hay thông tin kết nối cho client.

## Bước 8 Log JSON và shutdown

Thay logging text trong main bằng `logging.Formatter` tạo dictionary rồi `json.dumps`. Mỗi dòng app log cần là một JSON object; có thể gồm timestamp, level, event, path, status và thời gian xử lý. Không nhúng message vào chuỗi JSON bằng `%s`, vì dấu nháy hoặc newline có thể làm JSON sai.

Thêm lifespan cho FastAPI để log khởi động/tắt và đóng client Redis khi kết thúc. Để Uvicorn xử lý SIGTERM và chờ request đang chạy. Nếu tự đăng ký signal handler thì phải gọi lại handler trước đó, tránh process không thoát.

Chạy lại `python check_production_ready.py --static-only` để sửa những mục còn thiếu trước khi build.

## Bước 9 Viết Dockerfile và dockerignore

Thay Dockerfile khung bằng hai stage:

1. `builder` từ `python:3.11-slim`, copy requirements trước, cài dependencies.
2. `runtime` từ `python:3.11-slim`, chỉ copy packages và source cần chạy, tạo user non-root.

Cách đơn giản là cài packages vào `/opt/venv` ở builder, copy nguyên `/opt/venv` sang runtime và thêm `/opt/venv/bin` vào PATH. Nếu dùng `pip --user`, phải cấu hình `PYTHONUSERBASE` đúng nơi đã copy packages.

Thêm `HEALTHCHECK` gọi `/health`. Lệnh khởi động cần đọc `PORT`, chạy 2 worker và dùng `exec`:

```dockerfile
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 2"]
```

Tạo `.dockerignore` loại trừ `.env`, `.env.*` thực chứa secret, `__pycache__`, `*.pyc`, `venv`, `.venv`, `.git`. Không cần copy `benchmark-observability/` vào image Part 6; copy chọn lọc `app/` và `utils/` giúp giữ image nhỏ. Giữ `.env.example` để khai báo cấu hình.

## Bước 10 Hoàn thiện Compose

Trong `docker-compose.yml`, cấu hình agent build tại thư mục hiện tại và một Redis có healthcheck. Khung tham khảo:

```yaml
services:
  agent:
    build: .
    ports:
      - "8000:8000"
    env_file:
      - path: .env
        required: false
    environment:
      REDIS_URL: redis://redis:6379/0
    depends_on:
      redis:
        condition: service_healthy
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
```

Agent trong container dùng hostname `redis`, không dùng `localhost` để kết nối Redis khác container. Khi chạy local cần `.env` có key bạn tự đặt. Nếu Compose cũ không hiểu `required: false`, cập nhật Docker Compose theo môi trường của bạn.

## Bước 11 Điền config deploy tối thiểu

Chọn Railway hoặc Render. Với Railway, nội dung `railway.toml`:

```toml
[build]
builder = "DOCKERFILE"

[deploy]
healthcheckPath = "/health"
```

Không đưa secret vào file này. `render.yaml` có thể giữ nguyên phần comment khung khi bạn chọn Railway. Nếu viết config cho cả hai nền tảng thì cả hai phải hợp lệ. Bước deploy thật thực hiện trong [Part 3](03_CLOUD_DEPLOYMENT.md).

## Bước 12 Chạy stack và test API

```bash
cd "$LAB_ROOT/06-lab-complete"
docker compose -p k5-day14-final config --quiet
docker compose -p k5-day14-final up -d --build
docker compose -p k5-day14-final ps
```

Khi agent sẵn sàng:

```bash
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
```

Hai lệnh đầu phải 200, lệnh thiếu key phải 401. Nhập đúng key đã đặt trong `.env` để test tiếp:

```bash
read -rsp 'API key local: ' AGENT_API_KEY
echo
curl -i -X POST http://localhost:8000/ask \
  -H "X-API-Key: $AGENT_API_KEY" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
```

Mong đợi 200. Test Redis tạm dừng:

```bash
docker compose -p k5-day14-final stop redis
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
docker compose -p k5-day14-final start redis
```

Trong lúc Redis dừng: `/health` phải 200, `/ready` phải 503. Chờ Redis sẵn sàng rồi kiểm tra `/ready` về 200. Ghi lại kết quả; không để Redis dừng khi chạy chấm.

## Bước 13 Chạy bản chấm đầy đủ

```bash
cd "$LAB_ROOT/06-lab-complete"
python check_production_ready.py
```

Script tự khởi động agent kiểm tra, build image và chuẩn bị Redis nếu cần. Không trỏ script vào Redis đang chứa dữ liệu quan trọng; có thể để script tạo Redis thử nghiệm riêng.

Đọc từng mục ❌ hoặc ⚠️, sửa nguyên nhân rồi chạy lại. Kết quả chỉ hoàn tất khi đủ 12 mục ✅ và dòng `PASS 12/12`. Dán phần Checklist Deliverable vào `MISSION_ANSWERS.md`; không tự thay output.

| Nếu chưa đạt | Kiểm tra trước |
|---|---|
| Auth trả 422 hoặc 403 | `auto_error=False`, tự trả 401 cho thiếu/sai key |
| Rate limit mất sau restart | State còn nằm trong RAM hoặc bị xóa lúc startup |
| Không thấy 402 | Token/cost bị làm tròn thành 0, hoặc chưa gọi `check_budget` |
| Health lỗi khi Redis vắng | Có `ping()` lúc import/startup bắt buộc hoặc health phụ thuộc Redis |
| Shutdown treo hoặc Docker exit 137 | Handler chặn Uvicorn, thiếu `exec`, hoặc không chạy bằng WSL |
| Container không import được package | Vị trí packages, PATH và PYTHONUSERBASE |

## Bước 14 Hoàn tất bằng chứng và chuyển sang deploy

- [ ] Đủ 12 tiêu chí ✅, đã lưu output thật.
- [ ] `/ask` có validation và không lộ stack trace.
- [ ] Key, rate limit và cost guard đọc env, state cần chia sẻ nằm trong Redis.
- [ ] `.env.example` đủ biến, `.env` không được git theo dõi.
- [ ] Image dưới 500 MB; Dockerfile, Compose, config deploy hợp lệ.
- [ ] AI log ghi hỗ trợ đã dùng và các kiểm tra bạn đã tự chạy.

Không cần làm conversation history, streaming hoặc Nginx ×3 cho Part 6 để lấy điểm; các mục mở rộng này không có bonus trong rubric K5.

```bash
docker compose -p k5-day14-final down
```

Nguồn đối chiếu: [README Part 6](../06-lab-complete/README.md), [CP5](../CHECKPOINTS.md), [rubric Part 6](../RUBRIC.md), [luật lab](../RULES.md).

Tiếp theo: [Part 3 Cloud Deployment](03_CLOUD_DEPLOYMENT.md).
