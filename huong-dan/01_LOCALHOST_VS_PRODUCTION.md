# Part 1 So sánh Localhost và Production từng bước

Mục tiêu là nhận ra vì sao agent chạy được trên laptop vẫn cần cải thiện trước khi deploy. Phần này tương ứng Exercise 1.1 đến 1.3, khoảng 20 phút theo lịch K5 và chiếm 8 điểm thô. Chạy ví dụ có sẵn, đọc code và ghi kết quả vào `MISSION_ANSWERS.md`.

Chuẩn bị hai terminal WSL theo [hướng dẫn bắt đầu](00_BAT_DAU.md), có `$LAB_ROOT` và đã kích hoạt venv. Terminal A chạy server; Terminal B gọi API. Dừng app khác đang chiếm cổng 8000 trước khi bắt đầu.

## Bước 1 Đọc bản develop và tìm ít nhất năm vấn đề

Trong Terminal A:

```bash
cd "$LAB_ROOT/01-localhost-vs-production/develop"
nl -ba app.py
```

`nl -ba` hiển thị số dòng để bạn dẫn chứng đúng đoạn code. Tìm ít nhất năm anti-pattern, ghi vị trí và giải thích ảnh hưởng. Có thể dựa vào những chỗ sau:

| Chỗ cần đọc | Vấn đề cần giải thích |
|---|---|
| `OPENAI_API_KEY = ...` | Secret hardcode sẽ đi cùng source và lịch sử Git |
| `DATABASE_URL = ...` | Thông tin kết nối, tài khoản và địa chỉ bị cố định trong code |
| `print(...Using key...)` | Đưa secret vào log làm tăng nơi có thể lộ key |
| `print(...)` trong endpoint | Log thiếu cấu trúc ổn định để lọc và tổng hợp |
| Không có route `/health` | Chưa cung cấp endpoint health cho nền tảng giám sát |
| `host="localhost"` | App chỉ bind loopback, không phù hợp để nhận kết nối qua mạng container |
| `port=8000` | Không đọc cổng từ môi trường triển khai |
| `reload=True` | Tự nạp lại code luôn bật, chưa tách chế độ development và production |

Key trong ví dụ là key giả; không thay bằng key thật để làm bài. Viết Exercise 1.1 bằng lời của bạn, không chỉ chép tên vấn đề.

## Bước 2 Cài dependencies và chạy develop

Terminal A:

```bash
cd "$LAB_ROOT/01-localhost-vs-production/develop"
python -m pip install -r requirements.txt
python app.py
```

Chờ log cho thấy Uvicorn đã khởi động. Giữ terminal này chạy và chuyển sang Terminal B.

## Bước 3 Gọi bản develop bằng query string

Terminal B:

```bash
curl -i http://localhost:8000/
curl -i -X POST 'http://localhost:8000/ask?question=Hello'
```

Mong đợi HTTP 200; response `/ask` có trường `answer`. Mock không gọi dịch vụ LLM thật nên không cần OpenAI API key.

Bản develop nhận `question` qua query string. Không dùng lệnh gửi JSON trong ví dụ cũ của CODE_LAB cho bản này, vì nó không truyền đúng tham số và sẽ nhận 422.

Kiểm tra health của develop:

```bash
curl -i http://localhost:8000/health
```

Mong đợi 404 vì chưa có route đó. Quan sát Terminal A: endpoint dùng `print` và in cả key giả. Ghi vào Exercise 1.2 lệnh đã chạy, mã HTTP, response thực tế và nhận xét về log. Không ghi như thể đã test thành công khi chỉ mới đọc code.

## Bước 4 Đọc cấu hình bản production

Dừng server develop bằng Ctrl+C ở Terminal A. Sau đó:

```bash
cd "$LAB_ROOT/01-localhost-vs-production/production"
nl -ba config.py
nl -ba app.py
python -m pip install -r requirements.txt
```

Tìm `settings`, các lệnh `os.getenv`, `lifespan`, route `/health`, `/ready` và lệnh `uvicorn.run`. Chỉ ra ít nhất một vấn đề của develop đã được bản này cải thiện, kèm số dòng ở cả hai file.

`config.py` đọc biến môi trường bằng `os.getenv`. Chỉ copy `.env.example` thành `.env` rồi chạy `python app.py` không tự nạp file `.env`, vì code hiện không gọi `load_dotenv`. Các bước dưới truyền biến trực tiếp để kết quả rõ ràng.

## Bước 5 Chạy và test bản production

Terminal A:

```bash
cd "$LAB_ROOT/01-localhost-vs-production/production"
HOST=0.0.0.0 PORT=8000 DEBUG=false ENVIRONMENT=development python app.py
```

