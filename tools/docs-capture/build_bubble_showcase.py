#!/usr/bin/env python3
"""Capture & compose dual-theme (Light + Dark) Bubble Magnifier showcase & settings shots.

Uses a real MangaAlpha v4.4.0+ server binary and Playwright Chromium so the
Natural Sticker capture is genuinely produced by the live BubbleMicroUNet v1
Web Worker + Guided Filter pipeline on original zero-copyright demo artwork.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import io
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from build_hero_showcases import (
    CANVAS_H,
    CANVAS_W,
    LOGICAL_H,
    LOGICAL_W,
    add_rounded_card,
    make_gradient_bg,
)
from common import DOCS, read_json, write_json
from generate_demo import ASSETS_DIR, find_cjk_font, to_manga_screentone


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def load_font(font_path: Path | None, size: int) -> ImageFont.ImageFont:
    if font_path and font_path.is_file():
        try:
            return ImageFont.truetype(str(font_path), size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def draw_oval_tail_balloon(
    im: Image.Image,
    cx: int,
    cy: int,
    rx: int,
    ry: int,
    tail_tip: tuple[int, int],
    lines: list[str],
    font: ImageFont.ImageFont,
    vertical: bool = True,
) -> None:
    """Draw a classic manga oval balloon with a clean pointed tail and dark outline."""
    draw = ImageDraw.Draw(im)
    # Compute base of tail on the oval perimeter roughly pointing toward tail_tip
    dx = tail_tip[0] - cx
    dy = tail_tip[1] - cy
    ang = math.atan2(dy / max(ry, 1), dx / max(rx, 1))
    spread = 0.30
    p1 = (int(cx + rx * 0.88 * math.cos(ang - spread)), int(cy + ry * 0.88 * math.sin(ang - spread)))
    p2 = (int(cx + rx * 0.88 * math.cos(ang + spread)), int(cy + ry * 0.88 * math.sin(ang + spread)))

    # 1. Outer dark ink stroke (oval + perpendicular-expanded crisp tail polygon)
    stroke = 6
    draw.ellipse((cx - rx - stroke, cy - ry - stroke, cx + rx + stroke, cy + ry + stroke), fill=(16, 16, 20))
    # Expand tail sides perpendicularly so BOTH flanks and the tip have a crisp unbroken ink outline
    def offset_edge(a: tuple[int, int], b: tuple[int, int], dist: float) -> tuple[tuple[float, float], tuple[float, float]]:
        ex, ey = b[0] - a[0], b[1] - a[1]
        el = max(math.hypot(ex, ey), 1.0)
        nx, ny = -ey / el, ex / el
        # Choose outward normal pointing away from (cx, cy)
        mx, my = (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5
        if nx * (mx - cx) + ny * (my - cy) < 0:
            nx, ny = -nx, -ny
        return (a[0] + nx * dist, a[1] + ny * dist), (b[0] + nx * dist, b[1] + ny * dist)

    def line_intersect(p_a, p_b, p_c, p_d) -> tuple[float, float]:
        x1, y1 = p_a; x2, y2 = p_b; x3, y3 = p_c; x4, y4 = p_d
        denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
        if abs(denom) < 1e-6:
            return p_b
        px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
        py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
        return (px, py)

    e1a, e1b = offset_edge(p1, tail_tip, stroke + 0.5)
    e2a, e2b = offset_edge(p2, tail_tip, stroke + 0.5)
    outer_tip = line_intersect(e1a, e1b, e2a, e2b)
    # Clamp miter length so acute tips stay crisp rather than spiking too far
    tx, ty = outer_tip[0] - tail_tip[0], outer_tip[1] - tail_tip[1]
    tlen = math.hypot(tx, ty)
    if tlen > stroke * 2.4:
        outer_tip = (tail_tip[0] + tx / tlen * stroke * 2.4, tail_tip[1] + ty / tlen * stroke * 2.4)
    draw.polygon([(cx, cy), e1a, outer_tip, e2a], fill=(16, 16, 20))

    # 2. Inner crisp white fill (oval + tail interior overlapping seamlessly)
    draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(253, 253, 254))
    draw.polygon([(cx, cy), p1, tail_tip, p2], fill=(253, 253, 254))

    # 3. Crisp manga dialogue text inside
    if vertical:
        col_gap = int(getattr(font, "size", 24) * 1.32)
        char_gap = int(getattr(font, "size", 24) * 1.08)
        total_w = col_gap * (len(lines) - 1)
        start_x = cx + total_w // 2
        for ci, col_text in enumerate(lines):
            x = start_x - ci * col_gap
            col_h = char_gap * len(col_text)
            y0 = cy - col_h // 2
            for ri, ch in enumerate(col_text):
                bbox = draw.textbbox((0, 0), ch, font=font)
                cw = bbox[2] - bbox[0]
                draw.text((x - cw // 2, y0 + ri * char_gap), ch, fill=(18, 18, 22), font=font)
    else:
        line_h = int(getattr(font, "size", 24) * 1.35)
        total_h = line_h * len(lines)
        y0 = cy - total_h // 2
        for idx, text in enumerate(lines):
            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            draw.text((cx - tw // 2, y0 + idx * line_h), text, fill=(18, 18, 22), font=font)


def build_demo_bubble_page(font_path: Path | None) -> tuple[bytes, tuple[float, float]]:
    """Build a crisp 1000x1440 original zero-copyright manga page with oval+tail bubbles."""
    w, h = 1000, 1440
    margin = 52
    inner_w, inner_h = w - margin * 2, h - margin * 2
    page = Image.new("RGB", (w, h), (250, 250, 251))
    draw = ImageDraw.Draw(page)

    cafe = Image.open(ASSETS_DIR / "cover_cafe.jpg").convert("RGB")
    train = Image.open(ASSETS_DIR / "cover_train.jpg").convert("RGB")
    bookshop = Image.open(ASSETS_DIR / "cover_bookshop.jpg").convert("RGB")

    panels = [
        (cafe, (0.02, 0.05, 0.98, 0.50), (0, 0, inner_w, 420)),
        (train, (0.05, 0.16, 0.95, 0.78), (0, 442, 468, 920)),
        (bookshop, (0.12, 0.14, 0.96, 0.86), (490, 442, inner_w, 920)),
        (cafe, (0.12, 0.45, 0.96, 0.96), (0, 942, inner_w, inner_h)),
    ]
    for src_im, (fx0, fy0, fx1, fy1), (px0, py0, px1, py1) in panels:
        sw, sh = src_im.size
        crop = src_im.crop((int(sw * fx0), int(sh * fy0), int(sw * fx1), int(sh * fy1)))
        fitted = ImageOps.fit(crop, (px1 - px0, py1 - py0), method=Image.Resampling.LANCZOS)
        inked = to_manga_screentone(fitted)
        # Keep screentone mid-gray highlights below pure balloon white so only real speech bubbles pop
        inked = Image.eval(inked, lambda v: min(204, int(v * 0.78)))
        page.paste(inked, (margin + px0, margin + py0))
        draw.rectangle(
            (margin + px0, margin + py0, margin + px1 - 1, margin + py1 - 1),
            outline=(16, 16, 20),
            width=5,
        )

    f_main = load_font(font_path, 26)
    f_small = load_font(font_path, 24)

    # Upper-right bubble (compact tail cleanly inside the top panel)
    draw_oval_tail_balloon(
        page,
        cx=735,
        cy=248,
        rx=110,
        ry=126,
        tail_tip=(628, 326),
        lines=["雨越下越大了", "别忘了那封信！"],
        font=f_small,
        vertical=True,
    )

    # Hero oval+tail speech balloon (middle-left night-train panel: verified 200%-zoom razor-sharp
    # unbroken ink stroke & crisp pointed tail cutout against dark night-train bridge backdrop)
    hero_cx, hero_cy = 218, 675
    draw_oval_tail_balloon(
        page,
        cx=hero_cx,
        cy=hero_cy,
        rx=104,
        ry=132,
        tail_tip=(334, 752),
        lines=["今晚的末班车", "一定要赶上啊"],
        font=f_main,
        vertical=True,
    )

    # Third bubble on bottom cafe panel
    draw_oval_tail_balloon(
        page,
        cx=755,
        cy=1175,
        rx=122,
        ry=108,
        tail_tip=(624, 1218),
        lines=["放心吧！", "第七封信在这里"],
        font=f_small,
        vertical=False,
    )

    buf = io.BytesIO()
    page.save(buf, format="PNG", optimize=True)
    return buf.getvalue(), (hero_cx / w, hero_cy / h)


def seed_ephemeral_server(base_url: str, lib_dir: Path, password: str) -> tuple[str, str, list[dict]]:
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(cj),
    )

    def api(method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Origin": base_url}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
        with opener.open(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}

    api("POST", "/admin/api/auth/setup", {"username": "docadmin", "password": password})
    lib = api(
        "POST",
        "/admin/api/libraries",
        {"name": "示例漫画库", "providerType": "local", "rootPath": str(lib_dir), "enabled": True},
    )
    lib_id = lib["id"]
    api("POST", "/admin/api/scans", {"libraryId": lib_id})

    deadline = time.monotonic() + 30.0
    series_id = ""
    book_id = ""
    while time.monotonic() < deadline:
        s_resp = api("GET", "/api/v1/series?size=20")
        items = s_resp.get("content") or []
        if items:
            series_id = items[0]["id"]
            b_resp = api("GET", f"/api/v1/series/{series_id}/books?size=20")
            books = b_resp.get("content") or []
            if books:
                book_id = books[0]["id"]
                break
        time.sleep(0.25)
    if not series_id or not book_id:
        raise RuntimeError("Failed to scan demo bubble manga")

    # Configure single-page RTL so the hero page is large, centered, and crystal clear
    cookies = [
        {
            "name": c.name,
            "value": c.value,
            "domain": "127.0.0.1",
            "path": c.path or "/",
            "httpOnly": bool(c.has_nonstandard_attr("HttpOnly")),
            "secure": False,
        }
        for c in cj
    ]
    return series_id, book_id, cookies


PLAYWRIGHT_CAPTURE_DRIVER = r"""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

