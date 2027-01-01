# Dựng HTML khóa 2027 từ nguồn chính

## Đường vận hành duy nhất của website

### Cập nhật thông thường: ghi đè bản hiện hành

**Phát hành tuyệt đối không dựng lại.** Khi yêu cầu chỉ là phát hành, bỏ
toàn bộ bước dựng: chỉ lấy các tài nguyên liên quan đang có để đưa lên.
Dựng HTML, PDF, hình và các tài nguyên thuộc công việc dựng tài liệu riêng.
Nếu tài nguyên cần phát hành chưa tồn tại thì báo đúng phần thiếu, không
tự gọi bộ dựng để bổ sung trong nhiệm vụ phát hành. `prepare --page <HTML>`
cũng chỉ nhận đầu ra có sẵn, không render và không cần Quarto.

Theo chỉ thị chủ trì ngày 05/11/2026, chỉ vận hành một bản website hiện hành.
Sửa nguồn → dựng đúng trang chịu ảnh hưởng, ghi đè HTML ở `docs/` → khi được
giao cập nhật website, đưa phần thay đổi lên đúng địa chỉ cũ. Không tạo bản
song song, không dựng lại toàn khóa cho một sửa nhỏ, không mở lại nghiệm thu
nội dung hay dựng PDF chỉ để cập nhật HTML.

Đường phát hành HTML mặc định là `zo_publish.py prepare --course-html`, rồi
`zo_publish.py publish`, đều qua `scripts/zo_python.py`. Bước prepare lấy bản
HTML đã dựng; không render, không cần biên nhận duyệt theo ngày. Công cụ tự
ghi thông tin cần dùng trong lần cập nhật, chỉ ghi đè các tệp có byte thay đổi,
giữ PDF public và trang ngoài khóa nguyên trạng. Bản sao khôi phục chỉ là tạm
trong lúc cập nhật và được dọn khi xong; không là một phiên bản website khác.

Agent tự làm chuỗi commit nguồn → push nguồn vào `zo-math/zo-math` → prepare
→ publish khi người dùng yêu cầu đưa thay đổi lên zomath.vn. Không xin lại
quyền cho từng bước kỹ thuật đã nằm trong yêu cầu đó. Sau push website, theo
dõi kết quả triển khai; lỗi GitHub Pages là lỗi triển khai cần xử lý riêng,
không bắt người dùng duyệt hoặc dựng lại học liệu.

Các đường `--current-course`, `--approved-course`, `--existing-course` giữ để
đọc/tái kiểm hồ sơ cũ hoặc tác vụ có phạm vi riêng; không phải đường mặc định
cho cập nhật HTML thông thường. PDF mới/thay đổi chỉ đưa lên khi nhiệm vụ có
yêu cầu PDF; trạng thái hồ sơ PDF cục bộ không chặn cập nhật riêng HTML.

Tài liệu này sở hữu toàn bộ lệnh dựng, kiểm và cập nhật website khóa 2027. Các lệnh Quarto trực tiếp, bộ preview, checkpoint và shell kit cũ trong tài liệu khác đã hết hiệu lực đối với giao diện cuối. Chúng chỉ được gọi nội bộ khi bộ dựng hiện hành cần tạo nội dung native; không chạy chúng để ghi hoặc bàn giao website. Chỉ giữ nguồn nội dung và các hợp đồng toán/học tập còn hiệu lực, không kế thừa bố cục từ bản dựng cũ.

Giao diện nằm trong thư mục này: `build.py` ghép trang; `site.css` là lớp cơ sở; `course-redesign.css` ghi đè giao diện toàn khóa; `learning-redesign.css` và `learning-format.css` áp cho trang học. Khi sửa CSS, phải kiểm thứ tự nạp và giá trị computed trên bản cuối. Không sửa kit `_design/web_2027_mau_dung_chung` để chỉnh header website mới.

