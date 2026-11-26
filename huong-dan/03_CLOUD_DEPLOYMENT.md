# Part 3 Deploy agent Part 6 lên cloud từng bước

Làm phần này sau khi Part 6 đạt `PASS 12/12`. Deploy thư mục `06-lab-complete/`, có Redis trên cloud và API key. Chọn Railway hoặc Render là đủ; phần còn lại chỉ cần so sánh cấu hình để lấy điểm theo rubric K5.

Sản phẩm gồm URL public, `DEPLOYMENT.md`, mục Part 3 trong `MISSION_ANSWERS.md` và ba ảnh deploy.

## Bước 1 Kiểm tra trước khi deploy

Ở gốc repo, kiểm tra những file sẽ đưa lên GitHub:

```bash
cd "$LAB_ROOT"
git status --short
git ls-files -- '.env' '*.env' '.env.local' '.env.production'
git log --all --oneline -- '*.env' '.env'
```

Không commit `.env`, API key thật hoặc token nền tảng. Nếu đã lộ secret trong lịch sử thì cần thu hồi, tạo lại và báo Lab Coach theo RULES.md; chỉ xóa file hiện tại chưa giải quyết được lịch sử.

Đảm bảo Dockerfile Part 6 chạy theo `PORT`, không cố định một cổng riêng cho cloud; `/health` không phụ thuộc Redis. Chọn gói phù hợp với tài khoản trước khi tạo service. Nếu nền tảng yêu cầu thanh toán mà bạn không muốn tiếp tục, làm theo hướng dẫn của Lab Coach.

## Bước 2 Cài CLI và tạo project Railway

Nếu chọn Render, chuyển đến bước 6. Nếu chọn Railway, dùng Node.js và npm trong WSL:

```bash
node --version
npm --version
npm install -g @railway/cli
railway --version
railway login
```

Hoàn thành đăng nhập theo CLI. Sau đó, ở gốc repo:

```bash
cd "$LAB_ROOT"
railway init
```

Tạo project cho bài lab. Trong project, tạo service ứng dụng tên `day14-agent` nếu chưa có. Nếu bạn dùng tên khác, thay tên trong lệnh deploy ở bước 4. Dùng `railway link` khi cần chọn lại đúng project, environment và service hiện có.

## Bước 3 Tạo Redis và khai báo môi trường Railway

Trong cùng project/environment, thêm Redis từ nền tảng và chờ nó sẵn sàng. Ở **service agent**, đặt:

| Biến | Giá trị cần đặt |
|---|---|
| `AGENT_API_KEY` | Key riêng do bạn tạo, không chép vào báo cáo |
| `REDIS_URL` | Tham chiếu biến `REDIS_URL` của Redis service |
| `RATE_LIMIT_PER_MINUTE` | Ví dụ 10 cho lab |
| `DAILY_BUDGET_USD` | Ví dụ 1 cho lab |
| `ENVIRONMENT` | `production` |

