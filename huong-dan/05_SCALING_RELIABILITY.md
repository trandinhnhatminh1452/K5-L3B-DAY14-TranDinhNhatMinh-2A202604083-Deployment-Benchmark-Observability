# Part 5 Thực hành Scaling và Reliability từng bước

Mục tiêu là phân biệt health/readiness, quan sát shutdown và chứng minh nhiều agent dùng chung session trong Redis. Sản phẩm là mục Part 5 trong `MISSION_ANSWERS.md`, tương ứng Exercise 5.1 đến 5.5.

Chuẩn bị hai terminal WSL theo [hướng dẫn chung](00_BAT_DAU.md). Dừng server Part 4 để trả cổng 8000. Phần này dùng code mẫu có sẵn; không cần viết lại endpoints.

## Bước 1 Chạy bản develop và kiểm tra health

Terminal A:

```bash
cd "$LAB_ROOT/05-scaling-reliability/develop"
python -m pip install -r requirements.txt
python app.py
```

Terminal B, sau khi server đã khởi động:

```bash
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
curl -i -X POST 'http://localhost:8000/ask?question=Hello'
```

Mong đợi 200. Đọc `develop/app.py`, tìm `_is_ready`, `lifespan`, `health`, `ready`, `track_requests`.

Trong Exercise 5.1, giải thích `/health` dùng để biết process còn sống, `/ready` dùng để biết instance đã sẵn sàng nhận traffic. App mẫu develop kiểm tra cờ sẵn sàng; Part 6 còn yêu cầu kiểm tra Redis và trả 503 khi Redis mất kết nối.

## Bước 2 Quan sát graceful shutdown

Dừng server foreground bằng Ctrl+C ở Terminal A. Để có PID rõ ràng, chạy lại trực tiếp Uvicorn trong cùng terminal:

```bash
cd "$LAB_ROOT/05-scaling-reliability/develop"
python -m uvicorn app:app --host 0.0.0.0 --port 8000 \
  --timeout-graceful-shutdown 30 > /tmp/day14-p5-shutdown.log 2>&1 &
AGENT_PID=$!
```

Chạy lệnh sau đến khi nhận được 200, rồi mới gửi SIGTERM:

```bash
curl -i http://localhost:8000/health
```

Trong chính terminal đang giữ `AGENT_PID`:

```bash
curl -i -X POST 'http://localhost:8000/ask?question=Long%20task' &
REQUEST_PID=$!
sleep 0.05
kill -TERM "$AGENT_PID"
wait "$REQUEST_PID"
wait "$AGENT_PID"
cat /tmp/day14-p5-shutdown.log
```

Ghi output request và log shutdown vào Exercise 5.2. Mock trả lời nhanh nên request có thể đã xong trước lúc SIGTERM tới; lần chạy như vậy chỉ thể hiện server tắt bình thường. Không suy ra đã chứng minh request đang xử lý được giữ lại nếu không có bằng chứng thời điểm. Part 6 có script kiểm tra shutdown riêng.

Giải thích trình tự mong muốn: ngừng nhận request mới → chờ request đang xử lý → dọn kết nối → thoát. Để Uvicorn điều phối SIGTERM; nếu tự gắn handler thì không được chặn luồng shutdown của nó.

## Bước 3 Đọc cách lưu session bằng Redis

Mở `05-scaling-reliability/production/app.py`, đọc `save_session`, `load_session`, `append_to_history` và endpoint `/chat`.

Trong Exercise 5.3, mô tả:

- State trong dict RAM chỉ thuộc một process; request chuyển sang instance khác không đọc được nó.
- Redis lưu session ngoài agent; mọi instance cùng đọc bằng `session_id`.
- App mẫu có fallback sang RAM khi không kết nối được Redis. Với bài chứng minh stateless, phải thấy `storage: redis`, không chỉ thấy HTTP 200.

## Bước 4 Bật 3 instance qua Compose

```bash
cd "$LAB_ROOT/05-scaling-reliability/production"
touch .env.local
docker compose -p k5-day14-scaling config --quiet
docker compose -p k5-day14-scaling up -d --build --scale agent=3
docker compose -p k5-day14-scaling ps
```

Chờ agent và Redis sẵn sàng. Kiểm tra:

```bash
curl -i http://localhost:8080/health
curl -i http://localhost:8080/ready
docker compose -p k5-day14-scaling logs --tail 40 agent
```

Qua Nginx, stack này dùng **cổng 8080**, endpoint hội thoại là **POST /chat**. Log phải cho thấy Redis được sử dụng. Nếu đang fallback sang RAM, kiểm tra Redis healthy và `REDIS_URL` rồi tạo lại agent sau khi Redis sẵn sàng.

## Bước 5 Chạy test stateless

```bash
cd "$LAB_ROOT/05-scaling-reliability/production"
python test_stateless.py
```

Script dùng thư viện chuẩn Python, tự tạo session, gửi 5 câu hỏi liên tiếp với cùng `session_id`, rồi đọc history. Quan sát:

| Trường | Cần kiểm tra |
|---|---|
| `served_by` trong các response | Có nhiều instance tham gia phục vụ hay không |
| `storage` khi gọi `/chat` | Phải là `redis` |
| History | 5 câu hỏi + 5 câu trả lời, tổng 10 messages cho session mới |

Nếu chỉ thấy một instance, xác nhận `compose ps` có 3 agent, rồi thử lại. Trong mẫu Nginx này, nếu đổi số replica sau khi Nginx đã chạy, có thể cần restart Nginx để cập nhật upstream:

```bash
docker compose -p k5-day14-scaling restart nginx
python test_stateless.py
```

Không dựa riêng vào câu `✅` mà script in: tự xem instance đã dùng và số messages thực tế. Script không chủ động tắt instance nào.

## Bước 6 Test thủ công để có response minh chứng

```bash
curl -i -X POST http://localhost:8080/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is Redis used for?"}'
```

Sao chép `session_id` từ response và nhập vào biến:

```bash
read -r -p 'Dán session_id vừa nhận: ' SESSION_ID
curl -i -X POST http://localhost:8080/chat \
  -H 'Content-Type: application/json' \
  -d "{\"question\":\"Why use a shared session store?\",\"session_id\":\"$SESSION_ID\"}"
curl -i "http://localhost:8080/chat/$SESSION_ID/history"
```

Ghi kết quả vào Exercise 5.4 và 5.5: bạn đã chạy mấy instance, thấy bao nhiêu instance trong test, history còn đủ không và vì sao. Nếu chưa đạt, ghi lỗi thật và sửa trước khi kết luận.

## Bước 7 Hoàn tất và trả cổng

- [ ] Có output `/health`, `/ready` và giải thích khác nhau.
- [ ] Có log shutdown và nhận xét đúng mức bằng chứng đã quan sát.
- [ ] Có giải thích dict RAM và Redis.
- [ ] Có output `test_stateless.py`, số instance và số messages.
- [ ] Có sơ đồ Client → Nginx → agent ×3 → Redis.

```bash
cd "$LAB_ROOT/05-scaling-reliability/production"
docker compose -p k5-day14-scaling down
```

Nguồn đối chiếu: [CP4](../CHECKPOINTS.md), [README K5](../README.md), [app mẫu](../05-scaling-reliability/production/app.py), [test stateless](../05-scaling-reliability/production/test_stateless.py).

Tiếp theo: [Part 6 Final Project](06_FINAL_PROJECT.md).
