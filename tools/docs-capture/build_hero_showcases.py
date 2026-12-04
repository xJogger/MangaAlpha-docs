#!/usr/bin/env python3
"""Build dual-theme (Light + Dark) 2x composite Hero Showcases (2400x1380 WebP + JPG).

Supports two capture modes:
1. Live server mode: ``--server-url http://127.0.0.1:25600`` (with optional ``--username`` / ``--password``)
2. Static/mock UI mode: ``--source-repo /path/to/MangaAlpha`` (serves embedded Web UI + Reader with deterministic v3.8.2 mock APIs)
"""

import argparse
import http.server
import io
import json
import os
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import urllib.parse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from common import DOCS, HERE, read_json, write_json
from generate_demo import ASSETS_DIR, find_cjk_font, to_manga_screentone

CANVAS_W, CANVAS_H = 2400, 1380
LOGICAL_W, LOGICAL_H = 1200, 690


def resolve_source_repo(explicit: Path | None) -> Path:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if env_repo := os.environ.get("MANGAALPHA_REPO"):
        candidates.append(Path(env_repo))
    repo_parent = HERE.parents[2]
    candidates.extend((repo_parent / "fake-komga-115", repo_parent / "MangaAlpha"))
    for candidate in candidates:
        if (candidate / "internal/httpserver/static/ui/app.html").is_file():
            return candidate.resolve()
    raise FileNotFoundError("Could not locate MangaAlpha source checkout; pass --source-repo or --server-url.")


