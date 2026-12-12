# BTCN2 Web V0.9.3 — Adaptive Hybrid CPU Mining

## Phát hành V0.9.3

Web V0.9.3 đã được build và kiểm thử với Core V4.2.2 trên Windows. Hybrid phân bổ CPU cho RandomX và SHA-256d; không điều khiển ASIC, Bitaxe hay LAN Worker. Các phép thử regtest về đổi phân bổ luồng, tạo block, reorg và Community đạt; chưa kiểm thử thiết bị ASIC/Bitaxe thật. Các mục "Tình trạng" và "Kiểm thử tại môi trường tạo ZIP" bên dưới ghi lại trạng thái của gói source preview ban đầu.

## Tình trạng source preview gốc
Source preview độc lập từ V0.9.2 Persistent Community. Không phải Windows release đã build. Hybrid cần Core V4.2.0 + bản vá Community V0.9.2 hiện có + bản vá mining mới. Không sửa Genesis, ticket format, target, activation, chainwork, wallet, P2P Community. C++ chưa được biên dịch trong môi trường tạo ZIP; cần kiểm thử regtest trước mainnet. Không ghi đè bản hoạt động.

## Giao diện
- CPU Threads: tổng ngân sách worker mining (không phải giới hạn cứng toàn bộ tiến trình Core/Windows). Chọn 1..số luồng khả dụng, tối đa 61 như ParallelSHA hiện tại.
- Algorithm Balance: kéo trái tăng RandomX, kéo phải tăng SHA-256d. Với tổng 2 trở lên, mỗi thuật toán tối thiểu 1 worker; RandomX tối đa 32. Ví dụ 6 tổng, 5 RX, 1 SHA. Với tổng 1: chế độ tuần tự, chưa hỗ trợ tỷ lệ thời gian tùy chỉnh.
- Hybrid được chọn mặc định; bỏ chọn để chạy CPU Solo cũ với SHA workers và 1 RX riêng trong Core. Legacy không có ngân sách tổng tương đương Hybrid.
- Auto Balance: tùy chọn. Đánh giá cửa sổ 60 giây theo thời gian SHA thực sự chờ RPC khi không có candidate và tỷ lệ thời gian scan có spare candidate; không dùng dung lượng nonce lý thuyết. Nếu wait >20%, tăng RX 1; nếu wait <5% và spare >80%, giảm RX 1. Chỉ là heuristic, chưa tối ưu thực tế.
- Trong lúc mining: chỉnh hai thanh và nhấn Apply allocation. Backend phân biệt requested/applied. Không thay đổi job đã cấp, chờ RPC batch và SHA batch hoàn tất; không hứa đổi tức thời. RPC có timeout 180 giây; stop chờ batch đang chạy. Không tự restart mining. Lưu lựa chọn trong localStorage, không lưu RPC cookie hoặc worker password.
- LAN, ASIC, Bitaxe: không đổi.

## Backend
`hybrid_cpu.py`: một producer RPC và SHA scanner; tối đa một candidate đang scan và một candidate dự phòng. Không tích lũy vé không giới hạn. Job bind theo parent hash, kiểm tra lại trước submit; không đổi byte ngoài SHA nonce. SHA quét 32-bit nonce, không tự rolling time/version/extranonce. Khi đổi phân bổ, không reset nonce của candidate đang hoạt động. Nếu RPC trả lỗi khi parent thay đổi, bỏ kết quả cũ; lỗi khác dừng an toàn. Không retry submit mơ hồ. H/s hiển thị lần đo batch cuối, không phải tốc độ duy trì. Ticket export RPC có thể tìm nhiều vé trong một batch nhưng chỉ trả một candidate; số `tickets` là số vé đã export. Auto chỉ chuyển worker, không thay đổi xác suất hoặc quy tắc vé.

`POST /api/mining/rebalance` nhận đúng `{threads,rx,auto}`; yêu cầu local same-origin và session hợp lệ, chỉ áp dụng phiên Hybrid đang chạy, không áp dụng LAN/ASIC. Agent xác nhận `help dnacapacitymine` có `rx_threads` trước Start Hybrid; Core cũ bị từ chối rõ ràng, không fallback ngầm.

## Core integration (Codex / Windows developer)
Dùng source V4.2.0 commit c3ec557532411b7ec6c81af99deeb9032ef4e9d0 hoặc workspace đã tích hợp Community V0.9.2 với cùng mining source. Nếu Core sạch thì apply Community đúng một lần theo README V0.9.2. Không áp dụng Community lần nữa nếu đã vá.

```
py -3 core-integration/apply-hybrid-mining.py C:\path\BTCN2-Core --check
py -3 core-integration/apply-hybrid-mining.py C:\path\BTCN2-Core
```

Script kiểm tra 12 anchor trong 4 file, không apply nếu sai hoặc đã patch. RPC `dnacapacitymine` bổ sung tham số thứ 6 `rx_threads` (mặc định 1, tối đa 32); song song chỉ cho work_only, batch tối đa 32. Mỗi worker có VM riêng dùng cache đã khởi tạo, chỉ đọc; hoàn thành batch để cursor không bỏ sót range chưa thử. Hàm xác thực cũ dùng cùng byte serialization/hash, không thay đổi điều kiện đồng thuận. Cần xác minh build, shutdown, peak memory, RandomX thread-safety, tương đương digest, không tranh chấp wallet/Community, regtest và reorg trên node thật. Chạy bộ test Core hiện tại, kiểm thử RPC với 1/2/4 RX, kiểm tra `next_rx_nonce == start + rx_attempts`, kiểm tra ticket/block bằng verifier cũ; kiểm tra max 32 và lỗi invalid args, test V3 activation và không thay đổi V1 legacy.

Build Qt/daemon/CLI theo pipeline release hiện có; bật local RPC trên đúng datadir. Build Web bằng `Build-Windows.cmd`, copy toàn bộ `dist\BTCN2-Web\` vào thư mục `Web` cạnh Qt (bao gồm `_internal`). Dừng miner trước khi thay package. Không chạy updater/public gateway cho control. Chạy `Start.cmd --bundled` để kiểm thử source. Kiểm tra log, CPU utilization, hash rate và không có job cũ được submit sau reorg trước khi release.

## Kiểm thử tại môi trường tạo ZIP preview gốc
- `test_hybrid_cpu.py`: Python fake Core RPC + worker engine; một bài sử dụng SHA thực, kiểm tra resize/prefetch bằng fake SHA, reorg cùng height, validation và auto recommendation.
- Các test CPU V3, Mining API, Community API, ParallelSHA, Lifecycle, Auto Session, JS hiện có được chạy chọn lọc. Xem TEST-RESULTS-V0.9.3.txt.
- Chưa build Core, chưa chạy regtest/mainnet Hybrid, chưa test Windows PyInstaller hoặc hiệu năng phần cứng. Không coi preview là bản đã kiểm chứng an toàn mainnet.
