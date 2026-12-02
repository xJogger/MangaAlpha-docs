"""Shared catalog and filesystem helpers. This module has no external dependencies."""

import json
import os
import re
import tempfile
from pathlib import Path
from string import Formatter

HERE = Path(__file__).resolve().parent
DOCS = HERE.parents[1] / "docs"
SCALE = 2
ID = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
TOKEN_NAMES = {
    "library_main", "library_archive", "library_union", "collection", "readlist",
    *(f"{prefix}_{key}" for prefix in ("series", "book") for key in
      ("main", "completed", "webtoon", "oneshot", "pdf", "encrypted", "spread", "nsfw")),
}
ACTIONS = {"click", "wait", "fill", "scrollTo", "eval", "dismissToasts"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        temp.chmod(0o644)
        os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def load_shots(path=HERE / "shots.json"):
    catalog = read_json(path)
    if catalog["schemaVersion"] != 1:
        raise ValueError("Unsupported shots.json schema version")
    seen = set()
    for shot in catalog["shots"]:
        slug = shot["id"]
        if not ID.fullmatch(slug) or slug in seen:
            raise ValueError(f"Invalid or duplicate shot ID: {slug}")
        if shot["tier"] not in {"core", "full"}:
            raise ValueError(f"{slug}: invalid tier")
        if shot["themes"] not in (["light", "dark"], ["mono"]):
            raise ValueError(f"{slug}: invalid theme combination")
        if set(shot["viewport"]) != {"width", "height"} or any(
            type(value) is not int or value <= 0 for value in shot["viewport"].values()
        ):
            raise ValueError(f"{slug}: invalid viewport")
        for key in ("docPage", "alt", "caption"):
            if not isinstance(shot[key], str) or not shot[key].strip():
                raise ValueError(f"{slug}: invalid {key}")
        if type(shot.get("requiresAuth", True)) is not bool:
            raise ValueError(f"{slug}: requiresAuth must be a boolean")
        if shot["kind"] == "android-roborazzi":
            if set(shot["roborazzi"]) != set(shot["themes"]) or any(
                Path(name).name != name or not name.endswith(".png")
                for name in shot["roborazzi"].values()
            ):
                raise ValueError(f"{slug}: invalid Roborazzi mapping")
            if shot["route"] is not None:
                raise ValueError(f"{slug}: Android shots do not use web routes")
        elif shot["kind"] == "web":
            route = shot["route"]
            if not route.startswith("/") or route.startswith("//") or "\\" in route:
                raise ValueError(f"{slug}: expected a local route")
            for _, token, spec, conversion in Formatter().parse(route):
                if token is not None and (token not in TOKEN_NAMES or spec or conversion):
                    raise ValueError(f"{slug}: invalid route token {token!r}")
            if any(action["type"] not in ACTIONS for action in shot.get("actions", [])):
                raise ValueError(f"{slug}: unrecognized action")
        else:
            raise ValueError(f"{slug}: invalid kind")
        seen.add(slug)
    return catalog["shots"]


def select_shots(tier, only=None):
    catalog = load_shots()
    selected = [shot for shot in catalog if tier == "full" or shot["tier"] == "core"]
    if only is None:
        return selected
    requested = {slug.strip() for slug in only.split(",") if slug.strip()}
    missing = requested - {shot["id"] for shot in selected}
    if missing or not requested:
        raise ValueError(f"No matching shot in tier {tier}: {', '.join(sorted(missing)) or only!r}")
    return [shot for shot in selected if shot["id"] in requested]


def add_selection_args(parser):
    parser.add_argument("--tier", choices=("core", "full"), default="core",
                        help="core shots only, or core plus full-tier shots")
    parser.add_argument("--only", help="comma-separated IDs within the selected tier")
