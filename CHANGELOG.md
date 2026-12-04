# Nhật ký thay đổi

Các thay đổi đáng chú ý của dự án. Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/).

## [Chưa phát hành] — nhánh `2312682_HaLuyen_NangCapBanDo`

### Sửa sau đợt chụp giao diện (04/12)

- Sửa: thẻ "Điểm du lịch" ở trang tổng quan quản trị không còn đếm cửa hàng, cơ sở sản xuất; biểu đồ loại hình hiện tên tiếng Việt cho hai loại này.
- Sửa: nhãn lớp bản đồ rút gọn thành "Cơ sở" để không tràn khung.
- Sửa đầu trang: khi đã đăng nhập, menu không còn xuống dòng (ô tìm kiếm thu thành nút; máy tính hẹp hơn 1440 px chỉ hiện ảnh đại diện và biểu tượng đăng xuất); điện thoại hiện lại dòng "Đồ án học tập" thay cho số liên hệ; chữ vai trò, họ tên không còn mất dấu.

### Hoàn thiện trước bảo vệ, đợt 2

- Thêm: nhãn "Theo nguồn công khai, chưa đối chiếu quyết định" trên thẻ và trang chi tiết sản phẩm (`verification` trong API); nhãn "Ảnh minh họa" trên thẻ điểm du lịch chưa có ảnh riêng; thứ tự mặc định "Gợi ý" (mô tả thật lên trước, xen kẽ chủ thể).
- Đổi: lớp bản đồ "Cửa hàng" thành "Cơ sở, cửa hàng".
- Thêm: 3 tuyến tham quan gợi ý (`seed_tuyen_tham_quan.sql`).
- Bảo mật: đổi hoặc đặt lại mật khẩu thu hồi token cũ (migration `019_thu_hoi_phien.sql`); Nginx giới hạn tần suất đăng ký và gửi thư.
- Kiểm thử: 7 test tích hợp trên PostGIS thật, chạy trong CI.

### Hoàn thiện trước bảo vệ, đợt 1

- Sửa (bảo mật triển khai): Nginx chỉ gửi địa chỉ thật của kết nối trong `X-Forwarded-For` (trước đó có thể giả IP để vượt giới hạn); bản thật chạy 1 tiến trình; thêm `WEB_BIND`.
- Thêm: tìm kiếm không phân biệt dấu; migration `018_tim_kiem_va_chi_muc.sql` (extension `unaccent`, chỉ mục không gian trên `geom::geography`, chỉ mục khóa ngoại).
- Đổi: bỏ hotline, email, địa chỉ cơ quan nhà nước khỏi đầu trang và chân trang, dùng thông tin giữ chỗ ghi rõ "minh họa" và dòng "Đồ án học tập".
- Dữ liệu: thêm `tools/day_anh_noi_bo_len_cloudinary.py`; 10 ảnh URL `localhost` đã chuyển lên Cloudinary.
- Sửa tài liệu: thứ tự migration khi nâng cấp, số liệu sau khi nạp seed.

### Email tài khoản: quên mật khẩu, xác nhận email, thông báo

- Thêm (backend): `POST /auth/forgot-password`, `/auth/reset-password`, `/auth/verify-email`, `/auth/resend-verification`; mã một lần lưu dạng băm (bảng `user_email_tokens`, migration `017_email_tai_khoan.sql`); gửi thư bằng SMTP (`smtplib`, không thêm thư viện); thư xác nhận khi đăng ký, thư báo đổi mật khẩu, thư kết quả duyệt hồ sơ chủ thể, sản phẩm, địa điểm, đánh giá; tùy chọn tắt thư thông báo.
- Thêm (giao diện): trang mật khẩu riêng `/tai-khoan/mat-khau` (tách khỏi hồ sơ), `/quen-mat-khau`, `/dat-lai-mat-khau`, `/xac-nhan-email`; mục "Email và thông báo" trong hồ sơ; liên kết "Quên mật khẩu?" ở trang đăng nhập.
- Sửa: test backend chạy được trong container (cô lập biến `.env`, gắn thư mục seed); test frontend chạy được trên Windows; CI kiểm tra database nạp cả seed mới và chạy migration 014–017 hai lần.

