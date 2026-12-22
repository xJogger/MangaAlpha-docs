#!/usr/bin/env python3
"""Capture authentic KOReader-rendered WebP screenshots from the original demo library.

Seeds an isolated temporary MangaAlpha instance using generate_demo.py, installs the
packaged mangaalpha.koplugin.zip into an isolated KOReader plugin sandbox, drives real
koreader-headless across B&W 7.8", Color 7", and 10.3" Landscape profiles, and publishes
optimized WebP assets into docs/public/shots/ and docs/.vitepress/shots-manifest.json.
"""

from __future__ import annotations

import argparse
import contextlib
import http.cookiejar
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from PIL import Image

from common import DOCS, HERE, read_json, write_json
from generate_demo import generate as generate_demo_library


ADMIN = {"username": "alpha", "password": "DemoPassword123!", "remember": True}
IN_PROGRESS = {"queued", "pending", "running", "scanning", "cancelling", "in_progress"}
FAILED = {"failed", "error", "cancelled", "canceled"}

SHOT_SPECS = {
    "koreader-bookshelf": {
        "file": "koreader-bookshelf-mono.webp",
        "max_width": 760,
        "alt": "7.8 寸黑白墨水屏上的 MangaAlpha KOReader 插件 6-Tab 状态栏在线书架",
        "caption": "纯黑白直角零动画 6-Tab 状态栏在线书架（Kobo Aura ONE 7.8 寸 300 DPI 实机渲染），顶部常驻时间与 Wi-Fi/电量状态栏，底部 6 等宽导航内嵌设置防误触。",
        "docPage": "/clients/koreader",
    },
    "koreader-bookshelf-color": {
        "file": "koreader-bookshelf-color-mono.webp",
        "max_width": 760,
        "alt": "7 寸彩墨屏上的 MangaAlpha KOReader 插件彩色封面书架",
        "caption": "7 寸彩墨屏（1264×1680）自动启用彩色通道渲染，保持纯黑白清爽控件框架的同时原色呈现全部封面插画。",
        "docPage": "/clients/koreader",
    },
    "koreader-series-detail": {
        "file": "koreader-series-detail-mono.webp",
        "max_width": 760,
        "alt": "MangaAlpha KOReader 插件作品详情页与双排 6 卷封面网格",
        "caption": "7.8 寸屏作品详情页紧凑展示简介、多书库版本切换与双排 6 卷分卷网格（含 2/8 进度与未读角标）及底部分页按钮。",
        "docPage": "/clients/koreader",
    },
    "koreader-reader-chrome": {
        "file": "koreader-reader-chrome-mono.webp",
        "max_width": 760,
        "alt": "MangaAlpha KOReader 插件流式漫画阅读器与底置 5 键控制栏",
        "caption": "点击屏幕中央唤出顶部标题栏、RTL 水平跳页条与底栏 5 键（双页 / 旋转 / 裁白边 / 看大图 / 设置），零滑块防误触。",
        "docPage": "/clients/koreader",
    },
    "koreader-reader-spread": {
        "file": "koreader-reader-spread-mono.webp",
        "max_width": 1200,
        "alt": "10.3 寸横屏大屏双页对开拼版实景",
        "caption": "10.3 寸横屏自动启用日漫右翻双页对开拼版（含封面独占单页 Cover First），还原纸质单行本跨页阅读比例。",
        "docPage": "/clients/koreader",
    },
    "koreader-reader-settings": {
        "file": "koreader-reader-settings-mono.webp",
        "max_width": 760,
        "alt": "MangaAlpha KOReader 插件固定高度零滚动 3-Tab 阅读设置抽屉",
        "caption": "固定高度零滚动 3-Tab 阅读设置抽屉（翻页/切 Tab 顶边纹丝不动零残影），支持「当前系列 / 全局默认」双作用域、每 1 页默认全刷、分段刷新与 256B 净底色阶。",
        "docPage": "/clients/koreader",
    },
    "koreader-epub-handoff": {
        "file": "koreader-epub-handoff-mono.webp",
        "max_width": 760,
        "alt": "在线流式 EPUB 无缝移交 KOReader 原生排版引擎",
        "caption": "点击在线 EPUB 电子书自动流式缓存至隐藏目录并移交 KOReader 原生排版阅读，退出一键回到 MangaAlpha 书架并同步进度。",
        "docPage": "/clients/koreader",
    },
}

