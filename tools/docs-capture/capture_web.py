#!/usr/bin/env python3
"""Seed an isolated MangaAlpha instance and capture Playwright PNGs at 2x."""

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from base64 import b64encode
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from urllib.request import ProxyHandler, Request, build_opener

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from common import SCALE, add_selection_args, select_shots, write_json

ADMIN = {"username": "alpha", "password": "DemoPassword123!", "remember": True}
SERIES_TITLES = {
    "main": "潮汐邮局的第七封信",
    "completed": "玻璃温室的观测日记",
    "webtoon": "轨道电梯维修班",
    "oneshot": "雪夜列车站台",
    "pdf": "灯塔守望者绘本集",
    "encrypted": "古书店奇谭 · 限定秘藏小册子",
    "spread": "像素霓虹：赛博都市设定集",
    "nsfw": "午后红茶与猫咪指南",
}
IN_PROGRESS = {"queued", "pending", "running", "scanning", "cancelling", "in_progress"}
FAILED = {"failed", "error", "cancelled", "canceled"}
API_SERIES = "/api/v1/series?size=50"
VIEWPORT_READY = """
() => {
  const grid = document.querySelector('#grid');
  return !document.querySelector('.boot-splash, #admin-tab-body > .spinner')
    && (!grid || grid.getAttribute('aria-busy') !== 'true');
}
"""
VIEWPORT_IMAGES = """
() => [...document.images].filter(img => {
  const {top, bottom, left, right, width, height} = img.getBoundingClientRect();
  return img.currentSrc && width && height && top < innerHeight && bottom > 0
    && left < innerWidth && right > 0;
}).every(img => img.complete)
"""
TRACK_LAYOUT = """
(() => {
  window.__docsLastChange = performance.now();
  const observer = new MutationObserver(() => { window.__docsLastChange = performance.now(); });
  observer.observe(document, {subtree: true, childList: true, attributes: true, characterData: true});
})();
"""
LAYOUT_IDLE = "() => performance.now() - window.__docsLastChange >= 350"
CALLOUT_RECT = """
element => {
  const {x, y, width, height} = element.getBoundingClientRect();
  if (!width || !height || x >= innerWidth || y >= innerHeight || x + width <= 0 || y + height <= 0)
    return null;
  return {x, y, width, height};
}
"""
THEME_SCRIPT = """
(theme => {
  localStorage.setItem('fk115_theme_mode', theme);
  const apply = () => document.documentElement.setAttribute('data-theme', theme);
  if (document.documentElement) apply();
  else document.addEventListener('DOMContentLoaded', apply, {once: true});
})(%s)
"""
STABLE_KOBO_ORDER = """
() => {
  const sections = [
    ['[data-kobo-device]', '.kobo-actions > strong'],
    ['#kobo-send-panel .kobo-book', '.kobo-book-info > strong'],
  ];
  for (const [selector, name] of sections) {
    const elements = [...document.querySelectorAll(selector)];
    if (elements.length < 2) continue;
    const parent = elements[0].parentElement;
    const after = elements.at(-1).nextSibling;
    const text = element => element.querySelector(name)?.textContent.trim() || '';
    elements.sort((first, second) => text(first).localeCompare(text(second), 'zh-CN'));
    for (const element of elements) parent.insertBefore(element, after);
  }
}
"""
REDACT_DISPLAY = r"""
({redactions, demoDate}) => {
  const [year, month, day] = demoDate;
  const runtimeStamp = new RegExp(
    `\\b${year}[-/]0?${month}[-/]0?${day}(?:[T ]\\d{1,2}:\\d{2}(?::\\d{2})?(?:\\.\\d+)?Z?)?(?!\\d)`, 'g');
  const clean = value => {
    for (const [from, to] of redactions) value = value.replaceAll(from, to);
    return value.replace(runtimeStamp, stamp => {
      if (stamp.includes('T')) return '2025-06-15T09:30:00Z';
      if (stamp.includes(' ')) return '2025/6/15 09:30:00';
      return stamp.includes('/') ? '2025/6/15' : '2025-06-15';
    });
  };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    if (!node.parentElement.closest('style, script')) {
      const text = clean(node.data);
      if (text !== node.data) node.data = text;
    }
  }
  for (const input of document.querySelectorAll('input:not([type=password]), textarea')) {
    const value = clean(input.value);
    if (value !== input.value) input.value = value;
  }
  for (const time of document.querySelectorAll('.history-time')) time.textContent = '上午9:30';
  for (const label of document.querySelectorAll('.stat-box > .k')) {
    if (label.textContent.trim() !== '页数 / 索引状态') continue;
    const value = label.nextElementSibling;
    if (value) value.textContent = value.textContent.replace(/\(\d+(?:\.\d+)?\s*(?:ms|s)\)/, '(1.0 ms)');
  }
  for (const code of document.querySelectorAll('.card:has(#acc-devices) + .card tbody td:first-child code, #page-content table tbody td code')) {
    if (/^[a-z0-9_-]+…$/i.test(code.textContent.trim())) code.textContent = 'fk_••••••…';
  }
  for (const badge of document.querySelectorAll('[data-kobo-device] .badge, .account-connections .badge')) {
    const raw = badge.textContent.trim();
    if (/^[a-z0-9_-]+…$/i.test(raw)) badge.textContent = '••••••…';
    else if (raw.includes('🔑 Key：')) badge.textContent = raw.replace(/\([a-z0-9_-]+…\)/i, '(fk_••••••…)');
  }
}
"""