Chọn reference variable trong giao diện. Nếu Redis service tên `Redis`, biểu thức tham chiếu có dạng `${{Redis.REDIS_URL}}`. Dùng đúng tên service thực tế; không dùng `redis://localhost:6379` hoặc hostname Compose local trên cloud. Cách kết nối giữa các service qua biến Redis được mô tả trong [Railway Redis](https://docs.railway.com/databases/redis).

Để app đọc `PORT` do nền tảng cung cấp. Không ghi secret vào `railway.toml`.

## Bước 4 Upload đúng thư mục Part 6

Kiểm tra `06-lab-complete/railway.toml` đã có builder Dockerfile và healthcheck `/health`. Với cách upload dưới đây, để root directory service ở mặc định vì archive đã lấy Part 6 làm gốc.

```bash
cd "$LAB_ROOT"
railway up 06-lab-complete --path-as-root --service day14-agent
```

`--path-as-root` chọn thư mục Part 6 làm gốc upload, tránh lấy nhầm Dockerfile ở gốc repo. Chỉ `cd` xuống thư mục con rồi chạy `railway up` không bảo đảm đổi gốc upload theo CLI hiện hành. Xem [Railway deploying a specific path](https://docs.railway.com/cli/deploying#deploying-a-specific-path).

Theo dõi build/deploy của đúng service agent. Khi deploy thành công, tạo domain cho service agent:

```bash
railway domain --service day14-agent
```

Lệnh upload không tự làm service có URL public; cần cấu hình domain. Tham khảo [Railway up](https://docs.railway.com/cli/up).

## Bước 5 Xử lý lỗi deploy thường gặp

| Hiện tượng | Kiểm tra |
|---|---|
| Build nhầm app hoặc không tìm được source | Đã dùng `06-lab-complete --path-as-root` và đúng service chưa |
| Container khởi động rồi crash | Dependencies, import `app.main:app`, PATH và user runtime |
| Domain không truy cập được | Domain gắn đúng agent, app bind `0.0.0.0` và đọc `PORT` |
| `/health` 200 nhưng `/ready` 503 | Redis đã chạy, biến reference đúng và cùng environment chưa |
| `/ask` đúng key vẫn 401 | Key client có trùng key ở service agent không, deployment mới đã áp dụng env chưa |

Khi Railway đã chạy được, chuyển đến bước 7. Không cần deploy thêm Render để hoàn tất phần thực hành chính.

## Bước 6 Phương án Render

Nếu chọn Render làm nền tảng chính, commit và push code Part 6 lên repo GitHub cá nhân. Tạo Redis tương thích bằng Render Key Value, cùng vùng với web service; lấy internal connection URL để đặt ở `REDIS_URL` của agent.

Điền `06-lab-complete/render.yaml` với service web Docker, `healthCheckPath: /health`, secret dùng `sync: false` hoặc `generateValue: true`. Khi build từ GitHub repo này, đặt `rootDir: 06-lab-complete`, Dockerfile và build context tương ứng `./Dockerfile` và `.`. Không thêm đoạn `06-lab-complete` lần nữa vào đường dẫn tính từ rootDir. Đây là cách các trường rootDir, dockerfilePath và dockerContext được định nghĩa trong [Render Blueprint reference](https://render.com/docs/blueprint-spec).

Bạn có thể tạo Web Service từ repo và cấu hình các trường đó trong dashboard, hoặc tạo Blueprint và chỉ định đường dẫn file `06-lab-complete/render.yaml`. Redis cần được tạo riêng nếu không khai báo trong Blueprint. Khai báo các biến như bảng bước 3, dùng URL Redis thực tế của Render.

Chọn gói trước khi xác nhận tạo dịch vụ. Chờ service chạy, lấy URL public của web service, rồi làm các kiểm tra bên dưới.

## Bước 7 Chạy đúng bốn kiểm tra public

Trong terminal WSL, nhập URL và key; URL không thêm `/` ở cuối:

```bash
read -r -p 'Public URL, ví dụ https://ten-service.example: ' BASE
BASE="${BASE%/}"
read -rsp 'API key trên cloud: ' AGENT_API_KEY
echo
export AGENT_API_KEY
```

Chạy lần lượt:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" \
  -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
```

Thứ tự kết quả cần là **200, 200, 401, 200**. Đây là `POST /ask`; dùng GET để kiểm tra auth sẽ thành 405 và không chứng minh được API key.

Có thể chạy thêm bản chấm kèm public URL:

```bash
cd "$LAB_ROOT/06-lab-complete"
python check_production_ready.py --public-url "$BASE"
```

Lưu output thật. Nếu bị 429 do vừa gọi nhiều lần, chờ cửa sổ rate limit hết rồi kiểm tra lại.

## Bước 8 Chụp ba ảnh và viết DEPLOYMENT

Lưu vào `screenshots/` ở gốc repo:

- `dashboard.png`: project và deployment thành công, không lộ secret.
- `running.png`: service đang chạy, có URL hoặc trạng thái rõ ràng.
- `test.png`: kết quả bốn lệnh public, không lộ key.

Tạo `DEPLOYMENT.md` ở gốc repo với nội dung:

```text
# Deployment Information

## Public URL
URL thật của agent Part 6

## Platform
Nền tảng đã dùng

## Test Commands
Bốn lệnh public và mã HTTP thực tế; dùng biến môi trường cho key

## Environment Variables Set
Tên các biến đã đặt, không ghi giá trị secret

## Screenshots
Link ba ảnh trong screenshots/
```

## Bước 9 Hoàn tất câu trả lời Part 3

Trong `MISSION_ANSWERS.md`, ghi:

1. URL agent, nền tảng đã deploy và bằng chứng test.
2. So sánh `railway.toml` với `render.yaml`: định dạng TOML/YAML, builder/runtime, healthcheck, khai báo env/secret và cách xác định thư mục build. Không cần deploy cả hai.
3. Đọc `03-cloud-deployment/production-cloud-run/cloudbuild.yaml` và `service.yaml`, viết 3–5 dòng mô tả pipeline test → build → push image → deploy Cloud Run, kèm vai trò cấu hình tài nguyên, scale và secret. Không cần tài khoản GCP hoặc deploy Cloud Run.

- [ ] URL truy cập được từ bên ngoài máy.
- [ ] Bốn mã public đúng 200, 200, 401, 200.
- [ ] Redis thực sự kết nối được trên cloud.
- [ ] Có DEPLOYMENT.md và ba ảnh đúng tên.
- [ ] Có so sánh config và phần Cloud Run trong Mission Answers.

Giữ service đến khi được chấm. Dọn dịch vụ cloud sau khi đã được chấm theo RULES.md.

Nguồn đề bài: [CP6](../CHECKPOINTS.md), [rubric Part 3](../RUBRIC.md), [submission](../SUBMISSION.md).

Tiếp theo: [Part 7 Benchmark và Observability](07_BENCHMARK_OBSERVABILITY.md).
