# BTCN2 Web V0.9.4 — Live Mining Network Preview

Kế thừa V0.9.3 (Adaptive Hybrid Mining). Không sửa wallet, consensus, blockchain, Qt UI, RandomX ticket hay SHA worker. Không thay đổi Community storage hoặc yêu cầu Join Community để xem miner. Phần C++ mới dùng chung khóa định danh đã có của Community V0.9.2, cần Core có bản vá này trước khi tích hợp.

## Cài đặt / build thử nghiệm
1. Sao lưu source và ví, sử dụng worktree riêng từ Core hiện đang chạy (V4.2.2 hoặc mới hơn có Persistent Community và Hybrid). Dừng mining trước khi thay bản Web/Core. Không xóa datadir, không chạy hai Core cùng datadir.
2. Giải nén ZIP vào thư mục mới. Chạy từ thư mục Web:
   ```powershell
   py -3 .\core-integration\apply-mining-network.py "C:\path\to\BTCN2-Core" --check
   py -3 .\core-integration\apply-mining-network.py "C:\path\to\BTCN2-Core"
   ```
   Nếu anchor không khớp, dừng lại và đối chiếu source hiện hành, không ép thay thế. Script tạo backup `mining-network-v094-backup` trước khi ghi. Không chạy lại bản vá Community hay Hybrid đã áp dụng.
3. Review git diff, build Qt/daemon/CLI bằng quy trình hiện tại. Chạy functional test `test/functional/p2p_btcn2_mining_network.py` trên regtest và các test Community/Hybrid. Chưa có kết quả build C++ hay relay nhiều node thật trong gói này.
4. Chạy `Build-Windows.cmd` hoặc `Start.cmd` với Python, dùng bản Web 0.9.4 đầy đủ (không chỉ copy HTML/JS). Giữ cách Qt mở Web hiện tại. Kiểm tra `/api/version`.
5. Trong Qt RPC Console, kiểm tra `help getminingnetwork` và `help setminingheartbeat`. `getminingnetwork` trả `node_id` và `reports`. Trên Core cũ Web vẫn hiển thị trạng thái local, peer Unknown, cùng thông báo thiếu RPC.
6. Mở Live Network → Mining identity & publication → đặt tên ASCII 1–48 ký tự → bật Publish mining activity via P2P → Save. Tùy chọn được lưu tại `mining-network.json` bên cạnh RPC cookie (theo datadir). Mỗi node chỉ bật một lần, mặc định tắt để tránh tự ý liên kết danh tính công khai. Sau khi Start Mining, Web backend tự phát heartbeat, không cần mở tab Live Network. Nếu chạy read-only hoặc chỉ đào bằng ứng dụng ngoài Web thì không có heartbeat tự động. Dừng mining phát Idle, khi tắt đột ngột các report sẽ stale/expire. Tắt publication phát Idle cuối nếu trước đó đã công bố; không thu hồi các bản tin đã đến peer.

## Dữ liệu & an toàn
- `n2minhello` thương lượng hỗ trợ, `n2minstatus` mang report có chữ ký ECDSA (domain riêng, gắn genesis, thời gian, public key, tên, mode, running, tip/height, rates). Relay nhiều hop giữa các node đã nâng cấp, kể cả khi Community chat tắt. Không phát địa chỉ ví, IP, mật khẩu, tên worker, hoặc tin nhắn Community.
- Heartbeat mỗi 30 giây; backend kiểm tra thay đổi running/name/tip mỗi 3 giây (RPC chậm có thể kéo dài). Stale sau 90 giây, expire sau 180 giây. Giới hạn 256 định danh trong cache, 512 byte mỗi status, signature verification/rate limit per peer và toàn cục. Không phải hệ thống khám phá toàn mạng, không đảm bảo giao đủ dưới tải lớn. Cache report chỉ trong RAM; identity vẫn dùng SQLite đã có.
- Cùng một public key chỉ có một report mới nhất. LAN/ASIC nhiều worker do coordinator tổng hợp một lần; không cộng thêm từng worker. Các chế độ ASIC native không có rate đo đáng tin cậy thì Unknown. Rate làm tròn H/s; ASIC multi là ước lượng theo share, LAN là tự báo cáo. Running nghĩa là agent tự báo cáo đang chạy, không chứng minh đang thực hiện hash liên tục. Tổng SHA chỉ là tổng rate biết được của các report còn mới, không phải `getnetworkhashps` và không phải hashrate đã kiểm chứng.
- So sánh tip hash của node tự báo cáo với local, không khẳng định job SHA hiện hành có parent đó. Peer ID connection-local không được ánh xạ giả thành Node ID. Report từ xa có thể là multi-hop; node cũ hoặc không opt-in vẫn Unknown. Không thể suy ra tổng số miner độc lập hay chống Sybil chỉ bằng chữ ký. Các node dùng chung/clone cùng identity sẽ được tính một lần. Gateway public chỉ trả report đã công bố, không trả local agent/settings hay mapping local flag.

## Kiểm thử bắt buộc trước khi phát hành
- Regtest A—B—C, A và C không kết nối trực tiếp, Community chat tắt: A bắt đầu mining, C nhận đúng tên/Node ID; dừng → Idle; restart → giữ identity; chờ stale/expiry, replay và chữ ký giả phải bị từ chối. Test mẫu được cung cấp nhưng chưa chạy; bổ sung test giả mạo và flood trong Core thật.
- Trên Web chạy 2 node V4.2.2+ đã patch: kiểm tra auth settings, stop/restart, đổi tip/reorg, nguồn rate CPU/LAN/ASIC, node legacy, public gateway, và sự độc lập với Community/Hybrid. Không phát hành mainnet cho đến khi build và test thành công.
- Không giả định node mới tương thích source local chỉ dựa vào version string. Không làm thay đổi quy tắc đồng thuận.
