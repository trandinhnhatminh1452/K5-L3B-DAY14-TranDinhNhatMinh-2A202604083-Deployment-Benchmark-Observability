# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production
### Exercise 1.1: Anti-patterns


| STT | Vị trí trong `app.py` | Anti-pattern | Ảnh hưởng |
|---|---|---|---|
| 1 | Dòng 17–18 | API key và chuỗi kết nối database được hardcode trong source code. | Nếu thay bằng thông tin thật rồi commit lên Git, key và tài khoản database có thể bị lộ trong cả source lẫn lịch sử Git. Khi đổi môi trường triển khai, phải sửa code thay vì chỉ đổi cấu hình. |
| 2 | Dòng 21–22 | Các cấu hình `DEBUG` và `MAX_TOKENS` được gán cố định, không đọc từ biến môi trường. | Không thể thay đổi các giá trị này giữa development và production qua cấu hình triển khai. Riêng `DEBUG` chưa được dùng để điều khiển `reload`; dòng 53 vẫn bật `reload=True` trực tiếp. |
| 3 | Dòng 34 | In API key ra log qua `print(...Using key...)`. | Nếu dùng key thật, người có quyền xem terminal hoặc hệ thống lưu log có thể đọc được key, dù không có quyền truy cập source code. |
| 4 | Dòng 33 và 38 | Dùng `print()` để ghi câu hỏi và câu trả lời, chưa có logging có cấu trúc. | Các dòng log không có trường thời gian, mức độ và tên sự kiện ổn định, khiến việc lọc, tổng hợp và tìm nguyên nhân lỗi khi vận hành khó hơn. |
| 5 | Toàn bộ phần khai báo route; xem dòng 25 và 30 | Chỉ khai báo `/` và `/ask`, chưa có endpoint `/health`. | Nền tảng giám sát chưa có endpoint riêng để kiểm tra tình trạng ứng dụng. Cần bổ sung health check và cấu hình nền tảng sử dụng endpoint đó. |
| 6 | Dòng 51 | Server bind vào `host="localhost"`. | App chỉ lắng nghe trên loopback. Khi chạy trong container, kết nối đến địa chỉ mạng của container không được app tiếp nhận; nên bind `0.0.0.0` khi triển khai. |
| 7 | Dòng 52 | Cổng chạy bị cố định bằng `port=8000`. | App không đọc cổng từ biến môi trường `PORT`, nên có thể không khớp cổng mà nền tảng cloud yêu cầu. |
| 8 | Dòng 53 | Luôn bật `reload=True`. | Server theo dõi thay đổi file và tự khởi động lại, phù hợp khi phát triển nhưng gây thêm tài nguyên và khả năng khởi động lại ngoài ý muốn khi chạy production. |


### Exercise 1.2: Kết quả chạy

Bản develop chạy tại `http://localhost:8000`. Các kết quả dưới đây được kiểm tra lại trực tiếp trên server đang chạy.

**1. Kiểm tra trang gốc**

```bash
curl -i http://localhost:8000/
```

Kết quả: **HTTP 200 OK**.

```json
{"message":"Hello! Agent is running on my machine :)"}
```

**2. Gửi câu hỏi qua query string**

```bash
curl -i -X POST 'http://localhost:8000/ask?question=Hello'
```

Kết quả: **HTTP 200 OK**.