class CaptureError(RuntimeError):
    pass


def warn(message):
    print(f"Warning: {message}", file=sys.stderr, flush=True)


def url_id(value):
    return quote(str(value), safe="")


def wait_until(check, deadline, message, interval=0.25):
    while time.monotonic() < deadline:
        result = check()
        if result:
            return result
        time.sleep(interval)
    raise CaptureError(message)


def resolve_binary(command):
    executable = shutil.which(os.path.expanduser(command))
    if not executable:
        raise CaptureError("MangaAlpha executable not found. Supply --binary or put mangaalpha on PATH.")
    return str(Path(executable).resolve())


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def server_environment():
    # Start with OS essentials so that user-level app configuration cannot claim /setup.
    keep = ("PATH", "SYSTEMROOT", "WINDIR", "LD_LIBRARY_PATH")
    return {**{key: os.environ[key] for key in keep if key in os.environ}, "LC_ALL": "C.UTF-8", "TZ": "UTC"}


@contextlib.contextmanager
def mangaalpha_server(binary, out_dir, timeout):
    opener = build_opener(ProxyHandler({}))
    env = server_environment()
    help_result = subprocess.run([binary, "--help"], env=env, stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, errors="replace", timeout=timeout, check=False)
    help_text = help_result.stdout + help_result.stderr
    use_host_port = not re.search(r"(?m)^\s*--?listen(?:[\s=,]|$)", help_text) and bool(
        re.search(r"(?m)^\s*--?host(?:[\s=,]|$)", help_text)
        and re.search(r"(?m)^\s*--?port(?:[\s=,]|$)", help_text)
    )
    with tempfile.TemporaryDirectory(prefix="mangaalpha-docs-data-") as data_dir:
        port = free_port()
        origin = f"http://127.0.0.1:{port}"
        bind_args = ["--host", "127.0.0.1", "--port", str(port)] if use_host_port else [
            "--listen", f"127.0.0.1:{port}",
        ]
        with (out_dir / "server.log").open("wb") as log:
            process = subprocess.Popen([binary, *bind_args, "--data-dir", data_dir, "--no-tray"],
                                       env=env, cwd=data_dir, stdin=subprocess.DEVNULL,
                                       stdout=log, stderr=subprocess.STDOUT)

            def healthy():
                if process.poll() is not None:
                    raise CaptureError(f"MangaAlpha exited with status {process.returncode}; see server.log.")
                try:
                    with opener.open(origin + "/health", timeout=min(timeout, 2)) as response:
                        return json.load(response).get("status") == "ok"
                except (OSError, ValueError):
                    return False

            try:
                wait_until(healthy, time.monotonic() + timeout, "MangaAlpha health check timed out; see server.log.")
                yield origin, data_dir
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