LUA_CAPTURE_SCRIPT = r"""
local ko_root = os.getenv("KOREADER_ROOT")
if ko_root and ko_root ~= "" then
    package.path = ko_root .. "/?.lua;" .. ko_root .. "/common/?.lua;" .. ko_root .. "/frontend/?.lua;" .. ko_root .. "/ffi/?.lua;" .. package.path
    package.cpath = ko_root .. "/?.so;" .. ko_root .. "/common/?.so;" .. ko_root .. "/libs/?.so;" .. package.cpath
end

local ok_lfs, lfs = pcall(require, "libs/libkoreader-lfs")
if not ok_lfs then lfs = require("lfs") end
if ko_root and ko_root ~= "" then assert(lfs.chdir(ko_root)) end

local ffi = require("ffi")
ffi.log = function() end
require("setupkoenv")

local ffi_util = require("ffi/util")
local socket = require("socket")
local http = require("socket.http")
local ltn12 = require("ltn12")
local json = require("json")
local function shellQuote(s) return "'" .. tostring(s):gsub("'", "'\\''") .. "'" end
local function mkdirP(d)
    os.execute("mkdir -p " .. shellQuote(d))
end

local SERVER_URL = assert(os.getenv("DOCS_CAP_SERVER_URL"))
local API_KEY = assert(os.getenv("DOCS_CAP_API_KEY"))
local OUT_DIR = assert(os.getenv("DOCS_CAP_OUT_DIR"))
local PLUGIN_ZIP = assert(os.getenv("DOCS_CAP_PLUGIN_ZIP"))
local CAPTURE_MODE = assert(os.getenv("DOCS_CAP_MODE")) -- bw_full | color_shelf | landscape_spread
local MAIN_SERIES_ID = os.getenv("DOCS_CAP_MAIN_SERIES_ID") or ""

mkdirP(OUT_DIR)
local plugins_dir = OUT_DIR .. "/_plugins"
mkdirP(plugins_dir)
assert(os.execute("unzip -q -o " .. shellQuote(PLUGIN_ZIP) .. " -d " .. shellQuote(plugins_dir)) == 0)

_G.G_defaults = require("luadefaults"):open()
_G.G_reader_settings = require("luasettings"):open(OUT_DIR .. "/_ko_settings.reader.lua")

local Device = require("device")
local CanvasContext = require("document/canvascontext")
CanvasContext:init(Device)
local Screen = Device.screen
local UIManager = require("ui/uimanager")
UIManager:init()
local Event = require("ui/event")
local Geom = require("ui/geometry")
local PluginLoader = require("pluginloader")

local sw, sh = Screen:getWidth(), Screen:getHeight()
local has_bgr = (type(Device.hasBGRFrameBuffer) == "function" and Device:hasBGRFrameBuffer()) or false

local function nowSec()
    return socket.gettime()
end

local function pumpUntil(cond_fn, timeout_s)
    local deadline = nowSec() + (timeout_s or 8.0)
    while nowSec() < deadline do
        UIManager:_checkTasks()
        UIManager:forceRePaint()
        if cond_fn and cond_fn() then
            return true
        end
        ffi_util.usleep(20000)
    end
    return cond_fn and cond_fn() or false
end

local function capturePng(filename)
    UIManager:forceRePaint()
    local dst = OUT_DIR .. "/" .. filename
    Screen.bb:writePNG(dst, has_bgr)
    assert(lfs.attributes(dst, "mode") == "file", "writePNG failed for " .. dst)
end

local function makeTap(x, y)
    return Event:new("Tap", {
        ges = "tap",
        pos = Geom:new({ x = math.floor(x), y = math.floor(y), w = 0, h = 0 }),
        time = 0,
    })
end

-- Load unpacked mangaalpha.koplugin cleanly via KOReader PluginLoader
local plugin_dir = plugins_dir .. "/mangaalpha.koplugin"
local auth_file = plugin_dir .. "/mangaalpha.txt"
local af = assert(io.open(auth_file, "wb"))
af:write(SERVER_URL .. "\n" .. API_KEY .. "\n")
af:close()

G_reader_settings:saveSetting("extra_plugin_paths", { plugins_dir })
local enabled = PluginLoader:loadPlugins()
local ma_mod = nil
for _, mod in ipairs(enabled or {}) do
    if mod.name == "mangaalpha" and tostring(mod.path or ""):find(plugins_dir, 1, true) then
        ma_mod = mod
        break
    end
end
assert(ma_mod ~= nil, "PluginLoader failed to discover unpacked mangaalpha.koplugin")

local fm_stub = {
    menu = { registerToMainMenu = function() end },
}
local ok_inst, plugin = PluginLoader:createPluginInstance(ma_mod, { ui = fm_stub })
assert(ok_inst and type(plugin) == "table", "PluginLoader failed to instantiate mangaalpha: " .. tostring(plugin))

-- Open bookshelf
local shell = plugin:openBookshelf()
assert(type(shell) == "table", "plugin:openBookshelf() returned nil")

assert(pumpUntil(function()
    return shell.grid and type(shell.grid.cards) == "table" and #shell.grid.cards >= 5
end, 15.0), "Bookshelf did not load >= 5 demo series")

-- Wait for all visible covers to decode onto cards
pumpUntil(function()
    if not shell.grid or type(shell.grid.cards) ~= "table" or #shell.grid.cards == 0 then
        return false
    end
    local loaded = 0
    for _, card in ipairs(shell.grid.cards) do
        if card.cover_bb ~= nil then loaded = loaded + 1 end
    end
    return loaded >= #shell.grid.cards
end, 12.0)
pumpUntil(function() return false end, 0.35)

if CAPTURE_MODE == "color_shelf" then
    capturePng("koreader-bookshelf-color.png")
    os.exit(0)
end

if CAPTURE_MODE == "bw_full" then
    capturePng("koreader-bookshelf.png")

    -- Open the 6-volume union main series ("潮汐邮局的第七封信") directly by MAIN_SERIES_ID
    local main_item = nil
    if MAIN_SERIES_ID ~= "" then
        main_item = { id = MAIN_SERIES_ID, name = "潮汐邮局的第七封信", title = "潮汐邮局的第七封信" }
    else
        for _, it in ipairs(shell.items) do
            if tostring(it.title or it.name or ""):find("潮汐邮局的第七封信", 1, true) then
                main_item = it
                break
            end
        end
    end
    main_item = main_item or shell.items[1]
    assert(main_item, "main demo series not found")
    shell:openSeriesDetail(main_item)

    assert(pumpUntil(function()
        local top = UIManager:getTopmostVisibleWidget()
        return top and top ~= shell and type(top.books) == "table" and #top.books >= 4
    end, 15.0), "Series detail did not load volumes")
    local detail = UIManager:getTopmostVisibleWidget()
    pumpUntil(function()
        if not detail.grid or type(detail.grid.cards) ~= "table" then return false end
        local loaded = 0
        for _, card in ipairs(detail.grid.cards) do
            if card.cover_bb ~= nil then loaded = loaded + 1 end
        end
        return loaded >= math.min(6, #detail.grid.cards)
    end, 12.0)
    pumpUntil(function() return false end, 0.35)
    capturePng("koreader-series-detail.png")

    -- Open Vol.01 in StreamReader (starts at page 2 via seeded progress — screentone manga page!)
    local first_book = detail.books[1]
    shell:openBook(first_book, { books = detail.books, index = 1 })
    assert(pumpUntil(function()
        local top = UIManager:getTopmostVisibleWidget()
        return top and top ~= detail and top ~= shell
            and type(top.isCurrentSlotReady) == "function" and top:isCurrentSlotReady()
    end, 15.0), "StreamReader did not decode Vol.01 page")
    local reader = UIManager:getTopmostVisibleWidget()
    pumpUntil(function() return false end, 0.3)

    -- Center tap to show top title bar + bottom jump bar + 5-button action bar
    UIManager:sendEvent(makeTap(sw / 2, sh / 2))
    pumpUntil(function()
        local ch = reader.chrome or reader._chrome
        return reader.chrome_visible == true or (ch and ch.isBarsVisible and ch:isBarsVisible())
    end, 2.0)
    pumpUntil(function() return false end, 0.25)
    capturePng("koreader-reader-chrome.png")

    -- Open 3-Tab Reader Settings Drawer
    local ch_now = reader.chrome or reader._chrome
    assert(ch_now and type(ch_now.openSettingsDrawer) == "function", "openSettingsDrawer missing")
    ch_now:openSettingsDrawer()
    pumpUntil(function() return false end, 0.35)
    capturePng("koreader-reader-settings.png")

    -- Close settings sheet & reader & detail, then open EPUB ("潮汐邮局外传-灯塔来信")
    if type(ch_now.dismissTopLayer) == "function" then
        pcall(ch_now.dismissTopLayer, ch_now)
    end
    if type(reader.close) == "function" then reader:close() else UIManager:close(reader) end
    UIManager:close(detail)
    pumpUntil(function() return false end, 0.25)

    -- Fetch EPUB book metadata directly over real HTTP and hand off via shell:openBook()
    local epub_chunks = {}
    local _res, epub_code = http.request({
        url = SERVER_URL .. "/api/v1/books?size=50",
        method = "GET",
        headers = { ["X-API-Key"] = API_KEY, Accept = "application/json" },
        sink = ltn12.sink.table(epub_chunks),
    })
    assert(tonumber(epub_code) == 200, "Failed to query /api/v1/books for EPUB demo: " .. tostring(epub_code))
    local parsed_books = json.decode(table.concat(epub_chunks))
    local book_list = type(parsed_books) == "table" and (parsed_books.content or parsed_books) or {}
    local epub_book = nil
    for _, b in ipairs(book_list) do
        local mp = type(b.media) == "table" and tostring(b.media.mediaProfile or ""):upper() or ""
        local nm = tostring(b.name or "")
        if mp == "EPUB" or nm:lower():find("%.epub") or nm:find("灯塔来信", 1, true) then
            epub_book = b
            break
        end
    end
    assert(epub_book ~= nil, "EPUB demo book not found in /api/v1/books")
    shell:openBook(epub_book, { books = { epub_book }, index = 1 })
    local ReaderUI = require("apps/reader/readerui")
    assert(pumpUntil(function()
        return ReaderUI.instance ~= nil and ReaderUI.instance.document ~= nil
    end, 20.0), "Native ReaderUI did not open online EPUB")
    pumpUntil(function() return false end, 0.4)
    capturePng("koreader-epub-handoff.png")
    UIManager:close(ReaderUI.instance)
    os.exit(0)
end

if CAPTURE_MODE == "landscape_spread" then
    local main_item = nil
    if MAIN_SERIES_ID ~= "" then
        main_item = { id = MAIN_SERIES_ID, name = "潮汐邮局的第七封信", title = "潮汐邮局的第七封信" }
    else
        for _, it in ipairs(shell.items) do
            if tostring(it.title or it.name or ""):find("潮汐邮局的第七封信", 1, true) then
                main_item = it
                break
            end
        end
    end
    main_item = main_item or shell.items[1]
    assert(main_item, "main demo series not found")
    shell:openSeriesDetail(main_item)
    assert(pumpUntil(function()
        local top = UIManager:getTopmostVisibleWidget()
        return top and top ~= shell and type(top.books) == "table" and #top.books >= 1
    end, 15.0), "Detail view did not load")
    local detail = UIManager:getTopmostVisibleWidget()
    local first_book = detail.books[1]
    shell:openBook(first_book, { books = detail.books, index = 1 })
    assert(pumpUntil(function()
        local top = UIManager:getTopmostVisibleWidget()
        return top and top ~= detail and top ~= shell
            and type(top.isCurrentSlotReady) == "function" and top:isCurrentSlotReady()
    end, 15.0), "StreamReader did not load spread page")
    local reader = UIManager:getTopmostVisibleWidget()
    -- Ensure we are on double-page spread slot (page 2-3, since page 1 is cover-first solo)
    if reader.current_slot_index == 1 and type(reader.nextSlot) == "function" then
        reader:nextSlot()
        pumpUntil(function() return reader:isCurrentSlotReady() end, 10.0)
    end
    pumpUntil(function() return false end, 0.35)
    capturePng("koreader-reader-spread.png")
    os.exit(0)
end

error("Unknown DOCS_CAP_MODE: " .. tostring(CAPTURE_MODE))
"""


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(fn, timeout: float, message: str, interval: float = 0.25):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        val = fn()
        if val:
            return val
        time.sleep(interval)
    raise RuntimeError(message)