Giao diện khóa 2027 đọc hệ màu chính thức ZO Math từ
`_design/he_mau_zo_math_thu_nghiem/he-mau-zo-math-nguyen-tac-va-bang-mau.md`.
`course_palette.py` sinh bảng biến và giữ tên biến tương thích. Khi chỉ
cập nhật màu, dùng `assets --course-palette` để dựng CSS và các liên kết
stylesheet trên HTML hiện hành, giữ nội dung học liệu đang sử dụng.

Vận hành từ gốc repo qua `scripts/zo_python.py`: `zo_course_site.py plan` để xác định phạm vi; `build --page <QMD>` để dựng trang cụ thể; `check --page <QMD>` để kiểm kết quả. `zo_qmd.py render <QMD> --html-only` là cửa vào tương đương, có gọi lớp website cuối. `build --all` chỉ dùng cho nhiệm vụ toàn khóa. `assets` chỉ dùng với thay đổi được cổng tài nguyên chấp nhận; không gọi riêng `install_assets()` để bỏ qua hồ sơ độ mới và bảo vệ. Mở HTML đã dựng bằng `zo_html_preview.py`, bàn giao theo `zo_html_handoff.py`; không chạy Quarto preview để thay bản website.

Khi dựng riêng HTML trang Nhà, bước Quarto chạy trong cây nguồn tạm có
phạm vi đúng một QMD để tránh quét các bản dựng tích lũy. Sau khi kiểm
HTML trung gian, bộ dựng ghi trang và tài nguyên vào đúng đường dẫn hiện
hành trong `docs/`.

Khi chỉ sửa nội dung trang Nhà và đã có đầy đủ tài nguyên trên máy, dùng
`zo_course_site.py build --page content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/index.qmd --home-only`
qua launcher. Lệnh này giữ các trang Chuyên đề, Cách học, Đã lưu và hướng dẫn
hiện có, không cài lại giao diện dùng chung hay chép lại ảnh Thẻ khám phá.
Liên kết và tài nguyên được kiểm trên đầu ra thật trong `docs/`.

Dùng `zo_course_site.py assets --search-index` qua launcher để cập nhật
`docs/search.json` từ HTML hiện hành. Bước này giữ các mục ngoài khóa, dùng
cùng cách lấy nội dung với bản phát hành và kiểm kích thước trước khi ghi.

Nguồn biên tập và vận hành duy nhất là repository `E:\zo_math`. Không có bản R01 riêng hoặc prototype trong vòng vận hành. Không đọc `inputs/material`, `preview` hay `_audit` làm đầu vào dựng. Các module native mà CLI hiện hành gọi là thành phần nguồn đang hoạt động; chúng không phải phương án khôi phục website cũ.

## Quản lí minh họa thẻ

Danh mục ảnh cho website nằm trong thư viện ảnh bìa nội bộ của khóa, theo `illustrations/README.md`. Thẻ Chuyên đề dùng bản vuông, trang đọc dùng bản ngang. Cập nhật riêng các tệp ảnh qua `assets --topic-cover-images`. Nguồn ảnh gốc của từng gói và các bản xuất dành cho PDF tiếp tục theo hồ sơ gói.

## Nguồn nào sở hữu phần nào

