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
from functools import lru_cache
from pathlib import Path
from random import Random
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ASSETS_DIR = Path(__file__).resolve().parent / "assets"


@dataclass(frozen=True)
class Work:
    key: str
    title: str
    subtitle: str
    colors: tuple[str, str, str, str]
    genre: str
    cover_asset: str
    shelf_rank: int


WORKS = (
    Work("main", "潮汐邮局的第七封信", "THE TIDE POST", ("#f5e8ce", "#16353f", "#66a7a9", "#ed865d"), "奇幻", "cover_cafe.jpg", 10),
    Work("completed", "玻璃温室的观测日记", "GLASSHOUSE NOTES", ("#eff0d9", "#1e3f2d", "#92b578", "#edbe6e"), "日常", "cover_greenhouse.jpg", 8),
    Work("webtoon", "轨道电梯维修班", "ORBITAL SERVICE", ("#dce6fd", "#132647", "#7be3ff", "#ffd166"), "webtoon,条漫", "cover_orbital.jpg", 6),
    Work("oneshot", "雪夜列车站台", "THE WINTER PLATFORM", ("#e8eef4", "#15263d", "#7c9bb6", "#f4c97a"), "单篇", "cover_train.jpg", 9),
    Work("pdf", "灯塔守望者绘本集", "THE LIGHTKEEPER", ("#f6e6ca", "#1e2742", "#d29078", "#ffd97d"), "绘本", "cover_lighthouse.jpg", 7),
    Work("encrypted", "古书店奇谭 · 限定秘藏小册子", "THE LOCKED FOLIO", ("#eddded", "#2a1626", "#a46988", "#f2c97d"), "悬疑", "cover_bookshop.jpg", 2),
    Work("spread", "像素霓虹：赛博都市设定集", "PIXEL NEON", ("#d8d2f4", "#141229", "#9677cf", "#53f6ec"), "科幻", "cover_neon.jpg", 5),
    Work("nsfw", "午后红茶与猫咪指南", "TEA & CATS", ("#f8e1d6", "#381c29", "#dc9c8b", "#f4bd6a"), "生活", "cover_teacats.jpg", 1),
    Work("epub", "潮汐邮局外传-灯塔来信", "LETTERS FROM THE LIGHT", ("#e7e9d2", "#1b333b", "#7bad9c", "#f0c38e"), "外传", "cover_letters.jpg", 4),
)
KEPUB = Work("kepub", "云端书屋漫游笔记", "CLOUD LIBRARY", ("#ede0f2", "#2b2142", "#9b8bc7", "#fbe0c8"), "绘本", "cover_cloudlib.jpg", 3)

DEMO_ARCHIVE_PASSWORD = b"demo1234"
DATE = (2020, 1, 1, 0, 0, 0)
DOS_DATE = ((DATE[0] - 1980) << 9) | (DATE[1] << 5) | DATE[2]
PDF_DATE = "D:20200101000000Z"

BAYER_4X4 = (
    (15, 135, 45, 165),
    (195, 75, 225, 105),
    (60, 180, 30, 150),
    (240, 120, 210, 90),
)

DIALOGUES = (
    ("海风起了", "第七封信到了"),
    ("准点发车", "下一站海湾桥"),
    ("温室湿度正常", "新芽开花了"),
    ("灯塔光束稳定", "潮位正在回升"),
    ("电梯轨道锁定", "开始巡检作业"),
    ("霓虹雨夜", "信号已同步"),
)


def find_cjk_font():
    preferred = re.compile(r"lxgw|wenkai|noto.*cjk|source.?han|wenquanyi|wqy|ukai|uming|simhei|simsun", re.I)
    roots = (Path.home() / ".local/share/fonts", Path.home() / ".cache", Path("/usr/share/fonts"))
    for root in roots:
        if not root.is_dir():
            continue
        fonts = (path for path in root.rglob("*") if path.suffix.lower() in {".ttf", ".ttc", ".otf"})
        for path in sorted(fonts, key=lambda item: (not preferred.search(item.name), item)):
            try:
                font = ImageFont.truetype(str(path), 30)
                missing = bytes(font.getmask("\U0010ffff"))
                if all(bytes(font.getmask(character)) != missing for character in "潮雪灯馆"):
                    return path
            except OSError:
                continue
    return None