class API:
    def __init__(self, request, timeout):
        self.request = request
        self.timeout = timeout

    def call(self, method, path, *, allowed=(), **kwargs):
        # Only retry read requests. Replaying a timed-out creation can duplicate records.
        attempts = 3 if method == "GET" else 1
        for attempt in range(attempts):
            try:
                response = self.request.fetch(path, method=method, timeout=self.timeout * 1000,
                                              max_redirects=0, **kwargs)
            except PlaywrightError as error:
                if attempt + 1 == attempts:
                    raise CaptureError(f"{method} {path.split('?')[0]} did not complete") from error
            else:
                try:
                    if response.status in allowed:
                        return None
                    if response.ok:
                        if response.status == 204 or not response.body():
                            return {}
                        return response.json()
                    if response.status not in {429, 500, 502, 503, 504} or attempt + 1 == attempts:
                        try:
                            code = response.json().get("error", "")
                        except (ValueError, AttributeError):
                            code = ""
                        detail = f" ({code})" if isinstance(code, str) and re.fullmatch(r"[A-Z0-9_]+", code) else ""
                        raise CaptureError(f"{method} {path.split('?')[0]} returned HTTP {response.status}{detail}")
                finally:
                    response.dispose()
            time.sleep(0.25 * (attempt + 1))
        raise AssertionError("unreachable")


def rows(result):
    if isinstance(result, list):
        return result
    for field in ("content", "jobs", "scans", "items"):
        if isinstance(result.get(field), list):
            return result[field]
    return []


def entity_id(result, wrapper=None):
    entity = result.get(wrapper, result) if wrapper else result
    if not isinstance(entity, dict) or not entity.get("id"):
        raise CaptureError("A seeded entity response did not contain an ID.")
    return entity["id"]


def series_matches(catalog, title, library_id):
    return [item for item in catalog if
            item.get("libraryId") == library_id
            and title in {item.get("name"), item.get("metadata", {}).get("title")}]


def scan_libraries(api, libraries, timeout):
    queue_endpoint = "/admin/api/jobs"

    def pending_scans(library_id, run_id):
        nonlocal queue_endpoint
        status = api.call("GET", "/admin/api/status")
        queue = api.call("GET", queue_endpoint, allowed=(404, 405)) if queue_endpoint else None
        if queue is None and queue_endpoint == "/admin/api/jobs":
            queue_endpoint = "/admin/api/scans"
            queue = api.call("GET", queue_endpoint, allowed=(404, 405))
        if queue is None:
            queue_endpoint = None
        else:
            jobs = rows(queue)
            relevant = [job for job in jobs if job.get("libraryId") == library_id
                        or run_id and job.get("id") == run_id]
            if any(str(job.get("status", "")).lower() in FAILED for job in relevant):
                raise CaptureError("A local library scan failed; see server.log.")
            if any(str(job.get("status", "")).lower() in IN_PROGRESS for job in jobs):
                return True
        return any(status.get(key) for key in ("scanning", "scanRunning", "activeScan", "activeScans"))

    for library_id, expected_volumes in libraries:
        endpoint = f"/admin/api/libraries/{url_id(library_id)}/scan"
        run = api.call("POST", endpoint, allowed=(404, 405))
        if run is None:
            run = api.call("POST", "/admin/api/scans", data={"libraryId": library_id})
        run_id = run.get("id") if isinstance(run, dict) else None

        def ready():
            if pending_scans(library_id, run_id):
                return False
            catalog = rows(api.call("GET", f"{API_SERIES}&library_id={url_id(library_id)}"))
            match = series_matches(catalog, SERIES_TITLES["main"], library_id)
            return bool(match and len(book_ids(api, match[0]["id"])) == expected_volumes)

        wait_until(ready, time.monotonic() + timeout,
                   "A physical library scan did not expose its expected demo volumes before timeout.")


