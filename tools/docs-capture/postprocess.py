#!/usr/bin/env python3
"""Annotate 2x browser PNGs, import Android PNGs and publish the WebP manifest."""

import argparse
import math
import os
import sys
import tempfile
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

from common import DOCS, SCALE, add_selection_args, read_json, select_shots, write_json

ACCENT = "#4f8cff"
WHITE = "#ffffff"


@lru_cache(maxsize=1)
def _badge_font_path():
    candidates = (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    )
    for path in candidates:
        if path.is_file():
            return str(path)
    for root in (Path("/usr/share/fonts"), Path.home() / ".local/share/fonts"):
        if root.is_dir():
            for path in sorted(root.rglob("*.ttf")):
                return str(path)
    return None


def _load_badge_font(size):
    font_path = _badge_font_path()
    if font_path:
        try:
            return ImageFont.truetype(font_path, size), True
        except OSError:
            pass
    try:
        return ImageFont.load_default(size=size), True
    except TypeError:
        return ImageFont.load_default(), False


def clip_rect(rect, width, height, scale):
    coordinates = [rect[key] for key in ("x", "y", "width", "height")]
    if not all(math.isfinite(value) for value in coordinates):
        raise ValueError("Callout coordinates must be finite")
    x, y, rect_width, rect_height = coordinates
    left = max(0, math.floor(x * scale))
    top = max(0, math.floor(y * scale))
    right = min(width - 1, math.ceil((x + rect_width) * scale) - 1)
    bottom = min(height - 1, math.ceil((y + rect_height) * scale) - 1)
    return (left, top, right, bottom) if right > left and bottom > top else None


def badge_position(rect, image_size, radius, occupied):
    left, top, right, bottom = rect
    width, height = image_size
    margin = radius + 2
    candidates = []
    for position in ((left, top), (right, top), (left, bottom), (right, bottom)):
        x, y = position
        x = min(max(x, margin), width - 1 - margin)
        y = min(max(y, margin), height - 1 - margin)
        candidates.append((x, y))

    def spacing(point):
        return min((math.dist(point, other) for other in occupied), default=math.inf)

    return next((point for point in candidates if spacing(point) >= 2 * margin),
                max(candidates, key=spacing))