### Điểm du lịch: thêm điểm và ảnh có giấy phép

- Thêm: 2 điểm du lịch (làng hoa Thái Phiên, làng hoa Vạn Thành, tọa độ từ OpenStreetMap, gần đúng); 2 ảnh thật của đồi chè Cầu Đất từ Wikimedia Commons (CC BY 2.0, ghi tác giả và trang gốc) trong `seed_tourism_media.sql`; `tools/tim_anh_commons.py` để tìm ảnh có giấy phép. 10 điểm còn lại chưa có ảnh đúng địa điểm có giấy phép.
- Sửa: `tools/build_tourism_seed.py` sinh lại đúng như file seed đang dùng (thêm cột người duyệt, thời điểm duyệt).

### Thêm điểm cơ sở sản xuất cho chủ thể nông sản

- Thêm: `tools/build_nongsan_locations_seed.py` và `database/seed_nongsan_locations.sql`: 76 điểm "Cơ sở sản xuất" từ tọa độ đơn vị tự đánh dấu trên cổng nông sản (bản đồ từ 11 lên 87 điểm), gắn 169 sản phẩm với vai trò "giới thiệu tại đây". Bộ thu thập thêm trường `latitude`, `longitude`. Tọa độ chưa kiểm chứng thực địa; 57 chủ thể chưa có tọa độ trên cổng.

### Thử tra tọa độ bằng Nominatim

- Thêm: `tools/geocode_nongsan_nominatim.py` và `data/ocop/nongsan_geocode_nominatim.json` (kết quả tra 57 địa chỉ chưa có tọa độ). Độ chính xác thấp nên không nạp lên bản đồ; bổ sung bằng bảng điền tay.

### Cache cho API công khai

- Thêm (backend): `Cache-Control` (mặc định 60 giây, biến `PUBLIC_CACHE_SECONDS`, `0` là tắt) và `ETag` (trả 304 khi dữ liệu không đổi) cho danh sách và tổng hợp công khai: danh mục, sản phẩm, điểm du lịch, bản đồ, tin tức, tuyến, chủ thể. Không áp dụng cho trang chi tiết sản phẩm và điểm (mỗi lần mở tăng lượt xem), yêu cầu có đăng nhập, quản trị và chủ thể.
- Thêm (giao diện): cache 30 giây trong bộ nhớ (`services/cache.ts`) cho các lời gọi API công khai chỉ đọc, dùng chung request đang chạy, trả bản sao cho từng nơi gọi, bỏ khi có thao tác ghi thành công. Hệ quả: dữ liệu công khai có thể cũ tối đa khoảng một phút sau khi quản trị viên duyệt hoặc sửa.

### Đổi chữ về đánh giá chờ hiển thị

- Sửa: phía người viết đánh giá không còn chữ "chờ duyệt" hay "sau khi được duyệt"; thông báo nói đánh giá "sẽ sớm hiển thị trên trang", nhãn trạng thái là "Chưa hiển thị". Trang quản trị giữ nguyên chữ "chờ duyệt".

### Bỏ nhãn "Dữ liệu mẫu" khỏi dữ liệu

- Sửa: tên tài khoản chủ thể và ghi chú duyệt sản phẩm trong `seed_ocop_2025_2026.sql` (và bộ sinh `tools/build_ocop_seed.mjs`), tên hai tài khoản kỹ thuật trong `seed_dev.sql` không còn chữ "Dữ liệu mẫu"; ghi chú duyệt giờ bắt đầu bằng "Nguồn …".

### Trả cụm ghim bản đồ về kiểu cũ

- Sửa: bỏ kiểu cụm mới (vòng to theo loại hình kèm danh sách nhóm sản phẩm, các vòng chồng lên nhau); dùng lại một lớp cụm với vòng trung tính như trước, nay thêm icon ghim phía trên số điểm và các chấm icon theo loại hình có trong cụm (tối đa 3 chấm, loại nhiều điểm nhất trước); nhãn đọc cho trình đọc màn hình ghi số điểm theo từng loại. Giữ phần danh mục sản phẩm ở nhãn ghim, tooltip và thẻ thông tin, và nút thêm địa điểm cho chủ thể. Bỏ hàm đếm danh mục theo cụm vì không còn dùng.

