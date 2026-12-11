# BTCN2 Web V0.8.3 — Continuous Live Blockchain

Bản nâng cấp từ V0.8.2. Dừng mining/Web cũ an toàn, giữ Qt đang chạy, giải nén vào thư mục mới và chạy Start.cmd. Không thay đổi Core hoặc wallet.

## Explorer
- Mở Explorer → Live Blockchain. Mới nhất bên trái, kéo sang phải để xem block cũ. Tự tải từng nhóm 8 block khi cuộn gần cuối, hoặc nhấn Load older blocks. Nút Latest trở về đầu chuỗi.
- Block mới nối vào đầu chuỗi khi polling 10 giây. Lịch sử đã tải được giữ nếu có hash tổ tiên chung trong nhóm block mới; nếu không có giao điểm, đặt lại về snapshot mới rồi tải tiếp. Không nối sai nhánh. Nếu lịch sử tải lỗi, nhấn Load older blocks để thử lại.
- Reward recipient lấy từ output coinbase có giá trị dương; các output Capacity Ticket/witness giá trị 0 không được tính. Địa chỉ rút gọn ở cube, tooltip và Block Detail có địa chỉ đầy đủ. Nhiều địa chỉ được ghi riêng, script không có địa chỉ ghi rõ. Đây không phải bằng chứng node nào đã đào. Mining node vẫn Unknown; không suy đoán từ IP, địa chỉ ví hoặc 8 byte coinbase. Chưa phát triển Miner ID hay giao thức nhận diện mới.
- API GET /api/block-history?q=<hash block cuối đang xem> trả tối đa 8 block cha liên tiếp, xác minh cursor thuộc active chain trước và sau truy vấn. Dữ liệu tóm tắt được cache tối đa 512 hash; mỗi lần tải chỉ giữ dữ liệu thực có trong Core. Node pruned hoặc RPC lỗi có thể không cung cấp đầy đủ lịch sử. Lịch sử không nạp toàn bộ blockchain một lần.
- Gateway công khai cần nâng cấp cùng backend để có endpoint lịch sử. Public mode vẫn chỉ đọc; gateway cũ có thể chưa cung cấp payout hoặc trang lịch sử.

Các tính năng CPU Threads, đơn vị rút gọn và xác thực tự động giữ từ V0.8.2. Xem README-V0.8.2-VI.md cho Mining.
