# BTCN2 Web V0.7 — Integrated Mining (experimental)

Phát triển trực tiếp từ Web V0.6. Giữ nguyên Home, logo, Explorer, Community (local notebook), Resources, PWA, public gateway và Qt patch. Không sửa Core, consensus, wallet hoặc blockchain. Không chứa miner executable mới; chỉ điều khiển binary Stratum V3 tin cậy do maintainer cung cấp. Chưa có CPU solo V3, telemetry hash/share/ticket/thiết bị hoặc quản lý nhiều ASIC; các chỉ số trên đầu trang là của mạng, không phải hashrate máy cá nhân.

## 1. Chạy website

Đóng backend Web cũ (không tắt Core), giải nén V0.7 vào thư mục mới, chạy `Start.cmd` để xem dữ liệu như V0.6. Mining mặc định chỉ giám sát. Cần cài V0.7 thủ công một lần vì có backend mới và thêm frontend assets; updater V0.6 không tương thích gói này. Updater vẫn cần public signing key chính thức. Không tự cập nhật Core hay executable mining.

## 2. Chuẩn bị mining thực tế

- Sử dụng Qt mainnet và RPC loopback 19431, cookie trong datadir chính xác. Nếu sử dụng datadir/port khác đặt BTCN2_COOKIE và BTCN2_RPC_PORT trong môi trường trước khi chạy launcher. Không chia sẻ cookie.
- Chờ node hết IBD, blocks=headers, RandomX background audit hoàn tất, có peer, RPC báo capacity_ticket_version_next=3. Đây là điều kiện kiểm tra bảo thủ, không chứng minh mọi điều kiện mining đều đạt. Bridge tự kiểm tra thêm. Không tự bật --allow-stalled-chain. Nếu node còn kẹt ở 18923 và IBD=true thì Start Bridge sẽ từ chối, không bypass.
- Lấy `BTCN2-Stratum-V3.exe` từ bộ phát hành Core đã được maintainer xác minh, dùng SHA-256 từ manifest phát hành tin cậy. Không lấy hash của file không rõ nguồn làm bằng chứng nguồn gốc. Agent không tải hoặc cài binary.
- Đối chiếu genesis mainnet từ Core/release tin cậy. Kiểm tra bằng RPC `getblockhash 0` trên node đang chạy. Không dùng genesis testnet. Cấu hình trên máy local, không đưa lên repo.
- Copy `mining.example.json` vào `%LOCALAPPDATA%\BTCN2-Web\mining.json`, sửa đường dẫn tuyệt đối tới EXE, SHA-256, genesis và IP LAN riêng của máy tính. Có thể dùng 127.0.0.1 để kiểm thử cục bộ, nhưng ASIC LAN không kết nối được. Chỉ chấp nhận RFC1918 hoặc loopback, không bind 0.0.0.0.
- Có thể tạo thư mục bằng PowerShell: `New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\BTCN2-Web"` rồi `Copy-Item .\mining.example.json "$env:LOCALAPPDATA\BTCN2-Web\mining.json"` và sửa bằng Notepad. Không ghi đè cấu hình đang dùng.

## 3. Điều khiển

1. Tắt Web backend cũ, giữ Qt đang hoạt động. Chạy `Start-Mining.cmd` (hoặc `BTCN2-Web.exe --enable-mining --bundled` nếu đã build). Mở `http://127.0.0.1:19480/#Mining`.
2. Nhập token ngẫu nhiên in ở console local rồi Unlock. Token chỉ nằm trong bộ nhớ tab, không phải RPC cookie, không chia sẻ. Phiên mining dùng frontend bundled, không chạy frontend update từ xa.
3. Nhập địa chỉ nhận thưởng BTCN2 của chính bạn và mật khẩu worker riêng 12–80 ký tự (chữ, số, _.!@#%+=-). Start Mining Bridge, xác nhận. Agent xác minh cấu hình, hash, node, reward address, địa chỉ bind và port trước khi gọi binary bằng argv cố định, shell=False. Mật khẩu truyền qua môi trường tiến trình con, không URL hay CLI.
4. Cấu hình ASIC/Bitaxe: Stratum Host = IP LAN đã cấu hình, port = 3333, worker name theo bridge/firmware, password = mật khẩu đã đặt. Pool URL cho ASIC: `stratum+tcp://IP_LAN:3333`. Tối đa một thiết bị được cấp quyền trên mỗi bridge. Tự cấu hình firewall chỉ cho IP thiết bị đáng tin nếu cần, không port forwarding. Port 19431 luôn loopback. Không tự động đổi cấu hình thiết bị.
5. Bridge running chỉ chứng minh tiến trình còn chạy, không chứng minh thiết bị đã kết nối hoặc có share hợp lệ. Kiểm tra trang quản trị ASIC để đối chiếu. Stop Bridge chỉ dừng tiến trình bridge do agent quản lý; không dừng Qt. Chờ bridge dừng trước khi restart. Dừng bridge trước khi đóng launcher. Khi console bị đóng cưỡng bức/crash, có thể còn tiến trình con; xác minh thủ công trước khi chạy lại, không kill tiến trình không rõ nguồn gốc. Việc dừng tiến trình bridge không đảm bảo hủy ngay RPC đang chạy trong Core.

Public Mode: chỉ số mạng chỉ đọc; không có đường điều khiển miner từ xa. Gateway không có endpoint POST mining. Không mở local web 19480 ra ngoài máy.

## 4. Kiểm thử và giới hạn

14 tests Python: updater, gateway, mining agent và HTTP authorization; sử dụng mock RPC và mock process đối với native bridge. Không có binary Windows hoặc thiết bị thật trong môi trường kiểm thử. Chưa xác nhận tương thích firmware Bitaxe/ASIC, SHA-256d V3 CPU solo, device telemetry, accepted share, block submission, hay hiệu suất. Native stdout được drain và không đưa vào Web để tránh lộ credentials/metadata; lifecycle log chỉ ghi sự kiện start/stop/exit. Cần bổ sung telemetry có schema rõ ràng từ native engine. Source đối chiếu: `https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/contrib/dna/v42-mainnet/Start-Stratum-V3.ps1` và `https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/src/rpc/mining.cpp#L2346-L2450`. Release notes ghi rõ mainnet ASIC interoperability chưa được xác minh. Phải kiểm thử regtest hoặc môi trường độc lập trước khi xác nhận mining mainnet. Không chạy CPU worker V4.1 như thể tương thích V3.

Build Windows: `Build-Windows.cmd` với PyInstaller đã cài; chưa build Windows tại đây. Đóng gói bridge đã xác minh riêng. GitHub Pages và public gateway tiếp tục hoạt động theo hướng dẫn V0.6; chưa push hoặc deploy source V0.7. Qt button patch giữ nguyên, không build lại Qt trong package này.

Chromium browser smoke test: NOT TESTED (local navigation blocked by environment policy ERR_BLOCKED_BY_ADMINISTRATOR). No browser preview is included. HTML and JavaScript syntax/static checks only.