### Thêm dữ liệu từ cổng nông sản Đà Lạt – Lâm Đồng

- Thêm: `tools/crawl_nongsan_lamdong.py` (thu thập), `tools/build_nongsan_seed.py` (sinh seed), `data/ocop/nongsan_lamdong_raw.json` và `database/seed_nongsan_lamdong.sql`: 312 sản phẩm OCOP, 133 chủ thể, nguồn B1, ảnh phụ lưu URL gốc, ảnh chính đẩy lên Cloudinary bằng `tools/day_anh_nongsan_len_cloudinary.py` (chạy trong container backend). Test dữ liệu ở `tests/data/test_nongsan_lamdong.py`.

### Bỏ

- Dữ liệu minh họa của bản đồ (5 điểm giới thiệu OCOP, các cơ sở sản xuất tự sinh theo chủ thể, 2 tuyến tham quan) và hai file `seed_cua_hang_ban_do.sql`, `seed_tuyen_tham_quan.sql`. Chức năng cửa hàng và tuyến tham quan vẫn còn; mục "Tuyến tham quan" tự ẩn khi chưa có tuyến.

### Gộp phần cải tiến bản đồ của Khiêm Thuận

- Thêm: bay mượt đến điểm và tuyến đường (tắt khi giảm chuyển động); nút định vị và xem toàn bộ các điểm trên bản đồ; thu gọn bảng danh sách trên máy tính; danh sách gom nhóm theo loại hình; số địa bàn ở bản đồ xem trước trang chủ.
- Chưa nhận: lớp ranh giới tỉnh (tọa độ chỉ phủ Lâm Đồng trước sáp nhập, không ghi nguồn), thanh số liệu và thẻ nổi trùng chức năng đang có, hiệu ứng ghim nhấp nháy liên tục.

### Sửa — rà soát bản đồ số, đợt 2

- Bấm "Chỉ đường" nay hiện khoảng cách, thời gian, nút "Ẩn tuyến" và liên kết Google Maps. Trước đó các mục này, cùng thông báo "ngoài bộ lọc", "chưa có tọa độ" và hướng dẫn khi mở từ liên kết chỉ đường, nằm trong một thẻ bị CSS ẩn.
- Điện thoại: thẻ điểm nằm dưới bản đồ, cao tối đa 60% màn hình, nút luôn thấy.
- Trang chi tiết điểm du lịch: hết lỗi ghi chú ảnh minh họa đẩy phần thông tin xuống dưới; nhãn loại hình đủ tương phản.
- Giảm chữ đậm, bỏ chữ viết hoa và thẻ viền trái màu, mở rộng vùng chạm trên bản đồ và trang chi tiết điểm.

### Thêm