@lru_cache(maxsize=64)
def get_font(path_str, size):
    if path_str:
        return ImageFont.truetype(path_str, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


@lru_cache(maxsize=32)
def load_asset_image(filename: str) -> Image.Image:
    path = ASSETS_DIR / filename
    if path.is_file():
        with Image.open(path) as src:
            return src.convert("RGB")
    # Fallback gradient canvas if asset directory was stripped in minimal test envs.
    fallback = Image.new("RGB", (720, 1000), "#243b55")
    draw = ImageDraw.Draw(fallback)
    for y in range(1000):
        t = y / 999
        c = (int(36 * (1 - t) + 20 * t), int(75 * (1 - t) + 32 * t), int(112 * (1 - t) + 56 * t))
        draw.line([(0, y), (720, y)], fill=c)
    return fallback


@lru_cache(maxsize=16)
def _bayer_tile(size: tuple[int, int]) -> Image.Image:
    w, h = size
    base = Image.new("L", (4, 4))
    base.putdata([val for row in BAYER_4X4 for val in row])
    tile = Image.new("L", (max(4, w), max(4, h)))
    # Fast doubling paste in C instead of pixel loops.
    tile.paste(base, (0, 0))
    cur_w, cur_h = 4, 4
    while cur_w < w:
        step = min(cur_w, w - cur_w)
        tile.paste(tile.crop((0, 0, step, cur_h)), (cur_w, 0))
        cur_w += step
    while cur_h < h:
        step = min(cur_h, h - cur_h)
        tile.paste(tile.crop((0, 0, w, step)), (0, cur_h))
        cur_h += step
    return tile.crop((0, 0, w, h))


def to_manga_screentone(im: Image.Image) -> Image.Image:
    """Convert an illustration crop into crisp Japanese monochrome ink + 4x4 Bayer halftone screentone."""
    gray = ImageOps.autocontrast(im.convert("L"), cutoff=1)
    edges = ImageEnhance.Contrast(gray.filter(ImageFilter.FIND_EDGES)).enhance(2.4)
    bayer = _bayer_tile(gray.size)

    # Halftone dot mask: 24 where gray < bayer else 248, blended 2:1 with gray.
    diff = ImageChops.subtract(bayer, gray)
    dot_mask = diff.point(lambda d: 255 if d > 0 else 0)
    dots = Image.composite(Image.new("L", gray.size, 24), Image.new("L", gray.size, 248), dot_mask)
    toned = Image.blend(gray, dots, 1.0 / 3.0)

    # Crisp white highlights (> 224 -> 255)
    hi_mask = gray.point(lambda v: 255 if v > 224 else 0)
    toned = Image.composite(Image.new("L", gray.size, 255), toned, hi_mask)

    # Sharp dark ink contours (gray < 52 or edge > 118 -> 16)
    dark_gray = gray.point(lambda v: 255 if v < 52 else 0)
    dark_edge = edges.point(lambda e: 255 if e > 118 else 0)
    ink_mask = ImageChops.lighter(dark_gray, dark_edge)
    out = Image.composite(Image.new("L", gray.size, 16), toned, ink_mask)
    return out.convert("RGB")


def fit_text_size(draw: ImageDraw.ImageDraw, text: str, font_str: str | None, max_width: int, start_size: int, min_size: int = 14):
    size = start_size
    while size > min_size:
        font = get_font(font_str, size)
        left, _, right, _ = draw.textbbox((0, 0), text, font=font)
        if right - left <= max_width:
            return font
        size -= 2
    return get_font(font_str, min_size)


def draw_cover(work: Work, volume: int, size: tuple[int, int], font_str: str | None, oneshot: bool = False) -> Image.Image:
    """Compose a full-bleed illustrated cover with typography strictly inside safe margins."""
    width, height = size
    paper, ink, _, accent = work.colors
    art = load_asset_image(work.cover_asset)

    if width > height:
        # Wide artbook cover (e.g. spread 1800x1200) inside crisp white gallery border.
        canvas = Image.new("RGB", size, "#ffffff")
        pad = max(56, width // 26)
        inner_box = (pad, pad, width - pad, height - pad)
        iw, ih = inner_box[2] - inner_box[0], inner_box[3] - inner_box[1]
        fitted = ImageOps.fit(art, (iw, ih), method=Image.Resampling.LANCZOS)
        canvas.paste(fitted, (pad, pad))
        overlay = Image.new("RGBA", size, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        band_top = inner_box[3] - int(ih * 0.28)
        odraw.rectangle((pad, band_top, inner_box[2], inner_box[3]), fill=(14, 18, 32, 198))
        odraw.rectangle(inner_box, outline=(24, 28, 42, 255), width=4)
        canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
        draw = ImageDraw.Draw(canvas)
        safe_x = pad + 48
        max_tw = iw - 96
        title = work.title if font_str else work.subtitle
        t_font = fit_text_size(draw, title, font_str, max_tw, start_size=46, min_size=22)
        s_font = fit_text_size(draw, work.subtitle, font_str, max_tw, start_size=22, min_size=14)
        draw.text((safe_x, band_top + 28), title, font=t_font, fill="#ffffff")
        draw.text((safe_x, band_top + 96), f"{work.subtitle}  ·  ARTBOOK EDITION", font=s_font, fill=accent)
        return canvas

    # Portrait cover (720x1000 or 800x2400 webtoon episode cover)
    canvas = ImageOps.fit(art, size, method=Image.Resampling.LANCZOS).convert("RGBA")
    overlay = Image.new("RGBA", size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    # Safe inset >= 76px on 720px width so 2:3 shelf card center-crop (~27px/side) still leaves ~50px margin!
    safe_x = max(76, width // 9)
    max_tw = width - safe_x * 2
    card_bottom = height - max(58, height // 16)
    card_h = max(172, int(height * 0.185))
    card_top = card_bottom - card_h

    # Translucent dark title plate at bottom inside safe margins
    odraw.rounded_rectangle(
        (safe_x - 16, card_top, width - safe_x + 16, card_bottom),
        radius=16,
        fill=(15, 22, 36, 206),
        outline=(255, 255, 255, 76),
        width=2,
    )

    vol_badge = "ONESHOT" if oneshot or work.key in {"oneshot", "epub", "kepub"} else f"VOL.{volume:02d}"
    badge_top = max(58, height // 16)
    odraw.rounded_rectangle(
        (safe_x - 8, badge_top, safe_x + 116, badge_top + 36),
        radius=18,
        fill=(15, 22, 36, 192),
        outline=(255, 255, 255, 92),
        width=2,
    )

    canvas = Image.alpha_composite(canvas, overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)

    b_font = get_font(font_str, 17)
    draw.text((safe_x + 54, badge_top + 18), vol_badge, font=b_font, fill="#ffffff", anchor="mm")

    title = work.title if font_str else work.subtitle
    t_font = fit_text_size(draw, title, font_str, max_tw - 12, start_size=34, min_size=18)
    s_font = fit_text_size(draw, work.subtitle, font_str, max_tw - 12, start_size=17, min_size=12)

    draw.text(( width // 2, card_top + int(card_h * 0.38)), title, font=t_font, fill="#ffffff", anchor="mm")
    draw.line([(width // 2 - 56, card_top + int(card_h * 0.62)), (width // 2 + 56, card_top + int(card_h * 0.62))], fill=accent, width=2)
    draw.text((width // 2, card_top + int(card_h * 0.79)), work.subtitle, font=s_font, fill=paper, anchor="mm")
    return canvas


def draw_speech_balloon(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str, font_str: str | None):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(box, radius=min(24, (x1 - x0) // 3), fill=(255, 255, 255), outline=(20, 20, 24), width=3)
    pad = 12
    label = text if font_str else "MANGA"
    font = fit_text_size(draw, label, font_str, max(24, (x1 - x0) - pad * 2), start_size=19, min_size=12)
    draw.text(((x0 + x1) // 2, (y0 + y1) // 2), label, font=font, fill=(20, 20, 24), anchor="mm")


@lru_cache(maxsize=48)
def render_bw_manga_page(asset_a: str, asset_b: str, layout_idx: int, size: tuple[int, int], font_str: str | None) -> Image.Image:
    """Build a real multi-panel B&W screentone manga page with pure white outer scan margins."""
    width, height = size
    # Keep outer margins 100% pure #ffffff so mobile OffscreenCanvas auto-crop trims all 4 sides cleanly!
    mx = max(48, int(width * 0.075))
    my = max(48, int(height * 0.054))
    iw, ih = width - mx * 2, height - my * 2

    page = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(page)
    src_a = load_asset_image(asset_a)
    src_b = load_asset_image(asset_b)
    gutter = 14

    layouts = (
        # Layout 0: 4-panel classic Japanese tankobon page
        (
            (src_a, (0.0, 0.04, 1.0, 0.42), (0, 0, iw, int(ih * 0.30))),
            (src_a, (0.36, 0.36, 0.98, 0.74), (0, int(ih * 0.30) + gutter, int(iw * 0.56) - gutter // 2, int(ih * 0.66))),
            (src_b, (0.04, 0.26, 0.92, 0.68), (int(iw * 0.56) + gutter // 2, int(ih * 0.30) + gutter, iw, int(ih * 0.66))),
            (src_a, (0.44, 0.58, 0.98, 0.96), (0, int(ih * 0.66) + gutter, iw, ih)),
        ),
        # Layout 1: 3-panel dramatic wide cinematic cadence
        (
            (src_b, (0.08, 0.03, 0.92, 0.36), (0, 0, iw, int(ih * 0.29))),
            (src_b, (0.02, 0.28, 0.98, 0.68), (0, int(ih * 0.29) + gutter, iw, int(ih * 0.68))),
            (src_a, (0.12, 0.44, 0.88, 0.86), (0, int(ih * 0.68) + gutter, iw, ih)),
        ),
        # Layout 2: 4-panel staggered storytelling grid
        (
            (src_a, (0.04, 0.12, 0.66, 0.56), (0, 0, int(iw * 0.46) - gutter // 2, int(ih * 0.44))),
            (src_b, (0.18, 0.06, 0.94, 0.52), (int(iw * 0.46) + gutter // 2, 0, iw, int(ih * 0.44))),
            (src_b, (0.06, 0.52, 0.96, 0.88), (0, int(ih * 0.44) + gutter, iw, int(ih * 0.73))),
            (src_a, (0.20, 0.58, 0.96, 0.95), (0, int(ih * 0.73) + gutter, iw, ih)),
        ),
    )

    spec = layouts[layout_idx % len(layouts)]
    for idx, (src_im, (fx0, fy0, fx1, fy1), (px0, py0, px1, py1)) in enumerate(spec):
        sw, sh = src_im.size
        crop = src_im.crop((int(sw * fx0), int(sh * fy0), int(sw * fx1), int(sh * fy1)))
        pw, ph = max(16, px1 - px0), max(16, py1 - py0)
        fitted = ImageOps.fit(crop, (pw, ph), method=Image.Resampling.LANCZOS)
        inked = to_manga_screentone(fitted)
        page.paste(inked, (mx + px0, my + py0))
        draw.rectangle((mx + px0, my + py0, mx + px1 - 1, my + py1 - 1), outline=(18, 18, 22), width=3)

    line_a, line_b = DIALOGUES[layout_idx % len(DIALOGUES)]
    draw_speech_balloon(draw, (mx + iw - 188, my + 18, mx + iw - 18, my + 68), line_a, font_str)
    draw_speech_balloon(draw, (mx + 18, my + ih - 72, mx + 206, my + ih - 20), line_b, font_str)
    return page


@lru_cache(maxsize=16)
def render_spread_page(asset_a: str, asset_b: str, page_idx: int, size: tuple[int, int], font_str: str | None) -> Image.Image:
    """Build a wide panoramic B&W two-page spread (1800x1200) with pure white outer margins."""
    width, height = size
    pad = 68  # Guarantees (0, 0) == (255, 255, 255) for pipeline tests and crisp frame.
    iw, ih = width - pad * 2, height - pad * 2
    canvas = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(canvas)

    main_src = load_asset_image(asset_b if page_idx % 2 else asset_a)
    sub_src = load_asset_image(asset_a if page_idx % 2 else asset_b)
    sw, sh = main_src.size

    # Main panoramic hero panel spanning top 68% across both pages
    hero_h = int(ih * 0.68)
    hero_crop = main_src.crop((0, int(sh * 0.20), sw, int(sh * 0.82)))
    hero_ink = to_manga_screentone(ImageOps.fit(hero_crop, (iw, hero_h), method=Image.Resampling.LANCZOS))
    canvas.paste(hero_ink, (pad, pad))
    draw.rectangle((pad, pad, pad + iw - 1, pad + hero_h - 1), outline=(18, 18, 22), width=4)

    # Three bottom cinematic inset panels across the spread
    gutter = 16
    bot_y = pad + hero_h + gutter
    bot_h = ih - hero_h - gutter
    col_w = (iw - gutter * 2) // 3
    crops = ((0.02, 0.04, 0.90, 0.42), (0.15, 0.36, 0.92, 0.76), (0.30, 0.56, 0.98, 0.96))
    for col, (fx0, fy0, fx1, fy1) in enumerate(crops):
        x0 = pad + col * (col_w + gutter)
        x1 = pad + iw if col == 2 else x0 + col_w
        ssw, ssh = sub_src.size
        c_im = sub_src.crop((int(ssw * fx0), int(ssh * fy0), int(ssw * fx1), int(ssh * fy1)))
        inked = to_manga_screentone(ImageOps.fit(c_im, (x1 - x0, bot_h), method=Image.Resampling.LANCZOS))
        canvas.paste(inked, (x0, bot_y))
        draw.rectangle((x0, bot_y, x1 - 1, bot_y + bot_h - 1), outline=(18, 18, 22), width=4)

    line_a, line_b = DIALOGUES[page_idx % len(DIALOGUES)]
    draw_speech_balloon(draw, (pad + iw - 280, pad + 28, pad + iw - 32, pad + 92), line_a, font_str)
    draw_speech_balloon(draw, (pad + 32, pad + hero_h - 94, pad + 290, pad + hero_h - 30), line_b, font_str)
    return canvas


@lru_cache(maxsize=16)
def render_webtoon_page(asset_a: str, asset_b: str, page_idx: int, size: tuple[int, int], font_str: str | None) -> Image.Image:
    """Build a vertical full-color + inked comic strip (800x2400) for webtoon scrolling."""
    width, height = size
    canvas = Image.new("RGB", size, "#0e1526")
    draw = ImageDraw.Draw(canvas)
    src_a = load_asset_image(asset_a)
    src_b = load_asset_image(asset_b)

    mx = 52
    pw = width - mx * 2
    slices = (
        (src_a, (0.0, 0.02, 1.0, 0.44), 70, 620),
        (src_b, (0.04, 0.22, 0.96, 0.66), 770, 1450),
        (src_a, (0.08, 0.46, 0.96, 0.92), 1600, 2290),
    )
    for idx, (src, (fx0, fy0, fx1, fy1), y0, y1) in enumerate(slices):
        sw, sh = src.size
        crop = src.crop((int(sw * fx0), int(sh * fy0), int(sw * fx1), int(sh * fy1)))
        fitted = ImageOps.fit(crop, (pw, y1 - y0), method=Image.Resampling.LANCZOS)
        canvas.paste(fitted, (mx, y0))
        draw.rectangle((mx, y0, mx + pw - 1, y1 - 1), outline="#aeefff", width=3)

    line_a, line_b = DIALOGUES[(page_idx + 3) % len(DIALOGUES)]
    draw_speech_balloon(draw, (mx + pw - 250, 665, mx + pw - 24, 735), line_a, font_str)
    draw_speech_balloon(draw, (mx + 24, 1495, mx + 265, 1565), line_b, font_str)
    return canvas


def draw_page(work: Work, volume: int, page: int, size: tuple[int, int], font_path: Path | None, oneshot: bool = False) -> Image.Image:
    font_str = str(font_path) if font_path else None
    width, height = size
    if page == 1:
        return draw_cover(work, volume, (720, 1000), font_str, oneshot=oneshot).copy()

    companion = "cover_train.jpg" if work.cover_asset != "cover_train.jpg" else "cover_cafe.jpg"
    if height >= width * 2.4:
        return render_webtoon_page(work.cover_asset, companion, page + volume, size, font_str).copy()
    if width > height:
        return render_spread_page("cover_train.jpg", "cover_cafe.jpg", page + volume, size, font_str).copy()
    # Pair rich line-art covers so every B&W manga page has crisp ink linework and screentone gradients.
    ink_sources = ("cover_cafe.jpg", "cover_train.jpg")
    src_primary = work.cover_asset if work.cover_asset in ink_sources else ink_sources[(page + volume) % 2]
    src_secondary = ink_sources[1] if src_primary == ink_sources[0] else ink_sources[0]
    return render_bw_manga_page(src_primary, src_secondary, page + volume, size, font_str).copy()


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
        yield f"{page:03d}.jpg", jpeg(draw_page(work, volume, page, size, font_path, oneshot=oneshot)), ZIP_STORED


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
    cover = jpeg(draw_page(work, 1, 1, (720, 1000), font_path, oneshot=True))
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
        get_font(str(font_path), 24)  # Validate an explicit font before creating files.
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
    rank_by_key = {work.key: work.shelf_rank for work in (*WORKS, KEPUB)}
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
                    (out_dir / "cover-encrypted.jpg").write_bytes(
                        jpeg(draw_cover(work, volume, (720, 1000), str(font_path) if font_path else None))
                    )
                else:
                    write_zip(path, entries)
            records.append((work.key, work.title, volume, path.relative_to(out_dir).as_posix(), count))

    # Order modification timestamps by shelf_rank so vibrant unlocked illustrated covers
    # appear first on the bookshelf while keeping distinct, deterministic file dates.
    ordered_records = sorted(records, key=lambda item: (rank_by_key[item[0]], item[2]))
    for index, (_, _, _, relative, _) in enumerate(ordered_records):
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