Thư mục tên `production` nhưng bước này chạy với `ENVIRONMENT=development` để thử local. Nếu có cảnh báo chưa đặt `OPENAI_API_KEY`, vẫn tiếp tục vì bài dùng mock. Nếu tự chọn `ENVIRONMENT=production`, config yêu cầu thêm `AGENT_API_KEY`.

Terminal B, sau khi server sẵn sàng:

```bash
curl -i http://localhost:8000/
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is deployment?"}'
```

Mong đợi 200 ở cả bốn lệnh. Bản production nhận câu hỏi bằng JSON, khác với bản develop.

Test thiếu nội dung câu hỏi:

```bash
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' -d '{}'
```

Mong đợi 422 với thông báo thiếu `question`. Lưu output thật để đối chiếu hành vi hai bản.

## Bước 6 Kiểm chứng app đọc PORT từ môi trường

Dừng bản production bằng Ctrl+C ở Terminal A rồi chạy lại:

```bash
HOST=0.0.0.0 PORT=8003 DEBUG=false ENVIRONMENT=development python app.py
```

Terminal B:

```bash
curl -i http://localhost:8003/health
```

Mong đợi 200 ở cổng 8003 mà không sửa source. Đây là bằng chứng cấu hình cổng được tách khỏi code. Quan sát log khi startup và khi Ctrl+C để thấy các bước lifecycle; Part 5 và script Part 6 sẽ kiểm tra shutdown kỹ hơn.

## Bước 7 Viết bảng so sánh Exercise 1.3

Trong `MISSION_ANSWERS.md`, tạo bảng ít nhất các hàng sau. Mỗi hàng cần giải thích lợi ích và dẫn chứng từ source hoặc lệnh đã chạy:

| Feature | Develop | Production | Vì sao quan trọng |
|---|---|---|---|
| Config | Giá trị trong source | `Settings` đọc env | Đổi môi trường mà không sửa code |
| Secret | Key giả hardcode và in ra log | Đọc env, endpoint không in key | Giảm nguy cơ lộ thông tin nhạy cảm |
| Host và port | Loopback, cổng cố định | Đọc HOST/PORT | Phù hợp mạng container và cổng nền tảng cấp |
| Debug reload | Luôn bật | Theo DEBUG | Tách hành vi chạy phát triển và triển khai |
| Health/readiness | Không có | Có `/health`, `/ready` | Cho nền tảng biết process và trạng thái sẵn sàng |
| Logging | `print` | Dùng logger và thêm trường sự kiện | Dễ tổ chức thông tin log hơn |
| Lifecycle | Không có cleanup riêng trong app | Có lifespan startup/shutdown | Có nơi quản lý khởi tạo và dọn tài nguyên |
| Dữ liệu câu hỏi | Query string | JSON body, kiểm tra thiếu câu hỏi | Client phải dùng đúng hợp đồng của mỗi bản |

Phân biệt những gì ví dụ có với những gì chưa chứng minh: Uvicorn cũng có xử lý shutdown mặc định ở bản develop, nên không kết luận rằng bản đó luôn cắt mất request chỉ vì thiếu lifespan. Bản production mẫu dùng format log trông giống JSON nhưng message JSON lồng vào chưa escape đúng, vì vậy không khẳng định mọi dòng đều parse được. Part 6 yêu cầu formatter dùng `json.dumps` để tạo từng dòng JSON hợp lệ.

Việc khai báo `AGENT_API_KEY` trong config của Part 1 chưa đồng nghĩa `/ask` được bảo vệ; endpoint này chưa gắn dependency xác thực. Authentication là nội dung Part 4 và Part 6.

## Bước 8 Kiểm tra bài và chuyển sang Docker

Mục Part 1 trong `MISSION_ANSWERS.md` cần có:

- [ ] Exercise 1.1: ít nhất năm anti-pattern, vị trí và ảnh hưởng.
- [ ] Exercise 1.2: output gọi develop thành công, đúng query string.
- [ ] Exercise 1.3: bảng develop/production có cột giải thích cụ thể.
- [ ] Ít nhất một cặp dòng code chứng minh vấn đề đã được cải thiện.
- [ ] Giải thích được hardcode secret, health/readiness và mục đích shutdown an toàn.
- [ ] AI log nếu dùng AI để hỗ trợ trả lời.

Dừng server bằng Ctrl+C trước khi bật container bài tiếp theo. Không cần tự viết lại toàn bộ app Part 1 cho checkpoint này.

Nguồn đối chiếu: [CP1](../CHECKPOINTS.md), [README K5](../README.md), [đề Part 1](../CODE_LAB.md), [develop app](../01-localhost-vs-production/develop/app.py), [production app](../01-localhost-vs-production/production/app.py), [production config](../01-localhost-vs-production/production/config.py).

Tiếp theo: [Part 2 Docker](02_DOCKER.md).