- Danh mục sản phẩm công khai trên nhãn ghim, tooltip và thẻ địa điểm của bản đồ (cụm ghim giữ kiểu cũ: vòng trung tính kèm số điểm).
- Tuyến tham quan (giao diện): bản đồ có mục "Tuyến tham quan"; chọn tuyến (URL `tour`) thì chỉ hiện các chặng, nối bằng đường nét đứt theo thứ tự, kèm danh sách chặng có ghi chú; tuyến không còn công khai thì tự bỏ và báo.
- Tuyến tham quan (backend): bảng `tourism_routes`, `tourism_route_stops` (migration `016_tuyen_tham_quan.sql`), `GET /tours` và `GET /tours/{slug}` (chỉ tuyến published, chỉ chặng còn công khai, đúng thứ tự).
- Bản đồ số mới (giao diện): lớp Tất cả / Du lịch / Cửa hàng với số điểm từng lớp (lọc phía client nên chuyển lớp tức thì, lớp lưu trên URL `kind`); ghim cửa hàng và cơ sở sản xuất là hình vuông bo góc màu vàng dã quỳ, điểm du lịch giữ ghim giọt nước theo loại hình (phân biệt bằng hình dạng, không chỉ màu); thống kê đầu panel; chip lọc theo nhóm sản phẩm (`category`); lọc theo sản phẩm (`product`) với nhãn vai trò "Bán/Sản xuất/Giới thiệu tại đây" và đường nét đứt nối nơi sản xuất với nơi bán; lọc theo chủ thể (`subject`); chế độ danh sách "Danh sách / Chi tiết"; thẻ điểm có thêm điện thoại, website, giá vé (chỉ điểm du lịch), toàn bộ dịch vụ, sản phẩm kèm vai trò và liên kết "Xem nơi mua và sản xuất", liên kết chủ thể. Bộ lọc sản phẩm hoặc chủ thể không còn công khai thì tự bỏ và báo cho người dùng.
- Trang sản phẩm có mục "Mua sản phẩm này ở đâu" (danh sách điểm kèm vai trò, bản đồ nhỏ, liên kết sang bản đồ lớn theo sản phẩm và theo chủ thể); trang điểm du lịch ẩn "Giá vé" với cửa hàng và có liên kết xem các địa điểm của đơn vị trên bản đồ.
- Bản đồ GeoJSON trả thêm `contact_phone`, `website` của điểm.
- Form khai báo điểm của chủ thể có thêm loại "Cửa hàng OCOP" và "Cơ sở sản xuất".
- Bản đồ số liên kết điểm du lịch, cửa hàng, sản phẩm và chủ thể (backend): loại hình `ocop_store` (cửa hàng OCOP) và `workshop` (cơ sở sản xuất) tạo thành nhóm `shop`, suy ra từ loại hình nên không thêm cột; `location_ocop_products.role` (`produced_here`, `sold_here`, `displayed`); `/map/locations` và `/map/nearby` có tham số `kind`; `/map/locations` lọc thêm theo `product_id`, `category`, `subject_id`; `GET /products/{slug}/locations` (nơi mua, xem, sản xuất sản phẩm) và `GET /subjects/{id}` (điểm và sản phẩm của chủ thể). Danh sách `/locations` mặc định chỉ trả điểm du lịch. Migration `015_lien_ket_ban_do.sql`.
- SEO: `robots.txt`, `sitemap.xml` (trang tĩnh + sản phẩm + điểm du lịch công khai), thẻ meta/Open Graph/Twitter Card/canonical theo từng trang, `noindex` cho khu riêng tư, dữ liệu có cấu trúc JSON-LD (`Product`, `TouristAttraction`); trang HTML tĩnh cho bot Facebook/Zalo không chạy JavaScript.
- CI GitHub Actions (backend + PostGIS, dữ liệu, frontend, database khớp repo, tài liệu API, build image) và workflow triển khai tay qua SSH.
- Bản chạy thật: `docker-compose.prod.yml`, `backend/Dockerfile.prod`, `frontend/Dockerfile.prod`, cấu hình Nginx (proxy API, cache, header bảo mật, giới hạn đăng nhập), `.env.production.example`, script triển khai và sao lưu.
- Đánh giá sản phẩm và điểm du lịch: viết, sửa, xóa; quản trị viên duyệt/từ chối có lý do; điểm trung bình tự tính lại; trang "Đánh giá của tôi".
- Quản trị viên quản lý người dùng (tìm kiếm, lọc, khóa/mở khóa) và danh mục (thêm, sửa, ẩn/hiện, sắp xếp, xóa danh mục rỗng).
- Đăng nhập, đăng ký nhanh bằng Google và Facebook; liên kết/bỏ liên kết trong trang Tài khoản.
- Đổi mật khẩu; đặt mật khẩu cho tài khoản tạo bằng mạng xã hội.
- Chủ thể sửa trực tiếp thông tin liên hệ của đơn vị.
- Giới hạn đăng nhập sai (5 lần/15 phút mỗi email, 20 lần/15 phút mỗi IP).
- Tổng quan quản trị đếm sản phẩm thực sự hiển thị công khai; hàng đợi đánh giá chờ duyệt.
- Tiêu đề thẻ trình duyệt cho từng trang, link bỏ qua điều hướng, hiệu ứng chuyển trang nhẹ (tôn trọng giảm chuyển động), trạng thái lỗi có nút "Thử lại" ở mọi trang.
- Hiệu ứng chờ tải trang: thanh tiến trình trên đầu khi chuyển trang hoặc chờ API (hiện sau 150 ms để không nhấp nháy), khung xương trang cho lần mở đầu, thông báo ngoại tuyến/đã kết nối lại, thông báo "Chưa mở được trang" kèm nút Thử lại khi tải mã trang thất bại (tự tải lại một lần nếu nghi bản mới vừa triển khai), trang lỗi chung "Đã xảy ra sự cố" khi giao diện gặp lỗi khi dựng.
- Trang 404 hiện địa chỉ đã mở, lối về đúng khu (quản trị/chủ thể), nút Quay lại và ô tìm sản phẩm; trang 403 dùng chung khung với 404 và 500.
- Logo thương hiệu mới (biểu tượng + logo đầy đủ) ở đầu trang, chân trang (logo lớn), cột trái đăng nhập/đăng ký (khối thương hiệu cùng kiểu header, biểu tượng mờ chìm làm hình nền), tấm logo kính mờ ở trang chủ, trang lỗi, màn hình chờ tải, khu quản trị/chủ thể, favicon và ảnh chia sẻ.
- Hộp xác nhận dùng chung (`ConfirmDialog`) thay `window.confirm`; thông báo thành công/lỗi sau thao tác tự cuộn vào khung nhìn; chú giải bản đồ bấm để lọc loại hình; bộ lọc bản đồ và bộ lọc quản trị sản phẩm lưu trên URL; liên kết từ số liệu tổng quan mở đúng danh sách đã lọc.
- Tài liệu `docs/ux-ui-audit.md`, `docs/ux-ui-improvement-plan.md`, `docs/design-system.md`, `docs/ux-ui-improvement-report.md`.
- `PUBLIC_BASE_URL` cho URL ảnh khi chạy sau proxy; favicon.
- Migration tổng hợp `014_hoan_thien.sql`; công cụ kiểm tra database so cả kiểu cột, ràng buộc, index.
- `tools/sinh_tai_lieu_api.py` sinh `docs/API.md` (103 endpoint) và bộ Postman từ OpenAPI.
- Bản đồ GeoJSON bổ sung chủ thể và các sản phẩm OCOP công khai liên kết với từng điểm du lịch; panel bản đồ hiển thị ảnh, sản phẩm và liên kết chi tiết.
- Thẻ thông tin điểm được hiển thị nổi trực tiếp trên vùng bản đồ theo kiểu popup/card; trên điện thoại chuyển thành bottom-sheet có nút đóng, chỉ đường và xem chi tiết.
- Thẻ bản đồ neo theo marker, tự đổi phía khi marker gần mép khung nhìn; bổ sung mô tả, dịch vụ, đánh giá, giá vé và giờ mở cửa từ dữ liệu điểm đã duyệt.
- Form điểm du lịch hiển thị ảnh, nhóm ngành và hạng sao khi chọn sản phẩm OCOP; card bản đồ liệt kê tối đa ba sản phẩm đã gắn, kèm hạng sao và ảnh đại diện.
- Seed tham khảo DaLaVi: liên kết sản phẩm Dâu tây sấy dẻo 3 sao với cơ sở Păng Tiêng và cửa hàng 27/6E Yersin theo tọa độ Google Maps do nhóm cung cấp.
- Thêm 16 sản phẩm tham khảo từ Aso Farm/DaLaVi và Dalat Hasfarm ở trạng thái bản nháp; không gán hạng sao OCOP và không công khai trước khi chủ thể hoàn thiện hồ sơ.
- Sửa lỗi 500 ở danh sách hồ sơ chủ thể do email tài khoản kỹ thuật `.invalid` bị Pydantic từ chối; dùng domain ví dụ hợp lệ cho tài khoản bị khóa.
- Chuyển hồ sơ Hasfarm từ tài khoản kỹ thuật sang tài khoản chủ thể thật do nhóm cung cấp; giữ nguyên hồ sơ pending và các sản phẩm bản nháp, chưa tự động duyệt.
- Bổ sung ảnh chính CDN của Dalat Hasfarm cho 5 sản phẩm tham khảo, lưu nguồn, credit và quyền sử dụng; không thay đổi trạng thái bản nháp.
- Bổ sung 17 ảnh công khai cho 11 sản phẩm AsoFarm/DaLaVi; tổng 16 sản phẩm tham khảo đều có ảnh chính, không thay đổi số sản phẩm OCOP công khai.

