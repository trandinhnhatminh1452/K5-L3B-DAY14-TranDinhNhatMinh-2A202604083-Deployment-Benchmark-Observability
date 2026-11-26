# Part 7 Benchmark và Observability từng bước

Phần này đo tốc độ, chất lượng và khả năng giám sát bằng agent mẫu trong `06-lab-complete/benchmark-observability/`. Bước local dùng `develop/`; bước Docker dùng `production/`. Hai app này tách biệt với agent Part 6 vừa deploy.

Chuẩn bị WSL, venv và `$LAB_ROOT` theo [hướng dẫn chung](00_BAT_DAU.md). Hoàn tất local trước rồi chuyển sang stack Docker. Mọi số liệu báo cáo phải đến từ lần chạy của bạn.

## Bước 1 Tạo báo cáo một lần

Tại gốc repo:

```bash
cd "$LAB_ROOT"
cp -n 06-lab-complete/benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md BENCHMARK_REPORT.md
mkdir -p reports benchmark-results screenshots
cd 06-lab-complete/benchmark-observability/develop
python -m pip install -r requirements.txt
mkdir -p reports
```

`cp -n` giữ báo cáo đã có. Điền họ tên, ngày chạy, CPU/RAM, hệ điều hành và tài nguyên cấp cho Docker. Khai báo SLO ở mục 1 trước khi phân tích kết quả. `load_test.py` mặc định kiểm p95 ≤ 500 ms và error rate ≤ 2%; nếu bạn chọn ngưỡng khác, truyền tham số tương ứng và giải thích trong báo cáo.

Chuẩn bị ba terminal WSL: A chạy v1, B chạy v2, C chạy lệnh kiểm tra. Mỗi terminal phải có `$LAB_ROOT` và đã kích hoạt venv.

## Bước 2 Chạy v1 và v2

Terminal A:

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/develop"
AGENT_VERSION=v1 PORT=8001 MOCK_ERROR_RATE=0 python app.py
```

Terminal B:

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/develop"
AGENT_VERSION=v2 PORT=8002 MOCK_ERROR_RATE=0 MOCK_SLOW_RATE=0.03 python app.py
```

Terminal C:

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/develop"
curl -i http://localhost:8001/health
curl -i http://localhost:8002/health
```

Cần thấy version đúng ở mỗi cổng. Hướng dẫn dùng `MOCK_ERROR_RATE=0` ở local để so chất lượng không bị nhiễu do lỗi upstream giả lập. Ghi cấu hình này trong báo cáo; bước Docker sau dùng lỗi giả lập để quan sát alert. Giữ cùng model và các cấu hình còn lại khi so sánh.

## Bước 3 Đọc metrics và thêm histogram độ dài câu hỏi

Terminal C:

```bash
curl -sS -X POST http://localhost:8002/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Prometheus thu thập metrics như thế nào?"}'
curl -sS http://localhost:8002/metrics
```

Tìm Counter `http_requests_total`, Gauge `agent_in_flight_requests`, Histogram `http_request_duration_seconds`. Giải thích vì sao dùng route template thay vì URL lạ riêng lẻ: quá nhiều giá trị label làm tăng số time series và tốn bộ nhớ.

Sửa **`develop/app.py`**, cạnh các khai báo metrics:

```python
QUESTION_LENGTH = Histogram(
    "agent_question_length_chars",
    "Độ dài câu hỏi theo ký tự",
    buckets=(20, 50, 100, 200, 500, 1000, 2000),
)
```

Ở đầu endpoint `ask`, trước bước retrieval/LLM, thêm:

```python
QUESTION_LENGTH.observe(len(body.question))
```

Dừng rồi chạy lại cả v1 và v2 để nạp code mới. Gửi một câu hỏi đến v2 và kiểm tra:

```bash
curl -sS -X POST http://localhost:8002/ask \
  -H 'Content-Type: application/json' -d '{"question":"Hello metrics"}'
curl -sS http://localhost:8002/metrics | grep agent_question_length_chars
```

Phải có `_bucket`, `_sum`, `_count`; số quan sát tăng sau khi gửi câu hỏi. Không dùng giá trị độ dài hoặc nội dung câu hỏi làm label. Ghi câu trả lời Exercise 7.1 ở mục ghi chú của báo cáo, hoặc thêm phụ lục Exercise 7.1 vào `BENCHMARK_REPORT.md`.

## Bước 4 Load test bốn mức concurrency

Terminal C, v2 đang có `MOCK_SLOW_RATE=0.03`:

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/develop"
for c in 1 10 50 100; do
  python load_test.py --url http://localhost:8002 \
    --requests 300 --concurrency "$c" \
    --out "reports/load_v2_c${c}.json"
done
```

