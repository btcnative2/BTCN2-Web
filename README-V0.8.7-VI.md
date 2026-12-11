# BTCN2 Web V0.8.7 — Integrated Stratum Server Setup

Nâng cấp toàn bộ backend/frontend từ V0.8.6. Dừng miner cũ trước khi chạy Start.cmd ở thư mục mới. Giữ Core Qt hoạt động. Không thay đổi consensus, wallet, Genesis hay blockchain.

## Thiết lập Multi-ASIC từ Web

1. Mining → chọn ASIC / Bitaxe V3 · Multi-device (experimental).
2. Điền địa chỉ nhận thưởng hợp lệ. Chọn IPv4 LAN của máy node (ví dụ 192.168.1.193). Nút Detect / reload interfaces đọc lại các IP và thiết lập đã lưu; có thể nhập tay nếu không nhận diện được. Chọn TCP port (mặc định 3333) và giới hạn 1–16 thiết bị (mặc định 16).
3. Nhập IP các Bitaxe có API AxeOS nếu muốn đọc telemetry, cách nhau bằng dấu phẩy. Không bắt buộc. Password mặc định x (1–80 ký tự được hỗ trợ); không lưu mật khẩu vào mining.json.
4. Tùy chọn Create LAN firewall rule chỉ áp dụng Windows Domain/Private, TCP, IP/port đã chọn, RemoteAddress LocalSubnet; mặc định không chọn. Nếu chọn, tiến trình Web phải có quyền quản trị cần thiết. Không tự nâng quyền. Nếu rule đã tồn tại, thiếu quyền hoặc bị policy chặn, Web báo chưa tạo rule và vẫn có thể mở socket. Không xác nhận kết nối từ xa chỉ dựa trên rule. Các rule đã tạo tồn tại sau khi dừng mining; quản trị viên cần xem lại/xóa rule cũ khi đổi IP/port. Không mở port ra Internet. Với VLAN khác, quản trị viên phải cấu hình chính sách phù hợp. Mật khẩu x chỉ dành cho LAN tin cậy.
5. Start Mining → xác nhận. Core readiness (chain, genesis, peers, audit RandomX, ticket version, reward address, IBD) và bind socket được kiểm tra trước khi lưu config. Nếu lỗi, sửa thông số theo thông báo. Config được ghi nguyên tử, giữ các trường legacy. Checkbox stalled tip 18923 chỉ bật cho trường hợp phục hồi chính xác đã audit.
6. Sao chép Pool URL, ví dụ stratum+tcp://192.168.1.193:3333. Trên từng ASIC đặt worker riêng (asic01, asic02…) và mật khẩu giống Web. Kiểm tra từ máy LAN khác nếu không kết nối được. Chỉ khi thiết bị xác thực thì Managed devices tăng. Theo dõi shares, Ticket Capacity Monitor, Mining History.

Lần sau Web đọc lại listen/port/max_devices/axeos_ips từ %LOCALAPPDATA%\BTCN2-Web\mining.json. Không tự bắt đầu đào. Dừng miner trước khi đổi thông số. Nếu chọn Legacy single device, cấu hình trusted bridge EXE và SHA-256 vẫn cần theo hướng dẫn cũ; legacy dùng port 3333. CPU Solo và Distributed CPU giữ nguyên. Public Gateway không có quyền thiết lập Stratum.

## Kiểm thử và giới hạn

Kiểm thử Linux với socket TCP thật, RPC/ASIC mô phỏng; không chứng minh firmware thật tương thích, không đo hiệu suất mainnet. Windows interface detection và Windows Firewall chưa kiểm thử thực tế. Không tự cấp quyền quản trị; không build EXE Windows hoặc push GitHub. Giữ source Python, Start.cmd và Build-Windows.cmd. Cần build lại EXE nếu tích hợp Qt.