```json
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

Endpoint nhận được câu hỏi và trả response có trường `answer`. Đây là câu trả lời giả lập từ `utils/mock_llm.py`, không gọi dịch vụ LLM thật và không chứng minh ứng dụng đã được deploy lên cloud. Với câu hỏi `Hello`, mock chọn ngẫu nhiên câu trả lời nên nội dung có thể khác giữa các lần gọi.

**3. Kiểm tra health endpoint**

```bash
curl -i http://localhost:8000/health
```

Kết quả: **HTTP 404 Not Found**.

```json
{"detail":"Not Found"}
```

Bản develop chưa khai báo route `/health`.

**4. Kiểm tra khi gửi JSON body thay cho query string**

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

Kết quả: **HTTP 422 Unprocessable Entity**.

```json
{"detail":[{"type":"missing","loc":["query","question"],"msg":"Field required","input":null}]}
```

Hàm `ask_agent(question: str)` của bản develop nhận tham số `question` qua query string. Chỉ gửi JSON body không cung cấp tham số tại vị trí FastAPI yêu cầu, nên request bị từ chối. Vì vậy cần dùng lệnh ở mục 2 cho bản develop.

**Nhận xét về logging và khả năng triển khai**

Ứng dụng chạy được ở môi trường development, nhưng cần cải thiện cấu hình, bảo mật, logging và health check trước khi triển khai production.

### Exercise 1.3: Bảng so sánh

Các đường dẫn trong bảng tính từ `01-localhost-vs-production/`.

| Feature | Develop | Production mẫu | Vì sao quan trọng và dẫn chứng |
|---|---|---|---|
| Config | Gán trực tiếp trong `develop/app.py:17–22`. | `Settings` đọc biến môi trường trong `production/config.py:17–34`. | Đổi cấu hình giữa môi trường mà không sửa source. Lần thử `PORT=8003` vẫn gọi `/health` thành công. |
| Secret | Key giả hardcode ở dòng 17 và in vào log ở dòng 34. | Đọc `OPENAI_API_KEY` từ env ở `config.py:27`; endpoint chỉ log độ dài câu hỏi/response ở `app.py:111–122`. | Giảm nguy cơ lộ secret qua source và log. Cần giữ key thật ngoài Git. |
| Host và port | `host="localhost"`, `port=8000` ở dòng 51–52. | Đọc `HOST`, `PORT` ở `config.py:17–18`, truyền vào Uvicorn ở `app.py:196–197`. | Bind `0.0.0.0` phù hợp mạng container; cổng theo môi trường. Đã chạy được lần lượt trên 8000 và 8003. |
| Debug reload | Luôn `reload=True` ở dòng 53. | Đọc `DEBUG` ở `config.py:19`, dùng `reload=settings.debug` ở `app.py:198`. | Tách chế độ phát triển và triển khai. Log develop có reloader; lượt production `DEBUG=false` không có reloader. |
| Health/readiness | `/health` trả 404; không có `/ready` trong source. | Có `/health` ở `app.py:135`, `/ready` ở dòng 152; cả hai trả 200 sau startup. | Liveness cho biết app còn phản hồi; readiness cho biết đã sẵn sàng nhận request. Nền tảng phải được cấu hình gọi các probe này. |
| Logging | `print()` ở dòng 33–38, có in key giả. | Dùng `logging` và thêm trường sự kiện ở `app.py:28–30,49–55,111–122`. | Có cách tổ chức log tốt hơn, nhưng lượt chạy không có API key đã xác nhận root logger ở mức WARNING, khiến log INFO riêng của app bị lọc. Không khẳng định log hiện tại luôn là JSON hợp lệ. |
| Lifecycle/shutdown | Không có lifespan riêng; Uvicorn vẫn xử lý startup/shutdown mặc định. | Có lifespan ở `app.py:39–67`, gắn vào app ở dòng 73, đặt cờ readiness và có vị trí khởi tạo/dọn tài nguyên. | Có nơi quản lý vòng đời app. Cả hai bản đều dừng bằng SIGINT và thoát mã 0 trong lượt thử khi rảnh; chưa chứng minh khả năng chờ request đang xử lý. |
| Dữ liệu câu hỏi | Nhận `question` qua query string ở `develop/app.py:31`; gửi JSON đơn thuần trả 422. | Đọc JSON body ở `production/app.py:104–108`; thiếu `question` trả 422 có thông báo. | Client phải gửi đúng hợp đồng API; validation giúp báo lỗi input rõ ràng. |

**Tóm tắt đối chiếu kết quả chạy develop và production**

| Thao tác đã kiểm chứng | Develop | Production mẫu | Nhận xét |
|---|---|---|---|
| Gọi `GET /` | 200, trả thông báo app đang chạy. | 200, trả tên app, phiên bản, môi trường và trạng thái. | Cả hai bản đều phản hồi trên localhost; HTTP 200 ở route này chưa đủ kết luận production-ready. |
| Gọi `GET /health` | 404 vì chưa có route. | 200, trả `status: ok` và thời gian hoạt động. | Bản production mẫu bổ sung endpoint phục vụ liveness probe. |
| Gửi câu hỏi chỉ bằng JSON body | 422, báo thiếu `question` ở query string. | 200 với JSON có `question`. | Hai phiên bản có hợp đồng API khác nhau; client phải gửi đúng vị trí tham số. |
| Dừng bằng SIGINT khi app rảnh | Hoàn tất shutdown, exit code 0. | Hoàn tất shutdown, exit code 0. | Không kết luận develop luôn tắt đột ngột; lượt này chưa kiểm thử request đang xử lý. |

Các mã HTTP và mã thoát trong bảng lấy từ [verification.json](reports/part1/verification.json), không phải kết quả giả định.

**Cặp dòng code chứng minh cải thiện cấu hình cổng**

```python
# develop/app.py, dòng 52: cố định trong source
port=8000,

# production/config.py, dòng 18: đọc từ môi trường
port: int = field(default_factory=lambda: int(os.getenv("PORT", "8000")))