class HttpClient:
    def __init__(self, origin: str, timeout: float = 30.0) -> None:
        self.origin = origin.rstrip("/")
        self.timeout = timeout
        self.jar = http.cookiejar.CookieJar()
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(self.jar))

    def json(self, method: str, path: str, body: dict | None = None, headers: dict | None = None, allowed=()):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req_headers = {"Accept": "application/json"}
        if data is not None:
            req_headers["Content-Type"] = "application/json"
        if headers:
            req_headers.update(headers)
        req = Request(self.origin + path, data=data, headers=req_headers, method=method)
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                raw = resp.read()
                if not raw:
                    return {}
                return json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in allowed:
                return None
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"{method} {path} -> HTTP {exc.code}: {detail}") from exc


def rows(payload) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("content", "jobs", "scans", "items"):
            if isinstance(payload.get(key), list):
                return payload[key]
    return []


@contextlib.contextmanager
def run_temp_server(binary: str, work_dir: Path, timeout: float = 30.0):
    port = free_port()
    origin = f"http://127.0.0.1:{port}"
    data_dir = work_dir / "server-data"
    data_dir.mkdir(parents=True, exist_ok=True)
    log_path = work_dir / "server.log"
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "LD_LIBRARY_PATH")
    env = {**{k: os.environ[k] for k in keep if k in os.environ}, "LC_ALL": "C.UTF-8", "TZ": "UTC"}
    with log_path.open("wb") as lf:
        proc = subprocess.Popen(
            [binary, "--host", "127.0.0.1", "--port", str(port), "--data-dir", str(data_dir), "--no-tray"],
            env=env,
            cwd=str(data_dir),
            stdin=subprocess.DEVNULL,
            stdout=lf,
            stderr=subprocess.STDOUT,
        )
        opener = build_opener(ProxyHandler({}))

        def healthy():
            if proc.poll() is not None:
                raise RuntimeError(f"MangaAlpha server exited early (rc={proc.returncode}); check {log_path}")
            try:
                with opener.open(origin + "/health", timeout=2) as r:
                    return json.load(r).get("status") == "ok"
            except Exception:
                return False

        try:
            wait_until(healthy, timeout, "MangaAlpha demo server health timed out")
            yield origin
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def seed_demo_instance(origin: str, demo_dir: Path, timeout: float = 45.0) -> tuple[str, str]:
    # Copy generated EPUB into lib-main and enrich story text so MangaAlpha classifies it as a
    # reflowable text EPUB (mediaProfile=EPUB) and KOReader ReaderUI displays a rich book page.
    epub_src = demo_dir / "kobo-uploads" / "潮汐邮局外传-灯塔来信.epub"
    if epub_src.is_file():
        import zipfile
        epub_dst = demo_dir / "lib-main" / "潮汐邮局外传-灯塔来信" / epub_src.name
        epub_dst.parent.mkdir(parents=True, exist_ok=True)
        rich_story = (
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-CN">'
            '<head><title>潮汐邮局外传 · 灯塔来信</title></head><body>'
            '<h1>第一章 · 灯塔来信</h1>'
            '<p>值夜人打开窗户，把今天的最后一封信留给潮汐。海雾正沿着防波堤缓慢退去，远处的白光每隔七秒便在海面上划出一道笔直的银线。</p>'
            '<p>邮局三楼的铜铃轻轻响了一声。桌角那只涂着旧漆的木箱里，整齐码放着来自不同海湾的明信片与航行日志。每一枚邮戳都记录着退潮时刻的风向、气温，以及收信人留在信封背面的简短暗号。</p>'
            '<p>在 MangaAlpha 官方 KOReader 插件中，在线文本 EPUB 会通过流式缓存自动移交至 KOReader 原生排版引擎阅读，完整保留字体、段落间距、页边注记与词典查词体验，并在翻页与退出时自动将阅读进度回写服务端。</p>'
            '<p>钟声敲过十一点，灯塔守望者合上笔记本，沿着螺旋铁梯走下值班室。海风带来微凉的盐雾，明晨第一班渡轮靠岸前，第七封信就会抵达新的目的地。</p>'
            '</body></html>'
        ).encode("utf-8")
        with zipfile.ZipFile(epub_src, "r") as zin, zipfile.ZipFile(epub_dst, "w") as zout:
            for item in zin.infolist():
                if item.filename == "EPUB/story.xhtml":
                    zout.writestr(item, rich_story, compress_type=zipfile.ZIP_DEFLATED)
                else:
                    zout.writestr(item, zin.read(item.filename), compress_type=item.compress_type)
        # Keep slightly older mtime so the 6 illustrated manga covers fill page 1 while EPUB is on page 2.
        os.utime(epub_dst, (1_577_800_000, 1_577_800_000))

    api = HttpClient(origin, timeout=timeout)
    api.json("POST", "/admin/api/auth/setup", ADMIN)

    main_lib = api.json("POST", "/admin/api/libraries", {
        "name": "本地精选库", "providerType": "local", "rootPath": str(demo_dir / "lib-main"),
        "enabled": True, "oneshotsDirectory": "_oneshots",
    })
    main_id = main_lib["library"]["id"] if "library" in main_lib else main_lib["id"]

    arch_lib = api.json("POST", "/admin/api/libraries", {
        "name": "典藏归档库", "providerType": "local", "rootPath": str(demo_dir / "lib-archive"),
        "enabled": True, "oneshotsDirectory": "_oneshots",
    })
    arch_id = arch_lib["library"]["id"] if "library" in arch_lib else arch_lib["id"]

    for lib_id, want_vols in ((main_id, 4), (arch_id, 2)):
        res = api.json("POST", f"/admin/api/libraries/{quote(lib_id, safe='')}/scan", allowed=(404, 405))
        if res is None:
            api.json("POST", "/admin/api/scans", {"libraryId": lib_id})

        def lib_ready():
            st = api.json("GET", "/admin/api/status")
            if any(st.get(k) for k in ("scanning", "scanRunning", "activeScan", "activeScans")):
                return False
            cat = rows(api.json("GET", f"/api/v1/series?size=50&library_id={quote(lib_id, safe='')}"))
            hit = [s for s in cat if s.get("name") == "潮汐邮局的第七封信"]
            if not hit:
                return False
            bks = rows(api.json("GET", f"/api/v1/series/{quote(hit[0]['id'], safe='')}/books?size=50"))
            return len(bks) == want_vols

        wait_until(lib_ready, timeout, f"Library scan {lib_id} timed out")

    union_lib = api.json("POST", "/admin/api/libraries", {
        "name": "全站漫画联合库", "providerType": "union", "enabled": True,
        "memberLibraryIds": [main_id, arch_id],
    })
    union_id = union_lib["library"]["id"] if "library" in union_lib else union_lib["id"]

    def union_ready():
        cat = rows(api.json("GET", f"/api/v1/series?size=50&library_id={quote(union_id, safe='')}"))
        hit = [s for s in cat if s.get("name") == "潮汐邮局的第七封信"]
        if not hit:
            return None
        bks = rows(api.json("GET", f"/api/v1/series/{quote(hit[0]['id'], safe='')}/books?size=50&sort=metadata.numberSort,asc"))
        return (hit[0]["id"], bks) if len(bks) == 6 else None

    main_series_id, main_books = wait_until(union_ready, timeout, "Union library materialization timed out")

    # Refresh ComicInfo metadata so synopsis appears on Series Detail, and warm member + union covers
    # so all 6 volume cards render crisp original demo covers immediately (honoring zero-implicit-unpack).
    for b in main_books:
        api.json("POST", f"/admin/api/books/{quote(b['id'], safe='')}/comicinfo/refresh", {"force": True}, allowed=(404, 405))
    for lib_to_warm in (main_id, arch_id, union_id):
        job = api.json("POST", "/admin/api/cover-jobs", {"libraryId": lib_to_warm, "all": True}, allowed=(404, 405, 409))
        if isinstance(job, dict) and job.get("id"):
            job_id = job["id"]

            def covers_done(jid=job_id):
                items = rows(api.json("GET", "/admin/api/cover-jobs"))
                rec = next((i for i in items if i.get("id") == jid), None)
                return rec and str(rec.get("status", "")).lower() not in IN_PROGRESS

            wait_until(covers_done, timeout, f"Cover warm job ({lib_to_warm}) timed out")
    # Also fetch page 1 of each volume in main_books to guarantee per-book cover cache is populated.
    for b in main_books:
        req = Request(f"{origin}/api/v1/books/{quote(b['id'], safe='')}/pages/1")
        with contextlib.suppress(Exception):
            with api.opener.open(req, timeout=10) as resp:
                resp.read()

    # Seed page 2 read progress on Vol.01 so detail badge shows "2/8" and reader opens on screentone dialogue page!
    vol1_id = main_books[0]["id"]
    api.json("PATCH", f"/api/v1/books/{quote(vol1_id, safe='')}/read-progress", {"page": 2, "completed": False})

    # Probe the EPUB book once via /pages so MangaAlpha transitions its mediaProfile from cold DIVINA -> EPUB.
    all_books = rows(api.json("GET", "/api/v1/books?size=50"))
    for b in all_books:
        if "灯塔来信" in str(b.get("name", "")) or str(b.get("name", "")).lower().endswith(".epub"):
            api.json("GET", f"/api/v1/books/{quote(b['id'], safe='')}/pages", allowed=(400, 404, 409, 415, 422))
            break

    # Mint personal API key for KOReader plugin
    ak = api.json("POST", "/admin/api/auth/api-keys", {"name": "KOReader Docs Capture"})
    key = ak.get("key")
    if not key:
        raise RuntimeError(f"Failed to mint API key: {ak}")
    # Explicitly warm each volume's /thumbnail endpoint using the API key so DetailView shows 6/6 covers.
    for b in main_books:
        req = Request(
            f"{origin}/api/v1/books/{quote(b['id'], safe='')}/thumbnail?placeholder=0",
            headers={"X-API-Key": key},
        )
        with contextlib.suppress(Exception):
            with api.opener.open(req, timeout=10) as resp:
                resp.read()
    return key, main_series_id


