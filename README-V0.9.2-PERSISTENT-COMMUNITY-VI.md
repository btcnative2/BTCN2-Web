# BTCN2 Web V0.9.2 — Persistent Community Preview

## Trạng thái phát hành ngày 12/12/2026

Core V4.2.1 đã build Qt, CLI và daemon trên Windows. Bài regtest bốn node, kiểm tra lưu SQLite qua restart, Leave, Auto Join, đồng bộ lại tin còn hiệu lực, mở/đóng wallet và tương thích peer V4.2.0 đã đạt. Web V0.9.2 được nhúng trong Qt; khi nhấn nút Web, Qt giải nén vào data directory của mạng đang chạy. GitHub updater chỉ chọn bản Web đầy đủ có phiên bản cao hơn bản đã cài và bản nhúng, nên không hạ phiên bản Web thử nghiệm cục bộ. Community vẫn là tính năng thử nghiệm, truyền tin công khai theo best effort.

Các mục bên dưới ghi lại hướng dẫn và trạng thái kiểm thử của gói mã nguồn ban đầu trước khi tích hợp Core.

Bản thử nghiệm mã nguồn riêng, nâng cấp V0.9.1. Yêu cầu build lại BTCN2 Core. Không có binary Core mới trong ZIP. Không thay đổi quy tắc đồng thuận, Genesis, blockchain hay thuật toán mining. Không triển khai mainnet trước khi hoàn thành kiểm thử Core thực tế.

## 1. Dữ liệu tại node

Core tạo `community/messages.sqlite` dưới **data directory của mạng đang chạy**, lấy từ `args.GetDataDirNet()`. Mainnet, testnet và regtest tách dữ liệu theo thư mục và kiểm tra Genesis hash khi mở database. Không phụ thuộc thư mục AppData mặc định của Web. SQLite lưu message wire, ID duy nhất, timestamp, sequence cục bộ và khóa định danh Community riêng (meta). Không lưu trong wallet và không dùng khóa ví. Khóa Community lưu plaintext trong DB: chỉ chia sẻ bản sao nếu chấp nhận chia sẻ quyền ký danh tính Community; cần bảo vệ ACL thư mục dữ liệu Windows. Trên hệ POSIX giới hạn quyền thư mục và file cho chủ sở hữu. Không phải private chat; các tin đã relay không thể xóa từ xa.

* History giữ tối đa 30 ngày, 100.000 bản ghi; mục tiêu giới hạn file DB chính khoảng 200 MB (48.828 trang 4096 byte), không bao gồm journal tạm và dung lượng ngoài DB. Xóa bản ghi không đảm bảo file thu nhỏ hoặc xóa vật lý an toàn.
* Relay vẫn chỉ nhận/phát tin còn hiệu lực tối đa 24 giờ; cache RAM tối đa 1.000 tin, 4.000 ID gần đây, queue 256 tin. Dedupe lâu dài bằng UNIQUE(id) trong SQLite; tin được commit trước khi hiển thị hoặc relay. Luồng ghi riêng; RPC Send chờ tối đa 5 giây, nếu timeout phải kiểm tra lại lịch sử trước khi gửi lại (timeout không hủy queue).
* Join/Leave: opt-in mặc định, Leave dừng nhận/relay mới nhưng giữ lịch sử, danh tính và hoàn tất queue đã nhận. Đóng Web không dừng Core. Restart khôi phục các tin chưa hết TTL để relay; mặc định Offline. Nếu người dùng muốn tự động Join, thêm `communityautojoin=1` vào config của Core (hoặc tham số `-communityautojoin=1`); bỏ hoặc đặt 0 để không tự join. Chưa có nút Auto Join trong Web. Không có nút xóa lịch sử thủ công trong preview này; không xóa database khi Core đang chạy. Xóa DB khi đã tắt Core sẽ xóa cả danh tính, và tin còn TTL có thể được nhận lại.
* Giữ nguyên giao thức n2cmhello / n2cmmsg V1, đồng bộ best-effort bằng cách replay cache còn hạn khi peer join/rejoin; không thêm n2cminv/n2cmget trong preview này để giữ wire compatibility. Không cam kết đầy đủ 24h nếu cache quá 1000 tin, peer không giữ bản sao, mất kết nối, rate limit hoặc partition. Không ACK giao tin đầu cuối.
* SQLite runtime được chia sẻ giữa wallet và Community: chỉ chỉnh vòng đời thư viện trong src/wallet/sqlite.cpp, không chỉnh bảng/khóa/giao dịch của ví. Wallet mở/đóng đồng thời và các kiểu build wallet-disabled cần kiểm thử Core thực tế; SQLite trở thành dependency của node kể cả khi không build wallet. Nếu storage lỗi thì Community dừng, không tự xóa DB hoặc thay đổi chain state.