| Phần | Nguồn hiện hành |
|---|---|
| Nội dung toán, điều kiện, câu hỏi, lời giải, Nhật kí, ID của từng gói và D0 | `content/thpt/on_thi_toan_thpt/hoc_lieu/**/index.qmd` và các include được khai báo |
| Trang Nhà: lời giới thiệu, hình, phạm vi, lộ trình, dịch vụ, FAQ, bảo trợ | `content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/index.qmd` |
| Thẻ khám phá trên trang Nhà | [Hồ sơ từng mã KP](../../content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_quy_trinh/the_kham_pha/README.md) chứa nội dung Thành phẩm và hình. Cấu hình trang chỉ chọn mã và thứ tự. |
| Danh mục đầy đủ, tóm tắt gói, tám mạch và mô tả, mốc thi tham khảo | `2027/_data/chuong_trinh.yml`; metadata QMD và bìa có binding riêng |
| Ba thành phần dữ liệu trang Nhà | `zo_build_on_thi.py` sinh từ những nguồn trên; không sửa `_partials` bằng tay |
| Giới thiệu Tổng quan và hướng dẫn học r20 | `scripts/zo_course_site_sources/overview_content.py`, `guidance_content.py`, `learning_pages.py`; mục tiêu/toán trong Tổng quan lấy từ HTML vừa dựng của QMD |
| Giao diện, điều hướng và tài nguyên r20 chính | `scripts/zo_course_site_sources/`; `build.py` chỉ ghép bố cục, không thay nội dung toán |
| Nối nguồn → HTML chính, kiểm bảo toàn và liên kết | `scripts/zo_course_site.py`; được `zo_qmd.py` gọi sau kiểm định nguồn và HTML native thành công |
| Trạng thái công việc và bước tiếp theo | `03_dieu_hanh_chuong_trinh.md`; biên nhận xây dựng không tự cấp nghiệm thu |

## Dựng và kiểm

Khi cập nhật Thẻ khám phá, sửa hồ sơ KP rồi dùng `python -B scripts/zo_python.py -B scripts/zo_course_site.py build --home-opening`. Lượt dựng riêng trang Nhà và lượt dựng đầy đủ đều đọc câu hỏi, mô tả, lời giải và đường dẫn hình từ `the.yml` và `tai_nguyen/` của hồ sơ. Mã chuyên đề xác định tên chuyên đề và đích của nút **Vào bài học**.

### Một giao diện chung trong suốt quá trình biên tập

Mọi trang khóa 2027 dùng cùng bộ CSS/JS do `scripts/zo_course_site_sources/`
sở hữu, tại các đường dẫn ổn định trong `docs/assets/course_site_2027/`.
Sửa trực tiếp nguồn chung khi cải tiến giao diện, kể cả khi phát hiện vấn đề
ở một chuyên đề đang biên tập. Không ghim phiên bản CSS/JS theo chuyên đề
và không sinh một bộ tài nguyên vận hành riêng khi dựng từng phần.

Hình của khóa dùng chú thích mô tả và được dẫn chiếu theo nội dung hoặc vị trí
trong bài. Bản HTML bỏ số hình do trình dựng tạo và giữ ID để liên kết vẫn mở
đúng hình. Lệnh `assets --figure-labels` áp dụng quy tắc này cho HTML hiện hành.

Sửa CSS/JS tương thích với cấu trúc đang dùng thì chạy
`python scripts/zo_python.py scripts/zo_course_site.py assets --shared-interface`.
Lệnh cập nhật tài nguyên tại đường dẫn chung, đồng thời đưa các liên kết
giao diện cũ trong HTML hiện hành về các đường dẫn đó nếu còn. Lệnh không
render QMD và không xác nhận các thay đổi nội dung đang chờ dựng. Nếu giao
diện cần cấu trúc HTML mới, dựng thêm đúng các trang hoặc vùng chịu ảnh hưởng.
Kiểm trên chuyên đề đang biên tập và các loại trang đã dùng quy tắc đó;
khi được giao phát hành, đưa HTML liên quan và tài nguyên chung lên cùng lượt.

Khi đổi các lựa chọn màu nền, sửa `appearance_swatches()` trong `context.py`,
quy tắc đọc tùy chọn đã lưu trong `presence.js` và phần tương ứng của
`course-redesign.css`. Chạy `python scripts/zo_python.py scripts/zo_course_site.py assets --section appearance-canvas-options`
để đồng bộ bảng màu trong HTML, CSS và JS trên cả các trang học liệu cấp khóa.
Lệnh giữ nguyên nội dung bên ngoài nhóm Màu nền và không xác nhận nguồn QMD
đang chờ dựng.

Danh sách Chuyển chuyên đề có thể giới hạn theo phạm vi công khai bằng
`reader_catalog`, độc lập với CSS/JS. Dùng `build --page <QMD> --reader-catalog`
khi chỉ thu hẹp danh sách đã cấu hình. Khi đổi nhãn điều hướng đọc dùng chung,
dùng `build --reader-nav-labels` để cập nhật các HTML hiện hành.

