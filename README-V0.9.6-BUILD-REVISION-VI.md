# BTCN2 Web V0.9.6 Build 001 — Build Revision Preview

Kế thừa nguyên gói V0.9.6 Mandatory Mining Publication. Chỉ thay đổi cơ chế phát hành và chọn runtime, không sửa consensus, Genesis, ticket V3, wallet hay mining logic. Source preview; chưa build Windows, chưa chạy Qt C++ hoặc GitHub live. Không publish preview dưới stable trước khi kiểm thử.

## 1. Một Release cho một version

- Release `v0.9.6` trên **btcnative2/BTCN2-Web**. Các lần sửa nhỏ tăng `build` trong `version.json` (1, 2, 3...), không đổi `version`.
- Asset ZIP riêng cho mỗi build: `BTCN2-Web-v0.9.6-b1-Windows-x64.zip`, `...-b2-...`, v.v. Không tái sử dụng tên/build đã phát hành. `runtime-manifest.json` là envelope chữ ký RSA và metadata (version, build, API, policy, SHA-256, size, asset name). Upload ZIP trước, thay manifest sau khi xác minh asset. Giữ một số ZIP trước để phục hồi thủ công; không sửa ZIP đã phát hành. Release phải mutable để thay manifest; nếu GitHub immutable release, dùng một kênh manifest đã ký riêng trong tương lai hoặc release mới, không tắt bảo vệ một cách tùy tiện. Không cần thay tag commit cũ; ghi source commit cụ thể của từng build vào changelog. Source zip tự sinh của tag không tự thay đổi.
- Qt mới so sánh tuple (major,minor,patch,build). Runtime nằm trong `<datadir>/Web/0.9.6-b1`, `0.9.6-b2`... `current.json` trỏ tới build chọn. Không tự xóa các bản cũ. Nếu cập nhật lỗi trước khi ghi marker, dùng bản đang chọn. Chưa có tự động rollback khi runtime mới đã cài nhưng không khởi động; xử lý thủ công sau khi dừng mining, xác minh và chỉnh marker. Không sửa marker trong khi đang chạy. Bản cũ đang mining được giữ lại cho đến Stop Mining và mở lại Web. Không có cưỡng chế toàn mạng.
- Auto Update vẫn giữ điều kiện Qt hiện tại: auto enabled, network active, không cấu hình `-proxy` hoặc `-onlynet`. Không thêm kết nối clearnet khi người dùng bật proxy/onlynet. Không tự cập nhật Core Qt.

## 2. Bootstrap một lần (bắt buộc)

1. Tạo worktree riêng cho Core; thực hiện các patch V0.9.4/V0.9.5/V0.9.6 còn thiếu theo README tương ứng. `getminingnetwork` phải trả `managed_publication_policy: 1`.
2. **Provision khóa nhà phát hành trước khi build:** `py -3 tools/publish.py keygen C:\Secure\btcn2-publisher.pem` (nếu chưa có khóa). Nếu có khóa, giữ nguyên public key tương ứng. Không commit private key, không gửi khóa qua chat, không ghi đè khóa hiện có. Cần cryptography cho máy build. Gói source đi kèm publisher-key.json = null; updater runtime từ chối network khi chưa provision. Không thay khóa tùy tiện trong các build sau.
3. Đổi `channel` trong version.json từ preview thành stable chỉ sau khi kiểm thử; chạy Build-Windows.cmd (PyInstaller). `tools/prepare_build.py` đồng bộ HTML, docs, cache theo build; build đóng gói version.json và public key. Kiểm tra `dist/BTCN2-Web/_internal/version.json` và `publisher-key.json` đúng nội dung.
4. Chạy `py -3 qt-integration/apply-build-revision.py C:\path\BTCN2-Core --check` rồi bỏ `--check` để áp dụng. Script kiểm tra anchor và lưu backup. Được thiết kế cho luồng embedded runtime của main commit 644c8ef; nếu khác anchor, Codex phải review diff và tích hợp thủ công. Nhúng đúng onedir vào Qt, kiểm tra QRC chứa `_internal/version.json` và `_internal/publisher-key.json`. Qt đọc version/build từ QRC; build Qt/CLI/daemon và kiểm thử thực tế. Không dùng thư mục Web cạnh Qt để thay luồng embedded updater.
5. Cài Qt mới cho thành viên một lần. Qt cũ chỉ nhận version cao hơn và tên asset cũ, không hiểu build number/manifest mới. Không phát hành asset legacy V0.9.6 cho Core cũ chưa có policy, tránh tự nâng cấp Web không tương thích. Thông báo thành viên tải Qt mới thủ công.

## 3. Các lần fix lỗi nhỏ sau đó

Sửa Web, tăng `build` trong version.json (ví dụ 2), giữ version `0.9.6`, channel stable và key. Chạy regression, Build-Windows.cmd, rồi:

```
py -3 tools/package_runtime.py dist/BTCN2-Web C:\Secure\btcn2-publisher.pem release-output/b002
```

Tool xác minh marker, khóa, ZIP layout, ký manifest. Dùng output folder mới mỗi lần; upload ZIP mới vào Release v0.9.6 trước, sau đó thay runtime-manifest.json. Không đổi `api_version` hoặc Core requirement cho bản vá tương thích. Nếu cần Core mới/API mới, thiết kế migration mới thay vì dùng quy trình này. Trước khi push: test runtime thực, giới hạn ZIP 100 MiB, uncompressed 200 MiB, 300 entries, đúng key và version. Kiểm tra release latest stable trỏ đúng version. Không cần build Qt lại cho các bản vá Web tương thích.

## 4. Xác minh

`Invoke-RestMethod http://127.0.0.1:19480/api/version | ConvertTo-Json -Depth 5` — trường data.version, data.build, data.backend_version, data.backend_build. Test Build 001 -> 002 -> 003 cùng tag, miner idle, đang chạy, mất mạng, key sai, ZIP hỏng, Core thiếu capability, proxy/onlynet, chống downgrade và giữ wallet/datadir. Tắt miner an toàn trước khi chuyển backend. Web read-only signed frontend legacy vẫn là luồng riêng version-only; không phát hành frontend-only update cho build revision. Chỉ runtime signed manifest mới hỗ trợ cùng version khác build.

Giới hạn: không chống rollback nếu người dùng tự sửa local marker/files; không chứng minh peer nhận heartbeat. Chưa kiểm thử Windows/Qt C++/GitHub thực. Gói không chứa EXE, private key, hoặc Core source đầy đủ.