def union_series(api, union_id, timeout):
    def ready():
        catalog = rows(api.call("GET", API_SERIES))
        expected = {key: series_matches(catalog, title, union_id) for key, title in SERIES_TITLES.items()}
        if all(expected.values()) and len(book_ids(api, expected["main"][0]["id"])) == 6:
            return {key: matches[0]["id"] for key, matches in expected.items()}
        return None

    return wait_until(ready, time.monotonic() + timeout,
                      "The union library did not expose all expected demo series and volumes before timeout.")


def book_ids(api, series):
    items = rows(api.call("GET", f"/api/v1/series/{url_id(series)}/books?size=50&sort=metadata.numberSort,asc"))
    return [item["id"] for item in items]


def warm_covers(api, library_id, timeout):
    endpoint = "/admin/api/cover-jobs"
    job = api.call("POST", endpoint, allowed=(404, 405), data={"libraryId": library_id, "all": True})
    if job is None:
        warn("Cover generation endpoint is unavailable; covers will load on demand.")
        return
    job_id = entity_id(job)

    def completed():
        return next((item for item in rows(api.call("GET", endpoint))
                     if item["id"] == job_id and item["status"] not in IN_PROGRESS), None)

    result = wait_until(completed, time.monotonic() + timeout, "Cover generation did not finish before timeout.")
    if result["status"] in FAILED:
        raise CaptureError("Demo cover generation failed; see server.log.")
    # Locked archives may have a placeholder cover until their password is supplied.