Phông toán của HTML hiện hành là bản STIX Two Math có thêm cỡ căn gọn
cho biểu thức thấp và cỡ trung gian giữa hai cỡ đầu của STIX. Nguồn dựng là
`fonts/build_radical_font.py`, đọc STIX Two Math từ bộ tài nguyên thiết kế
0.4, cùng giấy phép `OFL_STIX.txt`. Dùng `python scripts/zo_python.py
scripts/zo_course_site_sources/fonts/build_radical_font.py` để sinh lại phông
khi cần cập nhật nguồn. Bộ dựng và lệnh `assets --shared-interface` đưa phông
chung sang `docs/assets/course_site_2027/fonts/ZOMathRadical.ttf`. CSS dùng
cùng tên phông trên toàn khóa. Quy chuẩn và các ca đối chứng nằm trong
[Quy chuẩn hiển thị toán](../../content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_quy_trinh/07_quy_chuan_cau_truc_trang_nguoi_hoc.md#phong-toan-html-dau-can).
Cả hai đường dựng dùng phép kiểm ở `context.shared_interface_asset` để chặn phông
khác bản đã duyệt hoặc CSS trỏ sai tệp. Dòng chữ, MathML và nguồn phông dùng cho PDF giữ
theo quy trình của từng đầu ra.

### Dựng phần HTML vừa sửa

Khi biên tập từng phần, dùng vùng có tên trong QMD. Quy ước áp dụng cho các nguồn trang của khóa, kể cả QMD dùng chung qua include. ID là ID của phần tử bao ngoài trong HTML hiện hành. Bao **nội dung bên trong** bằng hai dòng chú thích:

~~~markdown
<!-- zo-section kien-thuc -->

Nội dung Markdown của phần này.

<!-- /zo-section -->
~~~

Dạng mặc định dùng Markdown/Pandoc và MathML. Bố cục chuyên biệt được chọn bằng tên sau ID, chẳng hạn `<!-- zo-section tong-quan overview -->`. Bố cục Tổng quan dùng đoạn mở, nhãn và danh sách liên kết chọn phần, nhãn và bảng mục tiêu, rồi đến đoạn kiến thức cần dùng có nhãn đậm. QMD sở hữu lời văn. Mỗi ID phải ứng với đúng một vùng trong mỗi trang nhận. Không lồng vùng hoặc đặt lại ID của phần tử bao ngoài trong phần nội dung.

Khai `<!-- zo-section tong-quan overview reading-body=bat-dau -->` để dùng cùng đoạn nguồn cho Tổng quan và phần mở đầu của Bắt đầu trong Toàn văn. Chọn `--section bat-dau` khi chỉ cần đồng bộ Bắt đầu. Khi sửa lời văn chung, chọn cả `--section tong-quan` và `--section bat-dau`. Phần Bắt đầu giữ tiêu đề, bảng mục tiêu theo quy chuẩn bảng và các mục con sau phần mở đầu.

Với một trang tiện ích sinh từ nguồn trang Nhà, ghi thêm đích, ví dụ `<!-- zo-section faq markdown output=cach-hoc.html -->`. Đích mặc định là HTML cùng đường dẫn với QMD. Một đoạn Markdown thuần dùng chung có thể được include trong nhiều vùng khác tên.

~~~text
python scripts/zo_python.py scripts/zo_course_site.py plan --changed-sections
python scripts/zo_python.py scripts/zo_course_site.py build --changed-sections
python scripts/zo_python.py scripts/zo_course_site.py build --page <QMD> --section <ID>
~~~

`--changed-sections` so dấu vết nguồn và bộ sinh của từng vùng đã khai báo. Có thể giới hạn nguồn bằng `--page` hoặc lặp `--section` để chọn nhiều phần. Một vùng thuộc QMD dùng chung được cập nhật ở mọi trang QMD có include nguồn đó. Cả dựng phần và dựng trang dùng cùng hàm sinh HTML cho vùng. Lượt dựng phần giữ nguyên byte ngoài vùng, cập nhật hash đầu ra và bằng chứng riêng của từng vùng. Lượt này không xác nhận độ mới của phần còn lại.

Khi chỉ sửa mô tả ảnh cho trình đọc màn hình, đặt các ảnh có `fig-alt`
trong vùng `block-image-alt` ở đúng mục đang chứa ảnh. Dựng bằng lệnh
`build --page <QMD> --section <ID>` ở trên. Bộ dựng đối chiếu tên ảnh duy
nhất trong vùng và chỉ thay thuộc tính `alt`, không thay hình hoặc chú thích.
Mở bản cục bộ và kiểm cả thẻ riêng lẫn Toàn văn.

Bản dựng từng vùng là bản xem để kiểm; không tự xác nhận toàn trang đã
được dựng lại theo nguồn mới. Khi chuẩn bị hoặc xác minh gói phát hành
HTML, so cả bản HTML và toàn bộ QMD người đọc dùng trong từng trang được
chọn với hồ sơ dựng trang. Nếu nguồn đã đổi, dừng và dựng trang hiện hành;
không dùng bản cũ thay. Hồ sơ đã duyệt trước đó chỉ là lịch sử.

Các thẻ Lời giải include `hoc_lieu/_dung_chung/huong_dan_loi_giai.qmd` ngay dưới tiêu đề thẻ. Vùng `cach-thuc-hien-dung-loi-giai` dùng bố cục `solution-guide`. Nếu chuyên đề có lưu ý riêng, đặt sau include trong cùng vùng. Khi sửa khung dùng chung, dùng `build --section cach-thuc-hien-dung-loi-giai` để dựng phần mở đầu của các thẻ Lời giải.

Trước khi ghi đè, bộ dựng kiểm các đoạn CSS/JS dùng chung mà vùng HTML cần.
Có thể dùng `assets --section <vùng CSS>` để cập nhật đúng đoạn quy tắc tại
đường dẫn chung trước khi dựng phần. Với HTML native cô lập, đầu vào phải
trùng nguồn hiện hành và HTML phải được tạo sau các đầu vào đã kiểm.

Trang hoặc mục cũ chưa đánh dấu vẫn dùng đường dựng trang hiện hành. Khi cần biên tập riêng một mục cũ, xác định biên nguồn và đích HTML rồi khai báo vùng trước. Đối với mục phụ thuộc filter native, bài có mã thực thi hoặc nguồn sinh nhiều thành phần ngoài vùng, phải xác định đủ các phần chịu ảnh hưởng và bộ chiếu tương ứng. Lệnh dựng phần không tự chuyển thành dựng cả trang. PDF và xuất bản có lệnh riêng.

Khi đổi cấp đề mục hoặc chuyển vị trí một khối trong Bài học, dùng HTML native
từ một lần dựng cô lập trong `.quarto/`. Lệnh `build --page <QMD>` nhận các
`--section <ID>` của Bài học cùng `--native-lesson-input <HTML>`. Bộ dựng
đối chiếu nguồn của lần dựng cô lập, áp dụng bộ chiếu hiện hành và thay đúng
vùng Bài học trong trang chính.
Tạo môi trường dựng cô lập từ nguồn và công cụ hiện hành của repository.
Các gói R1-G01 và R1-G02 kiểm thêm cấu hình Quarto và bộ xử lí HTML dùng
trong môi trường ấy. Nếu một đầu vào lệch, dựng lại từ nguồn hiện hành
trước khi ghi đè HTML trong `docs/`.
Khi tổ chức lại Luyện tập, dùng cùng đường dựng cô lập với
`--native-practice-input <HTML>` và chọn các vùng đã khai báo của Luyện tập.
Nếu sửa kèm một lời giải hoặc hình nằm ngoài thẻ, lặp
`--native-related <ID>` cho từng vùng độc lập lấy từ cùng bản dựng.
Với Kiểm tra, dùng `--native-test-input <HTML>`. Khi sửa đề cùng lời giải,
chọn thêm `--native-related loi-giai-kiem-tra`.

Luôn chạy từ gốc repository, qua launcher:

```text
python scripts/zo_python.py scripts/zo_course_site.py build --page <QMD>
python scripts/zo_python.py scripts/zo_publish.py prepare --course-html
python scripts/zo_python.py scripts/zo_publish.py publish
```

Lệnh toàn khóa dựng D0, bảy gói, Nhà và Ôn nền dùng chung; sinh bảy trang tiện ích/hướng dẫn. Tất cả ghi vào vị trí canonical trong `docs/`; chỉ dựng HTML. Lệnh `zo_web_2027_bundle.py build/check` chuyển vào cùng đường này, không dùng bộ sáu trang/PDF cũ.

Để sửa riêng một gói, dùng `zo_qmd.py render <đường_dẫn_index.qmd> --html-only --report <báo_cáo_mới>`: kiểm nguồn và HTML native vẫn chạy trước lớp r20. Không tự mở rộng phạm vi khi tệp dùng chung đổi. `plan` báo từng trang còn cần cập nhật; đổi cấu hình bảng riêng hoặc metadata nội bộ chỉ tính cho trang sở hữu. Thay đổi thật sự dùng chung có thể làm nhiều trang chưa cập nhật, nhưng không chặn dựng trang được yêu cầu và không chứng nhận các trang còn lại. Lệnh `build` phải có `--page <QMD>` hoặc `--all`; chỉ dùng `--all` khi được giao rõ phạm vi toàn khóa. Lệnh Quarto thô là tầng trung gian, không phải điểm bàn giao website cuối.

`current_site_build.json` trong hồ sơ khóa ghi nguồn/đầu ra hiện hành và kiểm độ mới; đây là tệp sinh, không là biên nhận nghiệm thu. Không chỉnh hash trong hồ sơ lịch sử. Báo cáo `_audit` chỉ lưu kiểm chứng. Khi thêm gói mới, khai báo trong danh mục và bindings điều hướng/Tổng quan rồi kiểm lại đường dựng; không sao HTML cũ.

`zo_course_site_dependencies.py` theo dõi cả module dựng/kiểm được import, cấu hình Quarto, CSS/JS, mẫu Bảo trợ, màu, phông, logo, analytics và tài sản thuộc nguồn học liệu. Kiểm độ mới theo `page_inputs` riêng cho từng đầu ra, nhận biết tệp thêm/sửa/xóa; bảng tách phần dùng chung và cấu hình từng gói. Hồ sơ cũ được đọc bảo thủ, không gán dấu kiểm mới cho trang chưa dựng. `check --page <QMD>` chỉ kiểm trang được chọn; `plan` liệt kê trang còn cần cập nhật mà không dựng HTML. Một lượt dựng gói không ghi lại bảy trang tiện ích. Chạy thêm `zo_course_site_scope_selftest.py` khi sửa cơ chế phạm vi. Chạy `zo_course_site_dependencies_selftest.py` qua launcher khi sửa cơ chế này. Manifest `2027/_quy_trinh/ban_dang_duyet.json` bảo vệ toàn bộ đầu ra và nguồn hiện hành, không kế thừa trạng thái duyệt của bản cũ.

Bảng biến thiên được kiểm bằng `du_lieu/bang_bien_thien.json` và hợp đồng ngữ nghĩa `_quy_trinh/hop_dong_bang_bien_thien.json`, không đọc bản thảo đã nghỉ dùng. Hợp đồng giữ giới hạn, chiều biến thiên, điểm loại trừ và dữ kiện đạo hàm đã xác nhận. Khi chủ trì duyệt thay đổi toán học, cập nhật hợp đồng theo quyết định ấy; không sửa hash để che một phép kiểm thất bại. Bộ hồi quy `zo_course_math_assets.py --self-test` phải tiếp tục bắt được các trường hợp sửa sai dữ kiện.

### Dựng học liệu cấp khóa

Nguồn QMD nằm trong `2027/hoc-lieu-cap-khoa/`. Danh mục nằm ở
`2027/_data/hoc_lieu_cap_khoa.yml`. Đề, lời giải, hướng dẫn chữa, câu
sau chữa và câu kiểm lại có địa chỉ riêng. MathML hiển thị công thức tại
chỗ. Bản học sinh đặt lối vào phần chữa sau nội dung tự làm.

```powershell
python -B scripts/zo_python.py -B scripts/zo_course_site.py build --course-materials
python -B scripts/zo_python.py -B scripts/zo_course_site.py build --topics-catalog
```

Lệnh đầu kiểm liên kết trước khi ghi HTML cấp khóa. Lệnh sau cập nhật lối
vào từ trang Chuyên đề. Lối vào hiển thị trên địa chỉ loopback của PC.

Khi chủ trì duyệt đổi tên chuyên đề, cập nhật bảng tên chính thức và nguồn
QMD, dựng trang Chuyên đề bằng `build --topics-catalog`, rồi chạy
`build --topic-titles` qua cùng launcher để chiếu tên mới sang HTML
hiện hành. Đối chiếu thẻ và tiêu đề trang đích theo mã chuyên đề.

Khi chỉ sửa trang dẫn đường và ba nhánh Luyện tổng hợp, Thi thử, Ôn trước ngày thi, dùng `build --course-materials-index` qua cùng
launcher. Lệnh kiểm các đường tới D0, danh sách Chuyên đề và những học liệu đã có.
Khi thêm hoặc sửa một số học liệu, dùng `build --course-materials --page <index.qmd>`.
Lặp `--page` cho từng học liệu cần dựng. Lệnh cập nhật luôn bốn trang điều hướng. Khai báo nhánh và nhóm bài tại `2027/_data/luyen_de_va_on_cuoi.yml`. Giữ mã học liệu trong liên kết cũ và mã lỗi khi nhiều lỗi dùng cùng câu mới.

## Giới hạn và kiểm giao diện

### Hành trình của Nam

Danh sách tập nằm ở `2027/_data/hanh_trinh_cua_nam.json`. Giữ nguyên mã
`ZO-V` khi thay mã YouTube. Dùng `published` cho tập đã mở,
`scheduled` kèm `publishAt` cho tập đã có lịch và `unpublished` cho tập
chưa có lịch. Ảnh bìa gốc ở `2027/assets/video/hanh_trinh_cua_nam/`.
Các trường trạng thái và lịch lưu thông tin biên tập. Khi đã có mã YouTube,
khung video thử phát trực tiếp khi người học mở hoặc bấm Thử lại; không khóa
theo ngày giờ lưu trong hồ sơ. Trạng thái xem được chỉ được ghi nhận sau khi
YouTube báo đang phát và thời gian phát tiến lên. Mã dùng chung thuộc
`assets/js/zo_course_video_player.mjs`; kiểm hồi quy trạng thái giả lập bằng
`node scripts/zo_course_video_player_selftest.mjs` sau khi cập nhật tài nguyên.
Chạy `python -B scripts/zo_python.py -B scripts/zo_course_site.py build --nam-videos`
để cập nhật bản PC. Trang loạt và Tổng quan đọc cùng tệp JSON ở lúc mở.
Nút vào chuyên đề dùng trang thật trên cùng website, nên hoạt động khi
đường dẫn phục vụ đúng Tổng quan. Việc dựng trang loạt không phát hành chuyên đề.

### Chuẩn bị một đợt phát hành theo danh sách trang

`publish_public.yml` khai báo `course_release_pages` cho các HTML được chọn
và `course_release_held_materials` cho các nhánh luyện, thi đang chờ. Danh mục
vẫn giới thiệu đủ chuyên đề. Các URL chờ nhận một HTML thông báo tối giản
“Trang này chưa phát hành” tại chính địa chỉ cũ, có `noindex`. Khi thêm một
trang vào danh sách phát hành, gói mới sử dụng HTML thật ở địa chỉ đó.

~~~powershell
python -B scripts/zo_python.py -B scripts/zo_publish.py prepare --course-wave --candidate-dir _audit/<ten-goi>
python -B scripts/zo_python.py -B scripts/zo_publish.py validate --course-wave --candidate-dir _audit/<ten-goi>
python -B scripts/zo_python.py -B scripts/zo_publish_course_wave.py serve --candidate-dir _audit/<ten-goi> --port 8896
~~~

Mỗi gói có manifest riêng ngoài thư mục phục vụ. Bộ dựng gói lấy đúng tài
nguyên của các HTML hiện hành, đồng bộ danh sách chuyển chuyên đề từ danh
mục và sinh search/sitemap từ các trang được chọn. Cổng xuất bản toàn site
kiểm tiếp HTML, tài nguyên học liệu và đích chỉ mục thuộc nhóm chờ. Không ghi
nghiệm thu nguồn từ kết quả đóng gói.

Khi cần xác minh trên nền site đã công khai, dùng chế độ `assemble` của
`zo_publish_course_wave.py` với `--candidate-dir`, `--baseline` (cây public
hiện hành) và `--assembled-dir` (thư mục mới dưới `_audit/`). Chế độ ghép giữ
các trang ngoài phạm vi và loại tệp chờ khỏi cây ứng viên. Đây là kiểm chuẩn
bị cục bộ. Trước khi phát hành thực sự còn cần đi qua cổng nguồn, Git và
biên nhận phát hành của quy trình website.

D0 là khảo sát độc lập, không áp chu trình Kiểm tra của gói. PDF được dựng riêng theo từng biến thể và có provenance hiện hành; lớp HTML kế thừa trạng thái thật của từng bản tải. Không dựng PDF lại khi chỉ sửa HTML. Đợt phát hành hiện hành đã được giao dựng lại 49 PDF; quyền này không tự áp dụng cho các nhiệm vụ sau. Dựng HTML không commit, push hoặc xuất bản. Trước bàn giao localhost vẫn dùng prepare → quan sát trong trình duyệt ứng dụng → confirm → check theo quy trình chung.

Kiểm ít nhất: danh mục đủ D0 và bảy gói (R2-G02 có thẻ/lọc/điều hướng), Tổng quan, từng lượt Ôn lại, đáp án đóng, chặn mở hỗ trợ trong lượt Kiểm tra, quay lại vị trí gốc, Đã lưu và bố cục rộng/hẹp. Kiểm máy không thay quan sát hay nghiệm thu chủ trì.

## Chiếu nội dung trực tiếp cho R3

Năm gói R3 dùng `html_projection: current-reader-v1` trong `giao_dien/html.json`.
Sau khi Quarto chuyển QMD thành nội dung HTML và MathML, adapter giữ vùng đọc,
áp nhãn, bảng, disclosure và các cổng kiểm nguồn/DOM/tài nguyên. Module
`zo_course_reader_content.py` tạo tài liệu nội dung tối thiểu để bộ dựng hiện
hành nhận trực tiếp. Nhánh này bỏ ghép `page.html`, hero, footer và controller
của giao diện cũ. Breadcrumb và ảnh bìa tối thiểu được giữ ở lớp nội dung để
cổng kiểm bìa xác minh cùng tài sản đã khai. Giao diện cuối vẫn do `build.py`
ghi vào đúng trang trong `docs/`.

Vẫn dùng `zo_qmd.py render <QMD> --html-only` qua launcher. Quarto/Pandoc còn
đảm nhiệm chuyển đổi nội dung toán. Các gói ngoài phạm vi R3 tiếp tục dùng
nhánh tương thích hiện có. Kiểm thời gian cần đo cùng môi trường và đầu vào,
không suy tỉ lệ tiết kiệm từ việc bỏ một bước ghép trang.
