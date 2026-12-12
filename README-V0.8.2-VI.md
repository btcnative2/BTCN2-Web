# BTCN2 Web V0.8.2 — CPU Threads & Compact Metrics

Bản thử nghiệm phát triển từ V0.8.1. Giữ giao diện Classic Modern, logo, các module Web, xác thực tự động, bảo vệ backend và chế độ LAN/ASIC hiện có. Không sửa BTCN2 Core, consensus, wallet hoặc datadir.

## Cài đặt và sử dụng

1. Dừng miner V0.8.1 bằng Stop Mining và chờ trạng thái Stopped. Không tắt Qt nếu RPC đang hoạt động.
2. Giải nén toàn bộ V0.8.2 vào thư mục riêng. Chạy `Start.cmd` (Python 3 cần có đối với source; EXE phải build riêng). Launcher tự cấp phiên điều khiển local; không cần nhập token thủ công.
3. Kiểm tra header WEB V0.8.2, `/api/version` phải có backend_version và version 0.8.2. Chọn Mining, CPU Solo V3, địa chỉ ví của bạn và CPU Threads. Mặc định 1 nếu chưa có cấu hình. Chọn số luồng phù hợp nhiệt độ và tải máy, sau đó nhấn Start Mining và xác nhận.
4. Muốn đổi số luồng, nhấn Stop Mining, đợi Stopped, chọn số mới rồi Start Mining. Không có thay đổi số luồng trực tiếp khi đang đào.
5. Nếu Qt vẫn gọi Web EXE cũ, build lại toàn bộ Web bằng Build-Windows.cmd (cần PyInstaller), thay thư mục Web bên cạnh Qt sau khi đã dừng backend/miner. Không cần rebuild Qt nếu launcher cũ hỗ trợ tham số RPC tương thích. Không chép riêng frontend vào backend cũ.

## CPU Threads thực sự

- Một thanh chọn duy nhất. Backend tự phát hiện số logical CPU khả dụng, có xét affinity khi hệ điều hành hỗ trợ; tối đa 61 worker do giới hạn ProcessPoolExecutor trên Windows.
- RandomX vẫn được Core tạo qua RPC `dnacapacitymine` với `work_only=true`. Không có tùy chọn luồng RX/SHA riêng. Hai giai đoạn chạy theo lượt, không chạy RX song song. CPU Threads là số worker SHA tối đa khi vào giai đoạn SHA, không phải hard cap cho toàn bộ Qt/Core/hệ thống.
- SHA-256d dùng Python multiprocessing với spawn (1 luồng dùng đường thực thi cũ). Phạm vi nonce 32-bit chia rời nhau; không thay đổi các byte header khác hoặc coinbase. Stop được kiểm tra giữa các batch và trong worker, nhưng vẫn phải chờ RPC đang thực thi kết thúc. Core xác minh và submit block như cũ.
- Không triển khai Native C++/SIMD mới, chưa benchmark mức tăng tốc thực tế. Không khai thác hết toàn bộ không gian V3 (version rolling/extranonce/time), không hứa thời gian tìm block.

## LAN Workers

Thiết lập TLS và worker key theo README-V0.8-VI.md; mỗi máy LAN chạy bộ source/EXE mới tương ứng. Ví dụ trên máy được phép khai thác:

```
py -3 lan_worker.py .\CPU-01.json --threads 4 --duty 75
```

Hoặc sau khi build `Build-LAN-Worker.cmd`:

```
BTCN2-CPU-Worker.exe CPU-01.json --threads 4 --duty 75
```

`Start-LAN-Worker.cmd` cũng chuyển tiếp các tham số trên. Nhập worker key khi được hỏi. Số luồng được kiểm tra theo CPU của chính máy đó. Không cấu hình từ xa trên Web; RandomX vẫn ở Full Node. Worker cũ báo cáo nonce tuần tự vẫn tương thích với Coordinator mới, nhưng không nên kết nối worker đa luồng mới vào Coordinator cũ vì định dạng số lần thử khi tìm được nonce khác nhau. Coordinator mới xác minh PoW và nonce trong lease; số lần thử và hashrate LAN là telemetry tự báo, không phải share đã xác minh. Không chạy trên máy chưa được chủ sở hữu cho phép.

## Compact Metrics

Hiển thị H/s, kH/s, MH/s, GH/s, TH/s, PH/s, EH/s... theo SI, ví dụ 5,000,000,000 H/s → 5 GH/s. Difficulty không có đơn vị H/s, ví dụ 67.58362874637447 → 67.58, 5,250,000 → 5.25 M. Tối đa hai số thập phân cho giá trị thường; số dương rất nhỏ có thể dùng ký pháp khoa học để không thành 0. Di chuột để xem số gốc do API trả về. Chỉ làm tròn ở lớp hiển thị; không sửa số liệu RPC, target hoặc phép tính mining. Áp dụng Home, Explorer, Block Detail, Mining và LAN workers. ASIC hashrate chưa được instrument.

## Kiểm thử và giới hạn

`python -m unittest discover -s tests -q`: 41 bài đạt trên Linux, gồm 2 tiến trình SHA thật, chia nonce không trùng, kiểm thử submit RPC mô phỏng, TLS LAN và xác thực cũ. `node tests/test_format.js`: 23 kiểm tra formatter đạt. Kiểm tra cú pháp JS/Python. Chromium chặn truy cập localhost bởi chính sách môi trường nên chưa kiểm thử thao tác UI trực tiếp. Chưa kiểm thử Mainnet hoặc Windows thực tế, chưa build EXE, chưa phát hành GitHub. Cần cài toàn bộ gói vì thay đổi backend, không chỉ cập nhật frontend qua GitHub Releases.