cfg = json.loads(sys.argv[1])
base = cfg["base_url"]
raw_dir = Path(cfg["raw_dir"])
series_id = cfg["series_id"]
book_id = cfg["book_id"]
cookies = cfg["cookies"]
hero_fx, hero_fy = cfg["hero_norm"]
reader_url = f"{base}/reader/series/{series_id}/book/{book_id}"

def set_bubble_prefs(page, style: str, zoom: str = "2"):
    payload = {
        "webui.reader.globalMeta": {
            "changes": {
                "webUI_readingMode": "0",
                "webUI_readingDirection": "1",
                "webUI_bubbleMagnifier": json.dumps({
                    "enabled": True,
                    "showOutlines": False,
                    "zoom": zoom,
                    "displayStyle": style,
                    "hoverToZoom": False,
                }),
            }
        }
    }
    resp = page.evaluate(
        '''async ({ url, body }) => {
            const r = await fetch(url, {
                method: 'PATCH',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
            return { status: r.status, text: await r.text() };
        }''',
        {"url": f"{base}/api/v1/client-settings/user", "body": payload},
    )
    assert resp["status"] in (200, 204), f"unexpected settings status: {resp}"

def set_theme(page, mode: str):
    page.add_init_script(f'''
        try {{
            localStorage.setItem('fk115_theme_mode', {json.dumps(mode)});
            localStorage.setItem('fk115_theme', {json.dumps(mode)});
            localStorage.setItem('mangaalpha_theme', {json.dumps(mode)});
            localStorage.setItem('suwayomi-theme-mode', {json.dumps(mode)});
            const apply = () => document.documentElement.setAttribute('data-theme', {json.dumps(mode)});
            if (document.documentElement) apply();
            else document.addEventListener('DOMContentLoaded', apply, {{ once: true }});
        }} catch (_e) {{}}
    ''')

