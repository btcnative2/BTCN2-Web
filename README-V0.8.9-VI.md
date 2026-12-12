# BTCN2 Web V0.8.9 — Integrated Distributed Mining Setup

Nâng cấp toàn bộ backend và frontend từ V0.8.8, không thay đổi BTCN2 Core, consensus, ví hoặc blockchain. CPU LAN vẫn dùng RandomX tại node chính và SHA-256d phân tán. Đây là chế độ thử nghiệm, không phải pool tự chia thưởng.

## Máy chủ
1. Dừng miner cũ an toàn, giữ Qt đang chạy và giải nén V0.8.9 vào thư mục mới. Chạy `Start.cmd` và kiểm tra `/api/version` báo 0.8.9.
2. Mining → Distributed CPU LAN. Chọn IP LAN (ví dụ 192.168.1.193), port 3334 và nhập CPU-01. Nhấn Create Coordinator. Nếu đã có distributed.json, Web đọc lại cấu hình và roster cũ, không tạo lại chứng chỉ.
3. Khi tạo lần đầu cần Python 3.10+ và một trong hai: thư viện cryptography hoặc OpenSSL có sẵn trong PATH. Nếu thiếu cả hai, cài `py -3 -m pip install cryptography` và mở lại Web. Không tự tải/cài phần mềm. Bản PyInstaller nên build trong môi trường đã cài cryptography; Build-Windows.cmd đã kèm source worker cần thiết.
4. Sao chép worker key hiển thị một lần, tải worker ZIP. Thêm CPU-02, CPU-03... đến 64 danh tính. Chuyển key riêng tư cho đúng thành viên; không gửi key vào nhóm chat chung. ZIP không chứa key. Mất key thì Reset key khi miner đã dừng; khóa cũ không còn hiệu lực. Remove thu hồi danh tính; giữ ít nhất một worker. Cấu hình được lưu nguyên tử tại `%LOCALAPPDATA%\BTCN2-Web\distributed.json`; khóa TLS ở `lan-identity/key.pem`, không chia sẻ. Không ghi đè identity cũ. Chứng chỉ mới tự ký, thời hạn 365 ngày, worker pin SHA256 fingerprint; chưa có chức năng xoay chứng chỉ tự động.
5. Nếu cần firewall, nhấn Create LAN firewall rule (Windows) và xác nhận. Chỉ mở TCP trên IP/port đã lưu, RemoteAddress LocalSubnet, profile Domain/Private. Không tự nâng quyền; nếu thiếu quyền hoặc thiết bị ở VLAN khác, quản trị viên thiết lập rule giới hạn IP nguồn. Không mở Internet. Kiểm tra kết nối thực tế từ máy thành viên.
6. Nhập reward address và Start Mining. Chọn stalled-tip recovery chỉ khi đúng điều kiện đã kiểm chứng. Chỉnh IP/port bằng Save endpoint khi đã dừng miner. Sau đổi IP/port tải lại ZIP mới cho tất cả worker. Không cần sửa JSON thủ công.

## Máy thành viên
- Chỉ triển khai trên máy được chủ sở hữu/quản trị viên cho phép. Giải nén ZIP riêng; cài Python 3.10+ nếu chưa có; chạy Start-Worker.cmd. Chọn CPU Threads 1..giới hạn máy (tối đa 61), duty 1..100 (mặc định 75), nhập key riêng. Không cần Qt, wallet hoặc blockchain. Không cài service hoặc tự chạy nền. Ctrl+C để dừng.
- Gói tải xuống chứa Python source, chưa phải EXE. Có thể build EXE bằng Build-LAN-Worker.cmd trong source đầy đủ. Dùng worker 0.8.9 với Coordinator 0.8.9; worker cũ vẫn được chấp nhận nhưng số luồng có thể N/A.
- Sau khi dừng Coordinator, worker đang chạy sẽ thử kết nối lại; dừng worker trên từng máy khi không cần khai thác. Một node chạy một chế độ mining tại một thời điểm, không chạy CPU LAN và ASIC đồng thời. Toàn bộ thưởng về địa chỉ cấu hình trên máy chủ, chưa chia thưởng tự động.

## Monitor
Roster hiển thị danh tính đã cấp, kể cả offline. Online dựa trên request gần nhất (tối đa 180 giây). Số luồng và hashrate là tự báo cáo, không xác minh share. Cảnh báo ticket dựa trên thời gian ứng viên sẵn sàng tại Coordinator trong 60 giây và thời gian đang gọi RPC tìm ticket; không đo chính xác mức sử dụng CPU hoặc hashrate hữu ích, không quy mọi độ trễ cho thiếu CPU. Cần ít nhất 20 giây dữ liệu đủ điều kiện theo bộ đo hiện có. Không thay đổi quy tắc tìm ticket. Đóng trình duyệt không dừng mining; mở lại bằng launcher nếu hết hạn phiên.

## Giới hạn kiểm thử
Kiểm thử Python, TLS thật trên loopback với hai worker mô phỏng, và các kiểm thử JavaScript có sẵn. Kiểm thử Chromium localhost bị chính sách môi trường chặn (ERR_BLOCKED_BY_ADMINISTRATOR), chưa xác nhận luồng giao diện mới bằng trình duyệt thật. Không phải kiểm thử Windows, Qt, firewall Windows, Mainnet hoặc ASIC thật. Chưa build EXE hay push GitHub.