## 2. Tích hợp Core

Dùng worktree mới dựa trên commit `c3ec557532411b7ec6c81af99deeb9032ef4e9d0` (V4.2.0). Nếu workspace đã áp dụng V0.9.1, **không chạy script đè lên**; dùng worktree sạch và tái tích hợp các thay đổi Qt local cần thiết. Không xóa/revert workspace đang dùng, không chép data directory mainnet vào môi trường test.

```powershell
py -3 .\core-integration\apply-community.py "C:\PATH\TO\CORE-SOURCE" --check
py -3 .\core-integration\apply-community.py "C:\PATH\TO\CORE-SOURCE"
```

Review git diff; script tạo `community-v092-backup` chứa file Core đã sửa trước đó và thêm bốn file mới. Build Core Qt + CLI/daemon theo toolchain hiện tại, đảm bảo SQLite được link. Không thay đổi source consensus. Sau khi build, chạy `test/functional/p2p_btcn2_community.py` trên regtest 4 node. Kiểm tra mở/đóng và load/unload wallet cùng lúc, wallet-disabled build, DB lỗi/đầy, restart, kill/recovery, tính tương thích Core cũ / V0.9.1, network latency và đồng bộ block. Chỉ phát hành sau khi kiểm thử đạt.

## 3. Web

Giữ nút Web hiện có trong Qt và đóng gói Web V0.9.2 theo quy trình build trước đây. `Start.cmd --bundled` dùng frontend trong gói. Dùng RPC localhost 19431, đúng đường dẫn cookie `.cookie` của data directory thật; không mở RPC ra LAN/Internet. Có thể đặt `BTCN2_COOKIE` trước khi chạy launcher nếu thư mục cookie khác. Qt phải chạy `-server=1` (và bind/allow RPC loopback); không thay datadir đang dùng. `getcommunityinfo` phải trả `persistent:true`, `storage_ready:true`.

Tab Community có Join/Leave, gửi tin, trạng thái storage, ID bền vững, xem lịch sử khi Offline, Older messages / Latest (100 tin mỗi trang). RPC `getcommunityhistory [before]` trả messages và next_before; 0 nghĩa là hết trang. API Web yêu cầu session token. Core V0.9.1 không có persistent flag nên UI yêu cầu cập nhật Core, không giả vờ đã lưu.

## 4. Kiểm thử đã thực hiện

- C++ standalone `test_community_store.cpp` build với g++ C++20, -Wall -Wextra -Wpedantic -Werror, SQLite thực, PASS: restart, identity, dedup, lịch sử phân trang, TTL, network isolation, shared SQLite lifetime (hai kết nối giả lập). Không phải build hoặc test toàn bộ Core.
- 5 test Web Community API (HTTP local + Core RPC giả lập), PASS.
- 6 test auto-session và 7 test lifecycle, PASS.
- 60 kiểm tra JavaScript cũ, PASS; `node --check public/community.js`, PASS.
- 10 module mining/lifecycle byte-identical với V0.8.9, PASS.
- 18 anchor sửa source đã đối chiếu đúng một lần trên commit Core mục tiêu.
- Chưa compile Core, chưa chạy bài regtest 4 node, chưa test wallet thật, Windows binary, disk full/crash, giới hạn 100k/200MB dưới tải, mainnet/Tor hay giao diện trình duyệt thật.

Kiểm thử storage độc lập trên Linux khi có SQLite development headers:

```bash
g++ -std=c++20 -Werror -Wall -Wextra -Wpedantic -pthread core-integration/test_community_store.cpp -lsqlite3 -o /tmp/btcn2-store-test
/tmp/btcn2-store-test
```