# production/app.py, dòng 197: sử dụng cấu hình đã đọc
port=settings.port,
```

**Chạy bản production mẫu trên cổng 8000**

Sau khi dừng develop, chạy lần lượt:

```bash
cd "$LAB_ROOT/01-localhost-vs-production/production"
nl -ba config.py
nl -ba app.py
python -m pip install -r requirements.txt
HOST=0.0.0.0 PORT=8000 DEBUG=false ENVIRONMENT=development OPENAI_API_KEY= python app.py
```

Dùng `ENVIRONMENT=development` để thử local đúng hướng dẫn. Bản mẫu đọc biến môi trường bằng `os.getenv`, chưa tự nạp file `.env`; vì vậy lượt chạy truyền biến trực tiếp trong lệnh. `OPENAI_API_KEY=` bảo đảm lượt thử không dùng key thật; app vẫn trả lời bằng mock. Tên thư mục `production` không đồng nghĩa đã deploy cloud. [Log cài dependencies](reports/part1/production-install.log) và [log server](reports/part1/production-server.log).

**1. Trang gốc**

```bash
curl -i http://localhost:8000/
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{
  "app": "AI Agent",
  "version": "1.0.0",
  "environment": "development",
  "status": "running"
}
```

[Output HTTP đầy đủ](reports/part1/production-root.http).

**2. Health check**

```bash
curl -i http://localhost:8000/health
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{
  "status": "ok",
  "uptime_seconds": 1.4,
  "version": "1.0.0",
  "environment": "development",
  "timestamp": "2026-11-26T10:31:20.137978+00:00"
}
```

[Output HTTP đầy đủ](reports/part1/production-health.http).

**3. Readiness sau startup**

```bash
curl -i http://localhost:8000/ready
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{
  "ready": true
}
```

[Output HTTP đầy đủ](reports/part1/production-ready.http).

**4. Câu hỏi JSON hợp lệ**

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is deployment?"}'
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{
  "question": "What is deployment?",
  "answer": "Deployment là quá trình đưa code từ máy bạn lên server để người khác dùng được.",
  "model": "gpt-4o-mini"
}
```

[Output HTTP đầy đủ](reports/part1/production-ask.http).

Trường `model` là tên cấu hình; response trong ví dụ vẫn do mock tạo, không chứng minh gọi model thật. Request trên trả 200 khi không gửi API key: Part 1 chưa gắn xác thực cho endpoint `/ask`.

**5. Thiếu câu hỏi**

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' -d '{}'
```

Kết quả: **HTTP/1.1 422 Unprocessable Entity**.

```json
{
  "detail": "question field is required"
}
```

[Output HTTP đầy đủ](reports/part1/production-missing-question.http).

**Đổi sang cổng 8003 mà không sửa source**

Dừng server cổng 8000 bằng SIGINT, sau đó chạy:

```bash
HOST=0.0.0.0 PORT=8003 DEBUG=false ENVIRONMENT=development OPENAI_API_KEY= python app.py
```

**Health trên cổng mới**

```bash
curl -i http://localhost:8003/health
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{
  "status": "ok",
  "uptime_seconds": 1.3,
  "version": "1.0.0",
  "environment": "development",
  "timestamp": "2026-11-26T10:32:07.762140+00:00"
}
```

[Output HTTP đầy đủ](reports/part1/production-8003-health.http).

[Log cổng 8003](reports/part1/production-8003-server.log) xác nhận Uvicorn lắng nghe tại `http://0.0.0.0:8003`. Health trả 200 mà không sửa source, chứng minh `PORT` được đọc từ môi trường.

**Health, readiness và shutdown**

- `/health` trong ví dụ trả thông tin process còn phản hồi; không kiểm tra kết nối database hay LLM thật.
- `/ready` dùng cờ `is_ready`: đặt `True` sau bước startup giả lập, `False` khi shutdown; source trả 503 nếu cờ là `False`. Lượt kiểm tra HTTP sau startup nhận `{"ready": true}`; chưa thử tình huống mất dependency thật.
- Mục đích shutdown an toàn là ngừng nhận công việc mới, cho request đang xử lý có cơ hội hoàn thành rồi đóng tài nguyên. Lượt này gửi SIGINT khi app rảnh, có `Waiting for application shutdown.`, `Application shutdown complete.` và exit code 0. Không suy ra rằng đã kiểm thử SIGTERM hoặc request đang xử lý.
- [production-shutdown.txt](reports/part1/production-shutdown.txt) và [production-8003-shutdown.txt](reports/part1/production-8003-shutdown.txt) lưu mã thoát. Sau kiểm tra đã dừng toàn bộ server Part 1; [listeners-after.txt](reports/part1/listeners-after.txt) không còn cổng 8000 hoặc 8003.

**Giới hạn logging quan sát được**

Lượt chạy in `WARNING:root:OPENAI_API_KEY not set — using mock LLM`. `config.py:45` gọi `logging.warning()` trước `logging.basicConfig()` của app, tạo handler mặc định với mức WARNING; cấu hình sau đó không ghi đè handler đã có. Kiểm tra import app ghi `root_logger_level=WARNING` trong [logging-check.txt](reports/part1/logging-check.txt). Vì vậy không thấy các log INFO riêng của lifespan/endpoint trong lượt này, dù log Uvicorn vẫn có startup/shutdown.

