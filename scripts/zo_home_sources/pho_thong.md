# Toán phổ thông

Bản cục bộ hiện hành http://127.0.0.1:8916/docs/content/thpt/index.html

Biên tập nội dung ở `content/thpt/index.qmd`. Vị trí `<!-- course-strip -->` nhận băng gôn từ `index.qmd` ở gốc. Khi sửa băng gôn, dựng cả hai trang. Khung và tài nguyên dùng chung với trang chủ. Bộ dựng cập nhật riêng mục Phổ thông trong chỉ mục Quarto nếu có.

```powershell
python scripts/zo_python.py -B scripts/zo_home.py --build --page thpt
python scripts/zo_python.py -B scripts/zo_home.py --check --page thpt
python scripts/zo_python.py scripts/zo_html_preview.py --page docs/content/thpt/index.html --port 8916 --no-browser
```
