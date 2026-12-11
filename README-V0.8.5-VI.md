# BTCN2 Web V0.8.5 — ASIC Device Monitor

Nâng cấp toàn bộ backend + frontend từ V0.8.4. Không sửa Core, consensus, wallet, Genesis. Đây là source thử nghiệm, chưa kiểm chứng trên Windows, firmware ASIC thật hoặc mainnet.

## Cài đặt

1. Dừng mining cũ, giữ BTCN2 Qt đang chạy, giải nén vào thư mục mới, chạy `Start.cmd`.
2. Dùng `%LOCALAPPDATA%\BTCN2-Web\mining.json` hiện tại hoặc tạo file theo mẫu dưới đây. `listen` phải là IP riêng của máy node. Không sử dụng IP public/0.0.0.0. Chỉ mở TCP 3333 cho IP thiết bị được phép qua Windows Firewall, không NAT ra Internet.

```json
{
  "listen": "192.168.1.100",
  "genesis": "0000004cba78c3e592e47b5d9b2dc974f39e943f9ff1896cd962271c2593effb",
  "axeos_ips": ["192.168.1.103"]
}
```

`axeos_ips` là danh sách IP Bitaxe do người quản trị cho phép đọc API (tùy chọn; bỏ trường nếu không dùng). Chỉ đọc GET `/api/system/info` tại IP thiết bị đã kết nối Stratum; không quét mạng, không cấu hình thiết bị từ API. Model, hashRate (GH/s), power (W), temp và fanrpm do firmware báo cáo. Không có dữ liệu thì N/A. Không phải công suất đo tại ổ cắm. Không cung cấp tài khoản quản trị thiết bị.

3. Mining > ASIC / Bitaxe V3 · Multi-device (experimental), nhập reward address, password mặc định `x` (1–80 ký tự thuộc tập ASCII được hỗ trợ: chữ cái, số, `_ . ! @ # % + = -`). Chỉ bật stalled tip 18923 nếu thực sự đúng điều kiện recovery đã được Core kiểm chứng. Nhấn Start Mining. Chế độ multi không cần EXE Stratum ngoài.
4. Trong ASIC, cấu hình `stratum+tcp://192.168.1.100:3333`, tên worker riêng (ví dụ `asic01`, `bitaxe01`) và cùng mật khẩu. Bitaxe tách host và port nếu cần. Tên worker phải khác nhau giữa thiết bị. Mật khẩu x chỉ dùng LAN tin cậy, nên dùng mật khẩu dài nếu có thể. Stratum V1 TCP không mã hóa; không mở Internet. CPU LAN worker vẫn dùng TLS và khóa riêng như cũ.
5. Module ASIC Devices hiển thị worker, IP, firmware tự khai báo, trạng thái authorized/online, accepted/rejected shares, accepted blocks, hash ước tính từ share hợp lệ của bridge trong cửa sổ tối đa 5 phút. Khi chưa có share không thể biết hashrate từ pool. Hashrate thiết bị và share estimate là hai số khác nhau. Tổng điện chỉ cộng thiết bị báo cáo power và ghi rõ độ phủ; N/A nếu không có. Antminer/Avalon/Whatsminer hiện chỉ có thông tin Stratum; chưa có adapter đọc nhiệt độ, power, model riêng cho các hãng đó.
6. Bridge thử nghiệm hỗ trợ tối đa 16 kết nối đã xác thực. Cấp ticket khác nhau, luân phiên theo từng thiết bị bằng RPC `dnacapacitymine` tuần tự; không chia chung một ticket. Core có thể mất thời gian tạo RandomX ticket, nên có thể thiếu job/stale cao, đặc biệt nếu nhiều ASIC. Không đảm bảo throughput; đo thực tế trước. V3 giới hạn timestamp 16 giây tính từ anchor; dùng 2 byte extranonce cuối và version mask 0x1fffe000 theo Core V4.2.0. Core kiểm tra block cuối cùng. Share difficulty tối đa 64 và không cao hơn network difficulty. Cơ chế phân phối thưởng vẫn solo về reward address chung. Không có payout từng worker.
7. Khi Core trả thành công và kiểm tra block hash đúng ở active chain, ghi local Miner ID + worker name vào SQLite; giữ lịch sử cũ qua migration. Không phải chứng minh danh tính từ xa, không ghi on-chain. Live Network chỉ hiển thị tổng ASIC local; public gateway không công khai worker/IP. Dừng bridge rồi mới đổi chế độ. Chế độ cũ `ASIC / Bitaxe V3 · Legacy single device` vẫn dùng `bridge_exe`, `sha256` và genesis đã xác minh trong mining.json như V0.8.4, nhưng không có thống kê từng thiết bị. Một mode tại một thời điểm.

## Kiểm thử

`python -m unittest discover -s tests -v`, `node tests/test_history.js`, `node tests/test_format.js`. Các bài thử Stratum TCP dùng hai client mô phỏng và block giả lập target dễ, RPC giả lập; không chứng minh mainnet compatibility. `Build-Windows.cmd` cần chạy trên Windows với PyInstaller, chưa có EXE được build trong gói này.

Tham khảo giao thức V3: https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/contrib/dna/btcn2-v3-stratum.py và https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/contrib/dna/btcn2_v4_stratum_core.py . AxeOS API: https://github.com/bitaxeorg/ESP-Miner/blob/master/main/http_server/openapi.yaml .