Mỗi lần chạy có 300 request. Dùng các file này điền bảng 2.1: RPS, p50, p95, p99, error rate và kết luận SLO. Không gọi thêm tải khác khi đang đo.

Exit code 1 có thể là kết quả vi phạm SLO, không nhất thiết là script hỏng; JSON vẫn được lưu nếu script chạy xong. Giữ kết quả thật và giải thích giới hạn, không tăng ngưỡng chỉ để chuyển FAIL thành PASS.

## Bước 5 So sánh ba mức slow rate

Làm lần lượt từng cặp thao tác: Ctrl+C ở Terminal B, chạy lại v2 với một slow rate, chờ `/health` sẵn sàng, rồi chạy load test ở Terminal C. Giữ `MOCK_ERROR_RATE=0`, 300 request và concurrency 20 cho cả ba.

Lần thứ nhất, Terminal B:

```bash
AGENT_VERSION=v2 PORT=8002 MOCK_ERROR_RATE=0 MOCK_SLOW_RATE=0 python app.py
```

Terminal C:

```bash
python load_test.py --url http://localhost:8002 --requests 300 --concurrency 20 \
  --out reports/load_v2_slow_0.json
```

Lần thứ hai, dừng v2 ở Terminal B rồi chạy:

```bash
AGENT_VERSION=v2 PORT=8002 MOCK_ERROR_RATE=0 MOCK_SLOW_RATE=0.03 python app.py
```

Terminal C:

```bash
python load_test.py --url http://localhost:8002 --requests 300 --concurrency 20 \
  --out reports/load_v2_slow_0.03.json
```

Lần thứ ba, dừng v2 ở Terminal B rồi chạy:

```bash
AGENT_VERSION=v2 PORT=8002 MOCK_ERROR_RATE=0 MOCK_SLOW_RATE=0.1 python app.py
```

Terminal C:

```bash
python load_test.py --url http://localhost:8002 --requests 300 --concurrency 20 \
  --out reports/load_v2_slow_0.1.json
```

Điền avg, p95, p99 vào bảng 2.2. Giải thích percentile nào phản ánh phần request chậm ở từng tỷ lệ; số đo hữu hạn có thể dao động. So sánh SLO theo percentile với average bằng kết quả thực tế.

## Bước 6 Eval v1 và v2 trước khi sửa knowledge base

Dừng v2, trả Terminal B về cấu hình slow rate 0.03 như bước 2. Cả v1 và v2 vẫn dùng `MOCK_ERROR_RATE=0`. Terminal C:

```bash
python eval/run_eval.py --url http://localhost:8001 --out reports/eval_v1.json
python eval/run_eval.py --url http://localhost:8002 \
  --baseline reports/eval_v1.json --out reports/eval_v2.json
```

v1 có thể FAIL quality gate; đó là dữ liệu baseline cần lưu. Mở hai JSON, ghi accuracy, avg tokens, total cost, cost/câu đúng và quality gate vào mục 3. Giữ `eval_v2.json` ban đầu làm baseline, không ghi đè sau khi sửa KB.

## Bước 7 Sửa KB và đạt 23 trên 23

Mở `reports/eval_v2.json`, xem từng item có `passed: false`, `missing_keywords` và đáp án trả về. Sửa **`develop/utils/mock_llm.py`**, thêm kiến thức thiếu vào `KNOWLEDGE_BASE`. Đề gợi ý kiến thức Kubernetes HPA và JWT; dùng output thực tế để xác định câu nào còn sai.

Mỗi entry gồm danh sách keyword tìm kiếm và nội dung tài liệu. Ví dụ bổ sung kiến thức về HPA phải mô tả autoscale pod dựa trên CPU, memory hoặc custom metrics; kiến thức JWT phải nêu chữ ký, thông tin user/thời hạn và khác biệt với API key. Kiểm tra việc thêm keyword có khiến câu trước đó retrieve sai tài liệu hay không.

Không sửa `eval/golden_dataset.jsonl` hoặc thuật toán chấm để đạt điểm. Sau khi sửa KB, Ctrl+C và chạy lại v2 tại Terminal B. Terminal C:

```bash
python eval/run_eval.py --url http://localhost:8002 --min-accuracy 1.0 \
  --baseline reports/eval_v2.json --out reports/eval_v2_fixed.json
```

