import io
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import ZIP_STORED, ZipFile

from PIL import Image, ImageColor

from check_drift import UNLISTED_INTERNAL_ENV_VARS, check_drift, extract_go_env_vars, strip_go_comments
from common import DOCS, HERE, load_shots, read_json, select_shots, write_json
from drift_fixture import write_fixture
from generate_demo import generate
from postprocess import ACCENT, annotate, badge_position, postprocess


class CatalogTests(unittest.TestCase):
    def test_catalog_targets_and_theme_counts(self):
        catalog = load_shots()
        self.assertEqual(len({shot["id"] for shot in catalog}), len(catalog))
        self.assertEqual(len([shot for shot in catalog if shot["tier"] == "full"]), 27)
        core = select_shots("core")
        self.assertEqual(len(core), 42)
        self.assertEqual(sum(len(shot["themes"]) for shot in core), 79)
        self.assertEqual(sum(shot["kind"] == "android-roborazzi" for shot in core), 4)
        self.assertEqual(len(select_shots("full")), 69)

        for shot in catalog:
            with self.subTest(shot=shot["id"]):
                route = PurePosixPath(shot["docPage"])
                self.assertTrue(route.is_absolute())
                self.assertNotIn("..", route.parts)
                self.assertTrue((DOCS / route.relative_to("/")).with_suffix(".md").is_file())
                for field in ("alt", "caption"):
                    self.assertRegex(shot[field], r"[\u4e00-\u9fff]")
                if shot["id"].startswith("eink-"):
                    self.assertEqual(shot["themes"], ["mono"])
                else:
                    self.assertEqual(shot["themes"], ["light", "dark"])
                labels = [callout["label"] for callout in shot.get("callouts", [])]
                self.assertEqual(labels, [str(i) for i in range(1, len(labels) + 1)])
        self.assertEqual([shot["id"] for shot in select_shots("core", "web-setup,eink-home")],
                         ["web-setup", "eink-home"])
        with self.assertRaisesRegex(ValueError, "web-home-mobile"):
            select_shots("core", "web-home-mobile")


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        generate(cls.root)
        with sqlite3.connect(cls.root / "metadata.sqlite3") as database:
            cls.books = database.execute(
                "SELECT work_key, title, volume, path, pages FROM demo_books ORDER BY work_key, volume"
            ).fetchall()
            cls.integrity = database.execute("PRAGMA integrity_check").fetchone()

    def book(self, key, volume=1):
        return self.root / next(row[3] for row in self.books if row[0] == key and row[2] == volume)

    def test_sqlite_is_relocatable_and_tracks_all_fixtures(self):
        self.assertEqual(self.integrity, ("ok",))
        self.assertEqual(len(self.books), 17)
        self.assertEqual(len({row[0] for row in self.books}), 10)
        self.assertEqual(len({row[3] for row in self.books}), len(self.books))
        for key, _, volume, path, pages in self.books:
            with self.subTest(path=path):
                self.assertFalse(Path(path).is_absolute())
                self.assertTrue((self.root / path).is_file())
                self.assertGreater(pages, 0)
                if key == "main":
                    self.assertEqual(Path(path).parts[0], "lib-main" if volume <= 4 else "lib-archive")

    def test_comic_archives_and_page_geometry(self):
        for key, count, size in (
            ("main", 8, (720, 1000)), ("completed", 8, (720, 1000)), ("webtoon", 5, (800, 2400)),
            ("oneshot", 6, (720, 1000)), ("spread", 8, (1800, 1200)), ("nsfw", 8, (720, 1000)),
        ):
            with self.subTest(work=key), ZipFile(self.book(key)) as archive:
                self.assertIsNone(archive.testzip())
                info = ET.fromstring(archive.read("ComicInfo.xml"))
                self.assertEqual(int(info.findtext("PageCount")), count)
                self.assertEqual(len(archive.namelist()), count + 1)
                if key == "webtoon":
                    self.assertEqual(info.findtext("Genre"), "webtoon,条漫")
                    self.assertTrue(self.book(key, 2).is_file())
                if key == "oneshot":
                    self.assertEqual(self.book(key).parent.name, "_oneshots")
                with Image.open(io.BytesIO(archive.read("002.jpg"))) as image:
                    self.assertEqual(image.size, size)
                    if key == "spread":
                        self.assertEqual(image.getpixel((0, 0)), (255, 255, 255))

    def test_zipcrypto_archive_rejects_missing_and_incorrect_passwords(self):
        with ZipFile(self.book("encrypted")) as archive:
            self.assertTrue(all(entry.flag_bits & 1 for entry in archive.infolist()))
            with self.assertRaises(RuntimeError):
                archive.read("001.jpg")
            with self.assertRaises(RuntimeError):
                archive.read("001.jpg", pwd=b"incorrect")
            with archive.open("001.jpg", pwd=b"demo1234") as page:
                with Image.open(io.BytesIO(page.read())) as image:
                    self.assertEqual(image.size, (720, 1000))
                    image.verify()
            info = ET.fromstring(archive.read("ComicInfo.xml", pwd=b"demo1234"))
            self.assertEqual(info.findtext("PageCount"), "8")
            for name in archive.namelist():
                archive.read(name, pwd=b"demo1234")  # Reads and validates the CRC of every entry.

    def test_pdf_has_eight_pages(self):
        document = self.book("pdf").read_bytes()
        self.assertTrue(document.startswith(b"%PDF-"))
        self.assertTrue(document.rstrip().endswith(b"%%EOF"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", document)), 8)
        xref = int(re.search(rb"startxref\s+(\d+)", document)[1])
        self.assertRegex(document[xref:], rb"^xref\s+0\s+\d+\s+0000000000 65535 f")

    def test_kobo_files_have_valid_epub_structure_and_covers(self):
        expected_names = {
            "epub": "潮汐邮局外传-灯塔来信.epub",
            "kepub": "云端书屋漫游笔记.kepub.epub",
        }
        for key, filename in expected_names.items():
            with self.subTest(book=key), ZipFile(self.book(key)) as archive:
                self.assertEqual(self.book(key).name, filename)
                self.assertIsNone(archive.testzip())
                entry = archive.infolist()[0]
                self.assertEqual((entry.filename, entry.compress_type), ("mimetype", ZIP_STORED))
                self.assertEqual(archive.read("mimetype"), b"application/epub+zip")
                container = ET.fromstring(archive.read("META-INF/container.xml"))
                opf_path = PurePosixPath(container.find(".//{*}rootfile").attrib["full-path"])
                opf = ET.fromstring(archive.read(opf_path.as_posix()))
                self.assertEqual(opf.attrib["version"], "3.0")
                manifest = {item.attrib["id"]: item.attrib for item in opf.findall(".//{*}item")}
                cover = next(item for item in manifest.values() if item.get("properties") == "cover-image")
                with Image.open(io.BytesIO(archive.read((opf_path.parent / cover["href"]).as_posix()))) as image:
                    image.verify()
                for item in manifest.values():
                    if item["media-type"] == "application/xhtml+xml":
                        ET.fromstring(archive.read((opf_path.parent / item["href"]).as_posix()))
                if key == "kepub":
                    self.assertIn(b'class="koboSpan"', archive.read("EPUB/story.xhtml"))


class PostprocessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.raw = self.root / "raw"
        self.raw.mkdir()
        self.out = self.root / "public/shots"
        self.manifest = self.root / ".vitepress/shots-manifest.json"

    def mock_web(self, shot, dimensions_match=True):
        entries = []
        for theme in shot["themes"]:
            filename = f"{shot['id']}-{theme}.png"
            size = tuple(shot["viewport"][key] * 2 for key in ("width", "height"))
            with Image.new("RGB", size if dimensions_match else (30, 40), "#304050") as image:
                image.save(self.raw / filename)
            entries.append({"id": shot["id"], "theme": theme, "file": filename, "scale": 2, **shot["viewport"],
                            "callouts": [{"label": "1", "rect": {"x": 2, "y": 5, "width": 75, "height": 24}}]})
        write_json(self.raw / "raw-manifest.json", {"schemaVersion": 1, "shots": entries})

    def test_annotations_near_edges(self):
        target = (214, 154, 239, 179)
        x, y = badge_position(target, (240, 180), 26, [])
        self.assertLess(x + 26, 239)
        self.assertLess(y + 26, 179)
        with Image.new("RGB", (240, 180), "#17212b") as image:
            annotate(image, [
                {"label": "1", "rect": {"x": -7, "y": -8, "width": 23, "height": 30}},
                {"label": "2", "rect": {"x": 107, "y": 77, "width": 22, "height": 27}},
                {"label": "3", "rect": {"x": 200, "y": 150, "width": 10, "height": 10}},
            ])
            # At the left/top corner of the target, the outline is clipped but the halo stays inside.
            self.assertEqual(image.getpixel((0, 0)), ImageColor.getrgb(ACCENT))
            self.assertEqual(image.getpixel((28, 2)), (255, 255, 255))
            self.assertEqual(image.getpixel((x, y - 26)), (255, 255, 255))
            self.assertIn(ImageColor.getrgb(ACCENT), {color for _, color in image.getcolors(240 * 180)})

    def test_browser_and_android_webp_and_manifest_merge(self):
        web, android = select_shots("core", "eink-home,android-reader-bars")
        self.mock_web(web)
        device = self.root / "roborazzi"
        device.mkdir()
        for name in android["roborazzi"].values():
            with Image.new("RGB", (90, 160), "#ead9cd") as image:
                image.save(device / name)
        write_json(self.manifest, {
            "unrelated": {"light": "/shots/unrelated-light.webp", "width": 9, "height": 9},
            android["id"]: {"mono": "/shots/previous-mono.webp", "width": 10, "height": 10},
        })
        result = postprocess([web, android], self.raw, device, self.out, self.manifest)
        manifest = read_json(self.manifest)
        self.assertEqual(list(manifest), ["android-reader-bars", "eink-home", "unrelated"])
        self.assertEqual(manifest["unrelated"]["width"], 9)
        for shot, dimensions in ((web, (600, 800)), (android, (90, 160))):
            with self.subTest(shot=shot["id"]):
                entry = manifest[shot["id"]]
                self.assertEqual(entry, result[shot["id"]])
                self.assertEqual((entry["width"], entry["height"]), dimensions)
                for key in ("docPage", "alt", "caption"):
                    self.assertEqual(entry[key], shot[key])
                for theme in shot["themes"]:
                    filename = f"{shot['id']}-{theme}.webp"
                    self.assertEqual(entry[theme], f"/shots/{filename}")
                    with Image.open(self.out / filename) as image:
                        self.assertEqual(image.format, "WEBP")
                        self.assertEqual(image.size, tuple(value * 2 for value in dimensions))
                        image.load()

    def test_wrong_png_dimensions_do_not_publish(self):
        web, = select_shots("core", "web-home")
        self.mock_web(web, dimensions_match=False)
        with self.assertRaisesRegex(ValueError, "2x viewport"):
            postprocess([web], self.raw, None, self.out, self.manifest)
        self.assertFalse(self.manifest.exists())
        self.assertFalse(list(self.out.glob("*.webp")))


class DriftTests(unittest.TestCase):
    def test_self_test_command_passes(self):
        result = subprocess.run([sys.executable, "-B", str(HERE / "check_drift.py"), "--self-test"],
                                check=False, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("bilingual zh+en matching/drifted defaults", result.stdout)

    def test_changed_go_flag_and_default_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, docs = write_fixture(Path(temp))
            self.assertEqual(check_drift(repo, docs).errors, [])
            main = repo / "cmd/server/main.go"
            main.write_text(main.read_text().replace("25600", "26400").replace('"no-tray"', '"headless"'))
            report = check_drift(repo, docs)
            for locale in ("[zh]", "[en]"):
                self.assertTrue(
                    any(error.startswith(locale) and "--port default" in error and "26400" in error for error in report.errors),
                    f"Missing {locale} --port default drift in {report.errors}",
                )
                self.assertIn(f"{locale} CLI: missing documentation for --headless", report.errors)
                self.assertIn(f"{locale} CLI: no source option for --no-tray", report.errors)

    def test_recursive_env_scan_comments_whitelist_and_test_files(self):
        sample = (
            'package demo\n'
            '// os.Getenv("FK115_COMMENT_LINE")\n'
            '/* const EnvBlock = "FK115_COMMENT_BLOCK" */\n'
            'const url = "https://example.com//not-comment"; var a = os.Getenv("FK115_AFTER_URL")\n'
            'const raw = `/* not comment */`; var b = os.LookupEnv(`FK115_RAW_LITERAL`)\n'
            'const q = \'"\'; const EnvQuote = "FK115_AFTER_RUNE"\n'
            'const prefix = "FK115_WATCH_"; const dup = "FK115__BAD"\n'
            'const prose = "set FK115_PROSE_ONLY=1 in shell"\n'
        )
        stripped = strip_go_comments(sample)
        self.assertNotIn("FK115_COMMENT_LINE", stripped)
        self.assertNotIn("FK115_COMMENT_BLOCK", stripped)
        self.assertIn("https://example.com//not-comment", stripped)
        self.assertEqual(
            extract_go_env_vars(sample),
            {"FK115_AFTER_URL", "FK115_RAW_LITERAL", "FK115_AFTER_RUNE"},
        )

        with tempfile.TemporaryDirectory() as temp:
            repo, docs = write_fixture(Path(temp))
            sub = repo / "internal/foo"
            sub.mkdir(parents=True, exist_ok=True)
            (sub / "bar_test.go").write_text('package foo\nvar _ = os.Getenv("FK115_TEST_IGNORED")\n', encoding="utf-8")
            (sub / ".hidden.go").write_text('package foo\nvar _ = os.Getenv("FK115_DOTFILE_IGNORED")\n', encoding="utf-8")
            (sub / "_scratch.go").write_text('package foo\nvar _ = os.Getenv("FK115_UNDERSCORE_IGNORED")\n', encoding="utf-8")
            hidden_dir = sub / "_ignored"
            hidden_dir.mkdir(parents=True, exist_ok=True)
            (hidden_dir / "x.go").write_text('package foo\nvar _ = os.Getenv("FK115_UNDERSCORE_DIR_IGNORED")\n', encoding="utf-8")
            testdata = sub / "testdata"
            testdata.mkdir(parents=True, exist_ok=True)
            (testdata / "sample.go").write_text('package td\nvar _ = os.Getenv("FK115_TESTDATA_IGNORED")\n', encoding="utf-8")
            self.assertEqual(check_drift(repo, docs).errors, [])

            mobile_dir = repo / "mobile"
            mobile_dir.mkdir(parents=True, exist_ok=True)
            (mobile_dir / "bridge.go").write_text('package mobile\nvar _ = os.Getenv("FK115_MOBILE_NEW")\n', encoding="utf-8")
            self.assertEqual(
                check_drift(repo, docs).errors,
                [
                    "[zh] environment: missing documentation for FK115_MOBILE_NEW",
                    "[en] environment: missing documentation for FK115_MOBILE_NEW",
                ],
            )
            (mobile_dir / "bridge.go").unlink()

            (sub / "bar.go").write_text('package foo\nvar _ = os.Getenv("FK115_SUBDIR_NEW")\n', encoding="utf-8")
            self.assertEqual(
                check_drift(repo, docs).errors,
                [
                    "[zh] environment: missing documentation for FK115_SUBDIR_NEW",
                    "[en] environment: missing documentation for FK115_SUBDIR_NEW",
                ],
            )
            self.assertEqual(
                check_drift(
                    repo,
                    docs,
                    internal_env_vars={**UNLISTED_INTERNAL_ENV_VARS, "FK115_SUBDIR_NEW": "test exemption"},
                ).errors,
                [],
            )

    def test_pre_push_hook_passes_and_blocks_drift(self):
        repo_root = HERE.parents[1]
        hook = repo_root / "scripts/git-hooks/pre-push"
        self.assertTrue(hook.is_file())
        self.assertTrue(os.access(hook, os.X_OK))
        head_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        noop_refspec = f"refs/heads/main {head_sha} refs/heads/main {head_sha}\n"
        with tempfile.TemporaryDirectory() as temp:
            missing_src = Path(temp) / "no-such-source"
            # Invoke via relative path with CDPATH=. to guard against CDPATH stdout corruption.
            # Feed an explicit no-op Git pre-push refspec (local_sha == remote_sha) so this
            # drift-hook test stays hermetic in shallow CI clones without Playwright even when
            # HEAD itself touched UI files (Chromium UI checks run in the dedicated job/suite).
            ok_result = subprocess.run(
                ["bash", "scripts/git-hooks/pre-push"],
                cwd=repo_root,
                input=noop_refspec,
                env={
                    **os.environ,
                    "CDPATH": ".",
                    "SOURCE_REPO_DIR": str(missing_src),
                    "MA_PLAYWRIGHT_PYTHON": "/nonexistent/playwright-python",
                },
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok_result.returncode, 0, ok_result.stdout + ok_result.stderr)
            self.assertIn("Drift checker self-test passed", ok_result.stdout)

            drifted_src = Path(temp) / "drifted-source"
            drifted_src.mkdir()
            (drifted_src / "go.mod").write_text("module example.com/drifted\n", encoding="utf-8")
            bad_result = subprocess.run(
                ["bash", str(hook)],
                input=noop_refspec,
                env={**os.environ, "SOURCE_REPO_DIR": str(drifted_src)},
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad_result.returncode, 0)
            self.assertIn("[PRE-PUSH BLOCKED]", bad_result.stderr)


if __name__ == "__main__":
    unittest.main()