def run_koreader_capture(
    koreader_headless: str,
    profile: str,
    mode: str,
    origin: str,
    api_key: str,
    main_series_id: str,
    plugin_zip: Path,
    out_dir: Path,
    lua_script: Path,
) -> None:
    env = os.environ.copy()
    env.update({
        "DOCS_CAP_SERVER_URL": origin,
        "DOCS_CAP_API_KEY": api_key,
        "DOCS_CAP_MAIN_SERIES_ID": main_series_id,
        "DOCS_CAP_OUT_DIR": str(out_dir),
        "DOCS_CAP_PLUGIN_ZIP": str(plugin_zip),
        "DOCS_CAP_MODE": mode,
    })
    res = subprocess.run(
        [koreader_headless, "--profile", profile, "--", str(lua_script)],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"koreader-headless ({profile}/{mode}) failed rc={res.returncode}\n"
            f"STDOUT:\n{res.stdout[-1200:]}\nSTDERR:\n{res.stderr[-1200:]}"
        )


def convert_to_webp(src_png: Path, dst_webp: Path, max_width: int) -> tuple[int, int]:
    dst_webp.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_png) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if w > max_width:
            new_h = max(1, round(h * (max_width / w)))
            rgb = rgb.resize((max_width, new_h), Image.Resampling.LANCZOS)
            w, h = rgb.size
        rgb.save(dst_webp, format="WEBP", quality=88, method=6)
    return w, h


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, help="Path to MangaAlpha server executable")
    parser.add_argument("--plugin-zip", type=Path, required=True, help="Path to official mangaalpha.koplugin.zip")
    parser.add_argument("--koreader-headless", default="koreader-headless", help="Path to koreader-headless launcher")
    parser.add_argument("--out-dir", type=Path, default=DOCS / "public/shots")
    parser.add_argument("--manifest", type=Path, default=DOCS / ".vitepress/shots-manifest.json")
    parser.add_argument("--keep-temp", action="store_true")
    args = parser.parse_args()

    binary = shutil.which(os.path.expanduser(args.binary))
    if not binary:
        parser.error(f"MangaAlpha binary not found: {args.binary}")
    ko_bin = shutil.which(os.path.expanduser(args.koreader_headless))
    if not ko_bin:
        parser.error(f"koreader-headless not found: {args.koreader_headless}")
    plugin_zip = args.plugin_zip.expanduser().resolve()
    if not plugin_zip.is_file():
        parser.error(f"Plugin zip not found: {plugin_zip}")

    tmp_root = Path(tempfile.mkdtemp(prefix="ma-docs-koplugin-"))
    try:
        demo_dir = tmp_root / "demo"
        raw_dir = tmp_root / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        lua_script = tmp_root / "capture_koreader.lua"
        lua_script.write_text(LUA_CAPTURE_SCRIPT, encoding="utf-8")

        print("[capture_koreader_shots] Generating original demo library...")
        generate_demo_library(demo_dir)

        print("[capture_koreader_shots] Starting isolated temporary MangaAlpha server...")
        with run_temp_server(binary, tmp_root) as origin:
            api_key, main_series_id = seed_demo_instance(origin, demo_dir)
            print("[capture_koreader_shots] Demo seeded; capturing 7.8\" B&W shots...")
            run_koreader_capture(ko_bin, "kobo-aura-one-78", "bw_full", origin, api_key, main_series_id, plugin_zip, raw_dir / "bw", lua_script)
            print("[capture_koreader_shots] Capturing 7\" Color E-ink bookshelf...")
            run_koreader_capture(ko_bin, "color-eink-7", "color_shelf", origin, api_key, main_series_id, plugin_zip, raw_dir / "color", lua_script)
            print("[capture_koreader_shots] Capturing 10.3\" Landscape double-page spread...")
            run_koreader_capture(ko_bin, "kindle-scribe-10-landscape", "landscape_spread", origin, api_key, main_series_id, plugin_zip, raw_dir / "spread", lua_script)

        raw_map = {
            "koreader-bookshelf": raw_dir / "bw" / "koreader-bookshelf.png",
            "koreader-bookshelf-color": raw_dir / "color" / "koreader-bookshelf-color.png",
            "koreader-series-detail": raw_dir / "bw" / "koreader-series-detail.png",
            "koreader-reader-chrome": raw_dir / "bw" / "koreader-reader-chrome.png",
            "koreader-reader-spread": raw_dir / "spread" / "koreader-reader-spread.png",
            "koreader-reader-settings": raw_dir / "bw" / "koreader-reader-settings.png",
            "koreader-epub-handoff": raw_dir / "bw" / "koreader-epub-handoff.png",
        }

        manifest = read_json(args.manifest) if args.manifest.is_file() else {}
        for shot_id, spec in SHOT_SPECS.items():
            src_png = raw_map[shot_id]
            if not src_png.is_file():
                raise RuntimeError(f"Missing expected capture PNG: {src_png}")
            dst_webp = args.out_dir / spec["file"]
            w, h = convert_to_webp(src_png, dst_webp, spec["max_width"])
            manifest[shot_id] = {
                "alt": spec["alt"],
                "caption": spec["caption"],
                "docPage": spec["docPage"],
                "height": h,
                "mono": f"/shots/{spec['file']}",
                "width": w,
            }
            print(f"  [OK] {shot_id} -> {dst_webp.name} ({w}x{h}, {dst_webp.stat().st_size} B)")

        sorted_manifest = {k: manifest[k] for k in sorted(manifest)}
        write_json(args.manifest, sorted_manifest)
        print(f"[capture_koreader_shots] Updated {args.manifest} ({len(SHOT_SPECS)} KOReader shots).")
        return 0
    finally:
        if args.keep_temp:
            print(f"[capture_koreader_shots] Kept temp dir: {tmp_root}")
        else:
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
