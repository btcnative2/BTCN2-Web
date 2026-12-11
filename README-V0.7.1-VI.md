# BTCN2 Web V0.7.1 — Experimental CPU Solo V3

Bản source thử nghiệm phát triển từ V0.7. Không sửa Core, consensus, datadir, wallet hoặc Genesis. Không cần ASIC để thử CPU mode. Không có cam kết tạo được block mainnet.

## Chạy Windows

1. Giải nén gói vào thư mục riêng; tắt backend Web cũ đang chiếm 19480, không tắt node.
2. Khởi động Qt V4.2 tương thích Capacity Ticket V3 với RPC localhost 19431 và cookie đúng datadir. Nếu Qt đang chạy không có RPC, thoát an toàn rồi mở lại bằng `Start-Qt-Mainnet.cmd` chính thức hoặc tham số `-chain=main -dnaprivatetestnet=0 -server=1 -rpcbind=127.0.0.1 -rpcallowip=127.0.0.1 -rpcport=19431`. Không mở RPC ra LAN/Internet. Python 3 cần thiết cho bản source.
3. Chạy `Start-Mining.cmd`; mở http://127.0.0.1:19480/#Mining. Sao chép session token từ console local vào Unlock. Không chia sẻ token.
4. Chọn CPU Solo V3 (experimental), nhập địa chỉ nhận thưởng BTCN2 của chính mình, nhấn Start Mining. CPU không cần mining.json hoặc mật khẩu Stratum. Stop Mining trước khi đóng backend. Việc dừng đợi RPC đang chạy kết thúc; timeout client không đảm bảo hủy công việc bên Core. Không tự động retry một lần submit có kết quả không rõ.
5. ASIC/Bitaxe mode: cấu hình mining.json theo README-V0.7-VI.md, đặt bridge EXE và SHA-256 đáng tin cậy, IP LAN riêng và genesis trong mining.example.json. Chỉ một thiết bị được cấp quyền mỗi bridge; cấu hình password tối thiểu 12 ký tự. Không chạy CPU và bridge đồng thời trong cùng agent. Không chạy miner ngoài agent cùng lúc. Xác minh firmware, worker và share trên thiết bị thật.

## Ngoại lệ stalled chain

Mặc định không bật. Chỉ tick Allow exact audited stalled tip 18923 khi xác nhận đúng chuỗi đang đình trệ. Gate yêu cầu mainnet genesis chính thức, tip 18923/hash `0000000000f6ec2cfd4658a2c6473245168fe1b7ffcfeb06b4a36356a106d4ef`, headers=blocks, audit hoàn tất (background height 18923, remaining 0), ticket version next=3, có peers, không có warnings, tuổi tip >24h. Kiểm tra này là chính sách bảo thủ của Web, không chứng minh nguyên nhân IBD từ trạng thái RPC. Không ép IBD false. Bridge nhận cờ chính thức `--allow-stalled-chain` chỉ khi gate vượt qua. CPU kiểm tra readiness trước mỗi ticket, định kỳ trong vòng SHA, và trước submit. Nếu Core từ chối hoặc dữ liệu RPC không phù hợp, dừng worker. Không bỏ qua consensus.

## Cơ chế CPU

`dnacapacitymine(address,32,1,start_rx_nonce,true)` xuất candidate ticket V3; Core thực hiện RandomX. Python worker dùng hashlib SHA-256d, một luồng, chỉ thay 4 byte nonce header offset 76, giữ nguyên nTime, version, merkle root, coinbase và transactions. Chỉ khai thác một phần nhỏ không gian V3 (2^32 mỗi candidate, không rolling version/extranonce/time). Kiểm tra parent/target, bỏ candidate khi tip đổi, gửi `submitblock` khi hash đạt target; chỉ đếm block nếu `getblockhash(height)` trùng hash vừa submit. Thống kê session đo thực tế từng batch; không phải hashrate tối ưu hoặc đảm bảo block tồn tại sau reorg. Không giả lập dữ liệu trong phần mining chạy thật. Native CPU mining đa luồng, quản lý nhiều ASIC và ASIC telemetry vẫn chưa triển khai. CPU worker thực nghiệm có thể rất chậm so với ASIC; độ khó hiện hữu không thay đổi.

## An toàn và giới hạn

Mining controls chỉ loopback, POST same-origin + session token; phiên mining luôn dùng frontend bundled, không tải tự động frontend khi điều khiển miner. Public Gateway chỉ đọc; không expose private keys, không gửi giao dịch ví. Backend API mới không thể cập nhật độc lập chỉ bằng frontend: cài V0.7.1 thủ công, không ghi đè phiên bản đang chạy. Không bao gồm EXE Windows mới hoặc bridge binary. Chưa push GitHub.

## Kiểm thử

`python -m unittest discover -s tests -v` : 18 PASS (bao gồm Bitcoin genesis SHA vector, mock RPC candidate->submit->active block, stop, gate sai tip/audit/age, HTTP controls, updater, gateway). Kiểm tra cú pháp Python và JavaScript PASS. Chromium render thực tế NOT TESTED: localhost bị chính sách môi trường chặn. Windows, Core mainnet/regtest thực tế, ASIC/Bitaxe share, throughput và block V3 thật NOT TESTED. Không phải bản phát hành production. Kiểm tra trên node test phù hợp trước khi sử dụng mainnet.

## Nguồn Core đã đối chiếu
- https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/src/rpc/mining.cpp#L2346-L2510
- https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/src/primitives/block.h
- https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/src/kernel/chainparams.cpp#L140-L141
- https://github.com/btcnative2/BTCN2-Core/blob/v4.2.0/doc/v4.2/RELEASE_NOTES.md