def build_showcase_manga_page(src_im: Image.Image, panels: list[tuple[tuple[float, float, float, float], tuple[int, int, int, int]]],
                              inner_w: int = 720, inner_h: int = 1040, margin: int = 96) -> bytes:
    sw, sh = src_im.size
    page = Image.new("RGB", (inner_w + margin * 2, inner_h + margin * 2), (255, 255, 255))
    draw = ImageDraw.Draw(page)
    for (fx0, fy0, fx1, fy1), (px0, py0, px1, py1) in panels:
        crop = src_im.crop((int(sw * fx0), int(sh * fy0), int(sw * fx1), int(sh * fy1)))
        fitted = ImageOps.fit(crop, (px1 - px0, py1 - py0), method=Image.Resampling.LANCZOS)
        inked = to_manga_screentone(fitted)
        page.paste(inked, (margin + px0, margin + py0))
        draw.rectangle((margin + px0, margin + py0, margin + px1 - 1, margin + py1 - 1), outline=(18, 18, 22), width=4)
    buf = io.BytesIO()
    page.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def prepare_mock_media() -> tuple[dict[str, bytes], dict[int, bytes]]:
    cover_files = {
        "s1": "cover_cafe.jpg",
        "s2": "cover_train.jpg",
        "s3": "cover_bookshop.jpg",
        "s4": "cover_greenhouse.jpg",
        "s5": "cover_neon.jpg",
        "s6": "cover_teacats.jpg",
    }
    covers: dict[str, bytes] = {}
    for sid, filename in cover_files.items():
        with Image.open(ASSETS_DIR / filename) as im:
            fitted = ImageOps.fit(im.convert("RGB"), (420, 600), method=Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            fitted.save(buf, format="JPEG", quality=91, optimize=True)
            covers[sid] = buf.getvalue()

    c1_img = Image.open(ASSETS_DIR / "cover_cafe.jpg").convert("RGB")
    c2_img = Image.open(ASSETS_DIR / "cover_train.jpg").convert("RGB")
    pages = {
        1: build_showcase_manga_page(
            c1_img,
            [
                ((0.0, 0.04, 1.0, 0.44), (0, 0, 720, 310)),
                ((0.40, 0.36, 0.98, 0.74), (0, 326, 404, 676)),
                ((0.02, 0.44, 0.50, 0.78), (420, 326, 720, 676)),
                ((0.48, 0.60, 0.98, 0.98), (0, 692, 720, 1040)),
            ],
        ),
        2: build_showcase_manga_page(
            c2_img,
            [
                ((0.10, 0.03, 0.90, 0.34), (0, 0, 720, 300)),
                ((0.02, 0.28, 0.98, 0.68), (0, 316, 720, 696)),
                ((0.32, 0.60, 0.98, 0.98), (0, 712, 720, 1040)),
            ],
        ),
    }
    return covers, pages


MOCK_LIBS = [
    {"id": "lib-union", "name": "全站漫画联合库", "providerType": "union", "enabled": True, "oneshotsDirectory": False},
    {"id": "lib-smb", "name": "家庭 NAS 本地库", "providerType": "local", "enabled": True, "oneshotsDirectory": False},
    {"id": "lib-115", "name": "115 日漫珍藏库", "providerType": "115", "enabled": True, "oneshotsDirectory": False},
    {"id": "lib-wd", "name": "CloudDrive2 单篇精选", "providerType": "webdav", "webdavAccountName": "CloudDrive2", "enabled": True, "oneshotsDirectory": True},
]

MOCK_ADMIN_LIBS = [
    {
        "id": "lib-union", "name": "全站漫画联合库", "providerType": "union", "enabled": True, "oneShot": False,
        "seriesCount": 1840, "bookCount": 14620, "comicBytes": 620000000000,
        "lastScanStatus": "success", "lastScanCompletedAt": "2026-06-15T03:05:12Z",
        "metadataChainNeedsRematch": True,
        "metadataChain": [
            {"id": "bangumi", "name": "内置 Bangumi 源"},
            {"id": "src-komga", "name": "Komga 中文精校库"},
        ],
        "unionLayers": [
            {"memberLibraryId": "lib-sub1", "memberLibraryName": "家庭 NAS 本地高速层", "providerType": "local"},
            {"memberLibraryId": "lib-sub2", "memberLibraryName": "115 网盘全量归档层", "providerType": "115"},
        ],
    },
    {
        "id": "lib-sub1", "name": "家庭 NAS 本地高速层", "providerType": "local", "enabled": True, "oneShot": False,
        "rootPath": "/manga/series-local", "unionParentId": "lib-union", "unionParentName": "全站漫画联合库", "unionPriority": 0,
        "seriesCount": 620, "bookCount": 4950, "comicBytes": 210000000000,
        "lastScanStatus": "success", "lastScanCompletedAt": "2026-06-15T03:01:10Z",
    },
    {
        "id": "lib-sub2", "name": "115 网盘全量归档层", "providerType": "115", "enabled": True, "oneShot": False,
        "rootCid": "2938475610293847", "unionParentId": "lib-union", "unionParentName": "全站漫画联合库", "unionPriority": 1,
        "seriesCount": 1720, "bookCount": 13840, "comicBytes": 580000000000,
        "lastScanStatus": "success", "lastScanCompletedAt": "2026-06-14T20:10:00Z",
    },
    {
        "id": "lib-wd", "name": "CloudDrive2 单篇精选", "providerType": "webdav", "webdavAccountName": "CloudDrive2",
        "rootPath": "/Comics/Oneshots", "enabled": True, "oneShot": True,
        "seriesCount": 312, "bookCount": 312, "comicBytes": 24000000000,
        "lastScanStatus": "success", "lastScanCompletedAt": "2026-06-15T01:00:00Z",
        "metadataChain": [{"id": "src-meta2", "name": "漫画百科 v2 离线包"}, {"id": "bangumi", "name": "内置 Bangumi 源"}],
    },
]

MOCK_SERIES = [
    {
        "id": "s1", "libraryId": "lib-union", "name": "[海野晴][潮汐邮局的第七封信][14卷完结]",
        "booksCount": 14, "booksUnreadCount": 5, "booksReadCount": 8, "booksInProgressCount": 1,
        "oneshot": False, "bgmSubjectId": 10001, "bgmScore": 9.1,
        "metadata": {"title": "潮汐邮局的第七封信", "status": "ENDED", "publisher": "青空社", "genres": ["奇幻", "治愈", "日常"]},
    },
    {
        "id": "s2", "libraryId": "lib-115", "name": "[星川遥][雪夜列车站台][完全版]",
        "booksCount": 8, "booksUnreadCount": 4, "booksReadCount": 3, "booksInProgressCount": 1,
        "oneshot": False, "bgmSubjectId": 10002, "bgmScore": 8.9,
        "metadata": {"title": "雪夜列车站台", "status": "ENDED", "publisher": "银河文库", "genres": ["奇幻", "治愈"]},
    },
    {
        "id": "s4", "libraryId": "lib-union", "name": "[天宫翠][玻璃温室的观测日记]",
        "booksCount": 6, "booksUnreadCount": 6, "booksReadCount": 0, "booksInProgressCount": 0,
        "oneshot": False, "bgmSubjectId": 10004, "bgmScore": 8.8,
        "metadata": {"title": "玻璃温室的观测日记", "status": "ONGOING", "publisher": "白昼书房", "genres": ["日常", "植物"]},
    },
    {
        "id": "s5", "libraryId": "lib-115", "name": "[宵月铃][像素霓虹：赛博都市设定集]",
        "booksCount": 9, "booksUnreadCount": 9, "booksReadCount": 0, "booksInProgressCount": 0,
        "oneshot": False, "bgmSubjectId": 10005, "bgmScore": 8.7,
        "metadata": {"title": "像素霓虹：赛博都市设定集", "status": "ONGOING", "publisher": "琥珀社", "genres": ["科幻", "画集"]},
    },
    {
        "id": "s3", "libraryId": "lib-smb", "name": "[森下麦][古书店奇谭][12卷]",
        "booksCount": 12, "booksUnreadCount": 0, "booksReadCount": 12, "booksInProgressCount": 0,
        "oneshot": False, "bgmSubjectId": 10003, "bgmScore": 9.0,
        "metadata": {"title": "古书店奇谭", "status": "ENDED", "publisher": "晨风出版", "genres": ["悬疑", "奇幻"]},
    },
    {
        "id": "s6", "libraryId": "lib-wd", "name": "[秋山枫][红叶站台来信][全一册]",
        "booksCount": 1, "booksUnreadCount": 1, "booksReadCount": 0, "booksInProgressCount": 0,
        "oneshot": True, "bgmSubjectId": 10006, "bgmScore": 8.6,
        "metadata": {"title": "红叶站台来信", "status": "ENDED", "publisher": "山岚社", "genres": ["短篇", "治愈"]},
    },
]

MOCK_CONTINUE = [
    {
        "id": "b1", "seriesId": "s1", "libraryId": "lib-union", "seriesTitle": "潮汐邮局的第七封信",
        "name": "潮汐邮局的第七封信 Vol.09.cbz", "number": 9, "size": "184.2 MiB",
        "media": {"pagesCount": 208}, "metadata": {"title": "Vol.09 潮汐与夏风", "numberSort": 9},
        "readProgress": {"page": 84, "completed": False, "readDate": "2026-06-15T12:15:00Z"},
    },
    {
        "id": "b2", "seriesId": "s2", "libraryId": "lib-115", "seriesTitle": "雪夜列车站台",
        "name": "雪夜列车站台 Vol.04.cbz", "number": 4, "size": "210.5 MiB",
        "media": {"pagesCount": 240}, "metadata": {"title": "Vol.04 终末高架桥", "numberSort": 4},
        "readProgress": {"page": 132, "completed": False, "readDate": "2026-06-15T09:30:00Z"},
    },
    {
        "id": "b6", "seriesId": "s6", "libraryId": "lib-wd", "seriesTitle": "红叶站台来信",
        "name": "红叶站台来信 全一册.cbz", "number": 1, "size": "152.0 MiB",
        "media": {"pagesCount": 196}, "metadata": {"title": "红叶站台来信 全一册", "numberSort": 1},
        "readProgress": {"page": 68, "completed": False, "readDate": "2026-06-15T07:20:00Z"},
    },
]

MOCK_HISTORY = [
    MOCK_CONTINUE[0],
    {
        "id": "b1_prev", "seriesId": "s1", "libraryId": "lib-union", "seriesTitle": "潮汐邮局的第七封信",
        "name": "潮汐邮局的第七封信 Vol.08.cbz", "number": 8, "size": "178.0 MiB",
        "media": {"pagesCount": 216}, "metadata": {"title": "Vol.08 夕阳海岸线", "numberSort": 8},
        "readProgress": {"page": 216, "completed": True, "readDate": "2026-06-15T10:40:00Z"},
    },
    MOCK_CONTINUE[1],
    {
        "id": "b3_12", "seriesId": "s3", "libraryId": "lib-smb", "seriesTitle": "古书店奇谭",
        "name": "古书店奇谭 Vol.12.cbz", "number": 12, "size": "165.4 MiB",
        "media": {"pagesCount": 224}, "metadata": {"title": "Vol.12 秘藏终章", "numberSort": 12},
        "readProgress": {"page": 224, "completed": True, "readDate": "2026-06-14T14:32:00Z"},
    },
    {
        "id": "b3_11", "seriesId": "s3", "libraryId": "lib-smb", "seriesTitle": "古书店奇谭",
        "name": "古书店奇谭 Vol.11.cbz", "number": 11, "size": "159.0 MiB",
        "media": {"pagesCount": 196}, "metadata": {"title": "Vol.11 琥珀书签", "numberSort": 11},
        "readProgress": {"page": 196, "completed": True, "readDate": "2026-06-14T12:18:00Z"},
    },
]


def mock_api_json(path: str, query: dict):
    from datetime import datetime, timedelta
    now = datetime.now()
    today_key = now.strftime("%Y-%m-%d")
    yest_key = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    if path == "/admin/api/auth/status":
        return {
            "claimed": True, "authenticated": True, "userId": "u-admin", "username": "admin",
            "role": "admin", "isAdmin": True, "allowNsfw": True, "showNsfw": False,
            "allLibraries": True, "version": "", "codename": "",
        }
    if path in ("/api/v2/users/me", "/api/v1/users/me"):
        return {"id": "u-admin", "email": "admin", "roles": ["ROLE_ADMIN", "ROLE_USER"]}
    if path == "/api/v1/client-settings/user/list":
        return {}
    if path == "/api/v1/libraries":
        return MOCK_LIBS
    if path in ("/api/v1/series", "/admin/api/bookshelf/series"):
        return {"content": MOCK_SERIES, "totalElements": 2152, "totalPages": 60}
    if path == "/admin/api/bookshelf/continue-reading":
        return {"content": MOCK_CONTINUE, "totalElements": 3, "totalPages": 1}
    if path == "/admin/api/bookshelf/history":
        return {
            "content": [
                {"dayKey": today_key, "groupKey": "s1", "seriesTitle": "潮汐邮局的第七封信", "primary": MOCK_HISTORY[0], "others": [MOCK_HISTORY[1]]},
                {"dayKey": today_key, "groupKey": "s2", "seriesTitle": "雪夜列车站台", "primary": MOCK_HISTORY[2], "others": []},
                {"dayKey": yest_key, "groupKey": "s3", "seriesTitle": "古书店奇谭", "primary": MOCK_HISTORY[3], "others": [MOCK_HISTORY[4]]},
            ],
            "totalBooks": 48,
            "totalElements": 3,
            "totalPages": 1,
        }
    if path == "/api/v1/series/s1":
        return MOCK_SERIES[0]
    if path == "/api/v1/books/b1":
        return {
            "id": "b1", "seriesId": "s1", "libraryId": "lib-union", "name": "潮汐邮局的第七封信 Vol.09.cbz",
            "number": 1, "media": {"pagesCount": 4},
            "metadata": {"title": "Vol.09 潮汐与夏风", "numberSort": 1},
            "readProgress": {"page": 1, "completed": False},
        }
    if path == "/api/v1/series/s1/books":
        return {
            "content": [
                {
                    "id": "b1", "seriesId": "s1", "name": "潮汐邮局的第七封信 Vol.09.cbz", "number": 1,
                    "media": {"pagesCount": 4},
                    "metadata": {"title": "Vol.09 潮汐与夏风", "numberSort": 1},
                    "readProgress": {"page": 1, "completed": False},
                }
            ]
        }
    if path == "/api/v1/books/b1/pages":
        return [{"number": 1}, {"number": 2}, {"number": 3}, {"number": 4}]
    if path.startswith("/api/v1/books/b1/load-status"):
        return {"active": False, "bookId": "b1", "stage": "ready"}
    if path == "/api/v1/books":
        statuses = query.get("read_status", [])
        if "IN_PROGRESS" in statuses and "READ" in statuses:
            return {"content": MOCK_HISTORY, "totalElements": 48, "totalPages": 1}
        return {"content": MOCK_CONTINUE, "totalElements": 3, "totalPages": 1}
    if path == "/admin/api/update":
        return {"currentVersion": "v3.8.2", "latestVersion": "v3.8.2", "hasUpdate": False, "dismissed": False, "autoCheckEnabled": True}
    if path == "/admin/api/libraries":
        return MOCK_ADMIN_LIBS
    if path == "/admin/api/webdav-accounts":
        return [{"id": "wd1", "name": "CloudDrive2", "baseUrl": "http://192.0.2.10:19798/dav", "username": "reader", "ratePerSecond": 3}]
    if path == "/admin/api/schedules":
        return {"timezone": "Asia/Shanghai", "schedules": {"lib-union": {"enabled": True, "frequency": "daily", "timeOfDay": "03:00"}}}
    if path == "/admin/api/bangumi/status":
        return {
            "totalSeries": 2152, "matchedCount": 2038, "pendingCount": 0, "unmatchedCount": 114,
            "nsfwCount": 42, "showNsfw": False, "proxyUrl": "",
            "archiveSource": {"source": "zh_cn", "customUrl": "", "metaUrl": "https://raw.githubusercontent.com/xJogger/bangumi-archive-zh/main/aux/latest.json"},
            "archiveSchedule": {"enabled": True, "frequency": "weekly", "dayOfWeek": 4, "timeOfDay": "06:00", "nextRunAt": "2026-06-18T06:00:00+08:00"},
            "archive": {"ready": True, "subjectCount": 184200, "dumpName": "dump-2026-06-12.zh.zip", "importedAt": "2026-06-15T04:12:00Z", "lastSyncAt": "2026-06-15T04:15:00Z", "lastSyncUpdatedSeries": 124},
        }
    if path in ("/admin/api/ext-meta/overview", "/admin/api/metadata/overview"):
        return {
            "archive": {"ready": True, "subjectCount": 184200},
            "repos": [{"id": "r1", "name": "MangaAlpha 社区元数据仓库", "url": "https://malpha.cc/meta/repo.json", "enabled": True}],
            "sources": [
                {"id": "src-komga", "name": "Komga 中文精校库", "kind": "offline_sqlite", "schema": "komga_sqlite_v1", "enabled": True, "ready": True, "entryCount": 48600},
                {"id": "src-meta2", "name": "漫画百科 v2 离线包", "kind": "offline_sqlite", "schema": "mangaalpha_meta_v2", "enabled": True, "ready": True, "entryCount": 92400},
                {"id": "src-map", "name": "社区脱敏映射包", "kind": "mapping_pack", "schema": "mangaalpha_mapping_v1", "enabled": True, "ready": True, "entryCount": 12800},
            ],
            "libraryChains": {
                "lib-union": ["bangumi", "src-komga"],
                "lib-wd": ["src-meta2", "bangumi"],
            },
            "libraryChainStates": {
                "lib-union": {"needsRematch": True},
                "lib-wd": {"needsRematch": False},
            },
        }
    if path == "/admin/api/bangumi/runs":
        return [
            {"id": "ext_1", "libraryName": "全站漫画联合库", "mode": "incremental", "status": "completed", "processedSeries": 124, "totalSeries": 124, "matchedCount": 118, "unmatchedCount": 6, "skippedCount": 0, "startedAt": "2026-06-15T03:05:00Z"},
        ]
    return {}


def start_mock_server(source_repo: Path, font_path: Path | None):
    ui_dir = source_repo / "internal/httpserver/static/ui"
    reader_dist = source_repo / "internal/httpserver/static/reader_dist"
    covers, pages = prepare_mock_media()
    font_bytes = font_path.read_bytes() if font_path and font_path.is_file() else b""

    class MockHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_PATCH(self):
            length = int(self.headers.get("Content-Length", "0"))
            if length > 0:
                self.rfile.read(length)
            self.send_response(204)
            self.end_headers()

        def do_POST(self):
            self.do_PATCH()

        def _send(self, body: bytes, content_type: str):
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("X-FK115-User-Id", "u-admin")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            p = parsed.path
            if p == "/__showcase_font" and font_bytes:
                return self._send(font_bytes, "font/ttf")
            if p.startswith("/ui/"):
                fp = ui_dir / p[4:]
                if fp.is_file():
                    ct = {".css": "text/css; charset=utf-8", ".js": "application/javascript; charset=utf-8",
                          ".png": "image/png", ".woff2": "font/woff2"}.get(fp.suffix, "application/octet-stream")
                    return self._send(fp.read_bytes(), ct)
            if p.startswith("/reader/"):
                rel = p[len("/reader/"):]
                fp = reader_dist / rel
                if not fp.is_file():
                    fp = reader_dist / "index.html"
                ct = {".js": "application/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                      ".html": "text/html; charset=utf-8", ".png": "image/png", ".json": "application/json",
                      ".svg": "image/svg+xml"}.get(fp.suffix, "application/octet-stream")
                return self._send(fp.read_bytes(), ct)
            if "/pages/" in p:
                pg = int(p.rsplit("/", 1)[-1])
                return self._send(pages[1 if pg % 2 == 1 else 2], "image/png")
            if p.endswith("/thumbnail"):
                sid = "s1"
                for key in ("s1", "s2", "s3", "s4", "s5", "s6"):
                    if f"/{key}/" in p:
                        sid = key
                        break
                for bk, mapped in (("b1", "s1"), ("b1_prev", "s1"), ("b2", "s2"), ("b3_12", "s3"), ("b3_11", "s3"), ("b6", "s6")):
                    if f"/{bk}/" in p:
                        sid = mapped
                        break
                return self._send(covers[sid], "image/jpeg")
            if p.startswith("/api/") or p.startswith("/admin/api/"):
                payload = json.dumps(mock_api_json(p, urllib.parse.parse_qs(parsed.query)), ensure_ascii=False).encode("utf-8")
                return self._send(payload, "application/json; charset=utf-8")
            return self._send((ui_dir / "app.html").read_bytes(), "text/html; charset=utf-8")

    class ReusableTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    httpd = ReusableTCPServer(("127.0.0.1", 0), MockHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


PLAYWRIGHT_DRIVER = r"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

cfg = json.loads(sys.argv[1])
base = cfg["base_url"].rstrip("/")
raw_dir = Path(cfg["raw_dir"])
has_font = cfg["has_font"]
username = cfg.get("username")
password = cfg.get("password")

FONT_CSS = '''
@font-face {
  font-family: 'ShowcaseCJK';
  src: url('/__showcase_font');
  font-weight: 100 900;
  font-style: normal;
}
html, body, button, input, select, textarea {
  font-family: 'ShowcaseCJK', sans-serif !important;
}
'''

def apply_font(page):
    if has_font:
        page.add_style_tag(content=FONT_CSS)
        page.evaluate("document.fonts.ready")

def theme_init_script(mode):
    return f'''
      localStorage.setItem('fk115_theme_mode', {json.dumps(mode)});
      if (document.documentElement) document.documentElement.setAttribute('data-theme', {json.dumps(mode)});
      else document.addEventListener('DOMContentLoaded', () => document.documentElement.setAttribute('data-theme', {json.dumps(mode)}), {{once: true}});
    '''

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, args=["--no-proxy-server", "--disable-background-networking"])
    storage_state = None

    if username and password:
        auth_ctx = browser.new_context(base_url=base)
        resp = auth_ctx.request.post("/admin/api/auth/login", data={"username": username, "password": password, "remember": True})
        if not resp.ok:
            raise RuntimeError(f"Login failed with HTTP {resp.status}")
        storage_state = auth_ctx.storage_state()
        auth_ctx.close()

    # Resolve first readable book if running against live server without static s1/b1 IDs
    probe_ctx = browser.new_context(base_url=base, storage_state=storage_state)
    series_resp = probe_ctx.request.get("/api/v1/series?size=20")
    reader_route = "/reader/series/s1/book/b1?page=1"
    if series_resp.ok:
        items = series_resp.json().get("content", [])
        if items and not any(it.get("id") == "s1" for it in items):
            sid = items[0]["id"]
            b_resp = probe_ctx.request.get(f"/api/v1/series/{sid}/books?size=10&sort=metadata.numberSort,asc")
            if b_resp.ok and b_resp.json().get("content"):
                bid = b_resp.json()["content"][0]["id"]
                reader_route = f"/reader/series/{sid}/book/{bid}?page=2"
    probe_ctx.close()

    for mode in ("light", "dark"):
        # Desktop captures (1280x800 @ 2x = 2560x1600)
        dctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=2,
                                   color_scheme=mode, locale="zh-CN", storage_state=storage_state)
        dctx.add_init_script(theme_init_script(mode))
        dpage = dctx.new_page()

        dpage.goto(f"{base}/", wait_until="networkidle")
        apply_font(dpage)
        dpage.wait_for_timeout(450)
        dpage.screenshot(path=str(raw_dir / f"desk_home_{mode}.png"), animations="disabled")

        dpage.goto(f"{base}/admin?tab=libraries", wait_until="networkidle")
        apply_font(dpage)
        dpage.add_style_tag(content="#admin-update-banner { display: none !important; }")
        dpage.wait_for_timeout(350)
        toggle = dpage.locator("button[data-union-toggle]")
        if toggle.count() > 0:
            toggle.first.click()
            dpage.wait_for_timeout(250)
        dpage.evaluate('''() => {
            const heads = [...document.querySelectorAll('.card h3')];
            const target = heads.find(h => h.textContent.includes('已配置书库'));
            if (target) {
                target.closest('.card').scrollIntoView({block: 'start'});
                window.scrollBy(0, -76);
            }
        }''')
        # Open the v3.8.2 per-library [刮削 ▾] menu on the bottom card so it doesn't cover union sub-libraries
        scrape_menus = dpage.locator("details.lib-more-menu > summary")
        if scrape_menus.count() > 1:
            scrape_menus.last.click()
            dpage.wait_for_timeout(200)
        elif scrape_menus.count() == 1:
            scrape_menus.first.click()
            dpage.wait_for_timeout(200)
        dpage.evaluate('''() => {
            const openPanel = document.querySelector('details.lib-more-menu[open] .lib-more-panel');
            if (openPanel) {
                const rect = openPanel.getBoundingClientRect();
                if (rect.bottom > window.innerHeight - 16) {
                    window.scrollBy(0, rect.bottom - (window.innerHeight - 18));
                }
            }
        }''')
        dpage.wait_for_timeout(200)
        dpage.screenshot(path=str(raw_dir / f"desk_admin_{mode}.png"), animations="disabled")
        dctx.close()

        # Mobile captures (393x830 @ 2x = 786x1660)
        mctx = browser.new_context(viewport={"width": 393, "height": 830}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True, color_scheme=mode, locale="zh-CN",
                                   storage_state=storage_state)
        mctx.add_init_script(theme_init_script(mode))
        mpage = mctx.new_page()

        mpage.goto(f"{base}/history", wait_until="networkidle")
        apply_font(mpage)
        mpage.wait_for_timeout(400)
        hist_toggle = mpage.locator("button[data-hist-toggle]")
        if hist_toggle.count() > 0:
            hist_toggle.first.click()
            mpage.wait_for_timeout(250)
        mpage.screenshot(path=str(raw_dir / f"mob_history_{mode}.png"), animations="disabled")

        mpage.goto(f"{base}/admin?tab=bangumi", wait_until="networkidle")
        apply_font(mpage)
        mpage.add_style_tag(content="#admin-update-banner { display: none !important; }")
        mpage.wait_for_timeout(400)
        mpage.evaluate('''() => {
            const heads = [...document.querySelectorAll('.card h3')];
            const target = heads.find(h => h.textContent.includes('Bangumi 离线索引库'));
            if (target) {
                target.closest('.card').scrollIntoView({block: 'start'});
                window.scrollBy(0, -14);
            }
        }''')
        mpage.wait_for_timeout(250)
        mpage.screenshot(path=str(raw_dir / f"mob_admin_{mode}.png"), animations="disabled")
        mctx.close()

        # Reader captures (Desktop double-page RTL + Mobile auto-cropped single page)
        rdctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=2,
                                    color_scheme=mode, locale="zh-CN", storage_state=storage_state)
        rdctx.add_init_script(theme_init_script(mode))
        rdpage = rdctx.new_page()
        rdpage.goto(f"{base}{reader_route}", wait_until="networkidle")
        rdpage.wait_for_timeout(1500)
        rdpage.screenshot(path=str(raw_dir / f"desk_reader_{mode}.png"), animations="disabled")
        rdctx.close()

        rmctx = browser.new_context(viewport={"width": 393, "height": 830}, device_scale_factor=2,
                                    is_mobile=True, has_touch=True, color_scheme=mode, locale="zh-CN",
                                    storage_state=storage_state)
        rmctx.add_init_script(theme_init_script(mode))
        rmpage = rmctx.new_page()
        rmpage.goto(f"{base}{reader_route}", wait_until="networkidle")
        rmpage.wait_for_timeout(2000)
        rmpage.screenshot(path=str(raw_dir / f"mob_reader_{mode}.png"), animations="disabled")
        rmctx.close()

    browser.close()
