# BTCN2 Web V0.8.4 — Mining History & Live Network

Nâng cấp toàn bộ source V0.8.3. Không đổi Core, consensus, genesis hoặc wallet.

## Cài đặt
1. Dừng miner và đóng backend Web cũ an toàn; giữ Qt đang chạy.
2. Giải nén thư mục mới và chạy `Start.cmd`. Python 3 vẫn cần cho source. Nếu dùng Qt EXE, build lại bằng `Build-Windows.cmd` và thay toàn bộ Web bundle khi miner đã dừng.
3. Chọn **Mining History** (/#MiningHistory) hoặc **Live Network** (/#MiningNetwork). Các tab Home, Explorer, Mining, Community, Resources vẫn giữ nguyên.

## Mining History
- Khi mở tab, bộ lập chỉ mục đọc Core RPC theo nhóm tối đa 16 block mỗi lượt. Bắt đầu từ tip, ưu tiên block mới rồi đi ngược đến Genesis; không chặn giao diện. Tạm dừng sau 90 giây không có yêu cầu; mở lại tab để tiếp tục. Tốc độ và mức bao phủ phụ thuộc RPC, node và dữ liệu pruned. Giữ tab mở để lập chỉ mục toàn bộ lịch sử. Dữ liệu có thể chưa đủ hoặc cũ; giao diện hiện mức bao phủ và thời điểm kiểm tra. Không thay đổi blockchain.
- SQLite tại `%LOCALAPPDATA%\BTCN2-Web\history-local-<hash đường dẫn cookie>.sqlite3` (cùng datadir giữ cùng hồ sơ). File SQLite và WAL/SHM là dữ liệu local, không copy lên GitHub. Sao lưu khi backend đã dừng. Public Gateway dùng DB riêng `history-public-*`.
- Lọc 24h / 7d / 30d / All time; bảng xếp hạng 50 địa chỉ nhận thưởng theo số block, tổng coinbase; lịch sử phân trang 50 block. Địa chỉ có nhiều output nhận thưởng hoặc script không xác định được phân loại riêng, không gán hết cho một người. Profile theo địa chỉ là chỉ thống kê block có một địa chỉ nhận thưởng xác định; coinbase amount không phải số dư ví hay phần thưởng có thể tiêu ngay. Thời gian lọc theo timestamp block.
- Miner ID local tạo ngẫu nhiên, lưu lâu dài trong SQLite. Ghi nhận CPU Solo và Distributed CPU LAN khi Core trả submit thành công và block được xác nhận thuộc active chain lúc submit. Bản ghi không phải bằng chứng chữ ký và không chỉ ra chính xác máy worker vật lý. Không tự gán block cũ hoặc block native ASIC bridge cho ID local. Nếu reorg, index loại block khỏi thống kê active-chain nhưng giữ sự kiện submit local; Live Explorer chi tiết vẫn có thể cho thấy bản ghi cũ nếu người dùng xem block orphan.
- Miner Profile hỗ trợ địa chỉ nhận thưởng và Miner ID local; Live Explorer chú thích ID local khi có bản ghi. Remote ID chưa được xác minh, hiển thị Unknown.

## Live Network
- Hiển thị các peer trực tiếp từ `getpeerinfo`, trạng thái Mining Agent do Web quản lý, hashrate đo được/báo cáo và số LAN worker online. Peer ID chỉ là mã phiên của Core. Không công khai IP, cookie, worker key hay private key. Không suy luận peer đang đào từ kết nối. Public Gateway chỉ trả tổng kết nối và dữ liệu coinbase, không gửi ID miner local hay chi tiết peer.

## Chưa triển khai
- Đồng bộ P2P metadata, chữ ký và xác minh share/ticket cho node từ xa, Miner ID on-chain, hook xác nhận block native ASIC, attribution chính xác worker LAN. Không có số liệu global miner thật. Không có cơ chế công bố trạng thái từ xa. Chưa kiểm thử Windows/Qt/Mainnet/Chromium thực tế hoặc build EXE. Native RandomX phân tán vẫn chưa hỗ trợ.

## Kiểm thử
`python -m unittest discover -s tests`, `node tests/test_history.js`, `node tests/test_format.js`. Các bài kiểm thử index sử dụng Core RPC mô phỏng. Public pages được tạo từ `tools/prepare_pages.py`. Cần nâng cấp backend, không chỉ frontend.
