# BTCN2 Web V0.8.0 — Distributed CPU LAN (experimental)

Phát triển từ V0.7.2. Giữ Home, Explorer, logo, Local CPU V3, ASIC/Bitaxe và Public Mode chỉ đọc. Đây là bản source thử nghiệm giai đoạn A: **RandomX trên Core chính, SHA-256d trên nhiều CPU Worker**. Không sửa Core/consensus, không chia thưởng pool, không hỗ trợ RandomX phân tán hoặc rolling toàn bộ không gian V3. Mỗi candidate chỉ chia nonce 32-bit, cố định version/time/coinbase. Không chạy LAN Coordinator cùng chế độ CPU Solo/ASIC trong cùng Agent.

## 1. Máy chính
- Chỉ sử dụng máy và thiết bị được chủ sở hữu cho phép. Dừng miner cũ an toàn trước khi chuyển phiên bản. Giữ Qt Mainnet chạy RPC loopback 19431. Không mở RPC ra LAN.
- Giải nén vào thư mục riêng. Cần Python 3 (có lệnh `py -3`) và OpenSSL đáng tin cậy (có trong PATH hoặc truyền đường dẫn `--openssl`). Không tự tải công cụ từ mạng.
- Xem IP LAN với `ipconfig`, ví dụ `192.168.1.100`. Tại thư mục Web, chạy:

```powershell
py -3 tools\setup_lan.py --listen 192.168.1.100 --workers CPU-01 CPU-02 CPU-03
```

Công cụ tạo `%LOCALAPPDATA%\BTCN2-Web\distributed.json`, chứng chỉ TLS tự ký và JSON riêng cho mỗi worker trong `lan-identity`. Ghi lại mỗi worker key được in ra, gửi riêng cho đúng worker cùng JSON qua kênh tin cậy. Không gửi `key.pem`, RPC cookie, ví hoặc file cấu hình server. Hạn chế quyền NTFS thư mục identity cho tài khoản chủ node. Không commit các file này. Nếu cấu hình đã tồn tại, công cụ không ghi đè. Để đổi worker/khóa, dừng Coordinator rồi sửa cấu hình cục bộ hoặc sao lưu identity ra nơi an toàn và tạo lại. Chứng chỉ mới yêu cầu cập nhật fingerprint trên từng worker.

- Chỉ khi cần, tạo rule Windows Firewall inbound TCP 3334 cho IP các máy worker đã được cho phép (Private profile); không mở ra Internet, không port-forward router. Ví dụ trong PowerShell admin, thay IP thật:

```powershell
New-NetFirewallRule -DisplayName 'BTCN2 LAN workers' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3334 -LocalAddress 192.168.1.100 -RemoteAddress 192.168.1.101,192.168.1.102,192.168.1.103 -Profile Private
```

- Chạy `Start-Mining.cmd`. Nhập local session token từ console, Unlock. Nhập địa chỉ nhận thưởng BTCN2 của chính bạn. Chọn **Distributed CPU LAN (experimental)**. Nếu IBD vì tip 18923, chỉ chọn ngoại lệ đúng hash chính thức và audit hoàn tất; Agent tự kiểm tra. Nhấn Start Mining. Cần đúng Mainnet genesis, V3 next, audit đầy đủ, kết nối peers, không warnings. Không thay đổi IBD bằng tay.
- Nếu Qt tích hợp cũ vẫn mở Web V0.6, đóng backend cũ đã xác minh và dừng mining trước. Launcher V0.7.2 được kế thừa, có thể không nhận diện executable tùy chỉnh `--from-qt`; chưa sửa Qt launcher trong bản này.

## 2. Máy worker
Chỉ cần `lan_worker.py`, `cpu_v3.py`, `Start-LAN-Worker.cmd` và JSON riêng. Python 3 hoặc EXE build riêng. Không cần Qt, blockchain, ví, RPC cookie hay private key.

```powershell
py -3 lan_worker.py .\CPU-01.json --duty 75
```

Nhập worker key tại prompt, không truyền trên command line. 75 là tỷ lệ thời gian làm việc SHA gần đúng, không phải giới hạn CPU cứng. Mỗi process chạy một SHA thread. Dừng bằng Ctrl+C. Có thể dùng nhiều process trên máy nếu cấp mỗi process một danh tính/khóa khác nhau. Không dùng chung danh tính. Không tự chạy lúc khởi động máy. Nếu muốn EXE, cài PyInstaller từ môi trường tin cậy và chạy `Build-LAN-Worker.cmd` trên Windows; file đầu ra `dist\BTCN2-CPU-Worker.exe`. EXE chưa được build/kiểm thử trong gói này.

## 3. Hoạt động
Coordinator yêu cầu ticket V3 bằng Core RPC `dnacapacitymine(..., work_only=true)`, giữ block đầy đủ, cấp mỗi worker 1,048,576 nonce/lượt. Lease 180s; khoảng đã cấp không cấp lại trong cùng candidate, kể cả timeout hoặc mất mạng. Worker chỉ nhận 80-byte header, target, job/lease ID và nonce range. Khi tip đổi, coordinator hủy job cũ (kiểm tra khoảng 1s), mọi kết quả cũ bị từ chối. Coordinator tự kiểm tra SHA proof và Core xác minh `submitblock`; chỉ tăng accepted block khi hash khớp active chain local. Không coi telemetry worker là share đã được xác minh. Dashboard hiển thị worker online gần đây, hashrate tính từ attempts tự báo và thời gian lượt; không phải benchmark chính xác.

TLS pin SHA-256 của chứng chỉ được kiểm tra trước khi gửi token. Worker key riêng, server lưu hash. API worker chỉ nhận `/work`, `/report`; không có RPC tùy ý. Không có API start/stop mining từ Public Gateway. Chỉ Coordinator chạy ở IP LAN đã cấu hình, Web và RPC vẫn loopback. Stop Mining đóng listener và chờ RPC đang chạy. Worker mất kết nối sẽ thử lại; Ctrl+C để dừng hẳn. Không dùng cổng 3334 qua Internet. Chưa chống DoS chuyên dụng; giới hạn 64 danh tính, 24 kết nối đồng thời.

## 4. Giới hạn / kiểm thử
- 30 bài unittest đạt trên Linux, gồm thử nghiệm TLS thật trên loopback với hai client, phân chia nonce, stale, expiry, kiểm tra PoW và các regression V0.7.2. RPC thật/Mainnet và Windows LAN chưa được kiểm thử. Chưa xác nhận block 18924 mined. Chưa có benchmark native. Chưa thử render trình duyệt thực tế. Cần test với 2 máy trước khi mở rộng.
- Local Session Token vẫn giữ nguyên cho UI quản trị. Khóa worker là xác thực riêng. Tự xác thực Qt, native C++ đa luồng, RandomX phân tán, điều phối ASIC+CPU đồng thời, Qt launcher mới chưa triển khai.
- Nếu mất kết nối trước khi report, lease cũ hết hạn và range bị bỏ qua để không cấp trùng. Sau restart không lưu lịch sử lease, session mới dùng RX nonce ngẫu nhiên; không đảm bảo loại bỏ mọi trùng lặp giữa các phiên. Worker rates là ước tính, không thể chứng minh mọi hash đã thực hiện.
- Không tự động update backend qua GitHub. Cần cài bản này thủ công. Không push repo, không tạo release, không sửa blockchain, wallet hoặc Qt.
