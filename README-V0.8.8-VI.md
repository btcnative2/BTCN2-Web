# BTCN2 Web V0.8.8 — Mining Session Recovery

Bản bảo trì từ V0.8.7. Không sửa Core, consensus, wallet, thuật toán mining hoặc cấu hình Stratum.

## Cách nâng cấp an toàn
1. Giải nén vào thư mục mới, chạy Start.cmd (giữ Qt hoạt động).
2. Nếu backend cũ đang đào và cùng RPC identity đã xác minh, launcher mở trình duyệt với grant mới cho backend cũ. Không dừng miner, không mở server thứ hai. Đây chưa phải phiên bản 0.8.8 đang phục vụ.
3. Nếu muốn nâng cấp ngay, Stop Mining trong giao diện đã được cấp quyền, đợi miner thực sự dừng, chạy Start.cmd trong thư mục V0.8.8 lần nữa. Launcher kiểm tra và thay backend đã dừng bằng quy trình cũ.
4. Kiểm tra http://127.0.0.1:19480/api/version (backend_version 0.8.8). Không đóng console của miner đang chạy nếu muốn tiếp tục đào.
5. Khởi động mining theo yêu cầu. Đóng trình duyệt rồi mở lại cùng origin http://127.0.0.1:19480/#Mining bằng cùng profile trình duyệt. Khi phiên vẫn hợp lệ, frontend khôi phục quyền điều khiển và trạng thái miner.

## Bảo mật
- Lần đầu vẫn cần grant một lần từ Qt/launcher. Token phiên lưu ở localStorage theo origin và dự phòng sessionStorage; backend kiểm tra thời hạn 8 giờ như trước. Không lưu RPC cookie, mật khẩu Stratum hoặc grant vào localStorage.
- Sau khi hết hạn, xóa dữ liệu trình duyệt, đổi profile/origin hoặc restart backend, mở lại từ launcher để cấp grant mới. Không tự cấp quyền cho truy cập chưa xác thực.
- Backend cũ có RPC identity khác hoặc không xác minh được sẽ không được tự tiếp quản khi đang đào. Sử dụng launcher đúng RPC port/cookie của backend đó.
- Không sử dụng chung profile trình duyệt trên máy không tin cậy. Người có quyền truy cập profile có thể đọc dữ liệu localStorage. Không mở Web RPC ra mạng LAN/Internet.
- Khi chưa xác thực, hiển thị miner đang chạy nhưng yêu cầu xác thực thay vì giả định Legacy bridge. Khi lỗi kết nối, giữ token và thử lại.

## Giới hạn
- Chưa kiểm thử trực tiếp Windows, Qt, ASIC thật hoặc trình duyệt thật. Không có EXE build sẵn. Cần build lại EXE từ source nếu sử dụng Qt integration.
- Khi nâng cấp backend, vẫn phải dừng miner có chủ đích. Đóng/mở trình duyệt không cần dừng miner.
