#!/usr/bin/env python3
"""Unit and headless Chromium E2E tests for scripts/verify-ui-layout.py."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VERIFY_SCRIPT = REPO_ROOT / "scripts" / "verify-ui-layout.py"
PRE_PUSH_HOOK = REPO_ROOT / "scripts" / "git-hooks" / "pre-push"
DRIFT_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "drift-check.yml"


def _load_verify_module():
    spec = importlib.util.spec_from_file_location("verify_ui_layout", VERIFY_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


verify_mod = _load_verify_module()


def _has_playwright_runtime() -> bool:
    try:
        if importlib.util.find_spec("playwright.sync_api") is not None:
            return True
    except ModuleNotFoundError:
        pass
    env_py = os.environ.get("MA_PLAYWRIGHT_PYTHON")
    if env_py and os.path.isfile(env_py):
        return True
    return shutil.which("playwright-python") is not None


def _parse_last_json_line(output: str) -> dict:
    for line in reversed(output.splitlines()):
        stripped = line.strip()
        if stripped.startswith("{") and stripped.endswith("}"):
            return json.loads(stripped)
    raise AssertionError(f"No JSON summary found in output:\n{output}")


def _init_temp_git_repo(root: Path) -> None:
    def git(*args: str) -> None:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")

    git("init", "-q")
    git("config", "user.name", "Test Runner")
    git("config", "user.email", "test@example.invalid")
    (root / "docs" / "changelog").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "changelog" / "v4.8.0.md").write_text(
        "# v4.8.0\n\nInitial release notes.\n", encoding="utf-8"
    )
    git("add", ".")
    git("commit", "-q", "-m", "initial commit")


class FastSkipAndChangeDetectionTests(unittest.TestCase):
    def test_pure_markdown_fast_skip_via_diff_files_under_half_second(self):
        env = dict(os.environ)
        # Prove fast-skip never tries to execute Playwright or inspect dist-dir.
        env["MA_PLAYWRIGHT_PYTHON"] = "/nonexistent/playwright-python"

        t0 = time.perf_counter()
        proc = subprocess.run(
            [
                sys.executable,
                str(VERIFY_SCRIPT),
                "--changed-only",
                "--diff-files",
                "docs/changelog/v4.8.0.md,docs/guide/faq.md",
                "--dist-dir",
                "/nonexistent/dist",
            ],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        elapsed = time.perf_counter() - t0

        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("fast-skip", proc.stdout)
        self.assertIn("pure markdown change, fast-skip.", proc.stdout)
        self.assertLess(
            elapsed,
            0.5,
            msg=f"Pure markdown fast-skip took too long: {elapsed:.3f}s",
        )

    def test_pure_markdown_fast_skip_in_real_git_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            changelog = repo / "docs" / "changelog" / "v4.8.0.md"
            changelog.write_text(
                "# v4.8.0\n\n<PageMetaBar role=\"所有用户\" since=\"v4.8.0\" />\n\n"
                "Clarify `<DataDir>` migration notes.\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "docs: update changelog prose"],
                cwd=str(repo),
                check=True,
            )

            t0 = time.perf_counter()
            proc = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--changed-only"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            elapsed = time.perf_counter() - t0

            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            self.assertIn("fast-skip", proc.stdout)
            self.assertLess(elapsed, 0.5, msg=f"Git fast-skip took {elapsed:.3f}s")

    def test_change_classification_matrix(self):
        must_trigger_paths = [
            "docs/.vitepress/theme/components/FeedbackCenter.vue",
            "docs/.vitepress/theme/custom.css",
            "docs/.vitepress/theme/index.ts",
            "docs/.vitepress/config.mts",
            "docs/.vitepress/config.ts",
            "package.json",
            "package-lock.json",
            "pnpm-lock.yaml",
            "scripts/verify-ui-layout.py",
            "docs/custom/DemoWidget.vue",
            "docs/public/extra.css",
        ]
        for rel_path in must_trigger_paths:
            with self.subTest(trigger_path=rel_path):
                should_run, reasons = verify_mod.evaluate_changed_files([rel_path])
                self.assertTrue(should_run, msg=f"Expected trigger for {rel_path}")
                self.assertTrue(reasons)

        must_skip_paths = [
            "docs/guide/faq.md",
            "docs/changelog/v4.8.0.md",
            "docs/clients/koreader.md",
            "README.md",
            "tools/docs-capture/check_drift.py",
        ]
        for rel_path in must_skip_paths:
            with self.subTest(skip_path=rel_path):
                should_run, reasons = verify_mod.evaluate_changed_files(
                    [rel_path],
                    diff_by_file={
                        rel_path: (
                            "@@ -1 +1,2 @@\n"
                            "+## 更新说明\n"
                            "+<PageMetaBar role=\"所有用户\" since=\"v4.8.0\" />\n"
                            "+数据目录位于 `<DataDir>`。\n"
                        )
                    },
                )
                self.assertFalse(should_run, msg=f"Unexpected trigger for {rel_path}: {reasons}")

    def test_markdown_diff_style_and_vue_markup_triggers(self):
        trigger_diffs = [
            "+<style>\n+.broken { width: 2000px; }\n+</style>\n",
            "+<style scoped>\n",
            "+<div style=\"width: 2000px\">wide</div>\n",
            "+<FeedbackCenter :style=\"{ height: '220px' }\" />\n",
            "+<FeedbackCenter :class=\"{ wide: true }\" />\n",
            "+<div class=\"custom-box\">hello</div>\n",
            "+<script setup>\n+const x = 1\n+</script>\n",
            "+<input type=\"text\" name=\"q\" />\n",
            "+<select name=\"mode\"><option value=\"a\">A</option></select>\n",
            "+<textarea rows=\"4\"></textarea>\n",
            "+<button type=\"button\">Submit</button>\n",
            "+<form action=\"/submit\">\n",
        ]
        for diff_text in trigger_diffs:
            with self.subTest(diff=diff_text.strip()):
                should_run, reasons = verify_mod.evaluate_changed_files(
                    ["docs/guide/faq.md"],
                    diff_by_file={"docs/guide/faq.md": diff_text},
                )
                self.assertTrue(should_run, msg=f"Expected trigger for md diff: {diff_text}")
                self.assertTrue(reasons)

        # Untouched context lines containing <style> and unrelated tag names like <format> must not trigger.
        context_only_diff = (
            "--- a/docs/guide/faq.md\n"
            "+++ b/docs/guide/faq.md\n"
            "@@ -10,3 +10,5 @@\n"
            " <style>\n"
            "+普通文字更新，未修改任何样式，支持 `<format>` 占位符。\n"
            " </style>\n"
        )
        should_run, reasons = verify_mod.evaluate_changed_files(
            ["docs/guide/faq.md"],
            diff_by_file={"docs/guide/faq.md": context_only_diff},
        )
        self.assertFalse(should_run, msg=f"Context-only line should not trigger: {reasons}")

    def test_markdown_style_diff_triggers_in_real_git_repo_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            page = repo / "docs" / "changelog" / "v4.8.0.md"
            page.write_text(
                "# v4.8.0\n\n<style>.oops { width: 2400px; }</style>\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "docs: add inline style block"],
                cwd=str(repo),
                check=True,
            )

            proc = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--changed-only", "--dry-run"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, verify_mod.DRY_RUN_TRIGGER_EXIT_CODE, msg=proc.stderr)
            self.assertIn("md-style-or-vue", proc.stdout)

    def test_base_ref_rev_parse_and_fail_closed_on_dangling_zero_or_single_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)

            # Single-commit repo (simulates shallow depth=1 or first commit without parent):
            # must NOT fall back to HEAD; must fail-closed and trigger UI check.
            self.assertIsNone(verify_mod.infer_base_ref(repo))
            proc_single = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--changed-only", "--dry-run"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc_single.returncode,
                verify_mod.DRY_RUN_TRIGGER_EXIT_CODE,
                msg=f"Single-commit repo must fail-closed:\n{proc_single.stdout}\n{proc_single.stderr}",
            )
            self.assertIn("git-diff-unresolved", proc_single.stdout)

            # Dirty working tree in a single-commit repo must still fail-closed (never fall back to HEAD).
            (repo / "docs" / "changelog" / "v4.8.0.md").write_text(
                "# v4.8.0\n\nDirty prose change.\n", encoding="utf-8"
            )
            self.assertIsNone(verify_mod.infer_base_ref(repo))

            # Add a pure-markdown second commit so HEAD~1 exists.
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(
                ["git", "commit", "-q", "-m", "docs: pure markdown update"],
                cwd=str(repo),
                check=True,
            )

            # Nonexistent 40-hex SHA and all-zero SHA must fail _git_rev_parse via ^{commit}
            # and fail-closed instead of silently falling back to HEAD~1.
            dangling_sha = "a" * 40
            zero_sha = "0" * 40
            self.assertIsNone(verify_mod._git_rev_parse(repo, dangling_sha))
            self.assertIsNone(verify_mod._git_rev_parse(repo, zero_sha))
            self.assertIsNone(verify_mod.infer_base_ref(repo, dangling_sha))
            self.assertIsNone(verify_mod.infer_base_ref(repo, zero_sha))

            for bad_base in (dangling_sha, zero_sha):
                with self.subTest(bad_base=bad_base):
                    proc_bad = subprocess.run(
                        [
                            sys.executable,
                            str(VERIFY_SCRIPT),
                            "--changed-only",
                            "--base-ref",
                            bad_base,
                            "--dry-run",
                        ],
                        cwd=str(repo),
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        proc_bad.returncode,
                        verify_mod.DRY_RUN_TRIGGER_EXIT_CODE,
                        msg=f"Expected fail-closed for --base-ref {bad_base}, got rc={proc_bad.returncode}",
                    )
                    self.assertIn("git-diff-unresolved", proc_bad.stdout)

    def test_unicode_git_paths_and_quoted_unified_diff_parsing(self):
        # Octal-quoted git unified diff path decoding.
        quoted_diff = (
            'diff --git "a/docs/\\344\\270\\255\\346\\226\\207.md" "b/docs/\\344\\270\\255\\346\\226\\207.md"\n'
            '--- "a/docs/\\344\\270\\255\\346\\226\\207.md"\n'
            '+++ "b/docs/\\344\\270\\255\\346\\226\\207.md"\n'
            "@@ -1 +1,2 @@\n"
            "+<input type=\"text\" />\n"
        )
        parsed = verify_mod.parse_unified_diff_by_file(quoted_diff)
        self.assertIn("docs/中文.md", parsed)
        should_run, reasons = verify_mod.evaluate_changed_files(["docs/中文.md"], diff_by_file=parsed)
        self.assertTrue(should_run, msg="Expected quoted Unicode .md diff with <input> to trigger")
        self.assertTrue(reasons)

        # Real git repo with non-ASCII Markdown filename (even if repo config sets core.quotePath=true).
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)
            subprocess.run(["git", "config", "core.quotePath", "true"], cwd=str(repo), check=True)
            cn_doc = repo / "docs" / "guide" / "中文指南.md"
            cn_doc.parent.mkdir(parents=True, exist_ok=True)
            cn_doc.write_text("# 中文指南\n\n纯文本说明。\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "docs: add chinese prose"], cwd=str(repo), check=True)

            proc_skip = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--changed-only", "--dry-run"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_skip.returncode, 0, msg=f"Expected pure Chinese prose skip:\n{proc_skip.stdout}\n{proc_skip.stderr}")

            cn_doc.write_text("# 中文指南\n\n<input type=\"text\" placeholder=\"test\" />\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
            subprocess.run(["git", "commit", "-q", "-m", "docs: add raw input in chinese doc"], cwd=str(repo), check=True)

            proc_trig = subprocess.run(
                [sys.executable, str(VERIFY_SCRIPT), "--changed-only", "--dry-run"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc_trig.returncode,
                verify_mod.DRY_RUN_TRIGGER_EXIT_CODE,
                msg=f"Expected raw <input> in Chinese doc to trigger:\n{proc_trig.stdout}\n{proc_trig.stderr}",
            )

    def test_clean_url_static_handler_resolves_dotted_version_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            (dist / "changelog").mkdir(parents=True, exist_ok=True)
            (dist / "assets").mkdir(parents=True, exist_ok=True)
            (dist / "changelog" / "v4.8.0.html").write_text(
                "<!doctype html><html><body><h1>v4.8.0</h1></body></html>",
                encoding="utf-8",
            )
            (dist / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")

            with verify_mod.StaticSiteServer(dist) as server:
                with urllib.request.urlopen(f"{server.base_url}/changelog/v4.8.0") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                    self.assertIn("<h1>v4.8.0</h1>", resp.read().decode("utf-8"))

                with urllib.request.urlopen(f"{server.base_url}/assets/app.js") as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("console.log('ok');", resp.read().decode("utf-8"))

                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{server.base_url}/assets/missing.js")
                self.assertEqual(ctx.exception.code, 404)

    def test_bilingual_default_routes_and_feedback_route_matching(self):
        self.assertEqual(
            verify_mod.DEFAULT_ROUTES,
            (
                "/",
                "/feedback",
                "/clients/koreader",
                "/en/",
                "/en/feedback",
                "/en/clients/koreader",
            ),
        )
        for fb_route in ("/feedback", "/feedback/", "/en/feedback", "/en/feedback/"):
            with self.subTest(feedback_route=fb_route):
                self.assertTrue(verify_mod._is_feedback_route(fb_route))
        for non_fb_route in ("/", "/en/", "/clients/koreader", "/en/clients/koreader"):
            with self.subTest(non_feedback_route=non_fb_route):
                self.assertFalse(verify_mod._is_feedback_route(non_fb_route))


class HeadlessChromiumE2ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not _has_playwright_runtime():
            if os.environ.get("MA_REQUIRE_PLAYWRIGHT") == "1":
                raise AssertionError(
                    "MA_REQUIRE_PLAYWRIGHT=1 is set, but Playwright Chromium is unavailable."
                )
            raise unittest.SkipTest("Playwright Chromium runtime not available in this environment")

    def _run_verify(self, dist_dir: Path, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(VERIFY_SCRIPT),
                "--dist-dir",
                str(dist_dir),
                "--skip-build",
                "--force",
                *extra_args,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_red_catches_flex_stretched_220px_single_line_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Flex Stretched Input Fixture</title>
  <style>
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    .broken-field {
      display: flex;
      flex-direction: column;
      gap: 6px;
      min-height: 260px;
      max-width: 340px;
    }
    .broken-field input {
      flex: 1 1 220px;
      box-sizing: border-box;
      padding: 8px 12px;
    }
  </style>
</head>
<body>
  <form>
    <label class="broken-field">
      <span>显示名称</span>
      <input id="stretched-input" type="text" placeholder="会被纵向 Flex 撑成 220px" />
    </label>
  </form>
</body>
</html>
""",
                encoding="utf-8",
            )

            proc = self._run_verify(dist, "--routes", "/")
            self.assertNotEqual(proc.returncode, 0, msg="Expected non-zero exit for 220px input")

            summary = _parse_last_json_line(proc.stdout)
            shots_dir = summary.get("screenshots_dir")
            try:
                self.assertEqual(summary["status"], "fail")
                self.assertTrue(shots_dir and Path(shots_dir).is_dir())
                self.assertGreaterEqual(len(list(Path(shots_dir).glob("*.png"))), 4)

                input_violations = [
                    f
                    for f in summary["failures"]
                    if f["rule"] == "input_geometry" and "stretched-input" in f["selector"]
                ]
                self.assertTrue(
                    input_violations,
                    msg=f"Expected input_geometry violation for #stretched-input, got: {summary['failures']}",
                )
                first = input_violations[0]
                self.assertGreaterEqual(first["measured_rect"]["height"], 200.0)
                self.assertIn("72", first["detail"])
                self.assertIn("input#stretched-input", proc.stderr)
            finally:
                if shots_dir:
                    shutil.rmtree(shots_dir, ignore_errors=True)

    def test_red_catches_horizontal_overflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Horizontal Overflow Fixture</title>
  <style>
    body { margin: 0; }
    #overflow-banner { width: 2000px; height: 48px; background: #245bc3; }
  </style>
