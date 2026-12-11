# BTCN2 Web V0.8.1 — Automatic Local Mining Authorization

Bản bảo trì của V0.8.0, không thay đổi mining engine, coordinator LAN, ticket V3, Core, wallet hoặc consensus.

## Sử dụng

1. Dừng phiên khai thác đang hoạt động nếu cần nâng cấp backend. Giữ Qt chạy, RPC bind loopback, port 19431, cookie đúng datadir.
2. Giải nén vào thư mục riêng. Với source, máy cần Python 3. Chạy `Start.cmd` (không cần `Start-Mining.cmd`). Launcher bật sẵn Mining Agent, mở trình duyệt tại Mining và tự xác thực. `Start-Mining.cmd` giữ lại làm alias tương thích.
3. Chọn CPU Solo V3, Distributed CPU LAN hoặc ASIC / Bitaxe V3, nhập địa chỉ nhận thưởng của bạn rồi nhấn Start Mining và xác nhận. Không tự khai thác lúc khởi động Web. Dữ liệu cấu hình LAN/ASIC vẫn cần chuẩn bị theo README-V0.8-VI.md; không áp dụng bước nhập token trong tài liệu cũ.
4. Nếu mở URL trực tiếp từ một tab mới không được cấp phiên, hãy mở lại bằng Start.cmd hoặc nút Qt; không cần nhập token. Phiên hết hạn sau 8 giờ hoặc khi backend khởi động lại. Hết phiên không dừng miner. Có thể mở lại launcher để được cấp phiên mới.
5. Chế độ chỉ đọc: `Start.cmd --read-only` (public web vẫn chỉ đọc). Nếu một miner đang chạy, không chuyển backend/chế độ cho đến khi dừng miner an toàn.

## Qt / build Windows

`Build-Windows.cmd` dùng PyInstaller để build bản onedir. Cần môi trường Windows có Python và PyInstaller; phân phối toàn bộ `dist\BTCN2-Web\` (bao gồm `_internal` nếu có), không chỉ file EXE. Thay Web trong package thử nghiệm mới, không ghi đè dữ liệu ví. Giữ bản cũ để rollback.

Qt chỉ gọi launcher đáng tin cậy, không tự mở URL trước khi launcher cấp phiên. Launcher hỗ trợ lệnh đã dùng trên bản tích hợp Qt V0.6:

```
BTCN2-Web.exe --from-qt --rpc-port 19431 --cookie-file "C:\Users\<user>\AppData\Local\BTCNative2-V4.1\.cookie"
```

Dùng đường dẫn datadir thực tế do Qt cung cấp, không hardcode user. Không cần thêm --enable-mining. Nếu Qt chỉ gọi file EXE đúng vị trí hiện có, thay cả bộ Web có thể không cần build lại Qt; nếu Qt tự mở browser/đường dẫn cố định khác, cần chỉnh launcher integration trên source hiện tại rồi kiểm thử. `--no-browser` dùng cho test/headless, không cấp grant tự động. RPC phải sẵn sàng để mining; không thay đổi config Core âm thầm.

## Bảo mật

- Launcher dùng lifecycle secret riêng của instance hiện tại để yêu cầu grant một lần, TTL 90 giây. Grant đi qua URL fragment, không in vào log và được xóa khỏi thanh địa chỉ khi frontend xử lý. Grant được đổi thành token phiên riêng trong bộ nhớ backend, TTL 8 giờ; tab lưu bằng sessionStorage, không dùng RPC cookie hay master token của Agent. Không đăng token/URL cấp phiên. Không bảo vệ khỏi mã độc đang chạy dưới cùng tài khoản Windows.
- POST điều khiển và đổi grant chỉ nhận same-origin với Host/Origin đúng, JSON giới hạn, không CORS. Public Pages không gọi mining API local. Frontend điều khiển dùng bản bundled đáng tin cậy, không tự tải JavaScript mới để cấp quyền mining. Cơ chế cập nhật signed frontend giữ nguyên cho chế độ chỉ đọc; khóa publisher vẫn cần provision nếu muốn cập nhật.
- Chỉ lưu địa chỉ nhận thưởng và chế độ mining trong localStorage sau khi Start thành công; không lưu mật khẩu worker, stalled-chain override hoặc RPC cookie.
- Backend cũ có lifecycle API được yêu cầu shutdown có xác thực; bảo vệ phiên mining đang chạy. Với bản cũ Windows không có lifecycle API, chỉ nhận diện HTML fingerprint đã biết, process owner, PID/creation time và command line phù hợp. Bổ sung nhận diện --from-qt / --rpc-port / --cookie-file. Bản custom chưa biết hoặc dịch vụ khác vẫn bị từ chối thay thế tự động. Không dừng Qt hoặc tiến trình tùy ý.

## Kiểm thử

`python -m unittest discover -s tests -v` — 35 bài kiểm thử đạt trên Linux tại thời điểm đóng gói, gồm HTTP grant một lần, replay/expiry, cross-origin, read-only, chuyển chế độ backend, LAN TLS, SHA-256d và RPC mô phỏng. Kiểm tra cú pháp Python, JavaScript và ZIP. Chưa kiểm thử trình duyệt thực tế, Windows, build EXE, tích hợp Qt thực tế, GitHub Pages/Gateway hoặc đào Mainnet với phiên bản này. Worker LAN vẫn Python một luồng, RandomX vẫn ở node chính, các chế độ mining chạy luân phiên. Chưa triển khai native C++ đa luồng / RandomX phân tán. Chưa push GitHub.
