# BTCN2 Web V0.7.2 — Automatic Web Restart

Bản vá launcher, giữ nguyên Mining Studio V0.7.1, Core, wallet và consensus.

## Chạy

Giải nén vào thư mục riêng. Không cần đóng website cũ trước nếu nó được nhận diện an toàn. Giữ Qt chạy RPC loopback 19431. Chạy `Start.cmd` cho chế độ chỉ đọc hoặc `Start-Mining.cmd` cho điều khiển mining local. Source cần Python 3 như trước. Nếu chạy EXE, build lại bằng Build-Windows.cmd; không dùng EXE của bản cũ.

Launcher chuẩn bị frontend, nhận diện backend đang chiếm port 19480, thay thế nếu cần rồi xác minh /api/version và HTML thực tế trước khi mở URL mới với build và launch query riêng. Cùng backend và cùng chế độ thì mở lại, không tạo thêm server. Nếu bản đang chạy mới hơn, không downgrade. Tài nguyên CSS/JS dùng cache key mới; local mode dọn cache shell BTCN2 cũ và unregister service worker root sw.js nếu có. Không xóa local notebook, cookies hoặc dữ liệu ví. Public PWA vẫn hỗ trợ service worker, đổi cache shell theo version.

## Điều kiện thay thế

- V0.1–V0.7.1 nguyên bản trên Windows: kiểm tra SHA-256 của index.html theo các gói đã phát hành, tiến trình sở hữu cổng (CIM), cùng Windows user, tên và command line launcher/server phù hợp. Kiểm tra lại trước khi dừng đúng PID. Không kill Qt, Python khác, Stratum hay tiến trình tree.
- V0.7/V0.7.1: nếu phiên cũ bật điều khiển mining (kể cả chưa đào), từ chối takeover vì phiên cũ không có giao thức shutdown an toàn. Dừng miner trên web rồi đóng console cũ. Phiên chỉ đọc có thể thay thế tự động.
- V0.7.2 trở đi có local lifecycle endpoint với token ngẫu nhiên lưu trong LocalAppData của user, không trả token cho browser. Chặn yêu cầu từ browser, từ chối nếu miner đang chạy, vô hiệu hóa quyền start mining trước khi shutdown. Hai launcher mới được serialize bằng lock per port.
- Dịch vụ lạ, frontend sửa tay, không xác minh được PID, thiếu quyền hoặc port không nhả: dừng khởi động và yêu cầu kiểm tra thủ công. Không kill mù theo port. Legacy takeover chỉ triển khai cho Windows.
- Không tự bật mining khi mở web. Token mining và token lifecycle khác nhau. Không public lifecycle endpoint qua Gateway.

## Kiểm tra

`Invoke-RestMethod http://127.0.0.1:19480/api/version` phải báo `backend_version=0.7.2`, `version=0.7.2` với bundled mode. Khi sử dụng signed frontend mới hơn, version có thể khác. Giao diện bundled hiển thị WEB V0.7.2 và Mining Studio. Nếu đã mở tab cũ, chuyển sang tab mới launcher vừa mở, hoặc Ctrl+F5. Không cần xóa lịch sử trình duyệt.

24 tests Python (18 regression + 6 lifecycle) chạy trên Linux, gồm HTTP thật giữa hai launcher, chuyển read-only sang mining-enabled, chặn shutdown khi miner chạy, chặn sai token và mô phỏng nhận diện tiến trình Windows. Chưa thực thi CIM/Stop-Process trên Windows thật; chưa xác nhận render trên trình duyệt Windows hoặc build EXE. Chưa push GitHub. Không thay đổi mining engine, không kiểm thử đào Mainnet.

Khôi phục: đóng backend V0.7.2 an toàn rồi chạy bản trước từ thư mục cũ. Không cần thay đổi Qt/datadir. Các file source phiên bản cũ không bị ghi đè.
