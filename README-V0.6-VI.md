# BTCN2 Web V0.6 — Classic Modern, mobile access

V0.6 phát triển từ V0.5, giữ Home, Explorer 3D, Mining, Community local notebook, Resources. Logo dùng ảnh người dùng cung cấp; thêm favicon và PWA icons. Không sửa Core/wallet. Không dùng dữ liệu giả.

## Desktop
- Tắt backend cũ trên port 19480, giữ Qt chạy RPC loopback 19431, giải nén và chạy Start.cmd. `--offline` hoặc `--bundled` cho launcher.py vẫn được hỗ trợ. Qt patch và script PyInstaller giữ nguyên từ V0.5; chưa build Windows.
- V0.6 thêm 6 tài nguyên frontend nên launcher V0.5 (whitelist 4 file) không thể tự cập nhật gói mới; cần cài V0.6 một lần. Backend API vẫn v1. Từ V0.6, gói ký phải chứa chính xác whitelist mới. Khóa công khai hiện chưa được provision, updater mặc định tắt. Giữ private key bên ngoài repo. Xem README-V0.5-VI.md cho quy trình ký, thay số version bằng version phát hành thực tế. Không tải source main để thực thi.

## GitHub Pages (mobile)
1. Tạo repo public `btcnative2/BTCN2-Web` nếu chưa có. Upload source, không upload private key hoặc dữ liệu ví. Website chỉ dùng frontend tĩnh.
2. Nếu chưa có Gateway, giữ `public/gateways.json` như mặc định: Home/tài liệu vẫn xem được; dữ liệu live báo chưa cấu hình. Không dùng số demo.
3. Khi có Gateway, điền `genesis` là hash mainnet được đối chiếu từ node đáng tin cậy (RPC `getblockhash 0`), `gateways` là danh sách HTTPS origins, ví dụ `https://gateway.example.org` (chỉ là ví dụ, không phải endpoint thật). Không đưa IP riêng, token hay cookie vào JSON.
4. Chạy `python tools/prepare_pages.py` sau mọi thay đổi frontend/config, commit `docs/`. GitHub Settings > Pages > Deploy from a branch > main /docs. URL dự kiến https://btcnative2.github.io/BTCN2-Web/ . Mở Chrome Android hoặc Safari iOS và thêm vào màn hình chính nếu trình duyệt hỗ trợ. PWA cache chỉ shell, không cache API. Offline sau lần tải thành công chỉ đọc nội dung tĩnh.
5. Client chọn gateway cùng API v1, chain main và genesis đã pin; fallback ở status/live khi thất bại, không coi gateway là bằng chứng đồng thuận. Mỗi nguồn có mempool/template riêng. Không tự xác minh PoW hay so sánh quorum. Nếu gateway thay đổi, reload Explorer để lấy snapshot nhất quán. Transaction lookup cũ có thể cần txindex/block hash. Address indexer chưa có.

## Gateway cộng đồng — chưa public production
Chạy trên một node riêng, tắt wallet nếu có thể. Không mở RPC 19431 hoặc local Web 19480 ra Internet. Gateway chạy port loopback riêng 19481. Ví dụ:
```
python gateway.py --origin https://btcnative2.github.io --genesis YOUR_VERIFIED_MAINNET_GENESIS_HASH
```
Dùng reverse proxy hoặc tunnel HTTPS hướng về `127.0.0.1:19481` với rate limit, giới hạn concurrent connections, timeout, max request size, monitoring; chỉ public `/api/` GET. CORS chỉ cho phép origin đã cấu hình (không gồm đường dẫn `/BTCN2-Web/`). Không chuyển tiếp RPC tổng quát, không publish cookie hoặc wallet RPC. Gateway chỉ cho phép status/live/block/tx/mempool/version. `--template` opt-in cho block template (có thể không khả dụng khi IBD hoặc node không hỗ trợ). Gateway chỉ có bảo vệ cơ bản; cần load test, review và TLS thực tế trước khi mở public. Không chạy gateway từ máy chứa private keys nếu có lựa chọn node riêng.

## Trạng thái triển khai
Source local và bộ chuẩn bị GitHub Pages. Chưa tạo repo, chưa bật Pages, chưa có domain/Gateway HTTPS thật, chưa build Qt/Windows EXE. Cần cấu hình khóa ký thật. Không cam kết Mobile Live trước khi có gateway thật.