def draw_badge(image, position, radius, label):
    # Supersample the small badge for smooth edges without enlarging the screenshot.
    factor = 3
    diameter = 2 * radius + 1
    tile = Image.new("RGBA", (diameter * factor, diameter * factor))
    draw = ImageDraw.Draw(tile)
    edge = diameter * factor - 1
    inset = max(factor, radius * factor // 7)
    draw.ellipse((0, 0, edge, edge), fill=WHITE)
    draw.ellipse((inset, inset, edge - inset, edge - inset), fill=ACCENT)
    font_size = max(8, (diameter - 5) // max(2, len(label))) * factor
    font, is_truetype = _load_badge_font(font_size)
    if is_truetype:
        draw.text((edge / 2, edge / 2), label, font=font, fill="#09162d", anchor="mm",
                  stroke_width=factor // 2, stroke_fill="#09162d")
    else:
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        draw.text(((edge - (right - left)) / 2 - left, (edge - (bottom - top)) / 2 - top),
                  label, font=font, fill="#09162d")
    tile = tile.resize((diameter, diameter), Image.Resampling.LANCZOS)
    image.paste(tile, (position[0] - radius, position[1] - radius), tile)


def annotate(image, callouts, scale=SCALE):
    draw = ImageDraw.Draw(image)
    radius = min(13 * scale, (min(image.size) - 6) // 2)
    if radius < 4:
        return
    targets = []
    for callout in callouts:
        rect = clip_rect(callout["rect"], *image.size, scale)
        if rect:
            draw.rectangle(rect, outline=WHITE, width=3 * scale)
            draw.rectangle(rect, outline=ACCENT, width=scale)
            targets.append((rect, str(callout["label"])))
    occupied = []
    for rect, label in targets:
        point = badge_position(rect, image.size, radius, occupied)
        draw_badge(image, point, radius, label)
        occupied.append(point)


def web_sources(raw_dir, selected):
    expected = {(shot["id"], theme): shot["viewport"] for shot in selected for theme in shot["themes"]}
    if not expected:
        return {}
    if raw_dir is None:
        raise ValueError("--raw-dir is required for web shots")
    manifest = read_json(raw_dir / "raw-manifest.json")
    if manifest["schemaVersion"] != 1:
        raise ValueError("Unsupported raw-manifest.json schema version")
    sources = {}
    for entry in manifest["shots"]:
        key = (entry["id"], entry["theme"])
        if key not in expected:
            continue
        filename = f"{key[0]}-{key[1]}.png"
        size = (entry["width"], entry["height"])
        if (entry["file"] != filename or entry["scale"] != SCALE or key in sources
                or size != (expected[key]["width"], expected[key]["height"])):
            raise ValueError(f"Invalid raw capture entry for {filename}")
        sources[key] = raw_dir / filename, size, entry.get("callouts", [])
    if missing := expected.keys() - sources.keys():
        raise ValueError("Missing browser PNG entries: " + ", ".join("-".join(key) for key in sorted(missing)))
    return sources


def android_sources(root, selected):
    if not root or not selected:
        return {}
    if not root.is_dir():
        raise ValueError("--android-roborazzi-dir must be an existing directory")
    wanted = {name for shot in selected for name in shot["roborazzi"].values()}
    paths = {}
    for path in sorted(root.rglob("*.png")):
        if path.name in wanted:
            if path.name in paths:
                raise ValueError(f"Duplicate Roborazzi input {path.name}; choose a more specific directory")
            paths[path.name] = path
    sources = {}
    for shot in selected:
        for theme, name in shot["roborazzi"].items():
            if path := paths.get(name):
                sources[shot["id"], theme] = path, None, []
            else:
                print(f"Warning: Roborazzi PNG {name} is missing; skipped", file=sys.stderr)
    return sources


def encode(source, output):
    path, size, callouts = source
    with Image.open(path) as png:
        if png.format != "PNG":
            raise ValueError(f"{path.name} is not a PNG")
        image = png.convert("RGBA" if "A" in png.getbands() or "transparency" in png.info else "RGB")
    if size is None:
        # ReaderUiScreenshotTest records mdpi images, one input pixel per logical pixel.
        size = image.size
        image = image.resize(tuple(dimension * SCALE for dimension in size), Image.Resampling.LANCZOS)
    elif image.size != tuple(dimension * SCALE for dimension in size):
        raise ValueError(f"{path.name} does not match its recorded 2x viewport")

    annotate(image, callouts)
    image.save(output, format="WEBP", quality=86, method=6)
    return size


@contextmanager
def manifest_lock(parent):
    # The Linux capture target can lock the directory without leaving a lock file in the site.
    if os.name != "posix":
        yield
        return
    import fcntl

    descriptor = os.open(parent, os.O_RDONLY)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def postprocess(selected, raw_dir, android_dir, out_dir, manifest_path):
    if not features.check("webp"):
        raise ValueError("This Python installation needs Pillow with WebP support")
    web = [shot for shot in selected if shot["kind"] == "web"]
    android = [shot for shot in selected if shot["kind"] == "android-roborazzi"]
    sources = web_sources(raw_dir, web) | android_sources(android_dir, android)
    if not sources:
        raise ValueError("No input screenshots were found for the selected scenes")

    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".docs-capture-", dir=out_dir) as temp:
        staging = Path(temp)
        updates = {}
        for shot in selected:
            slug = shot["id"]
            entry = {key: shot[key] for key in ("alt", "caption", "docPage")}
            dimensions = None
            for theme in shot["themes"]:
                source = sources.get((slug, theme))
                if source is None:
                    continue
                filename = f"{slug}-{theme}.webp"
                size = encode(source, staging / filename)
                if dimensions is not None and dimensions != size:
                    raise ValueError(f"{slug} themes have different logical dimensions")
                dimensions = size
                entry[theme] = f"/shots/{filename}"
            if dimensions:
                entry["width"], entry["height"] = dimensions
                updates[slug] = entry

        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_lock(manifest_path.parent):
            manifest = read_json(manifest_path) if manifest_path.exists() else {}
            if not isinstance(manifest, dict):
                raise ValueError("shots-manifest.json must contain an object")
            for shot in selected:
                slug = shot["id"]
                if slug not in updates:
                    continue
                update = updates[slug]
                previous = manifest.get(slug, {})
                themes = {theme: previous[theme] for theme in shot["themes"]
                          if theme in previous and theme not in update}
                if themes and (previous.get("width"), previous.get("height")) != (update["width"], update["height"]):
                    raise ValueError(f"{slug} dimensions changed; regenerate all its themes together")
                manifest[slug] = themes | update
            for path in sorted(staging.iterdir()):
                os.replace(path, out_dir / path.name)
            write_json(manifest_path, manifest)
    print(f"Encoded {len(sources)} WebP files for {len(updates)} scenes.")
    return updates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path)
    parser.add_argument("--android-roborazzi-dir", type=Path)
    parser.add_argument("--out-dir", type=Path, default=DOCS / "public/shots")
    parser.add_argument("--manifest", type=Path, default=DOCS / ".vitepress/shots-manifest.json")
    add_selection_args(parser)
    args = parser.parse_args()
    try:
        postprocess(select_shots(args.tier, args.only), args.raw_dir, args.android_roborazzi_dir,
                    args.out_dir, args.manifest)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Postprocessing failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