### Sửa

- Rà soát bản đồ số theo checklist unslop: gọn đầu bảng (bỏ ô thống kê lặp), không hiện số 0 khi đang tải hoặc lỗi; thẻ điểm chỉ hiện ảnh thật, nút luôn nằm ngoài vùng cuộn; cụm ghim theo hệ màu; vùng chạm 44px; chọn tuyến tham quan không làm mất bản đồ và ghi rõ đường chấm không phải đường đi.
- Rà soát giao diện và trải nghiệm toàn bộ, tập trung bản đồ (axe: không còn lỗi trên các trang đã quét):
  - Bản đồ: thẻ điểm không còn bị cắt ở mép trên/dưới (tự kẹp theo chiều cao thẻ, đặt cạnh marker, chừa chỗ cho nút phóng to); trên điện thoại thẻ gọn hơn, nút Chỉ đường luôn thấy, bản đồ tự dịch để marker đang chọn không bị thẻ che, thẻ không che dòng ghi nguồn OpenStreetMap; bỏ tooltip trùng tên bị thẻ che mất một nửa.
  - Bản đồ: chiều cao khung bản đồ trừ đủ thanh thông báo và đầu trang (trước đây đáy bản đồ, danh sách và chú thích bản quyền bị đẩy ra ngoài màn hình); nút chọn lớp không còn xuống dòng, nhãn thống kê ngắn gọn, danh sách địa điểm lên trước, tuyến tham quan gập gọn, chip nhóm sản phẩm gập trong mục "Nhóm sản phẩm", nút Danh sách/Chi tiết không xuống dòng; lớp bản đồ dùng nút bật/tắt (aria-pressed) thay cho radiogroup không có phím mũi tên.
  - Liên kết số điện thoại, website và "Xem nơi mua và sản xuất" có vùng bấm đủ lớn; nút "Bỏ lọc" ở banner đủ tương phản.
  - Trang điểm du lịch: chưa có ảnh thì dùng ảnh minh họa theo loại hình kèm ghi chú thay vì khung trống; mini map ở trang sản phẩm gom cụm để ghim không đè nhau; ô tìm kiếm, nút mở tìm kiếm và nút menu ở đầu trang đạt vùng bấm 40–44px.
  - README: thêm hướng dẫn đặt `$OutputEncoding` UTF-8 khi nạp seed/migration bằng PowerShell 5.1 (nguyên nhân làm tiếng Việt thành dấu `?`), và các migration 015, 016.