def seed(api, origin, demo_dir, timeout):
    for path in (demo_dir / "lib-main", demo_dir / "lib-archive"):
        if not path.is_dir():
            raise CaptureError(f"Missing demo input directory: {path.name}")
    uploads = sorted((demo_dir / "kobo-uploads").glob("*.epub"))
    if len(uploads) != 2:
        raise CaptureError("Expected the two generated EPUB fixtures in kobo-uploads.")

    api.call("POST", "/admin/api/auth/setup", data=ADMIN)
    library_api = "/admin/api/libraries"
    main = entity_id(api.call("POST", library_api, data={
        "name": "本地精选库", "providerType": "local", "rootPath": str(demo_dir / "lib-main"),
        "enabled": True, "oneshotsDirectory": "_oneshots",
    }), "library")
    archive = entity_id(api.call("POST", library_api, data={
        "name": "典藏归档库", "providerType": "local", "rootPath": str(demo_dir / "lib-archive"),
        "enabled": True, "oneshotsDirectory": "_oneshots",
    }), "library")
    # Materialize the union after both scans to avoid a race between automatic union refresh jobs.
    scan_libraries(api, ((main, 4), (archive, 2)), timeout)
    union = entity_id(api.call("POST", library_api, data={
        "name": "全站漫画联合库", "providerType": "union", "enabled": True,
        "memberLibraryIds": [main, archive],
    }), "library")

    series = union_series(api, union, timeout)
    books = {key: book_ids(api, value) for key, value in series.items()}
    if any(not ids for ids in books.values()) or len(books["completed"]) != 2 or len(books["main"]) != 6:
        raise CaptureError("The union library did not materialize the expected work/volume layout.")

    for key in ("webtoon", "encrypted"):
        for book in books[key]:
            api.call("POST", f"/admin/api/books/{url_id(book)}/comicinfo/refresh", data={"force": True})
    warm_covers(api, union, timeout)
    enc_cover_path = demo_dir / "cover-encrypted.jpg"
    if not enc_cover_path.is_file():
        enc_cover_path = Path(__file__).resolve().parent / "assets/cover_bookshop.jpg"
    if enc_cover_path.is_file():
        api.call("POST", f"/admin/api/books/{url_id(books['encrypted'][0])}/cover", multipart={
            "file": {"name": "cover_bookshop.jpg", "mimeType": "image/jpeg", "buffer": enc_cover_path.read_bytes()},
        })
    api.call("POST", "/admin/api/users", data={
        "username": "reader", "password": "ReaderPassword123!", "allLibraries": False,
        "allowedLibraryIds": [main],
    })
    collection = api.call("POST", "/api/v1/collections", data={
        "name": "精选必读", "ordered": False, "seriesIds": [series["main"], series["webtoon"]],
        "koboSync": True,
    })
    collection_id = entity_id(collection)
    if not collection.get("koboSync"):
        api.call("PATCH", f"/api/v1/collections/{url_id(collection_id)}", data={"koboSync": True})
    readlist_id = entity_id(api.call("POST", "/api/v1/readlists", data={
        "name": "周末阅读路线", "summary": "从潮汐邮局出发，经雪夜站台抵达灯塔。",
        "ordered": True, "bookIds": [books[key][0] for key in ("main", "oneshot", "pdf")],
    }))
    finished_books = books["completed"]
    in_progress = [books["main"][0], books["webtoon"][0]]
    for book in (*in_progress, *finished_books):
        completed = book in finished_books
        api.call("PATCH", f"/api/v1/books/{url_id(book)}/read-progress",
                 data={"page": 8 if completed else 3, "completed": completed})

    api.call("PATCH", f"/api/v1/series/{url_id(series['nsfw'])}/metadata",
             data={"isNsfw": True, "nsfwLock": True})

    kobo = "/admin/api/me/kobo/devices"
    api.call("POST", kobo, data={
        "name": "客厅 Libra Colour", "modelId": "kobo_libra_colour", "isColor": True,
        "readingDirection": "RTL", "spreadMode": "split", "cropMargins": True,
        "gamma": 1.0, "antiRainbow": True, "unreadOnly": True,
    })
    api.call("POST", kobo, data={"name": "随身 Clara BW", "modelId": "kobo_clara_bw", "isColor": False})
    for file in uploads:
        api.call("POST", "/admin/api/kobo-send/upload", multipart={
            "file": {"name": file.name, "mimeType": "application/epub+zip", "buffer": file.read_bytes()},
        })
    # Register a secondary E-Ink reader session first, then keep the main capture session standard (isEink=False)
    # so visiting "/" renders the standard web bookshelf while /account displays both standard and E-Ink devices.
    eink_login = Request(
        f"{origin}/admin/api/auth/login",
        data=json.dumps(ADMIN).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Origin": origin,
            "X-FK115-UI": "1",
            "X-FK115-Device-Id": "docs-eink-demo",
            "User-Agent": "BooxBrowser/3.5 (Android 11; E-Ink)",
        },
        method="POST",
    )
    opener = build_opener(ProxyHandler({}))
    with opener.open(eink_login, timeout=min(timeout, 10)) as login_resp:
        eink_cookie = login_resp.headers.get("Set-Cookie", "").split(";", 1)[0]
    if eink_cookie:
        eink_reg = Request(
            f"{origin}/admin/api/me/devices/register",
            data=json.dumps({"deviceId": "docs-eink-demo", "label": "文石 Boox 阅读器", "isEink": True}).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Cookie": eink_cookie,
                "Origin": origin,
                "X-FK115-UI": "1",
                "User-Agent": "BooxBrowser/3.5 (Android 11; E-Ink)",
            },
            method="POST",
        )
        with opener.open(eink_reg, timeout=min(timeout, 10)) as resp:
            resp.read()

    api.call("POST", "/admin/api/me/devices/register", data={
        "deviceId": "docs-desktop-demo", "label": "桌面浏览器", "isEink": False,
    })
    ak_resp = api.call("POST", "/admin/api/auth/api-keys", data={"name": "Koharia 平板"})
    raw_api_key = ak_resp.get("key") if isinstance(ak_resp, dict) else None
    if raw_api_key:
        komga_req = Request(
            f"{origin}/api/v1/libraries",
            headers={"X-API-Key": raw_api_key, "User-Agent": "Koharia/1.4.0 (Android 14)"},
        )
        with opener.open(komga_req, timeout=min(timeout, 10)) as resp:
            resp.read()
    basic_token = b64encode(f"{ADMIN['username']}:{ADMIN['password']}".encode("utf-8")).decode("ascii")
    opds_req = Request(
        f"{origin}/api/opds/v1.2",
        headers={"Authorization": f"Basic {basic_token}", "User-Agent": "KOReader/2024.11"},
    )
    with opener.open(opds_req, timeout=min(timeout, 10)) as resp:
        resp.read()

    tokens = {"library_main": main, "library_archive": archive, "library_union": union,
              "collection": collection_id, "readlist": readlist_id}
    tokens.update({f"series_{key}": value for key, value in series.items()})
    tokens.update({f"book_{key}": values[0] for key, values in books.items()})
    return {key: url_id(value) for key, value in tokens.items()}


