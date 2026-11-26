# Part 4 Thực hành API Security từng bước

Mục tiêu là quan sát API key, JWT, rate limit và cost guard, rồi lưu output 401, 200, 429 vào `MISSION_ANSWERS.md`. Theo lịch K5, chạy ví dụ có sẵn và giải thích; phần tự hoàn thiện bảo vệ bằng Redis nằm ở Part 6.

Chuẩn bị terminal WSL theo [hướng dẫn chung](00_BAT_DAU.md). Dừng app cũ ở cổng 8000. Dùng Terminal A để chạy server, Terminal B để gọi curl.

## Bước 1 Chạy bản API key

Terminal A:

```bash
cd "$LAB_ROOT/04-api-gateway/develop"
python -m pip install -r requirements.txt
AGENT_API_KEY=secret-key-123 python app.py
```

`secret-key-123` là giá trị minh họa cho test local. Không dùng nó làm key thật khi deploy.

Terminal B gọi thiếu key:

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

Mong đợi **401**. Gọi đúng key:

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'X-API-Key: secret-key-123' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

Mong đợi **200** và `answer`. Test thêm key sai:

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'X-API-Key: wrong-key' \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

Bản develop Part 4 hiện trả **403** khi key sai. Ghi đúng kết quả này. Riêng Part 6 yêu cầu cả thiếu và sai key đều trả **401**.

## Bước 2 Viết câu trả lời Exercise 4.1

Mở `04-api-gateway/develop/app.py`, tìm `verify_api_key`. Viết vào `MISSION_ANSWERS.md`:

- Header nào được kiểm tra, key được đọc từ biến môi trường nào.
- Kết quả khi thiếu, sai và đúng key, kèm output curl có mã HTTP.
- Khi rotate key, cần đổi giá trị ở server và cập nhật client; không đưa key mới vào code hoặc báo cáo.

App mẫu in key khi khởi động. Che key nếu chụp log hoặc dán vào bài.

## Bước 3 Chuyển sang bản JWT

Dừng server develop bằng Ctrl+C trong Terminal A. Sau đó:

```bash
cd "$LAB_ROOT/04-api-gateway/production"
python -m pip install -r requirements.txt
python app.py
```

Terminal B lấy token bằng endpoint và tài khoản đúng của repo:

```bash
TOKEN=$(curl -fsS -X POST http://localhost:8000/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username":"student","password":"demo123"}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
test -n "$TOKEN" && echo 'Đã nhận token'
```

Không in token hoặc chép giá trị thật vào bài. Nếu lệnh báo lỗi, kiểm tra server đang chạy bản production và endpoint là `/auth/token`.

## Bước 4 Gọi API bằng JWT

Terminal B:

```bash
curl -i -X POST http://localhost:8000/ask \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain JWT"}'
```

Mong đợi 200. Header JWT là `Authorization: Bearer ...`, khác với header `X-API-Key` của bản trước.

Đọc `auth.py`, giải thích luồng đăng nhập → tạo token có chữ ký và thời hạn → gửi token → xác minh trước khi gọi agent. Bản mẫu đặt thời hạn token 60 phút.

## Bước 5 Gọi liên tiếp để thấy rate limit

Ngay sau khi có token, chạy:

```bash
for i in {1..20}; do
  echo "Request $i"
  curl -sS -i -X POST http://localhost:8000/ask \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' \
    -d '{"question":"Rate limit test"}'
  echo
done
```

Tài khoản `student` giới hạn **10 request trong 60 giây**. Request đã gọi ở bước 4 cũng được tính nên không nhất thiết đủ 10 response 200 trong vòng lặp. Cần thấy 429 và header `Retry-After`.

Trong Exercise 4.3, giải thích:

- `RateLimiter` dùng cửa sổ trượt bằng deque timestamp trong RAM.
- User thường có 10 request/phút, admin có 100 request/phút; admin được mức cao hơn, không phải bỏ toàn bộ giới hạn.
- Vì state nằm trong RAM, ví dụ này chưa phù hợp cho nhiều worker hoặc restart. Part 6 phải chuyển state sang Redis.

Nếu lần test mới toàn 429, đợi cửa sổ cũ hết hạn theo `Retry-After` rồi thử lại.

## Bước 6 Đọc cost guard và kiểm tra usage

```bash
curl -i http://localhost:8000/me/usage \
  -H "Authorization: Bearer $TOKEN"
```

Đọc `04-api-gateway/production/cost_guard.py`. Viết Exercise 4.4 bằng lời của bạn:

1. Kiểm tra tổng chi phí trước khi gọi LLM.
2. Sau khi gọi thành công, tính chi phí từ input/output tokens và cộng vào bộ đếm.
3. Tách ngân sách từng user và toàn hệ thống; chọn key theo user và kỳ ngày/tháng khi lưu Redis.
4. Khi hết ngân sách thì chặn lời gọi mới. Bản mẫu trả 402 cho budget user, 503 cho budget toàn hệ thống; Part 6 quy định cost guard trả 402.
5. Cần cả rate limit và cost guard: số request không phản ánh đầy đủ số token và giá model.

Mẫu Part 4 theo dõi ngân sách trong RAM. Theo CP3 của lớp K5, bạn giải thích cách làm cost guard ở đây và tự hoàn thiện phần Redis trong Part 6. Không cần gọi hàng nghìn request chỉ để làm cạn budget mẫu.

## Bước 7 Lưu bài và dừng server

Trong `MISSION_ANSWERS.md`, mục Part 4 phải có:

- [ ] Exercise 4.1: cơ chế API key và output thiếu/đúng key.
- [ ] Exercise 4.2: mô tả JWT flow và kết quả gọi API có token, token đã che.
- [ ] Exercise 4.3: output 429, giới hạn theo role và thuật toán.
- [ ] Exercise 4.4: công thức chi phí và thiết kế lưu budget trong Redis.
- [ ] AI log nếu có dùng AI hỗ trợ câu trả lời.

Dừng server bằng Ctrl+C ở Terminal A; Terminal B có thể xóa token khỏi môi trường shell:

```bash
unset TOKEN
```

Nguồn đối chiếu: [README K5 lưu ý Part 4](../README.md), [CP3](../CHECKPOINTS.md), [API key mẫu](../04-api-gateway/develop/app.py), [JWT mẫu](../04-api-gateway/production/auth.py), [rate limiter mẫu](../04-api-gateway/production/rate_limiter.py).

Tiếp theo: [Part 5 Scaling và Reliability](05_SCALING_RELIABILITY.md).