Cần đạt 23/23, accuracy 100%, không regression và quality gate PASS. Nếu còn sai, đọc output và sửa KB rồi chạy lại. Ghi ID, keyword thiếu và cách sửa vào bảng báo cáo.

Nếu muốn bản Docker dùng KB đã sửa, chuyển các entry bổ sung sang `production/utils/mock_llm.py` trước khi build. Hai thư mục có file riêng; sửa develop không tự cập nhật production.

## Bước 8 Trình bày quality gate trong CI

Theo CP7, có thể nộp file job CI hoặc giải thích cơ chế. Cách tối thiểu là thêm phụ lục Exercise 7.3 trong báo cáo, mô tả job:

1. Checkout repo, thiết lập Python 3.11 và cài requirements của `benchmark-observability/develop`.
2. Chạy agent v2 với `MOCK_ERROR_RATE=0`, chờ `/health` trả 200.
3. Chạy `python eval/run_eval.py --url http://localhost:8000 --min-accuracy 0.85` từ đúng thư mục develop.
4. Exit code 1 làm job thất bại. Muốn thực sự chặn merge trên GitHub, đặt job thành required status check trong quy tắc bảo vệ branch. Nếu so regression, truyền thêm report baseline hợp lệ.

Ngưỡng gate CI là 85%; yêu cầu bản v2 đã sửa để nộp vẫn là 100%. Nếu bạn chọn tạo workflow thật, lưu ở `.github/workflows/eval.yml` và kiểm tra job trên GitHub.

## Bước 9 Bật stack production với tên riêng

Có thể dừng v1/v2 bằng Ctrl+C để giảm tải máy trước khi benchmark Docker. Dừng stack Part 5 nếu còn chạy vì cùng dùng cổng host 8080.

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/production"
cp -n .env.example .env
mkdir -p benchmark-results
unset AGENT_API_KEY AGENT_VERSION LLM_MODEL MOCK_LATENCY_MS MOCK_SLOW_RATE MOCK_ERROR_RATE
docker compose -p k5-day14-observability config --quiet
docker compose -p k5-day14-observability up -d --build --scale agent=1
docker compose -p k5-day14-observability ps
```

Kiểm tra `.env` đang là v2, model small, latency 120 ms, slow rate 0.03, error rate 0.01 trước các phép đo chuẩn. Lệnh `unset` bỏ các giá trị export từ phần trước ở terminal hiện tại để Compose dùng `.env`; không xóa key đã đặt trên cloud. Kiểm tra cấu hình thật, không chia sẻ output có secret. Mọi lệnh Compose phần này dùng cùng `-p k5-day14-observability`.

| Dịch vụ | Địa chỉ |
|---|---|
| Agent qua Nginx | http://localhost:8080 |
| Grafana | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Jaeger | http://localhost:16686 |
| Locust | http://localhost:8089 |

Test:

```bash
curl -i -X POST http://localhost:8080/ask \
  -H 'X-API-Key: day14-lab-key' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Trong distributed tracing, span là gì?"}'
curl -i http://localhost:8080/metrics
```

Key trên là key lab mặc định trong `.env.example`; nếu đổi key phải dùng giá trị đã đặt và giữ Locust đồng bộ. `/ask` thường trả 200, nhưng error rate mặc định có thể tạo 503 ngẫu nhiên. `/metrics` qua Nginx trả **404** theo chủ đích; Prometheus scrape agent trực tiếp trong Docker network.

## Bước 10 Benchmark scale một và ba instance

Không chạy tải từ Locust web UI trong lúc đo headless. Giữ cấu hình mặc định như bước 9, chưa bật fault injection tăng mạnh.

Một instance:

```bash
docker compose -p k5-day14-observability run --rm locust \
  -f /mnt/locust/locustfile.py --host http://nginx \
  --headless -u 100 -r 10 -t 2m --csv /mnt/results/scale_1
```

Ba instance:

```bash
docker compose -p k5-day14-observability up -d --scale agent=3
docker compose -p k5-day14-observability ps
```

Chờ khoảng 15 giây để Nginx và Prometheus cập nhật DNS, xác nhận 3 target agent và traffic ở từng instance khi có tải. Sau đó:

```bash
docker compose -p k5-day14-observability run --rm locust \
  -f /mnt/locust/locustfile.py --host http://nginx \
  --headless -u 100 -r 10 -t 2m --csv /mnt/results/scale_3