</head>
<body>
  <div id="overflow-banner">Wide element causing horizontal overflow</div>
</body>
</html>
""",
                encoding="utf-8",
            )

            proc = self._run_verify(
                dist, "--routes", "/", "--save-screenshots", str(shots)
            )
            self.assertNotEqual(proc.returncode, 0, msg="Expected non-zero exit for overflow")
            summary = _parse_last_json_line(proc.stdout)
            overflow_violations = [
                f for f in summary["failures"] if f["rule"] == "horizontal_overflow"
            ]
            self.assertEqual(len(overflow_violations), 4)
            for v in overflow_violations:
                self.assertGreater(
                    v["measured_rect"]["scrollWidth"],
                    v["measured_rect"]["innerWidth"] + 2,
                )

    def test_red_catches_same_origin_static_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <title>Missing Asset Fixture</title>
  <script src="/assets/does-not-exist.js"></script>
</head>
<body><main><h1>Missing static asset</h1></main></body>
</html>
""",
                encoding="utf-8",
            )

            proc = self._run_verify(
                dist, "--routes", "/", "--save-screenshots", str(shots)
            )
            self.assertNotEqual(proc.returncode, 0, msg="Expected non-zero exit for same-origin 404")
            summary = _parse_last_json_line(proc.stdout)
            http_violations = [
                f for f in summary["failures"] if f["rule"] == "same_origin_http_error"
            ]
            self.assertTrue(http_violations, msg=f"Expected same_origin_http_error, got: {summary}")

    def test_green_normal_form_and_clean_url_and_offline_api_mock(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            dist.mkdir()
            svg_data_uri = (
                "data:image/svg+xml;utf8,"
                "<svg xmlns='http://www.w3.org/2000/svg' width='320' height='200'>"
                "<rect width='320' height='200' fill='%23245bc3'/></svg>"
            )
            (dist / "index.html").write_text(
                f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Healthy Form Fixture</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 16px; font-family: sans-serif; background: #fff; color: #111; }}
    html.dark body {{ background: #121212; color: #eee; }}
    .form-wrap {{ max-width: 340px; display: flex; flex-direction: column; gap: 12px; }}
    input[type="text"], select {{ width: 100%; height: 40px; padding: 0 12px; }}
    textarea {{ width: 100%; height: 120px; padding: 8px 12px; }}
    button.primary {{ width: 140px; height: 40px; padding: 8px 16px; }}
    .themed-shot__zoom {{ display: block; max-width: 100%; padding: 0; border: 1px solid #ccc; }}
    .themed-shot__zoom img {{ display: block; max-width: 100%; height: auto; }}
  </style>
</head>
<body>
  <main class="form-wrap">
    <form>
      <input id="title-input" type="text" value="MangaAlpha" />
      <select id="mode-select"><option value="a">默认策略</option></select>
      <textarea id="desc-area">正常多行描述文本框</textarea>
      <button type="submit" class="primary">提交表单</button>
    </form>
    <button type="button" class="themed-shot__zoom" aria-label="放大截图">
      <img src="{svg_data_uri}" alt="预览图" width="320" height="200" />
    </button>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            (dist / "feedback.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Feedback Clean URL Fixture</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    .ma-fb-btn { height: 40px; padding: 8px 16px; }
    .ma-fb-input { width: 100%; height: 38px; padding: 0 12px; }
    .ma-fb-claim-toggle { background: none; border: none; padding: 0; font-size: 13px; line-height: 1.5; }
  </style>
</head>
<body>
  <main class="ma-fb-root" id="fb-app">
    <div class="ma-fb-loading">加载中…</div>
  </main>
  <script>
    Promise.all([
      fetch('/api/feedback/v1/me').then((r) => r.json()),
      fetch('https://api.malpha.cc/v1/ping').then((r) => r.json()),
    ]).then(async ([me, ext]) => {
      const root = document.getElementById('fb-app');
      if (!me.ok || !ext.ok) {
        root.textContent = 'unexpected';
        return;
      }
      if (!me.authenticated) {
        root.innerHTML = '<button type="button" class="ma-fb-btn">使用 GitHub 登录</button>';
        return;
      }
      const codesResp = await fetch('/api/feedback/v1/maintainer/codes').then((r) => r.json());
      const firstItem = (codesResp.items && codesResp.items[0]) || null;
      root.innerHTML = `
        <section>
          <button type="button" class="ma-fb-claim-toggle" aria-expanded="false">▸ 认领专属反馈码</button>
          <div id="claim-slot"></div>
        </section>
        <section class="ma-fb-maintainer-card">
          <form class="ma-fb-m-form">
            <input id="m-display" type="text" class="ma-fb-input" placeholder="显示名称" />
            <select id="m-telemetry" class="ma-fb-input"><option value="permanent">长期</option></select>
            <button type="submit" class="ma-fb-btn">签发专属反馈码</button>
          </form>
          ${firstItem ? '<div class="ma-fb-m-row"><button type="button" class="ma-fb-btn" id="edit-btn">编辑</button><div id="edit-slot"></div></div>' : ''}
        </section>
      `;
      root.querySelector('.ma-fb-claim-toggle').addEventListener('click', (ev) => {
        ev.currentTarget.setAttribute('aria-expanded', 'true');
        document.getElementById('claim-slot').innerHTML =
          '<div class="ma-fb-claim-panel"><input id="claim-input" type="password" class="ma-fb-input" /></div>';
      });
      const editBtn = document.getElementById('edit-btn');
      if (editBtn) {
        editBtn.addEventListener('click', () => {
          document.getElementById('edit-slot').innerHTML =
            '<div class="ma-fb-m-edit"><input id="edit-display" type="text" class="ma-fb-input" /></div>';
        });
      }
    });
  </script>
</body>
</html>
""",
                encoding="utf-8",
            )

            proc = self._run_verify(dist, "--routes", "/,/feedback")
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"Expected green pass.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["status"], "pass")
            # / (4 checks) + /feedback guest (4 checks) + /feedback maintainer (4 checks)
            self.assertEqual(summary["checks"], 12)
            self.assertEqual(summary["failure_count"], 0)
            self.assertGreater(summary["controls_checked"], 0)
            # 2 on / + 4 on /feedback [maintainer] (display, telemetry, claim, edit) = 6 per viewport/theme = 24
            self.assertEqual(summary["input_select_controls_checked"], 24)
            # Default temp screenshot directory must be auto-cleaned on success.
            self.assertNotIn("screenshots_dir", summary)

    def test_red_feedback_fails_when_zero_form_controls_or_broken_maintainer_input(self):
        # Case A: /feedback never mounts any <input>/<select> even in maintainer mode -> must fail.
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "feedback.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8" /><title>Empty Feedback Fixture</title></head>
<body><main><button type="button" style="height: 36px; padding: 6px 14px;">登录</button></main></body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/feedback", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected failure when /feedback mounts 0 inputs/selects")
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["input_select_controls_checked"], 0)
            missing_rules = [f for f in summary["failures"] if f["rule"] == "missing_form_controls"]
            self.assertEqual(len(missing_rules), 4)

        # Case B: /feedback claim panel input is flex-stretched to 220px -> caught in maintainer state.
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "feedback.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Broken Claim Input Fixture</title>
  <style>
    body { margin: 0; padding: 16px; }
    .ma-fb-claim-panel { display: flex; flex-direction: column; min-height: 240px; }
    .ma-fb-claim-panel input { flex: 1 1 220px; }
  </style>
</head>
<body>
  <main class="ma-fb-root" id="app"></main>
  <script>
    fetch('/api/feedback/v1/me').then((r) => r.json()).then((me) => {
      const app = document.getElementById('app');
      if (!me.authenticated) {
        app.innerHTML = '<button type="button" style="height: 36px; padding: 6px 14px;">登录</button>';
        return;
      }
      app.innerHTML = '<button type="button" class="ma-fb-claim-toggle">认领</button><div id="slot"></div>';
      app.querySelector('.ma-fb-claim-toggle').addEventListener('click', () => {
        document.getElementById('slot').innerHTML =
          '<div class="ma-fb-claim-panel"><input id="broken-claim" type="password" /></div>';
      });
    });
  </script>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/feedback", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected claim panel stretched input to fail")
            summary = _parse_last_json_line(proc.stdout)
            claim_failures = [
                f
                for f in summary["failures"]
                if f["rule"] == "input_geometry"
                and "broken-claim" in f["selector"]
                and "[maintainer]" in f["route"]
            ]
            self.assertEqual(len(claim_failures), 4)

    def test_red_catches_zero_height_squashed_input_and_green_skips_closed_details(self):
        # RED: visible input squashed to height: 0 must NOT be skipped as invisible.
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Squashed Input Fixture</title>
  <style>
    body { margin: 0; padding: 16px; }
    #squashed-input {
      display: block;
      width: 200px;
      height: 0;
      padding: 0;
      border: 0;
      overflow: hidden;
    }
  </style>
</head>
<body>
  <form><input id="squashed-input" type="text" /></form>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected 0px squashed input to fail")
            summary = _parse_last_json_line(proc.stdout)
            squashed = [
                f
                for f in summary["failures"]
                if f["rule"] == "input_geometry" and "squashed-input" in f["selector"]
            ]
            self.assertEqual(len(squashed), 4)
            self.assertEqual(squashed[0]["measured_rect"]["height"], 0.0)

        # GREEN: controls inside closed <details> and sr-only elements must not false-positive;
        # non-/feedback fixture with 0 visible inputs must still pass.
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Closed Details Fixture</title>
  <style>
    body { margin: 0; padding: 16px; }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      border: 0;
    }
  </style>
</head>
<body>
  <main>
    <details>
      <summary>展开折叠区</summary>
      <input id="collapsed-details-input" type="text" style="height: 0; padding: 0; border: 0;" />
    </details>
    <input id="sr-only-input" class="sr-only" type="text" />
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/")
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"Closed <details> must not false-positive.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["input_select_controls_checked"], 0)
            self.assertEqual(summary["failure_count"], 0)

    def test_red_catches_below_the_fold_lazy_same_origin_image_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Below-The-Fold Lazy Image 404 Fixture</title>
  <style>
    body { margin: 0; padding: 16px; }
    .spacer { height: 3200px; }
  </style>
</head>
<body>
  <main>
    <h1>Top content</h1>
    <div class="spacer"></div>
    <img src="/assets/below-fold-missing.png" alt="missing lazy image" loading="lazy" width="240" height="120" />
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected below-the-fold lazy image 404 to fail")
            summary = _parse_last_json_line(proc.stdout)
            lazy_404s = [
                f
                for f in summary["failures"]
                if f["rule"] == "same_origin_http_error"
                and "/assets/below-fold-missing.png" in f["selector"]
            ]
            self.assertEqual(len(lazy_404s), 4, msg=f"Expected 4 lazy 404 failures, got: {summary['failures']}")

    def test_reexec_with_diff_patch_stdin_does_not_recheck_and_fast_skip(self):
        playwright_py = verify_mod.resolve_playwright_python()
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            dist.mkdir()
            (dist / "index.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8" /><style>#wide { width: 2000px; height: 20px; }</style></head>
<body><div id="wide">overflow</div></body>
</html>
""",
                encoding="utf-8",
            )
            env = dict(os.environ)
            env["MA_PLAYWRIGHT_PYTHON"] = playwright_py
            env.pop("_MA_UI_LAYOUT_REEXEC", None)
            patch_stdin = "+<style>.broken { width: 2000px; }</style>\n"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(VERIFY_SCRIPT),
                    "--changed-only",
                    "--diff-files",
                    "docs/guide/faq.md",
                    "--diff-patch",
                    "-",
                    "--dist-dir",
                    str(dist),
                    "--skip-build",
                    "--routes",
                    "/",
                    "--save-screenshots",
                    str(shots),
                ],
                input=patch_stdin,
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertNotIn("fast-skip", proc.stdout, msg="Re-exec must not re-read empty stdin and fast-skip")
            self.assertNotEqual(proc.returncode, 0, msg="Expected Chromium check to run and fail on overflow")
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["status"], "fail")

            # Also directly verify the post-exec child contract (_MA_UI_LAYOUT_REEXEC=1 with
            # drained/empty stdin) so CI environments where sys.executable already has Playwright
            # still exercise the guard path.
            env_reexec = dict(env)
            env_reexec["_MA_UI_LAYOUT_REEXEC"] = "1"
            proc_child = subprocess.run(
                [
                    playwright_py,
                    str(VERIFY_SCRIPT),
                    "--changed-only",
                    "--diff-files",
                    "docs/guide/faq.md",
                    "--diff-patch",
                    "-",
                    "--dist-dir",
                    str(dist),
                    "--skip-build",
                    "--routes",
                    "/",
                    "--save-screenshots",
                    str(shots),
                ],
                input="",
                capture_output=True,
                text=True,
                env=env_reexec,
                check=False,
            )
            self.assertNotIn("fast-skip", proc_child.stdout)
            self.assertNotEqual(proc_child.returncode, 0)
            self.assertEqual(_parse_last_json_line(proc_child.stdout)["status"], "fail")

    def test_green_dotted_changelog_clean_url_in_chromium(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            (dist / "changelog").mkdir(parents=True, exist_ok=True)
            (dist / "changelog" / "v4.8.0.html").write_text(
                """<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /></head>
<body><main><h1>MangaAlpha v4.8.0</h1></main></body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/changelog/v4.8.0")
            self.assertEqual(proc.returncode, 0, msg=f"Expected dotted cleanUrl pass:\n{proc.stdout}\n{proc.stderr}")
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["status"], "pass")
            self.assertEqual(summary["checks"], 4)

    def test_green_english_routes_and_en_feedback_maintainer_edit_button(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            (dist / "en" / "clients").mkdir(parents=True, exist_ok=True)
            (dist / "en" / "index.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /></head>
<body>
  <main>
    <h1>MangaAlpha</h1>
    <p>Self-hosted multi-source manga server. Glob example: <code>**/*</code></p>
    <pre><code>**kwargs</code></pre>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            (dist / "en" / "clients" / "koreader.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /></head>
<body><main><h1>Official KOReader Plugin</h1></main></body>
</html>
""",
                encoding="utf-8",
            )
            (dist / "en" / "feedback.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Feedback Center</title>
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    .ma-fb-btn { height: 40px; padding: 8px 16px; }
    .ma-fb-input { width: 100%; height: 38px; padding: 0 12px; }
    .ma-fb-claim-toggle { background: none; border: none; padding: 0; font-size: 13px; line-height: 1.5; }
  </style>
</head>
<body>
  <main class="ma-fb-root" id="fb-app">
    <div class="ma-fb-loading">Connecting…</div>
  </main>
  <script>
    fetch('/api/feedback/v1/me').then((r) => r.json()).then(async (me) => {
      const root = document.getElementById('fb-app');
      if (!me.authenticated) {
        root.innerHTML = '<button type="button" class="ma-fb-btn">Sign in with GitHub</button>';
        return;
      }
      const codesResp = await fetch('/api/feedback/v1/maintainer/codes').then((r) => r.json());
      const firstItem = (codesResp.items && codesResp.items[0]) || null;
      root.innerHTML = `
        <section>
          <button type="button" class="ma-fb-claim-toggle" aria-expanded="false">▸ Claim feedback code</button>
          <div id="claim-slot"></div>
        </section>
        <section class="ma-fb-maintainer-card">
          <form class="ma-fb-m-form">
            <input id="en-m-display" type="text" class="ma-fb-input" placeholder="Display name" />
            <select id="en-m-telemetry" class="ma-fb-input"><option value="permanent">Permanent</option></select>
            <button type="submit" class="ma-fb-btn">Issue Feedback Code</button>
          </form>
          ${firstItem ? '<div class="ma-fb-m-row"><button type="button" class="ma-fb-btn" data-ma-fb-action="edit" id="en-edit-btn">Edit</button><div id="edit-slot"></div></div>' : ''}
        </section>
      `;
      root.querySelector('.ma-fb-claim-toggle').addEventListener('click', (ev) => {
        ev.currentTarget.setAttribute('aria-expanded', 'true');
        document.getElementById('claim-slot').innerHTML =
          '<div class="ma-fb-claim-panel"><input id="en-claim-input" type="password" class="ma-fb-input" /></div>';
      });
      const editBtn = document.getElementById('en-edit-btn');
      if (editBtn) {
        editBtn.addEventListener('click', () => {
          document.getElementById('edit-slot').innerHTML =
            '<div class="ma-fb-m-edit"><input id="en-edit-display" type="text" class="ma-fb-input" /></div>';
        });
      }
    });
  </script>
</body>
</html>
""",
                encoding="utf-8",
            )

            proc = self._run_verify(dist, "--routes", "/en/,/en/feedback,/en/clients/koreader")
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"Expected English routes to pass.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["status"], "pass")
            # /en/ (4) + /en/feedback guest (4) + /en/feedback maintainer (4) + /en/clients/koreader (4)
            self.assertEqual(summary["checks"], 16)
            # 4 inputs/selects on /en/feedback [maintainer] (display, telemetry, claim, edit) * 4 = 16
            self.assertEqual(summary["input_select_controls_checked"], 16)

    def test_red_catches_leaked_raw_markdown_bold_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            (dist / "en").mkdir(parents=True, exist_ok=True)
            (dist / "en" / "index.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head><meta charset="utf-8" /><meta name="viewport" content="width=device-width, initial-scale=1" /></head>
<body>
  <main>
    <p id="leaked-prose">This has **unparsed bold** markers.</p>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/en/", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected leaked raw ** markers to fail")
            summary = _parse_last_json_line(proc.stdout)
            leaked = [
                f
                for f in summary["failures"]
                if f["rule"] == "leaked_markdown_emphasis" and "leaked-prose" in f["selector"]
            ]
            self.assertEqual(len(leaked), 4)

    def test_red_catches_english_midword_break_on_buttons_nav_and_badges(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            (dist / "en").mkdir(parents=True, exist_ok=True)
            (dist / "en" / "index.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    header nav { display: flex; gap: 12px; }
    #bad-nav { width: 52px; word-break: break-all; display: inline-block; }
    #bad-btn { width: 56px; min-height: 36px; padding: 6px; word-break: break-all; }
    #bad-badge { display: inline-block; width: 54px; overflow-wrap: anywhere; }
  </style>
</head>
<body>
  <header><nav><a id="bad-nav" href="/en/guide">Documentation</a></nav></header>
  <main>
    <button id="bad-btn" type="button">Settings</button>
    <span id="bad-badge" class="VPBadge">Contributor</span>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/en/", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected English mid-word break to fail")
            summary = _parse_last_json_line(proc.stdout)
            midword_failures = [f for f in summary["failures"] if f["rule"] == "en_midword_break"]
            selectors = {f["selector"] for f in midword_failures}
            for expected_id in ("bad-nav", "bad-btn", "bad-badge"):
                self.assertTrue(
                    any(expected_id in sel for sel in selectors),
                    msg=f"Expected en_midword_break for #{expected_id}, got: {midword_failures}",
                )

    def test_red_catches_wrapped_topnav_item_badge_and_overwrapped_action_button(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            shots = Path(tmp) / "shots"
            (dist / "en").mkdir(parents=True, exist_ok=True)
            (dist / "en" / "index.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    header nav a { display: inline-block; width: 64px; }
    .VPBadge { display: inline-block; width: 72px; }
    #crushed-btn { width: 76px; padding: 6px 8px; }
  </style>
</head>
<body>
  <header><nav><a id="wrapped-nav" href="/en/guide">User Manual Guide</a></nav></header>
  <main>
    <span id="wrapped-badge" class="VPBadge">Core Maintainer</span>
    <button id="crushed-btn" type="button">Download Accelerated Release Bundle</button>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/en/", "--save-screenshots", str(shots))
            self.assertNotEqual(proc.returncode, 0, msg="Expected wrapped nav/badge/button to fail")
            summary = _parse_last_json_line(proc.stdout)
            rules_hit = {f["rule"] for f in summary["failures"]}
            self.assertIn("nav_item_line_budget", rules_hit, msg=f"Missing nav_item_line_budget: {summary['failures']}")
            self.assertIn("badge_line_budget", rules_hit, msg=f"Missing badge_line_budget: {summary['failures']}")
            self.assertIn("button_line_budget", rules_hit, msg=f"Missing button_line_budget: {summary['failures']}")

    def test_green_clean_bilingual_nav_badges_and_buttons(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            (dist / "en").mkdir(parents=True, exist_ok=True)
            (dist / "en" / "index.html").write_text(
                """<!doctype html>
<html lang="en-US">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; padding: 16px; font-family: sans-serif; }
    header nav { display: flex; gap: 16px; }
    header nav a { white-space: nowrap; }
    .VPBadge { display: inline-block; white-space: nowrap; padding: 2px 8px; }
    button.primary { height: 40px; padding: 8px 16px; white-space: nowrap; }
    .ma-fb-kpi-btn { display: flex; flex-direction: column; gap: 4px; width: 180px; height: 72px; padding: 10px 12px; text-align: left; }
    .ma-fb-kpi-head { display: flex; justify-content: space-between; width: 100%; font-size: 12px; }
  </style>
</head>
<body>
  <header><nav><a href="/en/guide">Guide</a><a href="/en/clients">Clients</a></nav></header>
  <main>
    <span class="VPBadge">Core User</span>
    <button class="primary" type="button">Download APK</button>
    <button class="ma-fb-kpi ma-fb-kpi-btn" type="button">
      <span class="ma-fb-kpi-head"><span>Badges</span><span>All ▾</span></span>
      <strong>2 / 3</strong>
    </button>
  </main>
</body>
</html>
""",
                encoding="utf-8",
            )
            proc = self._run_verify(dist, "--routes", "/en/")
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"Expected clean English typography fixture to pass.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}",
            )
            summary = _parse_last_json_line(proc.stdout)
            self.assertEqual(summary["failure_count"], 0)


class HookWorkflowAndPrivacyStaticTests(unittest.TestCase):
    def test_pre_push_hook_chains_verify_ui_layout_changed_only(self):
        self.assertTrue(PRE_PUSH_HOOK.is_file())
        mode = PRE_PUSH_HOOK.stat().st_mode
        self.assertTrue(mode & stat.S_IXUSR, msg="pre-push hook must be executable")
        self.assertTrue(VERIFY_SCRIPT.stat().st_mode & stat.S_IXUSR, msg="verify-ui-layout.py must be executable")

        text = PRE_PUSH_HOOK.read_text(encoding="utf-8")
        drift_pos = text.find("check_drift.py")
        ui_pos = text.find("verify-ui-layout.py")
        self.assertGreater(drift_pos, -1)
        self.assertGreater(ui_pos, drift_pos, msg="verify-ui-layout.py must run after check_drift.py")
        self.assertIn("--changed-only", text)
        self.assertIn("--base-ref", text)
        self.assertIn("--head-ref", text)
        self.assertIn("PUSH_REFSPECS", text)

    def test_pre_push_hook_stdin_refspec_delete_tag_and_cross_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _init_temp_git_repo(repo)

            def git(*args: str) -> str:
                proc = subprocess.run(
                    ["git", *args],
                    cwd=str(repo),
                    capture_output=True,
                    text=True,
                    check=True,
                )
                return proc.stdout.strip()

            base_sha = git("rev-parse", "HEAD")
            # Simulate refs/remotes/origin/main pointing at initial commit.
            git("update-ref", "refs/remotes/origin/main", base_sha)

            # Prepare hook + stub drift script + real verify-ui-layout.py in temp repo.
            (repo / "tools" / "docs-capture").mkdir(parents=True, exist_ok=True)
            (repo / "tools" / "docs-capture" / "check_drift.py").write_text(
                "#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n",
                encoding="utf-8",
            )
            (repo / "scripts" / "git-hooks").mkdir(parents=True, exist_ok=True)
            hook_copy = repo / "scripts" / "git-hooks" / "pre-push"
            shutil.copy2(PRE_PUSH_HOOK, hook_copy)
            shutil.copy2(VERIFY_SCRIPT, repo / "scripts" / "verify-ui-layout.py")

            # Create a pure-markdown branch (md-branch) ahead of base_sha.
            git("checkout", "-q", "-b", "md-branch")
            (repo / "docs" / "changelog" / "v4.8.0.md").write_text(
                "# v4.8.0\n\nPure prose update on md-branch.\n", encoding="utf-8"
            )
            git("add", "docs/changelog/v4.8.0.md")
            git("commit", "-q", "-m", "docs: pure markdown on md-branch")
            md_sha = git("rev-parse", "HEAD")

            # Switch to another branch and create uncommitted .vue edit on HEAD
            # to prove cross-branch push inspects md-branch, NOT current HEAD/working tree.
            git("checkout", "-q", "-b", "ui-wip", base_sha)
            vue_file = repo / "docs" / ".vitepress" / "theme" / "Demo.vue"
            vue_file.parent.mkdir(parents=True, exist_ok=True)
            vue_file.write_text("<template><div /></template>\n", encoding="utf-8")
            git("add", str(vue_file))
            git("commit", "-q", "-m", "ui: change vue on ui-wip")
            ui_sha = git("rev-parse", "HEAD")

            zero_sha = "0" * 40
            env = dict(os.environ)
            # Ensure fast-skip paths never invoke Playwright.
            env["MA_PLAYWRIGHT_PYTHON"] = "/nonexistent/playwright-python"

            # 1. Pure branch deletion -> skips UI check.
            proc_del = subprocess.run(
                ["bash", str(hook_copy), "origin", "https://example.invalid/repo.git"],
                cwd=str(repo),
                input=f"(delete) {zero_sha} refs/heads/old-branch {base_sha}\n",
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc_del.returncode, 0, msg=proc_del.stderr)
            self.assertIn("Pure ref deletion", proc_del.stdout)

            # 2. Pure tag push on already-pushed base_sha -> skips UI check.
            git("tag", "-a", "v4.8.0", base_sha, "-m", "v4.8.0")
            tag_sha = git("rev-parse", "v4.8.0")
            proc_tag = subprocess.run(
                ["bash", str(hook_copy), "origin", "https://example.invalid/repo.git"],
                cwd=str(repo),
                input=f"refs/tags/v4.8.0 {tag_sha} refs/tags/v4.8.0 {zero_sha}\n",
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc_tag.returncode, 0, msg=proc_tag.stderr)
            self.assertIn("already-pushed commit", proc_tag.stdout)

            # 3. Cross-branch push of md-branch while HEAD is on ui-wip (.vue change) -> fast-skips!
            proc_cross = subprocess.run(
                ["bash", str(hook_copy), "origin", "https://example.invalid/repo.git"],
                cwd=str(repo),
                input=f"refs/heads/md-branch {md_sha} refs/heads/main {base_sha}\n",
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc_cross.returncode, 0, msg=f"STDOUT:\n{proc_cross.stdout}\nSTDERR:\n{proc_cross.stderr}")
            self.assertIn("fast-skip", proc_cross.stdout)

            # 4. Verify ui-wip push passes exact --base-ref and --head-ref to verify-ui-layout.py.
            args_log = repo / "verify-args.json"
            (repo / "scripts" / "verify-ui-layout.py").write_text(
                f"#!/usr/bin/env python3\nimport json, sys\nopen({str(args_log)!r}, 'w').write(json.dumps(sys.argv[1:]))\n",
                encoding="utf-8",
            )
            proc_ui = subprocess.run(
                ["bash", str(hook_copy), "origin", "https://example.invalid/repo.git"],
                cwd=str(repo),
                input=f"refs/heads/ui-wip {ui_sha} refs/heads/main {base_sha}\n",
                capture_output=True,
                text=True,
                env=env,
                check=False,
            )
            self.assertEqual(proc_ui.returncode, 0, msg=proc_ui.stderr)
            recorded_args = json.loads(args_log.read_text(encoding="utf-8"))
            self.assertEqual(
                recorded_args,
                ["--changed-only", "--head-ref", ui_sha, "--base-ref", base_sha],
            )

    def test_drift_check_workflow_triggers_apt_cleanup_and_no_schedule(self):
        self.assertTrue(DRIFT_WORKFLOW.is_file())
        text = DRIFT_WORKFLOW.read_text(encoding="utf-8")

        # Hard redline: zero schedule / cron triggers.
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            self.assertNotRegex(
                stripped,
                r"^(?:schedule|-\s*cron)\s*:",
                msg=f"Forbidden schedule/cron trigger at line {lineno}: {line}",
            )

        # Required trigger paths, fail-closed base-ref checks & APT cleanup tokens.
        for token in (
            "scripts/verify-ui-layout.py",
            "scripts/test_verify_ui_layout.py",
            "package.json",
            "package-lock.json",
            ".vue",
            ".css",
            "ui-layout-check",
            "0000000000000000000000000000000000000000",
            "^{commit}",
            "packages\\.microsoft\\.com",
            "/etc/apt/sources.list.d/",
            "--with-deps chromium",
            "verify-ui-layout.py --force",
        ):
            self.assertIn(token, text, msg=f"Missing required token in drift-check.yml: {token}")

        # Ensure no unguarded `grep ... | xargs` pipeline exists that crashes under bash -eo pipefail.
        self.assertNotRegex(
            text,
            r"sudo\s+grep\s+-rlE[^\n]*\n?\s*\|\s*xargs",
            msg="Found unguarded grep | xargs pipeline that fails on 0 matches under pipefail",
        )

        # Execute the inline Python APT cleanup snippet from drift-check.yml against a temp fixture dir
        # (including both *.list and Ubuntu 24.04 DEB822 *.sources, plus a zero-match second pass).
        m = re.search(r"sudo python3 - <<'PY'\n(.*?)\n\s*PY\b", text, re.DOTALL)
        self.assertIsNotNone(m, msg="Expected inline python3 APT cleanup snippet in drift-check.yml")
        snippet = textwrap.dedent(m.group(1))
        with tempfile.TemporaryDirectory() as tmp:
            src_dir = Path(tmp)
            (src_dir / "ubuntu.sources").write_text(
                "Types: deb\nURIs: http://azure.archive.ubuntu.com/ubuntu/\nSuites: noble\n",
                encoding="utf-8",
            )
            (src_dir / "canonical.list").write_text(
                "deb https://esm.ubuntu.com/apps/ubuntu noble main\n"
                "deb http://archive.canonical.com/ubuntu noble partner\n",
                encoding="utf-8",
            )
            (src_dir / "azure-ubuntu-mirror.list").write_text(
                "deb http://azure.archive.ubuntu.com/ubuntu/ noble main\n",
                encoding="utf-8",
            )
            third_party_files = {
                "microsoft-prod.list": "deb https://packages.microsoft.com/ubuntu/24.04/prod noble main\n",
                "microsoft-edge.sources": "Types: deb\nURIs: https://packages.microsoft.com/repos/edge\n",
                "google-chrome.sources": "Types: deb\nURIs: https://dl.google.com/linux/chrome/deb/\n",
                "adoptium.list": "deb https://packages.adoptium.net/artifactory/deb noble main\n",
                "github-cli.sources": "Types: deb\nURIs: https://cli.github.com/packages\n",
                "yarn.list": "deb https://dl.yarnpkg.com/debian/ stable main\n",
                "git-lfs.list": "deb https://packagecloud.io/github/git-lfs/ubuntu/ noble main\n",
                "azure-cli.sources": "Types: deb\nURIs: https://packages.microsoft.com/repos/azure-cli/\n",
            }
            for fname, body in third_party_files.items():
                (src_dir / fname).write_text(body, encoding="utf-8")

            patched_snippet = snippet.replace(
                'pathlib.Path("/etc/apt/sources.list.d/")',
                f"pathlib.Path({str(src_dir)!r})",
            )
            # First run: deletes all third-party *.list / *.sources, keeps official sources.
            proc1 = subprocess.run(
                ["bash", "-eo", "pipefail", "-c", "python3 - <<'PY'\n" + patched_snippet + "\nPY"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc1.returncode, 0, msg=proc1.stderr)
            remaining = sorted(p.name for p in src_dir.iterdir())
            self.assertEqual(
                remaining,
                ["azure-ubuntu-mirror.list", "canonical.list", "ubuntu.sources"],
            )

            # Second run (0 third-party matches): must still exit 0 under bash -eo pipefail.
            proc2 = subprocess.run(
                ["bash", "-eo", "pipefail", "-c", "python3 - <<'PY'\n" + patched_snippet + "\nPY"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc2.returncode, 0, msg=proc2.stderr)
            self.assertEqual(
                sorted(p.name for p in src_dir.iterdir()),
                ["azure-ubuntu-mirror.list", "canonical.list", "ubuntu.sources"],
            )

    def test_public_repo_zero_privacy_redline(self):
        # Scan newly added/modified gate files for hardcoded local home paths or private LAN IPs.
        home_re = re.compile(r"(?:[/\\](?:ho" r"me|Us" r"ers)[/\\][^\s/'\"\\]+|/ro" r"ot/[^\s/'\"\\]+)", re.IGNORECASE)
        lan_ip_re = re.compile(
            r"(?<![\w.])(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
            r"|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
            r"|192\.168\.\d{1,3}\.\d{1,3})(?!\w|\.\d)"
        )
        for path in (VERIFY_SCRIPT, Path(__file__).resolve(), PRE_PUSH_HOOK, DRIFT_WORKFLOW):
            content = path.read_text(encoding="utf-8")
            self.assertIsNone(
                home_re.search(content),
                msg=f"Hardcoded local home path found in {path.name}",
            )
            self.assertIsNone(
                lan_ip_re.search(content),
                msg=f"Private LAN IP found in {path.name}",
            )


if __name__ == "__main__":
    unittest.main()
