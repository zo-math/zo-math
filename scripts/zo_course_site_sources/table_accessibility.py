"""Project table accessibility metadata without changing the typeset cells."""
import html
import re

# Only interpret the short expressions used in 2027 table labels. Never strip
# unknown TeX or infer a reading from the visible cell's rendered text.
READINGS = {
    'f_i': 'ép chỉ số i', 'c_i': 'xê chỉ số i',
    'F': 'ép hoa', 'f': 'ép thường', 'N': 'en hoa', 'n': 'en thường',
    '(P)': 'mặt phẳng P', r'\alpha': 'an pha', r'\theta': 'thê ta',
    r'\sin\alpha': 'sin an pha', r'\cos\alpha': 'cô sin an pha',
    r'\tan\alpha': 'tang an pha', r'\cot\alpha': 'cô tang an pha',
    'B': 'biến cố B', 'T': 'biến cố T',
    r'\overline B': 'biến cố đối của B', r'\overline T': 'biến cố đối của T',
    r'f\left(\frac14\right)': 'giá trị của hàm ép tại một phần tư',
    'f(1)': 'giá trị của hàm ép tại một', 'f(4)': 'giá trị của hàm ép tại bốn',
    r'(0;+\infty)': 'khoảng từ không đến dương vô cùng, không lấy không',
    r'y=a^x': 'y bằng a mũ x', r'y=\log_a x': 'y bằng lôgarit cơ số a của x',
    'a>1': 'a lớn hơn một', '0<a<1': 'a lớn hơn không và nhỏ hơn một',
    '-1': 'âm một', r'\frac{1}{4}': 'một phần tư',
    '1{,}4': 'một phẩy bốn', '1{,}41': 'một phẩy bốn một',
    '1{,}414': 'một phẩy bốn một bốn',
    r'(A;\omega;\varphi;c)': 'gồm A hoa, ô mê ga, phi và c thường',
    'f(x)': 'ép thường của x', 'F(x)': 'ép hoa của x',
    r'\int f(x)\,dx': 'của hàm ép theo biến x',
    r'\int_a^b f(x)\,dx': 'từ a đến b của hàm ép theo biến x',
}


def spoken(match):
    tex = match[1]
    if tex in READINGS:
        return READINGS[tex]
    if re.fullmatch(r'[a-z]|\d+', tex):
        return tex
    if m := re.fullmatch(r'\[(\d+);(\d+)\)', tex):
        return f'từ {m[1]} đến dưới {m[2]}'
    if m := re.fullmatch(r'(\d+)\^\\circ', tex):
        return m[1] + ' độ'
    if m := re.fullmatch(r'([OABC])\((\d+);(\d+)\)', tex):
        return f'{m[1]} có hoành độ {m[2]}, tung độ {m[3]}'
    return match[0]


LABEL = re.compile(r'(<(div|th)\b[^<>]*?\saria-label=")([^"]*\$[^"]*\$[^"]*)(")')


def project(text):
    def replace(match):
        label = html.unescape(match[3])
        if match[2] == 'th':
            # A copied whole-row label on the first header overrides its name.
            first = label.split(' · ')[0]
            if first in ('Buổi học', 'Nhóm', 'Trạng thái') and text.startswith(
                    f' scope="col">{first}</th>', match.end()):
                label = first
        label = re.sub(r'\$([^$]+)\$', spoken, label)
        if '$' in label:
            return match[0]
        label = label.replace(' · ', ', ').replace(' ;', ';')
        label = re.sub(r'\bmm\b', 'mi-li-mét', label)
        return match[1] + html.escape(label, quote=True) + match[4]
    return LABEL.sub(replace, text)
