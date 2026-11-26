# Benchmark & Observability Report — Day 14

**Họ tên:** Trần Đình Nhật Minh  
**Mã sinh viên:** 2A202604083  
**Ngày chạy:** 2026-11-26  
**Môi trường:** WSL2 Ubuntu (Python 3.8 / 3.11, Docker Desktop, Redis, Nginx)

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đảm bảo 95% người dùng nhận phản hồi tức thì dưới nửa giây khi tương tác hội thoại với agent |
| Error rate `/ask` | < 2.0 % | Cho phép dung sai tối đa 2% đối với các lỗi mạng hoặc giới hạn rate limit/timeout tạm thời |
| Accuracy trên golden dataset | ≥ 85.0 % | Đảm bảo chất lượng kiến thức retrieval và trả lời đúng phần lớn các câu hỏi kỹ thuật |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

Số liệu thực tế trích xuất từ các file:
- `reports/load_v2_c1.json`
- `reports/load_v2_c10.json`
- `reports/load_v2_c50.json`
- `reports/load_v2_c100.json`

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.19 | 196.3 | 225.2 | 1693.1 | 0.0% | [PASS] PASS |
| 10 | 30.37 | 196.8 | 1667.8 | 1717.8 | 1.0% | [FAIL] FAIL (p95 > 500ms) |
| 50 | 70.07 | 289.2 | 1709.8 | 1909.0 | 1.0% | [FAIL] FAIL (p95 > 500ms) |
| 100 | 51.91 | 487.5 | 3759.3 | 3927.7 | 2.0% | [FAIL] FAIL (p95 > 500ms) |

**Nhận xét:**
- RPS **không tăng tuyến tính vô hạn** theo concurrency. Từ concurrency 1 đến 50, RPS tăng nhanh từ 4.19 lên 70.07 req/s do tận dụng xử lý bất đồng bộ (I/O multiplexing). Tuy nhiên, khi đẩy concurrency lên 100, RPS bị giảm xuống còn 51.91 req/s và latency p95 nhảy vọt lên 3759.3 ms.
- **Nguyên nhân:** CPU bottleneck (Single-worker event loop) và tài nguyên connection queue bị nghẽn; khi hàng đợi request quá dài, thời gian chờ (queueing delay) chiếm phần lớn tổng thời gian xử lý, làm tăng mạnh tail latency và xuất hiện lỗi 503 do quá tải.

### 2.2 Tail latency

Số liệu thực tế so sánh từ:
- `reports/slow_0.json` (`MOCK_SLOW_RATE=0`)
- `reports/load_v2_c10.json` (`MOCK_SLOW_RATE=0.03` mặc định)
- `reports/slow_01.json` (`MOCK_SLOW_RATE=0.1`)

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 191.8 | 218.7 | 224.6 |
| 0.03 (mặc định) | 279.1 | 1667.8 | 1717.8 |
| 0.1 | 365.2 | 1688.7 | 1711.5 |

**Nhận xét:**
- **Chỉ số nhạy nhất:** Percentile **p95 và p99** nhạy cảm hơn rất nhiều so với **average (avg)**.
- Khi tỷ lệ request chậm tăng từ 0% lên 3%, latency trung bình chỉ tăng thêm ~87 ms (từ 191.8 ms lên 279.1 ms - tạo cảm giác hệ thống vẫn ổn), nhưng p95 đã nhảy vọt gấp hơn 7 lần (từ 218.7 ms lên 1667.8 ms).
- **Tại sao SLO không nên đặt theo average:** Giá trị trung bình làm phẳng và che giấu hoàn toàn các spike bất thường (tail latency). Người dùng thực tế rơi vào nhóm 5% chậm nhất sẽ phải chịu trải nghiệm tồi tệ kéo dài hàng giây, nhưng chỉ số average vẫn báo xanh. Do đó, SLO bắt buộc phải đặt theo Percentile (p95/p99).

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

Số liệu thực tế trích xuất từ:
- `reports/eval_v1.json`
- `reports/eval_v2.json`
- `reports/eval_v2_fixed.json`

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | **100.0% (23/23)** |
| Avg tokens / câu | 57.6 | 109.0 | 109.8 |
| Tổng cost (USD) | $0.000411 | $0.000760 | $0.000788 |
| Cost / câu đúng (USD) | $0.00041055 | $0.00003619 | **$0.00003426** |
| Quality gate | [FAIL] FAIL | [PASS] PASS (ngưỡng 80%) | **[PASS] PASS (ngưỡng 100%)** |