with sync_playwright() as p:
    browser = p.chromium.launch()
    for mode in ("light", "dark"):
        # 1. Classic Card vs Natural Sticker on the exact same page/bubble (900x1080 @ 2x)
        for style, out_name in (("classic_card", f"classic_{mode}.png"), ("natural_sticker", f"natural_{mode}.png")):
            ctx = browser.new_context(
                viewport={"width": 900, "height": 1080},
                device_scale_factor=2,
                color_scheme=mode,
                locale="zh-CN",
            )
            ctx.add_cookies(cookies)
            set_theme(ctx, mode)
            page = ctx.new_page()
            page.goto(f"{base}/health", wait_until="domcontentloaded")
            set_bubble_prefs(page, style=style, zoom="2")
            page.goto(reader_url, wait_until="networkidle")
            img = page.locator('img[data-reader-page-image="true"][alt="Page #1"]').first
            img.wait_for(state="visible", timeout=20000)
            page.wait_for_function(
                "() => { const im = document.querySelector('img[data-reader-page-image=\"true\"][alt=\"Page #1\"]'); return !!(im && im.complete && im.naturalWidth > 0); }",
                timeout=15000,
            )
            page.wait_for_timeout(1400)
            # Warm bubble detection via pointermove on the hero bubble (matching real desktop use)
            box = img.bounding_box()
            assert box and box["width"] > 100 and box["height"] > 100, f"bad img box: {box}"
            click_x = box["x"] + box["width"] * hero_fx
            click_y = box["y"] + box["height"] * hero_fy
            page.mouse.move(click_x, click_y)
            page.wait_for_timeout(1500)
            page.mouse.move(click_x + 2, click_y + 2)
            page.wait_for_timeout(400)
            page.mouse.click(click_x, click_y)
            popup = page.locator(f'[data-reader-bubble-popup="true"][data-reader-bubble-style="{style}"]')
            popup.wait_for(state="visible", timeout=20000)
            if style == "natural_sticker":
                canvas = page.locator('[data-reader-bubble-sticker-canvas="true"]')
                canvas.wait_for(state="visible", timeout=20000)
                # Wait until BubbleMicroUNet v1 + GuidedFilter has genuinely painted opaque pixels into the canvas
                page.wait_for_function(
                    '''() => {
                        const c = document.querySelector('[data-reader-bubble-sticker-canvas="true"]');
                        if (!c || c.width < 40 || c.height < 40) return false;
                        const ctx = c.getContext('2d');
                        if (!ctx) return false;
                        const cx = Math.floor(c.width / 2);
                        const cy = Math.floor(c.height / 2);
                        const data = ctx.getImageData(Math.max(0, cx - 12), Math.max(0, cy - 12), 24, 24).data;
                        let maxA = 0;
                        for (let i = 3; i < data.length; i += 4) {
                            if (data[i] > maxA) maxA = data[i];
                        }
                        const style = getComputedStyle(c);
                        return maxA > 200 && parseFloat(style.opacity || '1') >= 0.99;
                    }''',
                    timeout=25000,
                )
                page.wait_for_timeout(600)
            else:
                # Wait briefly so full-page refinement counter matches natural_sticker identically
                page.wait_for_timeout(1500)
            page.screenshot(path=str(raw_dir / out_name), animations="disabled")
            ctx.close()

        # 2. Reader Bubble Settings Dialog (1440x900 @ 2x)
        sctx = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,
            color_scheme=mode,
            locale="zh-CN",
        )
        sctx.add_cookies(cookies)
        set_theme(sctx, mode)
        spage = sctx.new_page()
        spage.goto(f"{base}/health", wait_until="domcontentloaded")
        set_bubble_prefs(spage, style="natural_sticker", zoom="auto")
        spage.goto(reader_url, wait_until="networkidle")
        spage.locator('img[data-reader-page-image="true"]').first.wait_for(state="visible", timeout=20000)
        spage.wait_for_timeout(800)
        btn = spage.get_by_role("button", name=re.compile("设置|Settings"))
        if btn.count() == 0 or not btn.first.is_visible():
            spage.keyboard.press("m")
        btn.wait_for(state="visible", timeout=10000)
        btn.click()
        tab = spage.get_by_role("tab", name=re.compile("气泡|Bubble"))
        tab.wait_for(state="visible", timeout=10000)
        tab.click()
        spage.locator('input[aria-label="启用气泡放大"]').wait_for(state="attached", timeout=10000)
        spage.wait_for_timeout(500)
        spage.screenshot(path=str(raw_dir / f"settings_{mode}.png"), animations="disabled")
        sctx.close()

    browser.close()
