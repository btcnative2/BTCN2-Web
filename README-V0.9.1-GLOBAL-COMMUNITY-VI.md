# BTCN2 Web V0.9.1 — Global Community / bản thử nghiệm tích hợp Core

**Chưa phải bản release chính thức.** Web source dựa trên V0.9.0 Community Preview, vốn được tạo từ V0.8.9. Core integration được viết theo source GitHub `btcnative2/BTCN2-Core` commit `c3ec557532411b7ec6c81af99deeb9032ef4e9d0` (V4.2.0). Không có binary Core mới trong ZIP. Không thay đổi consensus hoặc chain params.

## Kiến trúc

- Tab `#Community` dùng RPC localhost `getcommunityinfo`, `setcommunityenabled`, `sendcommunitymessage` của Core. Join/Leave thay cho nhập IP; không có listener 19481, không mở thêm firewall, không gửi qua blockchain.
- Core thương lượng `n2cmhello` (version 1, 0 = rời) trên kết nối P2P đã bắt tay. Chỉ relay qua peer thích hợp đã tham gia. Không dùng các kết nối block-only, addr-fetch hoặc feeler. Peer cũ không chuyển tiếp Community.
- `n2cmmsg` mang timestamp, nonce, public key riêng, nội dung, chữ ký secp256k1. Chữ ký cam kết genesis hash và domain Community riêng. Không sử dụng khóa ví. ID là digest thông điệp đã ký; dedup không phụ thuộc encoding chữ ký. Core giữ signing key và cache trong RAM; rời Community hoặc restart Core xóa cache và đổi ID. Không đồng bộ dữ liệu SQLite của V0.9.0.
- Core kiểm tra UTF-8, thời gian, chữ ký low-S, kích thước; cache tối đa 1.000 tin / 4.000 ID, TTL tối đa 24 giờ, 3 tin gửi/phút, giới hạn nhận theo peer/danh tính/toàn node. Cache có thể đầy trước TTL, khi đó tin mới bị từ chối. Danh tính không chống Sybil. Chuyển tiếp và đồng bộ cache best-effort; không ACK từng node, không bảo đảm mọi node đều thấy. Tin nhắn công khai, không phải private chat. Không quảng bá bất kỳ địa chỉ IP nào trong message.
- Đóng trình duyệt/Web không dừng relay nếu Core vẫn chạy. Rời Community để dừng relay và xóa cache cục bộ; các bản sao đã phát tán không bị xóa từ xa. Khi Core tắt, relay dừng.

## Tích hợp Core trên máy phát triển Windows

1. Tạo bản sao/worktree riêng của Core, ưu tiên đúng commit nêu trên và bảo toàn thay đổi Qt local. Không sử dụng node mainnet đang hoạt động để thử nghiệm.
2. Giải nén ZIP vào thư mục riêng. Trong thư mục `BTCN2-Web`, kiểm tra rồi áp dụng:

```powershell
py -3 .\core-integration\apply-community.py "C:\PATH\TO\CORE-SOURCE" --check
py -3 .\core-integration\apply-community.py "C:\PATH\TO\CORE-SOURCE"
```

Thay `C:\PATH\TO\CORE-SOURCE` bằng đường dẫn source thực tế. Script kiểm tra tất cả anchor trước khi ghi, từ chối ghi đè file mới nếu đã tồn tại; lưu bản gốc các file thay đổi vào `community-v091-backup`. Kiểm tra `git diff`, bao gồm file mới, trước build. Script không build hay tự chạy Core. Khôi phục file gốc từ backup nếu cần và xóa hai file mới `src/btcn2_community_relay.h`, `test/functional/p2p_btcn2_community.py` để rollback. Nếu anchor không khớp, không áp dụng mù quáng; Codex cần đối chiếu local source và cập nhật script.

3. Dùng toolchain và lệnh build Core đã thành công trong workspace cũ. Phải compile cả Qt/node và CLI có RPC mới. Không bump protocol hoặc consensus. Phần integration này **chưa được compile trong môi trường ChatGPT**; xử lý lỗi compile dựa trên source thực tế, không đánh dấu PASS giả.
4. Kiểm thử regtest cô lập bằng bài `test/functional/p2p_btcn2_community.py` (chạy trực tiếp bằng Python với cấu hình test framework của build Core, hoặc đăng ký trong test runner). Không mở port Internet để thử. Kiểm tra thêm malformed frames, chữ ký sai, chống spam, peer Core cũ, network partition, NAT/Tor thực tế, restart, rejoin, block/tx latency và khả năng tương thích transport v1/v2. Đây là các bài chưa chạy trên Core thật.
5. Với Core đã build và kiểm thử, chạy Web:

```powershell
.\Start.cmd --bundled
```

Mở `http://127.0.0.1:19480/#Community` từ launcher đã cấp quyền. Nhấn Join ở các node tương thích. Khi số Community peers > 0, gửi tin. Nếu thấy `Core update required`, Core đang chạy không có RPC mới. Không cần cấu hình port 19481. RPC vẫn phải bind loopback với cookie của đúng node.

6. Đóng gói Web bằng `Build-Windows.cmd` sau khi xác nhận test. Tái sử dụng nút Web Qt đã có trong workspace/patch `qt-integration/add-web-button.patch` và thư mục `Web/` như bản V0.8.9. Không tự áp dụng patch Qt nếu local đã có nút. Không công khai bản preview như stable.

## Kiểm thử ở thời điểm bàn giao

- Kiểm tra 9 anchor nguồn Core trên GitHub: mỗi anchor xuất hiện đúng một lần trong commit mục tiêu.
- Python Web Community: 4/4 PASS (HTTP local thật, Core RPC giả lập; auth, same-origin, join/send/status/leave, Core cũ, dữ liệu sai).
- Python auto-session: 6/6 PASS; lifecycle: 7/7 PASS.
- JavaScript hiện có: 60/60 PASS (format, history, session, Stratum setup, ticket UI; nhiều bài mock DOM/API).
- Core C++ compile, bài regtest 4 node và kết nối toàn mạng: **CHƯA CHẠY**. Không có cam kết release-ready.
- Không có thay đổi các module mining, LAN worker, Stratum, RandomX, SHA-256d so với V0.8.9. Kiểm tra hash file trong quá trình đóng gói.

## Cảnh báo vận hành

Chỉ các node Core có relay mới, đang Join và nằm trong thành phần mạng liên thông mới nhận/relay tin. Node cũ không relay. Một người có thể có nhiều danh tính, tin đã ký không chứng minh độ tin cậy nội dung. Không gửi key, mật khẩu hoặc dữ liệu nhạy cảm. Không triển khai đại trà trước khi build và kiểm thử Core thực tế.
