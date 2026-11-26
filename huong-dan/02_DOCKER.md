# Part 2 Thực hành Docker từng bước

Mục tiêu là build hai image, gọi được agent trong container, so sánh dung lượng và chạy stack qua Nginx. Phần này tương ứng Exercise 2.1 đến 2.4, khoảng 30 phút theo lịch K5.

Điều kiện: hoàn tất [chuẩn bị WSL2 và Docker](00_BAT_DAU.md), khai báo `$LAB_ROOT`. Nếu server Part 1 còn chạy ở cổng 8000, dừng nó trước.

## Bước 1 Đọc Dockerfile develop và trả lời Exercise 2.1

```bash
cd "$LAB_ROOT"
cat 02-docker/develop/Dockerfile
```

Tìm bốn nội dung sau và viết bằng lời của bạn vào `MISSION_ANSWERS.md`, mục Part 2:

| Câu hỏi | Chỗ cần xem |
|---|---|
| Base image là gì | `FROM python:3.11` |
| Working directory là gì | `WORKDIR /app` |
| Vì sao copy requirements trước source | Hai lệnh `COPY` và layer cài dependencies ở giữa |
| CMD và ENTRYPOINT khác nhau thế nào | `CMD` trong file; giải thích lệnh mặc định và cách truyền lệnh khi chạy container |

Nêu được: khi chỉ sửa source mà requirements không đổi, Docker có thể dùng lại layer dependencies đã cache. `CMD` cung cấp lệnh hoặc đối số mặc định, còn `ENTRYPOINT` xác định chương trình được chạy; chúng có thể dùng cùng nhau.

## Bước 2 Build image develop từ gốc repo

```bash
cd "$LAB_ROOT"
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker images my-agent:develop
```

Dấu `.` cuối lệnh phải là gốc repo vì Dockerfile copy `02-docker/...` và `utils/...` từ build context đó. Lần build đầu cần mạng để tải image và packages.

Ghi dung lượng thực tế hiển thị, kèm đơn vị, vào báo cáo. Chưa dùng dung lượng ước lượng trong comment của Dockerfile làm kết quả.

## Bước 3 Chạy và test container develop

```bash
docker run -d --name day14-p2-develop -p 8000:8000 my-agent:develop
docker logs day14-p2-develop
```

Khi log cho thấy server đã khởi động, chạy:

```bash
curl -i http://localhost:8000/health
curl -i -X POST 'http://localhost:8000/ask?question=What%20is%20Docker%3F'
```

Mong đợi HTTP 200 và JSON có `answer`. Bản develop nhận `question` qua query string; gửi JSON cho endpoint này sẽ không đúng hợp đồng và có thể nhận 422.

Lưu output health và ask vào mục Exercise 2.2. Sau khi có bằng chứng, dừng và xóa container thử nghiệm:

```bash
docker stop day14-p2-develop
docker rm day14-p2-develop
```

## Bước 4 Đọc và build image production

```bash
cd "$LAB_ROOT"
cat 02-docker/production/Dockerfile
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker images my-agent
```

Giải thích stage `builder` cài dependencies, stage `runtime` lấy packages và source cần chạy. Compiler và các công cụ chỉ dùng lúc build không được mang nguyên sang image cuối.

Đo dung lượng theo cùng một đơn vị. Có thể lấy số byte chính xác:

```bash
docker image inspect my-agent:develop --format '{{.Size}}'
docker image inspect my-agent:advanced --format '{{.Size}}'
```

Ghi vào Exercise 2.3:

```text
Develop: ... byte, tương đương ... MB
Production: ... byte, tương đương ... MB
Tỷ lệ giảm = (develop_bytes - production_bytes) / develop_bytes × 100%
```

Nếu dùng MB, chia byte cho 1.000.000; nếu chia cho 1.048.576 thì ghi MiB. Giữ cách tính nhất quán. Không mặc định image production nhỏ hơn nếu số đo chưa chứng minh.

## Bước 5 Test container production riêng

```bash
docker run -d --name day14-p2-production -p 8000:8000 my-agent:advanced
docker logs day14-p2-production
```

Khi server đã sẵn sàng:

```bash
curl -i http://localhost:8000/health
curl -i -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain multi-stage build"}'
```

Bản production nhận JSON. Cả hai lệnh cần trả 200. Nếu gặp `ModuleNotFoundError` ngay khi khởi động, kiểm tra vị trí packages: Dockerfile cài `--user` ở builder rồi copy đến `/home/appuser/.local`. Nếu Python không tìm đúng user base, bổ sung `ENV PYTHONUSERBASE=/home/appuser/.local` ở runtime, build lại và ghi rõ thay đổi đã làm.

Sau khi lấy output:

```bash
docker stop day14-p2-production
docker rm day14-p2-production
```

## Bước 6 Chạy stack Compose

```bash
cd "$LAB_ROOT/02-docker/production"
touch .env.local
docker compose -p k5-day14-docker config --quiet
docker compose -p k5-day14-docker up -d --build
docker compose -p k5-day14-docker ps
```

`.env.local` có thể để trống vì bài dùng mock LLM. Chờ Redis, Qdrant và agent healthy; xem log nếu stack chưa chạy được:

```bash
docker compose -p k5-day14-docker logs --tail 80 agent redis qdrant nginx
```

Test qua Nginx ở cổng 80:

```bash
curl -i http://localhost/health
curl -i -X POST http://localhost/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"Explain microservices"}'
```

Mong đợi 200. Nếu cổng 80 hoặc 443 đang bận, tìm và dừng dịch vụ bài trước mà bạn đã bật, hoặc đổi cổng host trong Compose và dùng cổng mới khi test.

## Bước 7 Mô tả kiến trúc và hoàn tất bằng chứng

Trong Exercise 2.4, vẽ sơ đồ:

```text
Client → Nginx :80 → agent :8000
                       ├── Redis :6379
                       └── Qdrant :6333
```

Phân biệt cấu hình stack với chức năng app mẫu: Compose có Redis và Qdrant, nhưng `main.py` hiện gọi mock LLM, không thực hiện truy vấn Redis/Qdrant. Chỉ Nginx được map cổng cho client; các service trao đổi qua Docker network bằng tên service.

- [ ] Đã trả lời đủ bốn câu Exercise 2.1.
- [ ] Có output test container develop và production.
- [ ] Có dung lượng hai image, công thức và tỷ lệ chênh lệch từ số đo thật.
- [ ] Có sơ đồ stack, danh sách service và output test qua Nginx.

## Bước 8 Dừng stack trước phần tiếp theo

```bash
cd "$LAB_ROOT/02-docker/production"
docker compose -p k5-day14-docker down
```

`down` giữ volume để có thể dùng lại. Không thêm `-v` nếu còn cần dữ liệu; `-v` xóa volume của stack.

Nguồn đối chiếu: [README K5](../README.md), [CP2](../CHECKPOINTS.md), [CODE LAB Part 2](../CODE_LAB.md), [Compose Part 2](../02-docker/production/docker-compose.yml).

Tiếp theo: [Part 4 API Security](04_API_SECURITY.md).