"""


def make_gradient_bg(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    bg = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(bg)
    for y in range(h):
        t = y / max(1, h - 1)
        color = tuple(int(top_rgb[i] * (1 - t) + bot_rgb[i] * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=color)
    return bg.convert("RGBA")


def add_rounded_card(canvas: Image.Image, img: Image.Image, target_w: int, target_h: int, pos: tuple[int, int],
                     radius: int, border_color: tuple[int, int, int, int], border_w: int = 3,
                     shadow_blur: int = 36, shadow_alpha: int = 96, chrome_bar: str | None = None):
    im = img.convert("RGB")
    if chrome_bar:
        bar_h = 50
        inner_h = target_h - bar_h
        im = im.resize((target_w, inner_h), Image.Resampling.LANCZOS)
        bar_bg = (243, 246, 251) if chrome_bar == "light" else (24, 29, 40)
        framed = Image.new("RGB", (target_w, target_h), bar_bg)
        d = ImageDraw.Draw(framed)
        for i, dc in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
            cx = 28 + i * 26
            d.ellipse((cx - 7, bar_h // 2 - 7, cx + 7, bar_h // 2 + 7), fill=dc)
        sep = (221, 228, 238) if chrome_bar == "light" else (46, 54, 70)
        d.line([(0, bar_h - 1), (target_w, bar_h - 1)], fill=sep, width=2)
        framed.paste(im, (0, bar_h))
        im = framed
    else:
        im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)

    mask = Image.new("L", (target_w, target_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, target_w - 1, target_h - 1), radius=radius, fill=255)

    pad = shadow_blur * 2 + 18
    sh = Image.new("RGBA", (target_w + pad * 2, target_h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        (pad, pad + 14, pad + target_w - 1, pad + target_h + 13),
        radius=radius,
        fill=(8, 13, 24, shadow_alpha),
    )
    sh = sh.filter(ImageFilter.GaussianBlur(shadow_blur))
    canvas.alpha_composite(sh, (pos[0] - pad, pos[1] - pad))

    card = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
    card.paste(im.convert("RGBA"), (0, 0), mask)
    if border_w > 0:
        ImageDraw.Draw(card).rounded_rectangle(
            (0, 0, target_w - 1, target_h - 1),
            radius=radius,
            outline=border_color,
            width=border_w,
        )
    canvas.alpha_composite(card, pos)


def compose_showcase(desktop_png: Path, mobile_png: Path, out_webp: Path, out_jpg: Path | None, dark: bool):
    if dark:
        # Deep #0b101b -> #131c2e dark page backdrop
        bg = make_gradient_bg(CANVAS_W, CANVAS_H, (11, 16, 27), (19, 28, 46))
        border_desk = (66, 80, 106, 235)
        border_mob = (92, 108, 138, 240)
        chrome = "dark"
        sh_alpha = 158
        bezel_fill = (20, 25, 36)
    else:
        # Clean #eef2f8 -> #dde6f3 light page backdrop
        bg = make_gradient_bg(CANVAS_W, CANVAS_H, (238, 242, 248), (221, 230, 243))
        border_desk = (194, 206, 224, 255)
        border_mob = (38, 46, 62, 255)
        chrome = "light"
        sh_alpha = 74
        bezel_fill = (26, 31, 42)

    with Image.open(desktop_png) as desk, Image.open(mobile_png) as mob:
        # 2x geometry (1.5x of 1600x920 -> 2400x1380): zero overlap between desktop window and mobile bezel
        add_rounded_card(bg, desk, 1716, 1134, (60, 123), radius=24, border_color=border_desk, border_w=3,
                         shadow_blur=36, shadow_alpha=sh_alpha, chrome_bar=chrome)

        bezel = 14
        mw, mh = 495, 1106
        phone_w, phone_h = mw + bezel * 2, mh + bezel * 2
        phone_img = Image.new("RGB", (phone_w, phone_h), bezel_fill)
        mob_fit = mob.convert("RGB").resize((mw, mh), Image.Resampling.LANCZOS)
        inner_mask = Image.new("L", (mw, mh), 0)
        ImageDraw.Draw(inner_mask).rounded_rectangle((0, 0, mw - 1, mh - 1), radius=36, fill=255)
        phone_img.paste(mob_fit, (bezel, bezel), inner_mask)

        add_rounded_card(bg, phone_img, phone_w, phone_h, (CANVAS_W - phone_w - 58, 123),
                         radius=48, border_color=border_mob, border_w=3,
                         shadow_blur=38, shadow_alpha=sh_alpha + 20, chrome_bar=None)

    rgb = bg.convert("RGB")
    out_webp.parent.mkdir(parents=True, exist_ok=True)
    rgb.save(out_webp, format="WEBP", quality=88, method=6)
    print(f"Wrote {out_webp.name} ({out_webp.stat().st_size // 1024} KiB)")
    if out_jpg:
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        rgb.save(out_jpg, format="JPEG", quality=90, optimize=True, progressive=True)
        print(f"Wrote {out_jpg.name} ({out_jpg.stat().st_size // 1024} KiB)")


SHOWCASE_MANIFEST_META = {
    "showcase-bookshelf": {
        "alt": "桌面端网页书架首页与手机端阅读历史时间线组合实景",
        "caption": "左：桌面端响应式书架首页（继续阅读、最近更新与全局检索）；右：手机端按自然日分组与折叠展开的阅读历史时间线。",
        "docPage": "/",
    },
    "showcase-reader": {
        "alt": "桌面端日漫双页对开阅读器与手机端自动裁切白边对比实景",
        "caption": "左：桌面端默认日漫右翻双页对开，保留实体单行本留白比例；右：手机端默认单页自适应并由纯前端 OffscreenCanvas 自动裁切四周白边。",
        "docPage": "/manual/bookshelf/web-reader",
    },
    "showcase-admin": {
        "alt": "桌面端书库管理多源顺延链与移动端 Bangumi 离线索引库实景",
        "caption": "左：管理后台「书库管理」集中展示联合库物理子库、书库多源顺延链徽章与三模式刮削菜单；右：移动端「元数据刮削」Bangumi 中文简介增强镜像与定时同步设置。",
        "docPage": "/manual/admin/libraries",
    },
}


def update_manifest(manifest_path: Path):
    manifest = read_json(manifest_path) if manifest_path.is_file() else {}
    for slug, meta in SHOWCASE_MANIFEST_META.items():
        manifest[slug] = {
            **meta,
            "light": f"/shots/{slug}-light.webp",
            "dark": f"/shots/{slug}-dark.webp",
            "width": LOGICAL_W,
            "height": LOGICAL_H,
        }
    write_json(manifest_path, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-url", help="live MangaAlpha origin (e.g. http://127.0.0.1:25600); uses static/mock UI mode if omitted")
    parser.add_argument("--username", help="admin username when capturing against --server-url")
    parser.add_argument("--password", help="admin password when capturing against --server-url")
    parser.add_argument("--source-repo", type=Path, help="local MangaAlpha Go source checkout for static/mock UI mode")
    parser.add_argument("--playwright-python", help="Playwright Python wrapper; defaults to playwright-python on PATH")
    parser.add_argument("--out-dir", type=Path, default=DOCS / "public/shots")
    parser.add_argument("--jpg-dir", type=Path, help="optional directory to also emit .jpg showcase pairs")
    parser.add_argument("--manifest", type=Path, default=DOCS / ".vitepress/shots-manifest.json")
    parser.add_argument("--font", type=Path, help="optional CJK TTF/OTF font for mock server rendering")
    args = parser.parse_args()

    pw_py = args.playwright_python or shutil.which("playwright-python") or sys.executable
    pw_exec = shutil.which(os.path.expanduser(pw_py))
    if not pw_exec:
        parser.error("Playwright Python interpreter not found; pass --playwright-python.")

    httpd = None
    font_path = args.font or find_cjk_font()
    try:
        if args.server_url:
            base_url = args.server_url
            has_font = False
        else:
            repo = resolve_source_repo(args.source_repo)
            httpd, base_url = start_mock_server(repo, font_path)
            has_font = bool(font_path and font_path.is_file())

        with tempfile.TemporaryDirectory(prefix="ma-hero-raw-") as raw_tmp:
            raw_dir = Path(raw_tmp)
            driver_cfg = json.dumps({
                "base_url": base_url,
                "raw_dir": str(raw_dir),
                "has_font": has_font,
                "username": args.username,
                "password": args.password,
            })
            env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
            subprocess.run([pw_exec, "-c", PLAYWRIGHT_DRIVER, driver_cfg], env=env, check=True)

            pairs = (
                ("showcase-bookshelf", "desk_home", "mob_history"),
                ("showcase-reader", "desk_reader", "mob_reader"),
                ("showcase-admin", "desk_admin", "mob_admin"),
            )
            for slug, desk_stem, mob_stem in pairs:
                for mode in ("light", "dark"):
                    out_webp = args.out_dir / f"{slug}-{mode}.webp"
                    out_jpg = (args.jpg_dir / f"{slug}-{mode}.jpg") if args.jpg_dir else None
                    compose_showcase(
                        raw_dir / f"{desk_stem}_{mode}.png",
                        raw_dir / f"{mob_stem}_{mode}.png",
                        out_webp,
                        out_jpg,
                        dark=(mode == "dark"),
                    )
    finally:
        if httpd:
            httpd.shutdown()

    if args.manifest:
        update_manifest(args.manifest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
