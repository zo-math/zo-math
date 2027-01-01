"""Keep existing Quarto outputs usable without rendering the old manuscripts."""
from pathlib import Path
import re


def remove_heading_anchor(runtime):
    runtime = runtime.replace("anchorJS.add('.anchored');", "")
    return re.sub(r"(icon: icon\r?\n    };\r?\n)[ \t]+(?=\r?\n    const isCodeAnnotation = )",
                  r"\1", runtime)


def legacy_pages(root, output, paths, check):
    import zo_share
    bundle = Path("assets/zo_site/legacy.css")
    changes = {}
    count = 0
    for path in paths:
        if path.suffix != ".html" or not path.is_relative_to(output) or not path.is_file():
            continue
        data = path.read_bytes()
        if b"assets/zo_site/site.css" in data or b"learning-format.css" in data:
            continue
        if b"quarto-html" not in data and b"zo-web-2027-gateway" not in data:
            continue
        count += 1
        # Leave headings, IDs, fragment URLs and Quarto cross-reference handlers intact.
        updated = remove_heading_anchor(data.decode("utf-8")).encode("utf-8")
        updated = updated.replace(b'title="Copy to Clipboard"', 'title="Sao chép"'.encode())
        updated = updated.replace(b'"Copied!"', '"Đã sao chép"'.encode())
        prefix = "../" * len(path.relative_to(output).parent.parts)
        link = f'<link rel="stylesheet" href="{prefix}{bundle.as_posix()}">'.encode()
        if bundle.as_posix().encode() not in updated:
            if b"</head>" not in updated:
                raise ValueError(f"Missing head in {path}")
            updated = updated.replace(b"</head>", link + b"\n</head>", 1)
        updated = zo_share.project(updated.decode('utf8'), path.relative_to(output)).encode()
        if data != updated:
            changes[path] = updated
    if count:
        for name, data in zo_share.assets().items():
            dest = output / name
            if not dest.exists() or dest.read_bytes() != data:
                changes[dest] = data
        from zo_course_site_sources.course_palette import stylesheet
        css = stylesheet(root) + b"\n" + (root / bundle).read_bytes()
        if not (output / bundle).exists() or (output / bundle).read_bytes() != css:
            changes[output / bundle] = css
    if check and changes:
        raise ValueError(f"Stale legacy interactions: {list(changes)[:4]}")
    for path, data in changes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    if count:
        print(f"Quarto and gateway: {count} pages, {len(changes)} changed files")