Ngoài ra, format ở `production/app.py:30` chèn message vào chuỗi giống JSON nhưng chưa escape dấu ngoặc kép bên trong message. Do đó chưa thể gọi toàn bộ output là structured JSON hợp lệ; Part 6 cần formatter tạo JSON đúng cách.

**Kết luận Part 1:** bản production mẫu cải thiện cấu hình, API, health/readiness và lifecycle, nhưng mới được thử local với mock. Endpoint chưa có xác thực, logging còn giới hạn và chưa kiểm chứng dependency thật hoặc shutdown khi có request đang xử lý, nên không coi đây là bằng chứng sẵn sàng vận hành production thực tế.

Toàn bộ mười request đã được đối chiếu mã HTTP và response. `python -m pip check` báo `No broken requirements found.` trong [dependencies-check.txt](reports/part1/dependencies-check.txt); kết quả kiểm chứng tổng hợp ở [verification.json](reports/part1/verification.json).

## Part 2: Docker
### Exercise 2.1: Câu trả lời

Đối chiếu với [Dockerfile develop](02-docker/develop/Dockerfile):

**1. Base image là gì?**

Base image là image được dùng làm nền tảng để xây dựng một Docker image khác. Nó cung cấp hệ thống tệp ban đầu và có thể bao gồm các thành phần như hệ điều hành, môi trường thực thi hoặc thư viện. Các bước build tiếp theo bổ sung ứng dụng và cấu hình lên nền tảng đó.

**2. Working directory là gì?**

Working directory là thư mục làm việc mặc định của một tiến trình. Trong Docker, đây là thư mục bên trong image hoặc container được thiết lập để thực thi các lệnh và làm cơ sở cho các đường dẫn tương đối liên quan. Thiết lập working directory giúp tổ chức tệp và xác định rõ vị trí hoạt động của ứng dụng.

**3. Tại sao COPY requirements.txt trước source code?**


Mục đích là tận dụng Docker layer cache. Khi chỉ sửa `app.py`, còn `requirements.txt` và các layer trước không đổi, Docker có thể dùng lại layer đã cài dependencies, giúp build nhanh hơn và tránh tải/cài lại các package. Nếu copy source trước bước cài dependencies, thay đổi source có thể làm mất cache của bước cài đặt phía sau.


**4. CMD và ENTRYPOINT khác nhau thế nào?**

| Nội dung | CMD | ENTRYPOINT|
|---|---|---|
| Vai trò | Cung cấp lệnh hoặc đối số mặc định khi khởi động container. | Xác định chương trình chính được thực thi trong container. |
| Khi truyền lệnh/đối số sau tên image trong `docker run` | Thay thế giá trị CMD mặc định. | Thường được truyền thành đối số cho chương trình ENTRYPOINT, đồng thời thay thế các đối số CMD mặc định nếu có. |
| Cách thay đổi khi chạy | Truyền lệnh mới sau tên image. | Dùng tùy chọn `--entrypoint` để thay chương trình chính. |


### Exercise 2.2–2.4: Kết quả chạy và kích thước image

#### Exercise 2.2: Build và run


**1. Build và kiểm tra image develop**

Lệnh build từ thư mục gốc repo:

```bash
cd "$LAB_ROOT"
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker images my-agent:develop
```

Output kiểm tra image:

```text
REPOSITORY   TAG       IMAGE ID       CREATED         SIZE
my-agent     develop   7ef78fbf6f91   3 seconds ago   1.67GB
```

Image `my-agent:develop` đã được tạo, có ID `7ef78fbf6f91` và dung lượng hiển thị thực tế là **1.67 GB** theo `docker images`.

**2. Chạy container**

```bash
docker run -d --name day14-p2-develop -p 8000:8000 my-agent:develop
```

Docker trả về container ID:

```text
ce387de0732bb7fb8fde4601f2f4852f5b16708713f05c2670ff06bdff853c2c
```

Container chạy ở chế độ nền; cổng 8000 của máy host được ánh xạ tới cổng 8000 của container.

```bash
docker logs day14-p2-develop
```

Tại thời điểm gọi, lệnh logs chưa hiển thị nội dung. Các request HTTP sau đó đã nhận response thành công.

**3. Kiểm tra health**

```bash
curl -i http://localhost:8000/health
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{"status":"ok","uptime_seconds":10.6,"container":true}
```

Ứng dụng trong container phản hồi health check; response cho biết trạng thái `ok` và `container: true`.

**4. Gửi câu hỏi cho agent**

```bash
curl -i -X POST 'http://localhost:8000/ask?question=What%20is%20Docker%3F'
```

Kết quả: **HTTP/1.1 200 OK**.

