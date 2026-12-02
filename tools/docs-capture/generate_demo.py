#!/usr/bin/env python3
"""Create original, reproducible library and Kobo upload fixtures."""

import argparse
import io
import os
import re
import sqlite3
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from random import Random
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from PIL import Image, ImageDraw, ImageFont


@dataclass(frozen=True)
class Work:
    key: str
    title: str
    subtitle: str
    colors: tuple[str, str, str, str]
    genre: str


WORKS = (
    Work("main", "潮汐邮局的第七封信", "THE TIDE POST", ("#f5e8ce", "#214650", "#66a7a9", "#ed865d"), "奇幻"),
    Work("completed", "玻璃温室的观测日记", "GLASSHOUSE NOTES", ("#eff0d9", "#344e3a", "#92b578", "#edbe6e"), "日常"),
    Work("webtoon", "轨道电梯维修班", "ORBITAL SERVICE", ("#dce6fd", "#29345b", "#818ed0", "#f49fae"), "webtoon,条漫"),
    Work("oneshot", "雪夜列车站台", "THE WINTER PLATFORM", ("#e8eef4", "#273c50", "#7c9bb6", "#d98768"), "单篇"),
    Work("pdf", "灯塔守望者绘本集", "THE LIGHTKEEPER", ("#f6e6ca", "#363d5c", "#d29078", "#f2bd61"), "绘本"),
    Work("encrypted", "古书店奇谭 · 限定秘藏小册子", "THE LOCKED FOLIO", ("#eddded", "#4a2744", "#a46988", "#e0a97d"), "悬疑"),
    Work("spread", "像素霓虹：赛博都市设定集", "PIXEL NEON", ("#d8d2f4", "#242040", "#9677cf", "#64d4b9"), "科幻"),
    Work("nsfw", "午后红茶与猫咪指南", "TEA & CATS", ("#f8e1d6", "#5b3444", "#dc9c8b", "#eca855"), "生活"),
    Work("epub", "潮汐邮局外传-灯塔来信", "LETTERS FROM THE LIGHT", ("#e7e9d2", "#304a45", "#7bad9c", "#d39862"), "外传"),
)
KEPUB = Work("kepub", "云端书屋漫游笔记", "CLOUD LIBRARY", ("#ede0f2", "#433560", "#9b8bc7", "#ebb7a3"), "绘本")

DEMO_ARCHIVE_PASSWORD = b"demo1234"
DATE = (2020, 1, 1, 0, 0, 0)
DOS_DATE = ((DATE[0] - 1980) << 9) | (DATE[1] << 5) | DATE[2]
PDF_DATE = "D:20200101000000Z"


def find_cjk_font():
    preferred = re.compile(r"noto.*cjk|source.?han|wenquanyi|wqy|lxgw|ukai|uming|simhei|simsun", re.I)
    for root in (Path.home() / ".local/share/fonts", Path("/usr/share/fonts")):
        fonts = (path for path in root.rglob("*") if path.suffix.lower() in {".ttf", ".ttc", ".otf"})
        for path in sorted(fonts, key=lambda path: (not preferred.search(path.name), path)):
            try:
                font = ImageFont.truetype(str(path), 30)
                missing = bytes(font.getmask("\U0010ffff"))
                if all(bytes(font.getmask(character)) != missing for character in "潮雪灯"):
                    return path
            except OSError:
                continue
    return None


