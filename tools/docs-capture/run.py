#!/usr/bin/env python3
"""Regenerate documentation screenshots with separate system and browser Python runtimes."""

import argparse
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from common import DOCS, HERE, add_selection_args, select_shots


def call(interpreter, script, *args):
    command = [interpreter, "-B", str(HERE / script), *map(str, args)]
    with subprocess.Popen(command, start_new_session=os.name == "posix") as child:
        try:
            status = child.wait()
        except KeyboardInterrupt:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            raise
    if status != 0:
        raise subprocess.CalledProcessError(status, command)


def on_terminate(_signum, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="mangaalpha")
    parser.add_argument("--playwright-python", help="Playwright interpreter or wrapper; defaults to PATH discovery")
    parser.add_argument("--system-python", default="python3", help="Python interpreter with Pillow")
    parser.add_argument("--android-roborazzi-dir", type=Path)
    parser.add_argument("--out-dir", type=Path, default=DOCS / "public/shots")
    parser.add_argument("--manifest", type=Path, default=DOCS / ".vitepress/shots-manifest.json")
    parser.add_argument("--keep-temp", action="store_true")
    parser.add_argument("--font", type=Path)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--timeout", type=float, default=35, help="timeout in seconds for each major capture wait")
    add_selection_args(parser)
    args = parser.parse_args()
    if not 0 < args.timeout < float("inf"):
        parser.error("--timeout must be finite and positive")
    signal.signal(signal.SIGTERM, on_terminate)

    try:
        selected = select_shots(args.tier, args.only)
        has_web = any(shot["kind"] == "web" for shot in selected)
        if not has_web and args.android_roborazzi_dir is None:
            parser.error("--android-roborazzi-dir is required for Android-only selections")
        system_python = shutil.which(os.path.expanduser(args.system_python))
        if not system_python:
            parser.error("Python with Pillow was not found; supply --system-python")
        playwright_python = args.playwright_python or shutil.which("playwright-python") or sys.executable
        if has_web:
            playwright_python = shutil.which(os.path.expanduser(playwright_python))
            if not playwright_python:
                parser.error("Playwright interpreter was not found; supply --playwright-python")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    temp = Path(tempfile.mkdtemp(prefix="mangaalpha-docs-capture-"))
    demo, raw = temp / "demo", temp / "raw"
    selection = ["--tier", args.tier]
    if args.only:
        selection += ["--only", args.only]
    try:
        if has_web:
            font = ("--font", args.font) if args.font else ()
            call(system_python, "generate_demo.py", "--out-dir", demo, *font)
            headed = ("--headed",) if args.headed else ()
            call(playwright_python, "capture_web.py", "--binary", args.binary, "--demo-dir", demo,
                 "--out-dir", raw, "--timeout", args.timeout, *selection, *headed)
        android = ("--android-roborazzi-dir", args.android_roborazzi_dir) if args.android_roborazzi_dir else ()
        call(system_python, "postprocess.py", "--raw-dir", raw, "--out-dir", args.out_dir,
             "--manifest", args.manifest, *selection, *android)
    except subprocess.CalledProcessError as error:
        print(f"{Path(error.cmd[2]).name} exited with status {error.returncode}", file=sys.stderr)
        return error.returncode if error.returncode > 0 else 1
    except OSError as error:
        print(f"Could not run capture stage: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if args.keep_temp:
            print(f"Kept temporary fixtures, PNGs and server log in {temp}")
        else:
            shutil.rmtree(temp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