```

Locust có thể trả exit code 1 khi mock tạo request lỗi; vẫn kiểm tra và giữ CSV thật. Cần có `benchmark-results/scale_1_stats.csv`, `scale_3_stats.csv` trong thư mục production. Điền bảng 5 với cùng loại dòng ở cả hai CSV, ví dụ dòng `POST /ask`; ghi rõ dùng `/ask` hay Aggregated, không trộn lẫn.

So sánh RPS, p50/p95/p99 và failures. Không mặc định scale phải cải thiện mọi chỉ số; dùng latency LLM, tài nguyên máy và số liệu thực tế để giải thích.

## Bước 11 Tạo tải để đọc Grafana

Chuyển về 2 agent cho bài đọc dashboard hai instance:

```bash
docker compose -p k5-day14-observability up -d --scale agent=2
```

Mở Locust web, nhập **30 users**, **ramp up 5 user/s**, host `http://nginx`, rồi Start. Chờ có dữ liệu và mở Grafana, dashboard **Day 14 — AI Agent Overview**. Nếu cần login, tài khoản lab được cấu hình `admin/admin`.

Chụp `screenshots/grafana-dashboard.png` khi đang có tải. Ghi kết quả Exercise 7.4 trong báo cáo:

- p95 và avg thực tế, khoảng cách cho biết gì về request chậm.
- Requests/s theo instance có phân phối traffic ra sao.
- Vì sao input tokens/s và output tokens/s khác nhau.
- `/metrics` qua Nginx trả 404 vì sao.

Nếu template chưa có nơi cho các câu hỏi, thêm phụ lục Exercise 7.4; không bỏ phần trả lời chỉ vì đã có screenshot.

## Bước 12 Lưu trace chậm và trace lỗi

Mở Jaeger, chọn service `observable-agent`, Find Traces, sắp theo Longest First. Mở trace chậm, xem span retrieval và LLM, ghi:

1. `trace_id`, tổng thời gian request theo ms.
2. Span chiếm nhiều thời gian nhất, thời gian và tỷ lệ so với tổng.
3. Dòng log JSON có cùng `trace_id`.

Lưu ảnh `screenshots/jaeger-slow-trace.png`. Để tìm log:

```bash
read -r -p 'Trace ID từ Jaeger: ' TRACE_ID
docker compose -p k5-day14-observability logs --no-color --no-log-prefix agent \
  | grep -F "$TRACE_ID"
```

Chép một dòng JSON tương ứng vào mục 4.3 của báo cáo. Với trace lỗi, tìm tag `error=true`, mở span có event `exception`, chụp `screenshots/jaeger-error-trace.png`. Có thể lấy lỗi ở thí nghiệm bước 14 nếu cấu hình mặc định chưa xuất hiện lỗi.

## Bước 13 Chạy test alert rules

Trong thư mục production:

```bash
docker run --rm -v "$PWD/prometheus:/p" --entrypoint promtool \
  prom/prometheus:v3.16.0 test rules /p/alert_rules_test.yml
```

Cần thấy test thành công. Mở http://localhost:9090/alerts, đọc bốn rules và phân biệt inactive, pending, firing. `for: 1m` nghĩa là điều kiện phải đúng liên tục một phút, không có nghĩa alert chắc chắn firing đúng một phút sau khi sửa env.

## Bước 14 Thí nghiệm A làm tăng lỗi

Giữ Locust web chạy 30 users. Sửa `.env` của **production**:

```text
MOCK_ERROR_RATE=0.2
MOCK_SLOW_RATE=0.03
```

Áp dụng:

```bash
docker compose -p k5-day14-observability up -d --scale agent=2
date -Iseconds
```

Ghi thời điểm áp dụng cấu hình. Theo dõi error rate trên Grafana và rule `AgentHighErrorRate` trên Prometheus. Khi nó firing, ghi thời điểm và khoảng thời gian đã chờ vào bảng 4.2 hàng A.

Rule kiểm error rate 5xx trên `/ask` > 5% và duy trì 1 phút. Thời gian quan sát thực tế còn phụ thuộc cửa sổ đo, scrape và lúc bắt đầu đủ tải. Lưu bằng chứng thật, không điền sẵn thời gian theo `for`.

## Bước 15 Thí nghiệm B làm tăng latency và chụp hai alert cùng firing

Giữ error rate 0.2 để alert A còn hiệu lực, đổi thêm trong `.env`:

```text
MOCK_ERROR_RATE=0.2
MOCK_SLOW_RATE=0.3
```

Áp dụng bằng cùng lệnh Compose ở bước 14 và ghi thời điểm. Chờ rule `AgentHighLatencyP95` firing: rule yêu cầu p95 > 1 giây liên tục 2 phút. Việc tạo lại agent có thể làm trạng thái alert A thay đổi tạm thời; giữ tải đến khi **cả A và B cùng firing**.