"""


def draw_badge(
    canvas: Image.Image,
    x: int,
    y: int,
    text: str,
    font: ImageFont.ImageFont,
    bg_rgba: tuple[int, int, int, int],
    fg_rgb: tuple[int, int, int],
    border_rgba: tuple[int, int, int, int],
) -> None:
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    tb = d.textbbox((0, 0), text, font=font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = 26, 13
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    d.rounded_rectangle((x, y, x + bw, y + bh), radius=bh // 2, fill=bg_rgba, outline=border_rgba, width=2)
    d.text((x + pad_x - tb[0], y + pad_y - tb[1]), text, fill=(*fg_rgb, 255), font=font)
    canvas.alpha_composite(overlay)


def compose_bubble_compare(
    classic_png: Path,
    natural_png: Path,
    out_webp: Path,
    preview_png: Path | None,
    dark: bool,
    font_path: Path | None,
) -> None:
    if dark:
        bg = make_gradient_bg(CANVAS_W, CANVAS_H, (11, 16, 27), (19, 28, 46))
        border_l = (72, 86, 114, 235)
        border_r = (76, 148, 255, 245)
        chrome = "dark"
        sh_alpha = 158
        badge_l_bg = (30, 38, 54, 235)
        badge_l_fg = (212, 222, 240)
        badge_l_bd = (86, 102, 130, 230)
        badge_r_bg = (29, 78, 216, 240)
        badge_r_fg = (248, 250, 255)
        badge_r_bd = (96, 165, 250, 245)
    else:
        bg = make_gradient_bg(CANVAS_W, CANVAS_H, (238, 242, 248), (221, 230, 243))
        border_l = (188, 200, 220, 255)
        border_r = (59, 130, 246, 245)
        chrome = "light"
        sh_alpha = 74
        badge_l_bg = (255, 255, 255, 242)
        badge_l_fg = (51, 65, 85)
        badge_l_bd = (196, 208, 224, 255)
        badge_r_bg = (37, 99, 235, 245)
        badge_r_fg = (255, 255, 255)
        badge_r_bd = (29, 78, 216, 255)

    card_w, card_h = 1106, 1188
    top_y = 132
    left_x = 68
    right_x = CANVAS_W - 68 - card_w

    with Image.open(classic_png) as left_im, Image.open(natural_png) as right_im:
        add_rounded_card(
            bg, left_im, card_w, card_h, (left_x, top_y),
            radius=24, border_color=border_l, border_w=3,
            shadow_blur=34, shadow_alpha=sh_alpha, chrome_bar=chrome,
        )
        add_rounded_card(
            bg, right_im, card_w, card_h, (right_x, top_y),
            radius=24, border_color=border_r, border_w=4,
            shadow_blur=38, shadow_alpha=sh_alpha + 18, chrome_bar=chrome,
        )

    f_badge = load_font(font_path, 30)
    draw_badge(bg, left_x + 12, 46, "经典卡片 · 矩形浮窗", f_badge, badge_l_bg, badge_l_fg, badge_l_bd)
    draw_badge(bg, right_x + 12, 46, "v4.4.0 原位异形贴纸 · AI 沿墨线抠图浮起", f_badge, badge_r_bg, badge_r_fg, badge_r_bd)

    rgb = bg.convert("RGB")
    out_webp.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out_webp, format="WEBP", quality=88, method=6)
    print(f"Wrote {out_webp.name} ({out_webp.stat().st_size // 1024} KiB)")
    if preview_png:
        preview_png.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(preview_png, format="PNG", optimize=True)
        print(f"Wrote preview {preview_png}")


def save_settings_shot(raw_png: Path, out_webp: Path, preview_png: Path | None) -> None:
    with Image.open(raw_png) as im:
        rgb = im.convert("RGB")
        out_webp.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(out_webp, format="WEBP", quality=88, method=6)
        print(f"Wrote {out_webp.name} ({out_webp.stat().st_size // 1024} KiB)")
        if preview_png:
            preview_png.parent.mkdir(parents=True, exist_ok=True)
            rgb.save(preview_png, format="PNG", optimize=True)
            print(f"Wrote preview {preview_png}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True, help="MangaAlpha v4.4.0+ server binary")
    parser.add_argument("--playwright-python", default="playwright-python")
    parser.add_argument("--out-dir", type=Path, default=DOCS / "public/shots")
    parser.add_argument("--manifest", type=Path, default=DOCS / ".vitepress/shots-manifest.json")
    parser.add_argument("--preview-dir", type=Path, help="optional directory to save PNG previews for visual check")
    args = parser.parse_args()

    pw_exec = shutil.which(os.path.expanduser(args.playwright_python))
    if not pw_exec:
        raise FileNotFoundError(f"Playwright Python not found: {args.playwright_python}")

    font_path = find_cjk_font()
    page_png, hero_norm = build_demo_bubble_page(font_path)

    with tempfile.TemporaryDirectory(prefix="ma-bubble-showcase-") as td:
        tmp = Path(td)
        data_dir = tmp / "data"
        lib_dir = tmp / "library"
        series_dir = lib_dir / "潮汐邮局的第七封信"
        raw_dir = tmp / "raw"
        data_dir.mkdir(parents=True)
        series_dir.mkdir(parents=True)
        raw_dir.mkdir(parents=True)

        cbz_path = series_dir / "Vol 01.cbz"
        with ZipFile(cbz_path, "w", compression=ZIP_STORED) as zf:
            zf.writestr("001.png", page_png)
            zf.writestr("002.png", page_png)

        port = find_free_port()
        base_url = f"http://127.0.0.1:{port}"
        srv_log = (tmp / "server.log").open("w", encoding="utf-8")
        proc = subprocess.Popen(
            [
                str(args.binary),
                "--host", "127.0.0.1",
                "--port", str(port),
                "--data-dir", str(data_dir),
                "--no-tray",
                "--open-browser=false",
            ],
            stdout=srv_log,
            stderr=subprocess.STDOUT,
        )
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            deadline = time.monotonic() + 25.0
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f"Server exited early: {(tmp / 'server.log').read_text()}")
                try:
                    with opener.open(f"{base_url}/health", timeout=2) as resp:
                        if resp.status == 200:
                            ready = True
                            break
                except Exception:
                    pass
                time.sleep(0.2)
            if not ready:
                raise RuntimeError("Server did not become healthy in 25s")

            series_id, book_id, cookies = seed_ephemeral_server(base_url, lib_dir, "DocSmoke2026!")
            driver_cfg = json.dumps({
                "base_url": base_url,
                "raw_dir": str(raw_dir),
                "series_id": series_id,
                "book_id": book_id,
                "cookies": cookies,
                "hero_norm": list(hero_norm),
            })
            env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
            subprocess.run([pw_exec, "-c", PLAYWRIGHT_CAPTURE_DRIVER, driver_cfg], env=env, check=True)

            for mode in ("light", "dark"):
                is_dark = mode == "dark"
                compose_bubble_compare(
                    raw_dir / f"classic_{mode}.png",
                    raw_dir / f"natural_{mode}.png",
                    args.out_dir / f"showcase-bubble-sticker-{mode}.webp",
                    (args.preview_dir / f"01_bubble_compare_{mode}.png") if args.preview_dir else None,
                    dark=is_dark,
                    font_path=font_path,
                )
                save_settings_shot(
                    raw_dir / f"settings_{mode}.png",
                    args.out_dir / f"web-reader-bubble-settings-{mode}.webp",
                    (args.preview_dir / f"02_bubble_settings_{mode}.png") if args.preview_dir else None,
                )
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            srv_log.close()

    manifest = read_json(args.manifest) if args.manifest.is_file() else {}
    manifest["showcase-bubble-sticker"] = {
        "alt": "经典卡片与 v4.4.0 原位异形自然气泡贴纸对比实景",
        "caption": "左：经典卡片（矩形浮窗）；右：v4.4.0 默认自然贴纸（内置 215 KB 轻量微模型 + 导向滤波沿真实气泡轮廓原位透明浮起，并带柔和立体阴影）。",
        "dark": "/shots/showcase-bubble-sticker-dark.webp",
        "docPage": "/manual/bookshelf/web-reader",
        "height": LOGICAL_H,
        "light": "/shots/showcase-bubble-sticker-light.webp",
        "width": LOGICAL_W,
    }
    manifest["web-reader-bubble-settings"] = {
        "alt": "网页阅读器漫画气泡放大设置面板",
        "caption": "在阅读器设置「气泡」页签中可开启气泡放大、在「自然贴纸（默认）」与「经典卡片」之间切换，并按需调整放大倍数与桌面端悬停放大（默认关闭）。",
        "dark": "/shots/web-reader-bubble-settings-dark.webp",
        "docPage": "/manual/bookshelf/web-reader",
        "height": 900,
        "light": "/shots/web-reader-bubble-settings-light.webp",
        "width": 1440,
    }
    write_json(args.manifest, manifest)
    print("Updated shots-manifest.json cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