def dismiss_toasts(page):
    page.locator("#toast-root > *").evaluate_all("nodes => nodes.forEach(node => node.remove())")


def perform(page, action):
    kind = action["type"]
    locator = page.locator(action["selector"]).first if action.get("selector") else None
    timeout = action.get("timeoutMs", 3500)
    if kind == "click":
        locator.click(timeout=timeout)
    elif kind == "fill":
        locator.fill(action["value"], timeout=timeout)
    elif kind == "wait":
        if locator:
            locator.wait_for(state=action.get("state", "visible"), timeout=timeout)
        else:
            page.wait_for_function(action["expression"], timeout=timeout)
    elif kind == "scrollTo":
        if locator:
            locator.evaluate("(el, block) => el.scrollIntoView({block, behavior: 'instant'})",
                             action.get("block", "center"), timeout=timeout)
        else:
            page.evaluate("([x, y]) => scrollTo({left: x, top: y, behavior: 'instant'})",
                          [action.get("x", 0), action.get("y", 0)])
    elif kind == "eval":
        # wait_for_function also bounds async expressions that never resolve.
        page.wait_for_function("async () => { await (" + action["expression"] + "); return true; }",
                               timeout=timeout)
    elif kind == "dismissToasts":
        dismiss_toasts(page)


def new_context(browser, origin, **options):
    context = browser.new_context(
        base_url=origin, locale="zh-CN", timezone_id="UTC", device_scale_factor=SCALE,
        reduced_motion="reduce", service_workers="block", **options,
    )
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
    return context