Chụp **một ảnh** trang Alerts thấy ít nhất hai alert firing, lưu `screenshots/prometheus-alert-firing.png`. Template cũ có chỗ ghi một alert; yêu cầu K5 và rubric cần ít nhất hai alert cùng firing.

Ghi cấu hình kết hợp A+B, thời gian thực tế và panel phản ánh ở hàng B. Nếu thiếu trace lỗi ở bước 12, tìm trace lỗi lúc này. Ghi nhận thí nghiệm đã làm; không điền như thể đã chạy C, D hoặc E nếu chưa chạy.

Trả lời câu hỏi E: đổi v2 thành v1 có thể làm chất lượng giảm mà không kích hoạt alert hạ tầng; cần eval/quality gate và giám sát chất lượng câu trả lời. Không cần tự tạo số liệu thí nghiệm E để giải thích cơ chế này.

## Bước 16 Trả cấu hình về mặc định

Dừng tải Locust web. Sửa `.env` trở lại:

```text
AGENT_VERSION=v2
LLM_MODEL=mock-llm-small
MOCK_LATENCY_MS=120
MOCK_SLOW_RATE=0.03
MOCK_ERROR_RATE=0.01
```

Giữ key lab của bạn. Chạy `docker compose -p k5-day14-observability up -d --scale agent=2` để áp dụng. Không dùng CSV của lần fault injection thay cho benchmark scale chuẩn.

## Bước 17 Copy bằng chứng ra gốc và điền báo cáo

Chụp đủ ảnh và chép log trước khi tắt stack; Jaeger của bài không cấu hình lưu trace bền vững. Từ gốc repo:

```bash
cd "$LAB_ROOT"
cp -r 06-lab-complete/benchmark-observability/develop/reports/. reports/
cp -r 06-lab-complete/benchmark-observability/production/benchmark-results/. benchmark-results/
```

Đối chiếu bộ file tối thiểu:

```text
reports/
  load_v2_c1.json
  load_v2_c10.json
  load_v2_c50.json
  load_v2_c100.json
  load_v2_slow_0.json
  load_v2_slow_0.03.json
  load_v2_slow_0.1.json
  eval_v1.json
  eval_v2.json
  eval_v2_fixed.json
benchmark-results/
  scale_1_stats.csv
  scale_3_stats.csv
screenshots/
  grafana-dashboard.png
  jaeger-slow-trace.png
  jaeger-error-trace.png
  prometheus-alert-firing.png
```

Điền đủ sáu mục trong `BENCHMARK_REPORT.md`: SLO, hiệu năng, chất lượng, observability, scaling, kết luận. Thêm câu trả lời Exercise 7.1/7.4 và giải thích CI nếu chưa có chỗ trong template. Với hàng thí nghiệm không thực hiện, ghi rõ không thực hiện; cần hoàn tất ít nhất A và B như hướng dẫn này.

## Bước 18 Kiểm tra bài nộp và dọn stack

- [ ] Có 10 JSON, hai CSV chính và bốn ảnh Part 7.
- [ ] Số trong bảng khớp JSON/CSV; đơn vị ms, giây, %, USD được ghi đúng.
- [ ] Eval cuối 23/23, không regression.
- [ ] Ảnh Grafana có tải; hai ảnh Jaeger thấy span/event cần thiết.
- [ ] Có trace_id khớp log JSON và thời gian span thật.
- [ ] Ảnh Prometheus thấy ít nhất hai alert cùng firing; thời gian chờ do bạn đo.
- [ ] Báo cáo có nhận xét dựa trên kết quả, không chỉ dán bảng.

Khi đã lưu đủ bằng chứng:

```bash
cd "$LAB_ROOT/06-lab-complete/benchmark-observability/production"
docker compose -p k5-day14-observability down -v
```

Lệnh này dọn cả volume của project; chỉ chạy sau khi đã lấy đủ dữ liệu. Khi nộp toàn bộ lab, còn cần ba ảnh deploy, `MISSION_ANSWERS.md`, `DEPLOYMENT.md`, code Part 6 và output PASS 12/12. Nộp link repo Public lên LMS theo [SUBMISSION.md](../SUBMISSION.md), không nộp ZIP.

Nguồn đối chiếu: [CP7 và CP8](../CHECKPOINTS.md), [README benchmark](../06-lab-complete/benchmark-observability/README.md), [template báo cáo](../06-lab-complete/benchmark-observability/BENCHMARK_REPORT_TEMPLATE.md), [rubric](../RUBRIC.md).
