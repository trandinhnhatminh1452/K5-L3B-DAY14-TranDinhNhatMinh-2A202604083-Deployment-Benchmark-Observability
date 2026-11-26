# Hướng dẫn làm lab Day 14 từ Part 1 đến Part 7

Bộ hướng dẫn này dành cho bài cá nhân lớp K5, bao gồm Part 1 đến Part 7. Mỗi tài liệu chỉ rõ thư mục chạy lệnh, thao tác, kết quả cần quan sát và bằng chứng cần lưu. Các lệnh dùng Bash trong Ubuntu WSL2 trên Windows.

## Thứ tự thực hiện

| Thứ tự | Tài liệu | Sản phẩm chính |
|---|---|---|
| 1 | [Part 1 Localhost và Production](01_LOCALHOST_VS_PRODUCTION.md) | Anti-patterns, chạy hai bản, bảng so sánh có giải thích |
| 2 | [Part 2 Docker](02_DOCKER.md) | Image develop và production, số đo dung lượng, test Compose |
| 3 | [Part 4 API Security](04_API_SECURITY.md) | Output 401, 200, 429 và giải thích cost guard |
| 4 | [Part 5 Scaling và Reliability](05_SCALING_RELIABILITY.md) | Test health, shutdown, 3 instance và Redis |
| 5 | [Part 6 Final Project](06_FINAL_PROJECT.md) | Agent hoàn thiện, script chấm PASS 12/12 |
| 6 | [Part 3 Cloud Deployment](03_CLOUD_DEPLOYMENT.md) | URL public của agent Part 6 và DEPLOYMENT.md |
| 7 | [Part 7 Benchmark và Observability](07_BENCHMARK_OBSERVABILITY.md) | JSON, CSV, ảnh và BENCHMARK_REPORT.md |

Thứ tự thực hiện là Part 1 → 2 → 4 → 5 → 6 → 3 → 7. Part 3 làm sau Part 6 vì lớp K5 deploy chính agent đã hoàn thiện.

## Bước 1 Mở repo bằng WSL2

Bật Docker Desktop và tích hợp với bản Ubuntu WSL2 đang dùng. Mở terminal Ubuntu, chạy:

```bash
cd /mnt/c/Users/minh/OneDrive/Desktop/K5-L3B-DAY14-TranDinhNhatMinh-2A202604083-Deployment-Benchmark-Observability
export LAB_ROOT="$PWD"
python3 --version
python3 -c 'import os; print(os.name)'
docker compose version
docker run --rm hello-world
```

Python cần từ 3.11 trở lên. Lệnh kiểm tra hệ điều hành phải in `posix`. Nếu `python3` quá cũ, chọn Python 3.11+ đã cài trong WSL để tạo môi trường ở bước sau. Không dùng môi trường Python Windows cho bài kiểm tra SIGTERM.

## Bước 2 Chuẩn bị môi trường Python

Trong gốc repo:

```bash
python3 -m venv .venv
source .venv/bin/activate
python --version
python -c 'import os; print(os.name)'
```

Nếu `.venv` có sẵn từ Windows, tạo một môi trường WSL khác như `venv/` rồi thay đường dẫn kích hoạt cho phù hợp. Nếu Ubuntu báo thiếu `venv`, cài gói venv ứng với phiên bản Python đang sử dụng rồi chạy lại.

Mỗi phần có `requirements.txt` riêng. Cài lại requirements của đúng phần trước khi chạy Python. Part 2 dùng container nên chưa cần cài requirements lên máy.

## Bước 3 Chuẩn bị từng terminal mới

Mỗi lần mở terminal WSL mới, chạy:

```bash
cd /mnt/c/Users/minh/OneDrive/Desktop/K5-L3B-DAY14-TranDinhNhatMinh-2A202604083-Deployment-Benchmark-Observability
export LAB_ROOT="$PWD"
source .venv/bin/activate
```

Các hướng dẫn tiếp theo dùng `$LAB_ROOT` làm đường dẫn gốc. Biến này chỉ tồn tại trong terminal đã khai báo. Khi hướng dẫn yêu cầu Terminal A và B, chuẩn bị cả hai bằng đoạn trên.

## Bước 4 Chuẩn bị nơi lưu bằng chứng

Tại gốc repo:

```bash
mkdir -p reports benchmark-results screenshots
```

Tạo `MISSION_ANSWERS.md` ở gốc repo nếu chưa có. Chia mục Part 1 đến Part 6 và thêm mục AI log ở cuối. Ghi câu trả lời, output thật và giải thích ngay sau mỗi bài để tránh bỏ sót.

AI log cần ghi bạn hỏi gì, nhận gợi ý gì, đã tự sửa và kiểm tra thế nào. Ghi cả việc dùng AI để hỗ trợ câu trả lời hoặc code Part 6.

## Quy tắc dùng lệnh

- Chỉ chạy các khối `bash` trong WSL2; khối `python`, `yaml`, `toml` là nội dung tham khảo để sửa file.
- Chạy từng khối theo thứ tự, chờ server khởi động trước khi gọi API.
- Dùng Ctrl+C ở terminal đang chạy server để dừng trước khi bật server khác cùng cổng.
- Các stack có thư mục tên `production` phải dùng tên project Compose riêng. Dùng cùng `-p` cho `up`, `ps`, `logs`, `exec`, `down` của một phần.
- Output trong tài liệu là điều kiện mong đợi, không phải số liệu để chép vào bài. Đo trên máy của bạn rồi điền.
- Không sửa `06-lab-complete/check_production_ready.py` và golden dataset.
- Giữ secret trong biến môi trường hoặc file `.env` bị git bỏ qua. Chỉ đưa `.env.example` chứa giá trị minh họa vào repo.

## Trước khi nộp

Đối chiếu [SUBMISSION.md](../SUBMISSION.md) và [RUBRIC.md](../RUBRIC.md). Repo phải Public, đúng tên, có code trong `06-lab-complete/`, ba báo cáo ở gốc, JSON, CSV và 7 ảnh. Nộp link repo trên LMS trước deadline Lab Coach quy định. Theo đề, hạn mặc định là 23h59 GMT+7 ngày lab.

Hướng dẫn K5 trong [README.md](../README.md) và [CHECKPOINTS.md](../CHECKPOINTS.md) được ưu tiên khi khác các ví dụ cũ trong `CODE_LAB.md` hoặc checklist chung.

Tiếp tục với [Part 1 Localhost và Production](01_LOCALHOST_VS_PRODUCTION.md).