- Rà soát phong cách ở trang quản trị, chủ thể và tài khoản: chữ đậm tối đa 600 (token mới `--ocop-font-weight-semibold`), bỏ lời chào ở dashboard và trang đăng nhập, bỏ dấu chấm than ở thông báo gửi đánh giá, thay `transition: all`, bỏ viền trái màu ở ghi chú duyệt hồ sơ.
- Trang chủ chỉ tải 12 sản phẩm để chọn 8 sản phẩm nổi bật, đồng thời rút ngắn hiệu ứng hiện nội dung để giảm thời gian chờ cảm nhận.
- Các API bản đồ xem trước, tin tức và điểm du lịch trên trang chủ được lên lịch khi trình duyệt rảnh để ưu tiên nội dung đầu trang.
- Trang đăng nhập/đăng ký vừa màn hình laptop (Windows 125–150%, trình duyệt 100%): không còn tràn theo chiều dọc ở 1536×784 và 1366×650 (đăng nhập), vẫn giữ ba dòng lợi ích ở cột trái và ghi chú quyền riêng tư (chỉ ẩn ghi chú khi cao dưới 700 px); thanh thông báo đầu trang tự gọn khi màn hình thấp; nút Google/Facebook xếp hai cột.
- Thẻ lỗi 404 không còn tràn ngang trên màn hình 375 px.
- Viền focus đặc 3 px, tương phản từ 3:1 trên mọi nền (nền tối dùng màu dã quỳ); tên truy cập của thẻ sản phẩm chứa nội dung nhìn thấy; màu chữ nhãn nhóm sản phẩm đạt 4,5:1.
- Danh sách và chi tiết sản phẩm: không tràn ngang trên điện thoại, ngăn kéo bộ lọc có bẫy phím Tab, biểu mẫu đánh giá đưa focus vào thông báo, liên kết nguồn thành nút "Xem nguồn chính thức", trạng thái tải/lỗi/rỗng nhất quán.
- Bản đồ số: chọn điểm bằng Enter/Space, chọn điểm trên điện thoại cuộn tới thẻ chi tiết, điểm có tọa độ ngoài Lâm Đồng bị bỏ khỏi bản đồ thay vì làm sập, tuyến đường tự thu phóng vừa khung, Esc bỏ chọn, vị trí cuộn của trang đúng khi đổi trang.
- Quản trị và chủ thể: lỗi 422 hiện bằng tiếng Việt theo trường, lỗi duyệt hiện ngay trong modal, danh sách hồ sơ chủ thể dạng thẻ trên điện thoại, menu điện thoại, trang 403 riêng.
- Chân trang không còn nhảy xuống khi nội dung trang công khai tải xong (CLS từ 0,8 về 0); font Google nạp không chặn hiển thị.
- Test seed ảnh Dehavi (chỉ chạy với PostGIS tạm) lệch vì lượt xem tăng giữa hai lần chạy.
- Trang duyệt hồ sơ chủ thể lỗi 500 với dữ liệu loại chủ thể `company`; lỗi 500 trả JSON có CORS.
- Backend từ chối khởi động khi `JWT_SECRET_KEY` là giá trị mẫu.
- Tin tức: không giữ khóa khi gọi mạng, dùng bản cũ khi nguồn lỗi.
- Không xóa được ảnh/chứng nhận đang dùng trong yêu cầu thay đổi đang chờ.
- Trang công khai trống với bộ seed chuẩn; nội dung chủ thể bị khóa ẩn khỏi trang công khai.
- Tài khoản bị khóa kết thúc phiên ngay; trang đăng ký chủ thể tự cập nhật khi được duyệt.
- Không tạo bản nháp trùng khi gửi duyệt lỗi; thời gian chờ tải file 120 giây; số điện thoại đúng định dạng.
- Lưu sản phẩm/điểm không báo nhầm "Không tìm thấy file ảnh" sau khi đổi nơi lưu ảnh.
- Tìm kiếm hiểu `%`, `_` theo nghĩa đen; lượt xem trang chi tiết được ghi nhận và không làm đổi `updated_at`.
- PostgreSQL và pgAdmin chỉ mở trên `127.0.0.1`.

### Thay đổi

- Tài liệu gộp còn 5 file trong `docs/` (nghiệp vụ, API, kiến trúc, dữ liệu, cấu hình); README viết lại. Kế hoạch đồ án, nhật ký giao diện và các file Word chuyển ra thư mục đồ án ngoài repo.
- Migration 001–013 chuyển vào `database/migrations/archive/`.

## Các mốc trước

| Ngày | Nội dung | PR |
|---|---|---|
| 15/10/2026 | Sửa lỗi lưu ảnh sau khi đổi nơi lưu | #14 |
| 10/10/2026 | Trải nghiệm sản phẩm OCOP, dữ liệu và ảnh Dehavi | #12 |
| 07/10/2026 | Viết lại README | #13 |
| 06/10/2026 | Lưu ảnh Cloudinary, nguồn/giấy phép ảnh (migration 012) | #11 |
| 28/09/2026 | Chủ thể khai báo điểm du lịch, admin duyệt (migration 009–011) | #7 |
| 24/09/2026 | Bản đồ số và điểm du lịch (migration 008) | #2 |
