# Kiến tạo

Bản cục bộ hiện hành http://127.0.0.1:8916/docs/content/kien_tao/index.html

Biên tập mục lục trong `content/kien_tao/index.qmd`. Đường dẫn trong khối HTML tính từ gốc website. Giữ nguyên neo từng bài và kiểm tra liên kết sau khi dựng.

```powershell
python scripts/zo_python.py -B scripts/zo_home.py --build --page kien_tao
python scripts/zo_python.py -B scripts/zo_home.py --check --page kien_tao
python scripts/zo_python.py scripts/zo_html_preview.py --page docs/content/kien_tao/index.html --port 8916 --no-browser
```

## Giao diện bài viết

Hai bài giữ nguồn QMD và bộ dựng Quarto. Sau khi Quarto tạo HTML, `scripts/zo_home.py --post-render` áp dụng `articles.py` cho đúng bài vừa dựng. Phần đọc dùng `assets/zo_site/article.css` và `article.js`, cùng phần đầu, chân trang, điều hướng và tìm kiếm của trang chủ.

Khi chỉ thay giao diện, áp dụng cho HTML Quarto hiện có bằng hai lệnh sau. Các lệnh này không biên dịch lại nội dung hay PDF.

```powershell
python scripts/zo_python.py -B scripts/zo_home.py --build --page articles
python scripts/zo_python.py -B scripts/zo_home.py --check --page articles
```