```json
{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

Endpoint nhận câu hỏi qua query string và trả response có trường `answer`. Nội dung trả lời được tạo bởi mock LLM trong bài lab.

**5. Dừng và xóa container thử nghiệm**

```bash
docker stop day14-p2-develop
```

Output:

```text
day14-p2-develop
```

```bash
docker rm day14-p2-develop
```

Output:

```text
day14-p2-develop
```

Container thử nghiệm đã được dừng và xóa. Image `my-agent:develop` vẫn được giữ để sử dụng hoặc so sánh ở bài tiếp theo.

**Kết luận:** đã build được image develop dung lượng **1.67 GB**, chạy container và kiểm tra thành công cả `/health` lẫn `/ask` với mã HTTP 200.

---

#### Exercise 2.3: Multi-stage build

**Câu hỏi phân tích Dockerfile**

**1. Stage 1 (`builder`) làm gì?**

Stage 1 đảm nhận toàn bộ việc biên dịch và cài đặt dependencies:

- Dùng `python:3.11-slim` làm nền.
- Cài build tools hệ thống (`gcc`, `libpq-dev`) cần để compile một số Python package (như psycopg2 hay numpy).
- Copy `requirements.txt` rồi chạy `pip install --no-cache-dir --user -r requirements.txt` — cờ `--user` khiến pip đặt toàn bộ package vào `/root/.local`, giúp dễ copy sang stage khác.

Stage này **không** được deploy; nó chỉ tồn tại để "xây".

**2. Stage 2 (`runtime`) làm gì?**

Stage 2 tạo image chạy thực sự, không chứa bất kỳ build tool nào:

- Dùng lại `python:3.11-slim` làm nền (clean slate).
- Tạo non-root user `appuser` (security best practice).
- Copy thư mục `/root/.local` từ builder sang `/home/appuser/.local` bằng `COPY --from=builder` — đây là "magic line" của multi-stage.
- Copy source code (`main.py`, `utils/mock_llm.py`).
- Chuyển ownership về `appuser` và switch sang user đó.
- Thiết lập `PATH` và `PYTHONPATH`, expose port 8000, khai báo `HEALTHCHECK` và `CMD`.

**3. Tại sao image nhỏ hơn nhiều?**

Stage 2 chỉ chứa:
- Python runtime + site-packages từ builder
- Source code ứng dụng

Hoàn toàn loại bỏ: `gcc`, `libpq-dev`, `apt` cache, `pip` cache, header file C, và toàn bộ intermediate build artifacts. Kết quả: image cuối nhỏ hơn 7× so với image develop single-stage.

**Kết quả build và so sánh kích thước**

```bash
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images my-agent
```

```text
REPOSITORY   TAG        IMAGE ID       CREATED              SIZE
my-agent     advanced   366a01cf2a3b   3 seconds ago        239MB
my-agent     develop    7ef78fbf6f91   18 minutes ago       1.67GB
```

| Metric | `my-agent:develop` | `my-agent:advanced` | Giảm |
|--------|-------------------|---------------------|------|
| Size hiển thị (`docker images`) | 1.67 GB | 239 MB | ~86% |
| Actual bytes (`docker image inspect --format '{{.Size}}'`) | 426,320,126 bytes (~406 MB) | 57,236,107 bytes (~54.6 MB) | ~87% |

**Tính tỷ lệ giảm theo bytes thực tế (`docker image inspect --format '{{.Size}}'`):**

```
Develop:    426,320,126 byte, tương đương ~406.6 MB
Production:  57,236,107 byte, tương đương  ~54.6 MB

Tỷ lệ giảm = (426,320,126 - 57,236,107) / 426,320,126 × 100%
           = 369,084,019 / 426,320,126 × 100%
           ≈ 86.6%
```

> **Lưu ý:** `docker images` báo compressed/display size dựa trên layer deduplication; `inspect .Size` báo uncompressed bytes thực tế trên disk. Cả hai đều xác nhận multi-stage giảm rõ rệt.

**Kiểm chứng container chạy đúng**

```bash
docker run -d --name day14-p2-production -p 8000:8000 my-agent:advanced
curl -i http://localhost:8000/health
```

Kết quả: **HTTP/1.1 200 OK**

```json
{"status":"ok","uptime_seconds":3.6,"version":"2.0.0","timestamp":"2026-11-26T11:11:01.523276"}
```

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain multi-stage build"}'
```

Kết quả: **HTTP/1.1 200 OK**