def get_font(path, size):
    if path:
        return ImageFont.truetype(str(path), size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def motif(draw, box, work, seed):
    """Draw a landscape from geometric shapes in a normalized coordinate system."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    paper, ink, tone, accent = work.colors

    def coords(points):
        return [(left + x * width, top + y * height) for x, y in points]

    rng = Random(seed)
    draw.rectangle(box, fill=ink)
    for index in range(7):
        y = (index + 1) / 10
        draw.line(coords([(0.06, y), (0.94, y)]), fill=tone, width=max(1, width // 250))
    sun_x = rng.uniform(0.30, 0.72)
    draw.ellipse([*coords([(sun_x - 0.11, 0.15)]), *coords([(sun_x + 0.11, 0.43)])], fill=accent)
    if work.key in {"webtoon", "spread", "epub", "kepub"}:
        for i in range(13):
            x = 0.05 + i * 0.068
            y = rng.uniform(0.26, 0.70)
            draw.rectangle(coords([(x, y), (x + 0.047, 0.92)]), fill=tone if i % 2 else paper)
            for floor in range(3):
                offset = 0.035 + floor * 0.048
                draw.line(coords([(x + 0.011, y + offset), (x + 0.035, y + offset)]),
                          fill=ink, width=max(1, width // 120))
    elif work.key == "completed":
        # A greenhouse with benches and rows of seedlings.
        for row in range(3):
            y = 0.52 + 0.13 * row
            draw.rectangle(coords([(0.10, y), (0.90, y + 0.08)]), fill=tone)
            for col in range(8):
                x = 0.15 + 0.10 * col
                draw.ellipse(coords([(x - 0.03, y - 0.03), (x + 0.03, y + 0.02)]), fill=accent)
        for start, end in (((0.05, 1), (0.31, 0.09)), ((0.95, 1), (0.69, 0.09)),
                           ((0.31, 0.09), (0.69, 0.09)), ((0.50, 0.09), (0.50, 0.49))):
            draw.line(coords([start, end]), fill=paper, width=max(2, width // 90))
    elif work.key == "oneshot":
        # Lit train windows across a snowy platform.
        draw.polygon(coords([(0, 0.74), (1, 0.63), (1, 1), (0, 1)]), fill=paper)
        draw.rounded_rectangle(coords([(0.10, 0.43), (0.92, 0.73)]), radius=width // 25, fill=tone)
        for col in range(6):
            x = 0.17 + col * 0.12
            draw.rounded_rectangle(coords([(x, 0.49), (x + 0.075, 0.60)]),
                                   radius=width // 70, fill=accent)
        for y in (0.82, 0.91):
            draw.line(coords([(0, y), (1, y - 0.07)]), fill=ink, width=max(2, width // 85))
        for _ in range(35):
            x, y = rng.uniform(0.02, 0.98), rng.uniform(0.05, 0.76)
            draw.ellipse(coords([(x, y), (x + 0.006, y + 0.009)]), fill=paper)
    elif work.key == "encrypted":
        # A shelf of geometric book spines.
        for row in range(2):
            base = 0.53 + 0.37 * row
            draw.line(coords([(0.06, base), (0.94, base)]), fill=paper, width=max(2, width // 60))
            for col in range(9):
                x = 0.09 + 0.09 * col
                y = base - rng.uniform(0.14, 0.31)
                draw.rectangle(coords([(x, y), (x + 0.07, base - 0.02)]),
                               fill=(tone, paper, accent)[col % 3])
                draw.line(coords([(x + 0.012, y + 0.04), (x + 0.058, y + 0.04)]),
                          fill=ink, width=max(1, width // 180))
    else:
        ridge = [(i / 10, rng.uniform(0.4, 0.76)) for i in range(11)]
        draw.polygon(coords(ridge + [(1, 1), (0, 1)]), fill=tone)
        draw.polygon(coords([(0, 0.82), (0.29, 0.70), (0.64, 0.86), (1, 0.73), (1, 1), (0, 1)]), fill=paper)
        x = 0.32 + rng.random() * 0.32
        draw.polygon(coords([(x - 0.07, 0.77), (x - 0.04, 0.41), (x + 0.04, 0.41), (x + 0.07, 0.77)]), fill=ink)
        draw.polygon(coords([(x - 0.08, 0.42), (x, 0.34), (x + 0.08, 0.42)]), fill=accent)
        draw.rectangle(coords([(x - 0.018, 0.47), (x + 0.018, 0.52)]), fill=accent)
        if work.key == "nsfw":
            draw.ellipse(coords([(0.68, 0.65), (0.83, 0.83)]), fill=ink)
            for ear in (0.69, 0.78):
                draw.polygon(coords([(ear, 0.72), (ear + 0.023, 0.61), (ear + 0.044, 0.72)]), fill=ink)


def draw_page(work, volume, page, size, font_path):
    width, height = size
    paper, ink, tone, _ = work.colors
    spread = width > height
    image = Image.new("RGB", size, "#ffffff" if spread else paper)
    draw = ImageDraw.Draw(image)
    seed = sum(map(ord, work.title)) + volume * 83 + page * 31
    if page == 1:
        pad = width // (9 if spread else 12)
        title = work.title if font_path else work.subtitle
        title_size = min(width // 13, height // 12, (width - 2 * pad) // len(title))
        draw.text((pad, height * 0.09), title, font=get_font(font_path, title_size), fill=ink)
        draw.text((pad, height * 0.18), work.subtitle, font=get_font(None, width // 31), fill=ink)
        motif(draw, (pad, int(height * 0.27), width - pad, int(height * 0.84)), work, seed)
        draw.text((pad, height * 0.89), f"VOL. {volume:02d}   /   MANGAALPHA DEMO", font=get_font(None, width // 38), fill=ink)
        return image

    margin = width // (10 if spread else 16)
    band = height // 18
    columns = 2 if spread else 1
    rows = 5 if height >= width * 3 else 2
    cell_width = (width - 2 * margin) // columns
    cell_height = (height - 2 * band) // rows
    gap = min(cell_width, cell_height) // 19
    for row in range(rows):
        for col in range(columns):
            x = margin + col * cell_width + gap
            y = band + row * cell_height + gap
            right, bottom = x + cell_width - 2 * gap, y + cell_height - 2 * gap
            motif(draw, (x, y, right, bottom), work, seed + row * 16 + col)
            if (page + row + col) % 3 == 0:
                draw.rounded_rectangle((x + gap, y + gap, x + 8 * gap, y + 3 * gap),
                                       radius=gap, fill=paper, outline=tone, width=2)
                draw.line((x + 2 * gap, y + 2 * gap, x + 7 * gap, y + 2 * gap), fill=ink, width=2)
    draw.text((width - margin, height - band // 2), f"{page:02d}", anchor="rt",
              font=get_font(None, width // 38), fill=ink)
    return image


def jpeg(image):
    result = io.BytesIO()
    image.save(result, "JPEG", quality=88, optimize=True)
    return result.getvalue()


def write_zip(path, entries):
    with ZipFile(path, "w") as archive:
        for name, data, method in entries:
            archive.writestr(ZipInfo(name, DATE), data, compress_type=method)


def crc32_byte(crc, value):
    return zlib.crc32(bytes((value,)), crc ^ 0xFFFFFFFF) ^ 0xFFFFFFFF


def zipcrypto(data, password):
    first, second, third = 0x12345678, 0x23456789, 0x34567890

    def update(value):
        nonlocal first, second, third
        first = crc32_byte(first, value)
        second = ((second + (first & 0xFF)) * 134775813 + 1) & 0xFFFFFFFF
        third = crc32_byte(third, second >> 24)

    for value in password:
        update(value)
    result = bytearray()
    for value in data:
        word = (third | 2) & 0xFFFF
        result.append(value ^ (((word * (word ^ 1)) >> 8) & 0xFF))
        update(value)
    return result


def write_encrypted_zip(path, entries):
    """Write traditional ZipCrypto with stored entries and CRC verification bytes."""
    central = []
    with path.open("wb") as archive:
        for name, data, _ in entries:
            filename = name.encode("utf-8")
            crc = zlib.crc32(data)
            header = Random(name).randbytes(11) + bytes((crc >> 24,))
            encrypted = zipcrypto(header + data, DEMO_ARCHIVE_PASSWORD)
            offset = archive.tell()
            fields = (20, 0x801, ZIP_STORED, 0, DOS_DATE, crc, len(encrypted), len(data), len(filename), 0)
            archive.write(struct.pack("<4s5H3I2H", b"PK\x03\x04", *fields))
            archive.write(filename)
            archive.write(encrypted)
            central.append(struct.pack("<4s6H3I5H2I", b"PK\x01\x02", 20, *fields, 0, 0, 0, 0, offset)
                           + filename)
        offset = archive.tell()
        directory = b"".join(central)
        archive.write(directory)
        archive.write(struct.pack("<4s4H2IH", b"PK\x05\x06", 0, 0, len(central), len(central),
                                  len(directory), offset, 0))


def comic_entries(work, volume, count, size, font_path, oneshot=False):
    info = ET.Element("ComicInfo")
    fields = {
        "Series": work.title, "Title": work.title if oneshot else f"Vol.{volume:02d}",
        "Number": str(volume), "PageCount": str(count), "Genre": work.genre,
        "Summary": f"原创演示作品《{work.title}》的图文样例。",
    }
    for key, value in fields.items():
        ET.SubElement(info, key).text = value
    yield "ComicInfo.xml", ET.tostring(info, encoding="utf-8", xml_declaration=True), ZIP_DEFLATED
    for page in range(1, count + 1):
        yield f"{page:03d}.jpg", jpeg(draw_page(work, volume, page, size, font_path)), ZIP_STORED


def write_pdf(path, work, volume, count, size, font_path):
    pages = [draw_page(work, volume, page, size, font_path) for page in range(1, count + 1)]
    try:
        pages[0].save(path, format="PDF", save_all=True, append_images=pages[1:], title=work.subtitle,
                      creationDate=PDF_DATE, modDate=PDF_DATE)
    finally:
        for page in pages:
            page.close()
    # Some Pillow versions give the free object zero an out-of-range xref
    # generation. Normalize that fixed-width field without moving any offsets.
    content = path.read_bytes()
    marker = content.rfind(b"\nxref\n")
    if marker >= 0:
        start = content.index(b"\n", marker + len(b"\nxref\n")) + 1
        invalid = b"0000000000 65536 f "
        if content[start:].startswith(invalid):
            path.write_bytes(content[:start] + b"0000000000 65535 f " + content[start + len(invalid):])


def write_epub(path, work, font_path):
    title = escape(work.title)
    cover = jpeg(draw_page(work, 1, 1, (720, 1000), font_path))
    container = """<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
      <rootfiles><rootfile full-path="EPUB/content.opf" media-type="application/oebps-package+xml"/></rootfiles>
    </container>"""
    opf = f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="demo-id">
      <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
        <dc:identifier id="demo-id">urn:mangaalpha:docs:{work.key}</dc:identifier>
        <dc:title>{title}</dc:title><dc:language>zh-CN</dc:language>
        <meta property="dcterms:modified">2020-01-01T00:00:00Z</meta><meta name="cover" content="cover"/>
      </metadata>
      <manifest>
        <item id="cover" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>
        <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
        <item id="story" href="story.xhtml" media-type="application/xhtml+xml"/>
      </manifest>
      <spine><itemref idref="story"/></spine>
    </package>"""
    xhtml = '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN">'
    nav = f'{xhtml}<head><title>目录</title></head><body><nav epub:type="toc"><ol><li><a href="story.xhtml">{title}</a></li></ol></nav></body></html>'
    text = "值夜人打开窗户，把今天的最后一封信留给潮汐。"
    if work.key == "kepub":
        text = f'<span class="koboSpan" id="kobo.1.1">{text}</span>'
    story = (f'{xhtml}<head><title>{title}</title></head><body><h1>{title}</h1>'
             f'<img src="cover.jpg" alt="{title}"/><p>{text}</p></body></html>')
    write_zip(path, [
        ("mimetype", b"application/epub+zip", ZIP_STORED),
        ("META-INF/container.xml", container.encode(), ZIP_DEFLATED),
        ("EPUB/content.opf", opf.encode(), ZIP_DEFLATED),
        ("EPUB/nav.xhtml", nav.encode(), ZIP_DEFLATED),
        ("EPUB/story.xhtml", story.encode(), ZIP_DEFLATED),
        ("EPUB/cover.jpg", cover, ZIP_STORED),
    ])


def generate(out_dir, font_path=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    font_path = font_path or find_cjk_font()
    if font_path:
        get_font(font_path, 24)  # Validate an explicit font before creating files.
    else:
        print("Warning: no CJK font found; demo artwork will use Latin cover titles.")

    plans = {
        "main": (6, 8, (720, 1000), ".cbz"),
        "completed": (2, 8, (720, 1000), ".zip"),
        "webtoon": (2, 5, (800, 2400), ".cbz"),
        "oneshot": (1, 6, (720, 1000), ".cbz"),
        "pdf": (1, 8, (720, 1000), ".pdf"),
        "encrypted": (1, 8, (720, 1000), ".zip"),
        "spread": (1, 8, (1800, 1200), ".cbz"),
        "nsfw": (1, 8, (720, 1000), ".cbz"),
    }
    (out_dir / "lib-archive" / "_oneshots").mkdir(parents=True, exist_ok=True)
    records = []
    for work in (*WORKS, KEPUB):
        if work.key in {"epub", "kepub"}:
            suffix = ".epub" if work.key == "epub" else ".kepub.epub"
            path = out_dir / "kobo-uploads" / (work.title + suffix)
            path.parent.mkdir(exist_ok=True)
            write_epub(path, work, font_path)
            records.append((work.key, work.title, 1, path.relative_to(out_dir).as_posix(), 1))
            continue
        volumes, count, size, extension = plans[work.key]
        for volume in range(1, volumes + 1):
            library = "lib-archive" if work.key == "main" and volume > 4 else "lib-main"
            if work.key == "oneshot":
                path = out_dir / library / "_oneshots" / (work.title + extension)
            else:
                path = out_dir / library / work.title / f"{work.title} Vol.{volume:02d}{extension}"
            path.parent.mkdir(parents=True, exist_ok=True)
            if extension == ".pdf":
                write_pdf(path, work, volume, count, size, font_path)
            else:
                entries = comic_entries(work, volume, count, size, font_path, work.key == "oneshot")
                if work.key == "encrypted":
                    write_encrypted_zip(path, entries)
                else:
                    write_zip(path, entries)
            records.append((work.key, work.title, volume, path.relative_to(out_dir).as_posix(), count))

    # The bookshelf sorts by source modification date. Use stable, distinct
    # dates so its ordering does not depend on filesystem enumeration or scan races.
    for index, (_, _, _, relative, _) in enumerate(records):
        timestamp = 1_577_836_800 + index * 86_400
        os.utime(out_dir / relative, (timestamp, timestamp))

    connection = sqlite3.connect(out_dir / "metadata.sqlite3")
    try:
        with connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS demo_books (
                work_key TEXT NOT NULL, title TEXT NOT NULL, volume INTEGER NOT NULL,
                path TEXT NOT NULL, pages INTEGER NOT NULL, PRIMARY KEY (work_key, volume)
            )""")
            connection.executemany("INSERT OR REPLACE INTO demo_books VALUES (?, ?, ?, ?, ?)", records)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--font", type=Path, help="CJK TTF, TTC or OTF for demo artwork")
    args = parser.parse_args()
    generate(args.out_dir, args.font)


if __name__ == "__main__":
    main()
