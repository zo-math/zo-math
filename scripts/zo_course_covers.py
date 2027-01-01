"""Build the canonical SVG masters and their PNG/SVG cover formats for Ôn toán 2027."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from string import Template
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw, ImageFont
import yaml

from zo_course_site_sources import context
from zo_course_site_sources.illustrations import cover_scenes, geometry_covers
from zo_topic_art import load_registry


ROOT = context.ROOT
SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)

DESCRIPTIONS = {
    'r1_g04': 'Hai nhánh đồ thị tách bởi tiệm cận đứng và tiến sát tiệm cận xiên y = x. Hai điểm đỏ đánh dấu cực đại và cực tiểu.',
    'r2_g01': 'Khi thời gian chờ cuối tăng từ 8 lên 28 phút, trung bình tăng từ 4 lên 8 phút và trung vị vẫn là 3 phút.',
    'r2_g02': 'Hai cân đo cùng vật chuẩn 100 g, một cân đọc 103 g cả ba lần, cân kia đọc 99, 100 và 101 g.',
    'r3_g03': 'Bán kính vuông góc với tiếp tuyến đỏ tại tiếp điểm. Hai dây nét đứt cùng đi qua tiếp điểm.',
    'r3_g04': 'Hai mặt phẳng có hai điểm chung S và O. Đường đỏ SO là giao tuyến của chúng.',
    'r3_g07': 'Hai mũi tên song song nối các đỉnh tương ứng từ hình chữ nhật gốc sang hình bình hành chiếu.',
    'r3_g08': 'Hai đường a và b được thay bằng hai đường cùng phương a′ và b′ đi qua cùng một điểm. Cung đỏ cho thấy góc giữa chúng.',
    'r3_g09': 'Đường đỏ nằm ngay trên mặt sàn và vuông góc với hai vạch song song trên sàn.',
    'r3_g14': 'Hai vị trí B₁ và B₂ trên cùng tia từ A cách đều C, tạo hai tam giác với cùng cạnh AC và cùng góc A.',
    'r3_g15': 'Hai vị trí khác nhau trên elip nối về cùng hai tiêu điểm. Hai khoảng cách thay đổi nhưng tổng của chúng giữ nguyên.',
    'r3_g17': 'Nhìn từ trên, ảnh của hai đường cắt nhau tại (1; 2). Tại đó, hai điểm thật có độ cao 1 và −1 nên hai đường không cắt nhau.',
    'r4_g01': 'Sáu đầu mút mang các mã A1, A2, B2, C1, C2 và C3. Đường từ gốc đến C3 và nhãn C3 cùng màu đỏ.',
    'r4_g02': 'Hai hàng đầu cho hai thứ tự ABC và BAC. Ngoặc ở hàng dưới gom cùng ba chữ thành một nhóm.',
    'r4_g03': 'Hai hệ số 3 của tam giác Pascal dẫn đến hệ số 6.',
    'r4_g04': 'Trong 36 cặp kết quả khi gieo hai xúc xắc, sáu chấm đỏ ứng với tổng bằng 7.',
    'r4_g06': 'Cây xác suất có hai đường màu đỏ dẫn từ gốc đến biến cố B, một qua A và một qua phần bù của A.',
    'r5_g01': 'Lượng hàng vừa đạt mức 1 950 sản phẩm ở tuần 6 và lần đầu vượt mức ấy ở tuần 7.',
    'r5_g02': 'Các số hạng của cấp số cộng với hai bước tăng bằng nhau.',
    'r5_g03': 'Hai dãy cột cùng tỉ lệ đối chiếu phép cộng 10 mỗi bước với phép nhân đôi mỗi bước.',
    'r5_g05': 'Mô hình chất màu giảm từ 60 g theo lũy thừa cơ số một nửa. Mốc 6 giờ ứng với số mũ 3/2.',
    'r5_g07': 'Hai đồ thị mũ và lôgarit cùng cơ số một phần tư. Hai điểm có tọa độ (0; 1) và (1; 0) đối xứng qua đường y = x.',
    'r5_g08': 'Đồ thị mũ y = 8^x cắt mức y = 2 tại điểm có hoành độ một phần ba.',
    'r5_g09': 'Đồ thị lôgarit giảm, phần đỏ nằm trên hoặc chạm mức y = −2. Loại 1 vì đối số bằng 0. Lấy 5 vì lôgarit bằng −2.',
    'r6_g01': 'Quay 120 độ ngược chiều kim đồng hồ và 240 độ thuận chiều kim đồng hồ tới cùng một tia cuối.',
    'r6_g04': 'Mũi tên dịch đồ thị sin sang trái π/2 để đỉnh của nó trùng với đỉnh đồ thị cos.',
    'r6_g05': 'Ba nhánh của đồ thị tan tách nhau tại các tiệm cận đứng x = −π/2 và x = π/2.',
    'r6_g06': 'Mức một phần hai cắt đồ thị sin tại hai điểm, cho hai nghiệm π/6 và 5π/6 trong một chu kì.',
    'r6_g07': 'Với sin 2x = 0, giữ ba nghiệm −π/2, 0 và π/2, còn π nằm ở đầu mút mở nên bị loại.',
    'r7_g01': 'Hai đồ thị lượng nước có cùng đạo hàm, bắt đầu ở 5 và 9 lít và luôn cách nhau 4 lít.',
    'r7_g02': 'Hai tam giác nằm hai phía của trục hoành, đóng góp −1 và +4 vào tích phân.',
    'r7_g03': 'Vùng giữa đường thẳng và parabol kết thúc ở hai giao điểm, với các cận −1 và 2.',
    'r7_g04': 'Một lát cắt tròn màu đỏ có bề dày, nổi lên giữa các lát của khối tròn xoay.',
    'r7_g05': 'Vật đi 4 mét tới trước rồi lùi 1 mét. Độ dời cuối cùng là 3 mét theo chiều dương.',
    'r8_g02': 'Đường mức F = 12 cắt qua miền nghiệm. Mũi tên chỉ chiều trượt tới đường mức F = 18, vừa chạm miền tại đỉnh (2; 6).',
    'r8_g03': 'Diện tích 24 m² đạt được ở chiều rộng 6 m khi cho phép lấy mốc 6. Nếu buộc chiều rộng nhỏ hơn 6 m thì không đạt diện tích ấy.',
    'r8_g04': 'Hai đỉnh liên tiếp của đồ thị độ cao xuất hiện ở giây thứ 1 và giây thứ 5, cho chu kì 4 giây.',
    'r8_g05': 'Quy trình B đứng trước A trong từng nhóm công việc. Khi gộp hai nhóm, A đứng trước B.',
    'r8_g06': 'Bình nón có vạch đích 1,5 dm. Sau một chu kì mực nước còn dưới vạch, sau hai chu kì đã vượt vạch mà chưa tràn.',
}

REVIEW_CONCEPTS = {
    'r3_g17': ('Hai đường có ảnh chiếu cắt nhau thì có điểm chung trong không gian không?',
               'Cùng vị trí ngang (1; 2) cho hai điểm thật ở hai độ cao khác nhau.'),
    'r5_g01': ('Tuần đầu vừa đạt và tuần đầu vượt mức 1 950 có trùng nhau không?',
               'Tuần 6 nằm đúng trên đường mức. Tuần 7 là điểm đầu tiên nằm cao hơn đường ấy.'),
    'r5_g04': ('Một dãy luân phiên trên và dưới vẫn có thể có giới hạn không?',
               'Các số hạng rời rạc nằm xen kẽ hai phía và ngày càng gần mức 2.'),
    'r5_g08': ('Làm sao tìm số mũ để hàm mũ đạt đúng mức 2?',
               'Hoành độ ghi cạnh giao điểm của đồ thị và đường mức là số mũ cần tìm.'),
    'r6_g06': ('Vì sao mức một phần hai cho hai nghiệm sin trong cùng một chu kì?',
               'Hai giao điểm với đường mức cho hai góc khác nhau, ghi ngay cạnh mỗi điểm.'),
    'r7_g01': ('Vì sao cùng một đạo hàm lại cho cả một họ nguyên hàm?',
               'Hai bể nhận cùng một lượng nước nên độ chênh ban đầu 4 lít luôn được giữ.'),
    'r7_g05': ('Vì sao đi tới 4 m rồi lùi 1 m chỉ làm vị trí đổi 3 m?',
               'Cộng hai độ dời có dấu để đi từ vị trí 5 m tới 8 m.'),
    'r8_g03': ('Bỏ chiều rộng đúng 6 m thì diện tích 24 m² còn đạt được không?',
               'Cùng phương án rộng 6 m, một điều kiện cho phép lấy biên, điều kiện kia loại biên.'),
    'r8_g04': ('Đọc một chu kì giữa hai đỉnh liên tiếp như thế nào?',
               'Đồ thị độ cao lặp lại sau 4 giây. Hai đỉnh đánh dấu cùng một pha ở giây thứ 1 và giây thứ 5.'),
    'r8_g05': ('Vì sao B tốt hơn trong từng nhóm nhưng A lại tốt hơn khi gộp?',
               'Tỉ trọng hai nhóm của A và B khác nhau nên phép so gộp đảo thứ tự.'),
    'r8_g06': ('Cần bao nhiêu chu kì trọn vẹn để mực nước đạt vạch 1,5 dm?',
               'Dùng hình nón để đổi lượng nước thành chiều cao rồi kiểm mức cần đạt và sức chứa.'),
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def cover_inputs(keys, course_keys):
    requested = keys or course_keys
    if len(set(requested)) != len(requested) or set(requested) - set(course_keys):
        raise ValueError('Mã bìa không hợp lệ hoặc bị lặp.')
    for key in requested:
        binding_path = ROOT / context.BASE / 'hoc_lieu' / key / 'giao_dien/anh_bia.json'
        binding = json.loads(binding_path.read_text('utf-8'))
        if binding['package'] != key:
            raise ValueError(f'Bìa không thuộc gói {key}.')
        master = binding_path.parent.parent / binding['image']
        if digest(master) != binding['sha256']:
            raise ValueError(f'Mẫu bìa {key} không khớp hồ sơ.')
        yield key, DESCRIPTIONS.get(key, binding['alt']), master, binding['sha256']


def write_master(key, alt, target):
    if key.startswith('r3_'):
        module = geometry_covers
        name = key.removeprefix('r3_')
        scene = getattr(module, name)()
    else:
        module = cover_scenes
        name = key
        scene = cover_scenes.Scene()
        getattr(module, name)(scene)
    scene.save(target, alt)
    source = Path(module.__file__)
    return {'source': source.relative_to(ROOT).as_posix(),
            'function': name, 'source_sha256': digest(source)}


def check_vector(file):
    root = ET.parse(file).getroot()
    if root.tag != f'{{{SVG}}}svg' or root.find(f'.//{{{SVG}}}image') is not None:
        raise ValueError(f'Ảnh gốc phải là SVG vector: {file}')
    width, height = [float(value) for value in root.attrib['viewBox'].split()[2:]]
    if (width, height) != (cover_scenes.FRAME, cover_scenes.FRAME):
        raise ValueError(f'Khung SVG không theo chuẩn ảnh bìa: {file}')
    for node in root.iter():
        for name, value in node.attrib.items():
            if name.rsplit('}', 1)[-1] == 'href' and not value.startswith('#'):
                raise ValueError(f'SVG gọi tài nguyên bên ngoài: {file}')


def render_png(paths):
    inkscape = shutil.which('inkscape')
    if not inkscape:
        raise RuntimeError('Cần Inkscape để xuất PNG từ SVG.')
    # Each SVG has a different directory, so their adjacent PNGs cannot collide.
    for start in range(0, len(paths), 15):
        command = [inkscape, '--export-type=png', '--export-width=1600',
                   *map(str, paths[start:start + 15])]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace')
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
    for path in paths:
        with Image.open(path.with_suffix('.png')) as image:
            if image.mode != 'RGBA' or image.getchannel('A').getextrema()[0] != 0:
                raise ValueError(f'Ảnh PNG phải có nền trong suốt: {path}')


def variants(master, formats):
    svg = ET.parse(master).getroot()
    mask = master.with_suffix('.png')
    records = {}
    with Image.open(mask) as original:
        for ratio, size in formats.items():
            width, height = size
            svg.attrib.update(width=str(width), height=str(height), preserveAspectRatio='xMidYMid meet')
            vector = master.with_name(ratio + '.svg')
            vector.write_bytes(ET.tostring(svg, encoding='utf-8'))
            image = original.convert('RGBa')
            image.thumbnail((width, height), Image.Resampling.LANCZOS)
            frame = Image.new('RGBA', (width, height))
            frame.paste(image.convert('RGBA'), ((width-image.width)//2, (height-image.height)//2))
            raster = vector.with_suffix('.png')
            frame.save(raster, optimize=True)
            records[ratio] = dict(size=size, svg=vector.name, svg_sha256=digest(vector),
                                  png=raster.name, png_sha256=digest(raster))
    return records


def cover_sheet(keys, folder):
    for start in range(0, len(keys), 15):
        block = keys[start:start+15]
        sheet = Image.new('RGB', (1120, ((len(block)+4)//5)*190), '#E6DED1')
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.load_default(size=15)
        for index, key in enumerate(block):
            x, y = (index % 5)*224, (index // 5)*190
            draw.rounded_rectangle((x+5, y+5, x+218, y+164), radius=6, fill='white')
            with Image.open(folder / key / 'master.png') as thumb:
                thumb.thumbnail((200, 151))
                sheet.paste(thumb, (x+(224-thumb.width)//2, y+7+(151-thumb.height)//2), thumb)
            draw.text((x+12, y+168), key.upper().replace('_', '-'), fill='#3E3A35', font=font)
        sheet.save(folder / f'cover-sheet-{start//15+1}.png')


def gallery(folder, program, reports):
    strands = {item['id']: item['title'] for item in program['strands']}
    procedure = ROOT / context.HOME / '_quy_trinh'
    names = procedure / 'bang_ten_chinh_thuc_chuyen_de.md'
    topics = dict(re.findall(r'^\| (R\d+-G\d+) \| (.+?) \|$', names.read_text('utf-8'), re.M))
    groups = {}
    for key, record in reports.items():
        profile_path = procedure / 'anh_bia' / key / 'ho-so.json'
        profile = json.loads(profile_path.read_text(encoding='utf-8'))
        if profile['package'] != key or not profile['question'].strip() or not profile['idea'].strip():
            raise ValueError(f'Hồ sơ bìa thiếu hoặc lệch câu hỏi và ý tưởng: {key}')
        code = key.upper().replace('_', '-')
        group = code.split('-')[0]
        title = escape(topics[code], quote=True)
        alt = escape(record['alt'], quote=True)
        question, idea = REVIEW_CONCEPTS.get(key, (profile['question'], profile['idea']))
        groups.setdefault(group, []).append(
            f'<li><a href="{key}/master.svg">'
            f'<img src="{key}/master.svg" alt="{alt}"><span class="code">{code}</span>'
            f'<span class="topic">{title}</span></a>'
            f'<div class="cover-question" hidden><p><strong>{escape(question)}</strong></p>'
            f'<p>{escape(idea)}</p></div></li>'
        )
    sections = ''.join(
        f'<section><h2>{escape(strands[group])}</h2><ul>{"".join(items)}</ul></section>'
        for group, items in groups.items()
    )
    template = Path(__file__).with_name('zo_course_cover_review.html.in')
    (folder / 'index.html').write_text(
        Template(template.read_text(encoding='utf-8')).substitute(count=len(reports), sections=sections),
        encoding='utf-8',
    )


def build(output, keys, include_sheet):
    output = Path(output).resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError('Chọn thư mục đầu ra chưa tồn tại hoặc đang trống.')
    output.parent.mkdir(parents=True, exist_ok=True)
    registry = load_registry(ROOT)
    config = yaml.safe_load(context.DATA.read_text('utf-8'))
    program = config['program']
    inputs = list(cover_inputs(keys, program['local_topic_catalog']))
    with TemporaryDirectory(prefix='cover-build-', dir=output.parent) as temporary:
        folder = Path(temporary) / 'covers'
        masters = []
        reports = {}
        for key, alt, old, reference_hash in inputs:
            master = folder / key / 'master.svg'
            master.parent.mkdir(parents=True)
            recipe = write_master(key, alt, master)
            check_vector(master)
            masters.append(master)
            reports[key] = dict(**recipe, reference=old.relative_to(ROOT).as_posix(),
                                reference_sha256=reference_hash, svg_sha256=digest(master), alt=alt)
        render_png(masters)
        for (key, _, _, _), master in zip(inputs, masters):
            reports[key]['formats'] = variants(master, registry['formats'])
            reports[key]['png_sha256'] = digest(master.with_suffix('.png'))
        if include_sheet:
            cover_sheet(list(reports), folder)
        gallery(folder, program, reports)
        (folder / 'manifest.json').write_text(
            json.dumps({'covers': reports}, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        if output.exists():
            output.rmdir()
        folder.rename(output)
    return reports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--package', action='append')
    parser.add_argument('--sheet', action='store_true')
    args = parser.parse_args()
    try:
        reports = build(args.output, args.package, args.sheet)
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, str(error) + '\n')
    print(f'Đã dựng {len(reports)} bìa SVG và năm tỉ lệ SVG/PNG cho mỗi bìa.')


if __name__ == '__main__':
    main()