```json
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

```bash
docker stop day14-p2-production && docker rm day14-p2-production
```

**Kết luận Exercise 2.3:** Multi-stage build tách rời môi trường build và runtime. Stage 1 (`builder`) cài build tools + compile dependencies; Stage 2 (`runtime`) chỉ nhận kết quả cuối cùng. Image advanced (54.6 MB thực) nhỏ hơn ~87% so với image develop single-stage (406 MB thực), đồng thời chạy non-root user — an toàn hơn và phù hợp production.

---

#### Exercise 2.4: Docker Compose stack

**Phân tích `docker-compose.yml`**

Đọc [`docker-compose.yml`](02-docker/production/docker-compose.yml) và [`nginx/nginx.conf`](02-docker/production/nginx/nginx.conf):

**Services được khởi động:**

| Service | Image | Vai trò | Port expose |
|---------|-------|---------|-------------|
| `agent` | `k5-day14-docker-agent` (build từ Dockerfile) | FastAPI AI agent — xử lý `/ask` và `/health` | Không expose ra host (chỉ trong network `internal`) |
| `redis` | `redis:7-alpine` | Cache session và rate limiting, maxmemory 256 MB | Không expose ra host |
| `qdrant` | `qdrant/qdrant:v1.9.0` | Vector database cho RAG (Retrieval-Augmented Generation) | Không expose ra host |
| `nginx` | `nginx:alpine` | Reverse proxy + load balancer + security headers | `80:80`, `443:443` |

**Luồng giao tiếp giữa các services (Architecture):**

```
Client (browser/curl)
       │  HTTP :80
       ▼
  ┌─────────┐   rate limit 10 req/s   security headers
  │  Nginx  │ ──────────────────────► X-Frame-Options, X-XSS-Protection
  └────┬────┘
       │  proxy_pass http://agent:8000
       │  round-robin (có thể scale thêm instances)
       ▼
  ┌─────────┐
  │  Agent  │  FastAPI + Uvicorn (2 workers)
  │ :8000   │  ENVIRONMENT=staging
  └────┬────┘
       │               │
       ▼               ▼
  ┌─────────┐    ┌──────────┐
  │  Redis  │    │  Qdrant  │
  │  :6379  │    │  :6333   │
  │  cache  │    │  vector  │
  │  rate   │    │   RAG    │
  └─────────┘    └──────────┘