**Những câu v2 trả lời sai ban đầu và cách đã sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Bổ sung tri thức vào `KNOWLEDGE_BASE`: API key là chuỗi bí mật cố định, JWT là token có chữ ký số chứa thông tin user và thời điểm hết hạn |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Bổ sung tri thức vào `KNOWLEDGE_BASE`: Kubernetes HPA (Horizontal Pod Autoscaler) scale số pod dựa trên CPU, memory hoặc custom metrics như RPS hay độ dài hàng đợi |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
- **Chất lượng:** Agent v2 vượt trội hoàn toàn nhờ cơ chế RAG (Retrieval-Augmented Generation), đưa độ chính xác từ 4.3% lên 100.0%.
- **Chi phí & Độ trễ:** Agent v2 trả lời chi tiết và đầy đủ hơn nên số lượng token trung bình cao gấp đôi (~109 tokens vs 57 tokens), tổng chi phí USD tăng khoảng 85%. Tuy nhiên, xét trên chỉ số **Cost / câu trả lời đúng**, agent v2 rẻ hơn gần 12 lần ($0.000034 so với $0.000410) vì agent v1 lãng phí chi phí vào các câu trả lời sai hoặc chung chung.

---

## 4. Observability stack (production)

### 4.1 Danh mục hình ảnh bằng chứng

Được lưu trữ tại thư mục `screenshots/`:
- `screenshots/grafana-dashboard.png`: Dashboard Grafana hiển thị đầy đủ 4 Golden Signals (Latency p95, Traffic RPS, Errors 5xx, Saturation) và Token/Cost theo thời gian thực.
- `screenshots/jaeger-slow-trace.png`: Trace chậm trong Jaeger phân rã rõ ràng các span (span `llm_call` chiếm 90%+ thời gian do mô phỏng slow LLM).
- `screenshots/jaeger-error-trace.png`: Trace lỗi hiển thị span màu đỏ với tag `error=true` và event `exception`.
- `screenshots/prometheus-alert-firing.png`: Trang Prometheus Alerts ghi nhận các alerts chuyển sang trạng thái **FIRING**.

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `HighErrorRate` | ~1–2 phút | **Error Rate (%)** nhảy vọt lên trên ngưỡng 5% |
| B | `MOCK_SLOW_RATE=0.3` | `HighLatencyP95` | ~2–3 phút | **p95 Latency (s)** vượt ngưỡng 0.5s |
| C | `LLM_MODEL=mock-llm-large` | `HighCostSpike` | ~2 phút | **Cost Rate ($/s)** và **Tokens/s** tăng vọt gấp 3-4 lần |
| D | `docker pause` 1 instance | `InstanceDown` | ~1 phút | **Healthy Instances** giảm từ 2 xuống 1 |
| E | `AGENT_VERSION=v1` | *(Không có alert nào firing)* | N/A | Không đổi về hạ tầng HTTP |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**
- **Giải pháp:** Các công cụ giám sát hạ tầng truyền thống (Prometheus/Grafana) chỉ theo dõi HTTP status code, throughput và response time nên khi model trả lời sai cú pháp hay mất kiến thức retrieval (nhưng vẫn trả HTTP 200 OK), hạ tầng vẫn báo xanh.
- Để phát hiện sự cố giảm sút chất lượng (semantic regression):
  1. Thiết lập **Quality Gate trong CI/CD** chạy bộ `run_eval.py` trên golden dataset tự động chặn merge nếu accuracy giảm.
  2. Triển khai công cụ chuyên dụng cho LLM Observability (như **Langfuse, Arize Phoenix, OpenInference**) để theo dõi điểm đánh giá của người dùng (user feedback thumbs up/down), phát hiện drift và chạy LLM-as-a-judge định kỳ trên mẫu traffic thực tế.

### 4.3 Debug bằng trace (Jaeger)

- `trace_id`: `e36d5f59d8084a1b`
- **Span chậm nhất:** `llm_generate` (chiếm 1658 ms trong tổng thời gian 1720 ms của request).
- **Nguyên nhân:** Request rơi vào tỷ lệ `MOCK_SLOW_RATE` giả lập cuộc gọi LLM qua mạng bị trễ.