def capture_shot(browser, origin, shot, theme, tokens, state, out_dir, timeout, display):
    key = f"{shot['id']}-{theme}"
    route = shot["route"].format_map(tokens)
    mode = "dark" if theme == "dark" else "light"
    context = new_context(browser, origin, viewport=shot["viewport"], color_scheme=mode, storage_state=state)
    try:
        context.add_init_script(THEME_SCRIPT % json.dumps(mode))
        context.add_init_script(TRACK_LAYOUT)
        page = context.new_page()
        page.set_default_timeout(timeout * 1000)
        response = page.goto(route, wait_until="domcontentloaded")
        if response is None or not response.ok or page.url.split("?", 1)[0].endswith("/login") and not route.startswith("/login"):
            status = response.status if response else "no response"
            raise CaptureError(f"{key}: navigation failed ({status})")
        if selector := shot.get("ready"):
            try:
                page.locator(selector).first.wait_for(state="visible")
            except PlaywrightError:
                raise CaptureError(f"{key}: route did not render {selector}") from None
        page.wait_for_function(VIEWPORT_READY)
        if route.startswith("/admin"):
            page.add_style_tag(content="#admin-update-banner { display: none !important; }")
        if route.startswith(("/account", "/kobo-send")):
            page.evaluate(STABLE_KOBO_ORDER)
        for action in shot.get("actions", []):
            try:
                perform(page, action)
            except (PlaywrightError, KeyError, TypeError, ValueError) as error:
                warn(f"{key}: {action['type']} {action.get('selector', '')} skipped ({str(error).splitlines()[0]}).")

        for condition in (VIEWPORT_READY, VIEWPORT_IMAGES, LAYOUT_IDLE):
            try:
                page.wait_for_function(condition, timeout=min(timeout * 1000, 5000))
            except PlaywrightError:
                warn(f"{key}: some viewport content was still loading.")
        if theme == "mono":
            page.add_style_tag(content="img { filter: grayscale(1); }")
        page.evaluate(REDACT_DISPLAY, display)
        dismiss_toasts(page)
        page.mouse.move(0, 0)
        callouts = []
        for spec in shot.get("callouts", []):
            try:
                rect = page.locator(spec["selector"]).first.evaluate(CALLOUT_RECT, timeout=650)
                if rect is None:
                    warn(f"{key}: callout {spec['label']} is outside the viewport.")
                else:
                    callouts.append({"label": spec["label"], "rect": rect})
            except PlaywrightError:
                warn(f"{key}: callout {spec['label']} skipped; selector {spec['selector']} was unavailable.")
        filename = f"{key}.png"
        page.screenshot(path=out_dir / filename, animations="disabled", caret="hide", scale="device")
        print(f"Captured {key}", flush=True)
        return {"id": shot["id"], "theme": theme, "file": filename, **shot["viewport"],
                "scale": SCALE, "callouts": callouts}
    finally:
        context.close()


def capture(args, selected):
    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = args.out_dir / "raw-manifest.json"
    manifest.unlink(missing_ok=True)
    if not selected:
        write_json(manifest, {"schemaVersion": 1, "shots": []})
        return
    binary = resolve_binary(args.binary)
    entries, failures = [], []
    setup = [shot for shot in selected if shot["route"] == "/setup"]
    other = [shot for shot in selected if shot["route"] != "/setup"]
    with mangaalpha_server(binary, args.out_dir, args.timeout) as (origin, data_dir), sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=args.headless, args=["--no-proxy-server", "--disable-background-networking"])
        demo_dir = args.demo_dir.resolve()
        now = datetime.now(timezone.utc)
        display = {
            "demoDate": [now.year, now.month, now.day],
            "redactions": [(str(demo_dir), "<DemoDir>"), (data_dir, "<DataDir>"), (origin, "http://localhost")],
        }

        def capture_list(shots, tokens, state):
            for shot in shots:
                for theme in shot["themes"]:
                    try:
                        auth = state if shot.get("requiresAuth", True) else None
                        entries.append(capture_shot(browser, origin, shot, theme, tokens, auth,
                                                    args.out_dir, args.timeout, display))
                    except (CaptureError, PlaywrightError) as error:
                        failures.append(f"{shot['id']}-{theme}")
                        warn(str(error))

        try:
            capture_list(setup, {}, None)
            if other:
                with new_context(browser, origin) as seed_context:
                    tokens = seed(API(seed_context.request, args.timeout), origin, demo_dir, args.timeout)
                    state = seed_context.storage_state()
                capture_list(other, tokens, state)
        finally:
            browser.close()
    if failures:
        raise CaptureError("Capture failed for: " + ", ".join(failures))
    write_json(manifest, {"schemaVersion": 1, "shots": entries})


def on_terminate(_signum, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="mangaalpha")
    parser.add_argument("--demo-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--headless", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--headed", action="store_false", dest="headless")
    parser.add_argument("--timeout", type=float, default=35, help="timeout in seconds for each major wait")
    add_selection_args(parser)
    args = parser.parse_args()
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be finite and positive")
    signal.signal(signal.SIGTERM, on_terminate)
    try:
        selected = [shot for shot in select_shots(args.tier, args.only) if shot["kind"] == "web"]
        capture(args, selected)
    except (CaptureError, PlaywrightError, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(f"Capture failed: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
