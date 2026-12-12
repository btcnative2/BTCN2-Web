# BTCN2 Web V0.9.5 — Real-time Mining Statistics Preview + Core Qt upgrade

Kế thừa V0.9.4. Home, Mining Studio và Live Network ưu tiên tổng SHA-256d và RandomX từ các heartbeat đã được Core kiểm tra chữ ký. `getnetworkhashps` vẫn hiển thị riêng dưới tên Historical network hashrate. Không đổi consensus hoặc wallet.

## Cách tính
- Cùng public key chỉ chọn report mới nhất. Chỉ tính report running, age <90 s, parent hash đúng active tip và height=local height+1. Report idle, stale, khác parent/height bị loại. Report mất sau 180 s. Nếu tip thay đổi khi lấy snapshot thì tổng không khả dụng, chờ refresh.
- Không cộng riêng local agent hoặc từng LAN worker/ASIC; chỉ tính report coordinator đã công bố. Unknown khác 0: tổng null nếu chưa có rate đủ điều kiện. Hiển thị số report có rate/tổng số miner cùng tip. Hashrate không được kiểm chứng bằng chữ ký; SHA ASIC share estimate và LAN rates vẫn là số báo cáo, không phải global census. V0.9.4 wire format vẫn dùng H/s nguyên, không đổi định dạng chữ ký; RX dưới 1 H/s có thể làm tròn.
- Home/Mining refresh 5 s (không gọi chồng), Live Network 10 s; nguồn heartbeat 30 s, không phải đo trực tiếp từng giây. Cùng thuật toán tổng hợp trên API status và mining-network, có thể khác tạm thời do thời điểm lấy snapshot hoặc node/gateway khác nhau.

## Tích hợp Core Qt
1. Dừng miner, sao lưu ví và source, tạo worktree riêng từ Core mới nhất đang dùng. Không xóa datadir.
2. Nếu Core chưa có `getminingnetwork`, áp dụng bản vá V0.9.4 theo README-V0.9.4-LIVE-MINING-NETWORK-VI.md (cần Persistent Community). Không áp dụng lại nếu đã có. Hybrid patch giữ nguyên.
3. Từ thư mục Web, chạy:
   ```powershell
   py -3 .\core-integration\apply-live-statistics.py "C:\path\to\BTCN2-Core" --check
   py -3 .\core-integration\apply-live-statistics.py "C:\path\to\BTCN2-Core"
   ```
   Script chỉ sửa src/rpc/net.cpp, thêm functional test, backup `live-statistics-v095-backup`. Nếu anchor mismatch dừng và review. RPC `getminingnetworksummary` cho Qt RPC Console/CLI, không sửa layout Qt Wallet. Web tổng hợp trực tiếp từ snapshot getminingnetwork để giữ tương thích và đồng nhất danh sách/tổng trên cùng response.
4. Build Qt/CLI/daemon theo quy trình dự án, build Web qua Build-Windows.cmd, tích hợp vào Web/ bên cạnh Qt với _internal. Không ghi đè bản đang chạy. Xác nhận /api/version 0.9.5. Kiểm tra `help getminingnetworksummary`, `getminingnetworksummary`, `getminingnetwork`.
5. Regtest chạy test/functional/p2p_btcn2_mining_network.py và p2p_btcn2_mining_summary.py; kiểm thử A-B-C multi-hop, heartbeat, khác tip, idle, stale, expiry, reorg, thiếu rate và đối chiếu Web. Kiểm thử hai Qt qua Tor trước khi phát hành. Observer không cần bật Publish; miner phải opt-in. Nếu Core V0.9.4 chưa có summary RPC, Web vẫn tính được từ getminingnetwork.

Không cần hard fork. Không thay đổi Capacity Ticket V3, Genesis, difficulty, blockchain, SQLite, giao dịch, giao diện ví. Chưa build C++ hoặc Windows exe trong gói source này. Kiểm thử thực tế là điều kiện phát hành.
