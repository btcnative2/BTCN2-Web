# BTCN2 Web V0.9.0 — Community Preview

Bản thử nghiệm riêng phát triển từ ZIP Web V0.8.9. Không sửa Core, consensus, Qt patch, thuật toán mining, cấu hình mining hoặc worker. Chưa build Windows EXE. Không phải bản phát hành chính thức.

## Cài đặt và sử dụng

1. Giữ bản V0.8.9 và backup dữ liệu hiện có. Dừng mining chủ động trước khi thay thế backend; launcher có cơ chế từ chối thay thế miner đang chạy. Dừng bản Web cũ để tránh trùng port. Không xóa mining.json, distributed.json, wallet.dat hoặc blockchain.
2. Giải nén vào thư mục riêng. Python 3.10+ và thư viện cryptography cần thiết cho Community (nếu chưa có: `py -3 -m pip install cryptography`). Không tự tải dependency khi khởi động.
3. Chạy `Start.cmd --bundled` từ thư mục mới hoặc chạy `py -3 launcher.py --bundled`. Mở từ launcher để nhận phiên local có quyền điều khiển. Chọn tab Community (`http://127.0.0.1:19480/#Community`) sau khi Web mở xong. Read-only/public gateway không có quyền điều khiển Community.
4. Node A: Local listen IPv4 = IP LAN thực của A (ví dụ 192.168.1.193), Port = 19481, Peer = IP LAN thật của B (ví dụ 192.168.1.10:19481). Node B: làm ngược lại. Nhấn Connect trên cả hai rồi gửi tin. Cấu hình mặc định 127.0.0.1 chỉ dùng local, không nhận kết nối từ LAN. Tối đa 8 peer, dùng IPv4:port. Chỉ mở Windows Firewall cho TCP 19481 trên mạng Private khi cần và được phép. Không mở port RPC hoặc Dashboard. Không tự mở firewall hoặc NAT. Không dán địa chỉ peer mà bạn không tin cậy.
5. Muốn đổi peer hoặc IP: Disconnect rồi Connect lại. Đóng tab không dừng Community; thoát backend sẽ dừng listener. Community không tự khởi động sau khi restart backend. Peer và listener không tự lưu thiết lập; danh tính và tin còn hạn được giữ. Các bản V0.8.9 không tham gia Community P2P.
6. Build Windows theo quy trình gốc `Build-Windows.cmd` trong môi trường đã cài PyInstaller và cryptography; copy nguyên thư mục `dist\BTCN2-Web` sang vị trí Web cạnh Qt theo patch hiện có, sau khi backup bản cũ. Chưa kiểm thử trên Windows, nên chạy source trước. Không thay Core binary.

## Giao thức

- Overlay P2P độc lập với P2P Core, cổng TCP 19481 mặc định, opt-in. Core RPC chỉ đọc getblockhash 0 để phân tách network/genesis. Web Dashboard vẫn localhost 19480; mining 3333/3334 không đổi.
- Các Web peer trao đổi GET /v1/messages (pull-only), không có API gửi tin từ xa. Danh sách peer được nhập thủ công; cả hai phía cần thêm nhau để trao đổi hai chiều. A-B-C relay qua peer B. Không tự kết nối đến địa chỉ mà peer gửi; không dò mạng. Không phải gossip qua socket BTCN2 Core hiện tại. Không tự khám phá, không NAT traversal, không hỗ trợ onion/Tor ở bản này. Qua Internet chỉ khi các endpoint có thể kết nối trực tiếp và người vận hành tự chấp nhận rủi ro. Ưu tiên LAN.
- Ed25519 dùng khóa Community riêng, không dùng khóa ví. Dữ liệu được ký theo network, public key, thời điểm, nonce, nội dung. Kiểm tra chữ ký, genesis, thời hạn và duplicate. Peer có thể từ chối, trì hoãn, bỏ qua hoặc đọc tin; HTTP transport không mã hóa, địa chỉ IP và tin công khai có thể bị quan sát. Không gửi mật khẩu, Worker key, thông tin cá nhân. Chữ ký không chống Sybil hay đảm bảo danh tính người thật; giới hạn spam chỉ là cơ bản.
- SQLite: `%LOCALAPPDATA%\BTCN2-Web\community\<genesis>\messages.sqlite`, gồm khóa ký riêng và tin nhắn. Bảo vệ file bằng quyền tài khoản hệ điều hành, không chia sẻ database. Tối đa 1000 bản ghi còn hạn trên node, 24 giờ, mỗi tin 1024 byte UTF-8; 3 tin/phút local, tối đa 6 tin/phút nhận theo sender và 120 tin/phút tổng; mỗi pull lấy 50 tin mới, giao hàng best effort. Cơ chế TTL chỉ prune khi Community chạy; database có thể giữ trang SQLite đã xóa và không phải secure erase. Không cam kết chat luôn đồng bộ hoặc lịch sử đầy đủ. Không gửi tin lên blockchain, không trả phí, không tạo giao dịch.
- API điều khiển Web dùng kiểm tra origin và session launcher hiện có, không chia sẻ token với peer. Nội dung hiển thị bằng textContent. Public Pages không gọi Community API. Local notebook cũ giữ nguyên, không gửi ghi chú cũ sang peer.

## Kết quả kiểm thử

- `python -m unittest discover -s tests -p test_community.py -v`: 3/3 PASS; kiểm thử A-B-C relay hai chiều bằng HTTP thực trên loopback, duplicate, chữ ký bị sửa, network khác, TTL, rate limit, 1024 bytes, SQLite identity persistence, từ chối POST từ xa, phiên local và origin, start/send/stop. Core RPC mocked, không thử mainnet.
- 5/5 bộ JavaScript cũ: PASS (60 checks, mock DOM/storage/API); `node --check public/community.js`: PASS. Chưa kiểm thử browser thực cho giao diện mới.
- Full Python regression: chưa hoàn tất, timeout tại test_lan_setup.test_create_and_package sau một số test cũ đạt. Không tuyên bố full regression PASS; cần chạy lại ở môi trường Windows mục tiêu.
- Chưa xác minh thực tế 2 máy vật lý, LAN firewall, WAN, Tor, Qt release, Windows PyInstaller, tải lớn, an ninh độc lập. Bản thử nghiệm, không triển khai rộng trước khi đánh giá.

## File mới

community.py, public/community.js, public/community.css, tests/test_community.py, README này (và bản sao tài nguyên docs/).

## File thay đổi

server.py, launcher.py, updater.py, version.json, .gitignore, public/index.html, public/transport.js, public/sw.js, docs/ tương ứng. Các module mining, worker, stratum và qt-integration nguyên vẹn từ V0.8.9. Không tích hợp sửa clipboard Worker key trong bản Community này.

## Rollback

Disconnect Community, Stop Mining, đóng backend Web. Chạy lại bản V0.8.9 gốc. Không copy database Community vào ví hoặc dữ liệu Core. Nếu cần xóa dữ liệu thử nghiệm, chỉ xóa thư mục community sau khi đã dừng Web và backup theo nhu cầu.