```

**Tất cả services dùng chung network `internal` (bridge driver) — không có service nào tiếp cận được từ ngoài trừ qua Nginx.**

**Thứ tự khởi động (dependency chain):**

1. `redis` và `qdrant` khởi động trước, cả hai có `healthcheck`
2. `agent` chờ `redis` và `qdrant` **healthy** (`depends_on: condition: service_healthy`) rồi mới start
3. `nginx` chờ `agent` start xong, nhận traffic và forward về `agent:8000`

**Volumes persistent:**

| Volume | Dùng bởi | Mục đích |
|--------|----------|---------|
| `redis_data` | Redis | Lưu dữ liệu cache qua restart |
| `qdrant_data` | Qdrant | Lưu vector embeddings qua restart |

**Kết quả chạy `docker compose up`**

```bash
cd "$LAB_ROOT/02-docker/production"
touch .env.local
docker compose -p k5-day14-docker up -d --build
```

Toàn bộ 25 layer được pull/build xong; 4 containers healthy:

```bash
docker compose -p k5-day14-docker ps
```

```text
NAME                       IMAGE                   COMMAND                  SERVICE   CREATED          STATUS                    PORTS
k5-day14-docker-agent-1    k5-day14-docker-agent   "uvicorn main:app --…"   agent     18 seconds ago   Up 6 seconds (healthy)    8000/tcp
k5-day14-docker-nginx-1    nginx:alpine            "/docker-entrypoint.…"   nginx     18 seconds ago   Up 5 seconds              0.0.0.0:80->80/tcp, [::]:80->80/tcp, 0.0.0.0:443->443/tcp, [::]:443->443/tcp
k5-day14-docker-qdrant-1   qdrant/qdrant:v1.9.0    "./entrypoint.sh"        qdrant    21 seconds ago   Up 16 seconds (healthy)   6333-6334/tcp
k5-day14-docker-redis-1    redis:7-alpine          "docker-entrypoint.s…"   redis     21 seconds ago   Up 16 seconds (healthy)   6379/tcp
```

**Kiểm chứng qua Nginx (port 80)**

```bash
curl -i http://localhost/health
```

Kết quả: **HTTP/1.1 200 OK** — Server header: `nginx` (xác nhận đi qua reverse proxy)

```json
{"status":"ok","uptime_seconds":32.7,"version":"2.0.0","timestamp":"2026-11-26T11:16:09.844491"}
```

Security headers xác nhận Nginx đang hoạt động:
```
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block
```

```bash
curl -i -X POST http://localhost/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain microservices"}'
```

Kết quả: **HTTP/1.1 200 OK**

```json
{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

**Log xác nhận toàn bộ stack hoạt động:**

```text
agent-1   | INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
agent-1   | INFO:     Started parent process [1]
agent-1   | {"time":"...","level":"INFO","msg":"Starting agent..."}
agent-1   | {"time":"...","level":"INFO","msg":"Agent ready"}
agent-1   | INFO:     Application startup complete.
agent-1   | INFO:     127.0.0.1:59890 - "GET /health HTTP/1.1" 200 OK
redis-1   | * Ready to accept connections tcp
qdrant-1  | INFO qdrant::actix: Qdrant HTTP listening on 6333
nginx-1   | /docker-entrypoint.sh: Configuration complete; ready for start up
```

**Kết luận Exercise 2.4:** Docker Compose orchestrate thành công 4-service stack:  
- **Nginx** làm entry point duy nhất (port 80/443), áp rate limit 10 req/s, thêm security headers.  
- **Agent** chạy trong network nội bộ, không expose trực tiếp ra internet.  
- **Redis** và **Qdrant** khởi động trước và phải healthy trước khi Agent được phép start.  
- Toàn bộ traffic từ ngoài phải đi qua Nginx → Agent → (Redis/Qdrant nếu cần).  
- Volumes persistent bảo đảm dữ liệu cache và vector không mất khi restart container.

## Part 3: Cloud Deployment

### Exercise 3.1: Deploy Railway

**Các bước thực hiện:**

```bash
# Cài Railway CLI bằng install script (không cần Node.js)
curl -fsSL https://railway.com/install.sh | sh

# Login
railway login

# Vào thư mục deploy (copy ra ngoài OneDrive để tránh encoding issue)
cp -r .../03-cloud-deployment/railway ~/railway-deploy
cd ~/railway-deploy

# Khởi tạo project
railway init   # → tên: k5-day14-agent

# Deploy (tạo service)
railway up

# Set environment variables
railway variables set PORT=8000
railway variables set AGENT_API_KEY=my-secret-key
railway variables set ENVIRONMENT=production

# Lấy public URL
railway domain
```

**Kết quả deploy:**

| Thông tin | Giá trị |
|-----------|---------|
| Project | k5-day14-agent |
| Public URL | https://k5-day14-agent-production-553a126d.up.railway.app |
| Region | Hong Kong (hkg1) |
| Platform | Railway Hikari |
| Status | ✅ Running |

**Kiểm chứng public URL:**

```bash
curl -i https://k5-day14-agent-production-553a126d.up.railway.app/health
```

Kết quả: **HTTP/2 200**

```json
{"status":"ok","uptime_seconds":124.2,"platform":"Railway","timestamp":"2026-11-26T12:07:37.539797+00:00"}
```

```bash
curl -i -X POST https://k5-day14-agent-production-553a126d.up.railway.app/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain cloud deployment"}'
```

Kết quả: **HTTP/2 200**

```json
{"question":"Explain cloud deployment","answer":"Deployment là quá trình đưa code từ máy bạn lên server để người khác dùng được.","platform":"Railway"}
```

Response headers xác nhận traffic đi qua Railway infrastructure:
```
server: railway-hikari
x-railway-request-id: dNkZGk3RRuuShFMBFFmdQQ
x-hikari-trace: hkg1.aebn
x-railway-edge: hkg1
```

**Cách set environment variables trên Railway:**

```bash
# Qua CLI
railway variables set KEY=VALUE

# Xem tất cả variables đã set
railway variables
```

**Cách xem logs:**

```bash
# Qua CLI
railway logs

# Qua web: railway.com/project/<id> → Deployments → Logs
```

Log Railway khi khởi động:
```
Starting Container
INFO:     Started server process [1]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

---

### Exercise 3.2: So sánh `railway.toml` và `render.yaml`

Đọc [`railway.toml`](03-cloud-deployment/railway/railway.toml) và [`render.yaml`](03-cloud-deployment/render/render.yaml):

| Tiêu chí | `railway.toml` | `render.yaml` |
|----------|---------------|---------------|
| **Format** | TOML | YAML |
| **Build system** | Nixpacks (auto-detect Python) | Pip trực tiếp (`buildCommand`) |
| **Start command** | `uvicorn app:app --host 0.0.0.0 --port $PORT` | `uvicorn app:app --host 0.0.0.0 --port $PORT` |
| **Health check** | `healthcheckPath = "/health"`, timeout 30s | `healthCheckPath: /health` |
| **Auto-deploy** | Không có trong file, bật trên dashboard | `autoDeploy: true` — commit lên GitHub là tự deploy |
| **Secrets** | Set qua CLI (`railway variables set`) hoặc dashboard | `sync: false` → set thủ công trên dashboard; `generateValue: true` → Render tự sinh |
| **Redis** | Plugin riêng thêm vào project trên dashboard | Khai báo thẳng trong `render.yaml` như 1 service |
| **Region** | Chọn trên dashboard khi deploy | `region: singapore` — khai báo trong file |
| **Port** | Railway inject `$PORT` tự động | Render inject `$PORT` tự động |
| **IaC style** | Deployment config only | Full blueprint — web service + Redis trong 1 file |

**Điểm khác biệt chính:**  
- `render.yaml` là **blueprint đầy đủ** — 1 file định nghĩa cả web service lẫn Redis add-on, Render tự tạo tất cả.  
- `railway.toml` chỉ config deployment của 1 service — các service khác (Redis, database) thêm riêng qua Railway dashboard.  
- Render hỗ trợ `generateValue: true` để tự sinh API key ngẫu nhiên — Railway không có tính năng này.

---

### Exercise 3.3: GCP Cloud Run — Phân tích CI/CD Pipeline

Đọc [`cloudbuild.yaml`](03-cloud-deployment/production-cloud-run/cloudbuild.yaml) và [`service.yaml`](03-cloud-deployment/production-cloud-run/service.yaml):

**CI/CD Pipeline 4 bước trong `cloudbuild.yaml`:**

```
Push to main branch
       │
       ▼
  Step 1: test          ← python:3.11-slim, chạy pytest
       │  waitFor: -
       ▼
  Step 2: build         ← docker build, tag bằng $COMMIT_SHA + latest
       │  waitFor: [test]
       ▼
  Step 3: push          ← docker push --all-tags lên gcr.io/$PROJECT_ID/ai-agent
       │  waitFor: [build]
       ▼
  Step 4: deploy        ← gcloud run deploy, region asia-southeast1
          waitFor: [push]
```

**Điểm nổi bật của `cloudbuild.yaml`:**
- Tag image bằng `$COMMIT_SHA` → mỗi commit có image riêng, dễ rollback.
- `--cache-from gcr.io/.../ai-agent:latest` → tái sử dụng layer cache, build nhanh hơn.
- Secrets đọc từ **GCP Secret Manager** (`--set-secrets=OPENAI_API_KEY=openai-key:latest`) — không hardcode.
- Build timeout 20 phút, dùng máy `E2_MEDIUM`.

**Scaling config trong `service.yaml`:**

| Tham số | Giá trị | Ý nghĩa |
|---------|---------|---------|
| `minScale` | 1 | Giữ 1 instance luôn chạy → không cold start |
| `maxScale` | 10 | Scale tối đa 10 instances |
| `containerConcurrency` | 80 | Mỗi instance xử lý 80 request đồng thời |
| CPU request/limit | 0.5 / 1 | Bình thường dùng 0.5 CPU, burst lên 1 |
| Memory request/limit | 256Mi / 512Mi | Tương tự |

**Health checks trong `service.yaml`:**
- `livenessProbe` → GET `/health` mỗi 30s — container còn sống không?
- `startupProbe` → GET `/ready` mỗi 3s, tối đa 10 lần — container đã sẵn sàng nhận traffic chưa?

> **Exercise 3.3 là Optional** — không yêu cầu deploy thực tế, chỉ cần đọc hiểu pipeline.

---

### Checkpoint 3

- [x] Deploy thành công lên Railway
- [x] Public URL hoạt động: `https://k5-day14-agent-production-553a126d.up.railway.app`
- [x] Hiểu cách set environment variables: `railway variables set KEY=VALUE`
- [x] Biết cách xem logs: `railway logs` hoặc Railway dashboard → Deployments → Logs

## Part 4: API Security
### Kết quả 401 / 200 / 429
### Cost guard

## Part 5: Scaling & Reliability
### Health, readiness, shutdown
### Stateless và load balancing

## Part 6: Final Project
### Output `check_production_ready.py`
### Kết quả deploy

## AI log
- Đã hỏi AI về: Nội dung cần điền cho Exercise 1.1 và yêu cầu AI điền phần phân tích anti-pattern vào `MISSION_ANSWERS.md`.
- Gợi ý nhận được: Bảng tám anti-pattern trong `01-localhost-vs-production/develop/app.py`, kèm số dòng, ảnh hưởng và hướng cải thiện.
- Tôi tự sửa và kiểm tra bằng: Chưa ghi nhận bước tự kiểm tra của học viên. AI đã đối chiếu nội dung với `app.py` và hướng dẫn Exercise 1.1; học viên cần đọc lại, xác nhận cách hiểu và cập nhật mục này trước khi nộp.

- Bổ sung Exercise 1.2:
  - Đã hỏi AI về: Hoàn thiện phần kết quả sau khi đã chạy bản develop.
  - Gợi ý và kiểm chứng nhận được: AI gọi lại server đang chạy, ghi response thực tế cho `/`, `/ask?question=Hello`, `/health` và trường hợp gửi JSON body; giải thích các mã 200, 404, 422 và đối chiếu logging với source code.
  - Tôi tự thực hiện: Đã chạy bản develop trước khi yêu cầu AI hoàn thiện mục này. Console log của lần chạy không được lưu trong phần kiểm chứng của AI.

