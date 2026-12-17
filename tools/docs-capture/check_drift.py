#!/usr/bin/env python3
"""Compare the documentation's settings and CLI tables with a local Go checkout."""

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

from common import DOCS

SETTINGS_PAGE = Path("manual/admin/settings.md")
CLI_PAGE = Path("reference/cli-and-env.md")
UNLISTED_DATABASE_DEFAULTS = {
    "page_prefetch_count", "rar_index_block_size", "rar_max_dictionary_size", "show_nsfw",
    "volume_index_prefetch_enabled", "volume_index_prefetch_remaining_pages",
}
GO_STRING = r'"(?:[^"\\]|\\.)*"|`[^`]*`'
GO_COMMENT_OR_STRING = re.compile(rf"({GO_STRING}|'(?:[^'\\]|\\.)*')|//[^\n]*|/\*[\s\S]*?\*/")


def source(repo, relative):
    return GO_COMMENT_OR_STRING.sub(lambda match: match[1] or " ",
                                    (repo / relative).read_text(encoding="utf-8"))


def literal(value):
    value = value.strip()
    if value.startswith("`"):
        return value[1:-1]
    if value.startswith('"'):
        return json.loads(value)
    return value.replace("_", "") if re.fullmatch(r"[0-9_]+", value) else value


def find(pattern, content, name, group=1):
    match = re.search(pattern, content, re.MULTILINE)
    if match is None:
        raise ValueError(f"could not locate {name} in source")
    return match.group(group)


def code_spans(text):
    return re.findall(r"`([^`]+)`", text)


def table_rows(markdown):
    for line in markdown.splitlines():
        if line.startswith("|") and line.rstrip().endswith("|"):
            yield [part.strip() for part in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def keyed_table(markdown, prefix, columns):
    values = {}
    for parts in table_rows(markdown):
        if len(parts) != columns or not parts[0].startswith("`"):
            continue
        keys = code_spans(parts[0])
        if len(keys) != 1 or not re.fullmatch(prefix, keys[0]):
            continue
        if keys[0] in values:
            raise ValueError(f"duplicate documentation row: {keys[0]}")
        values[keys[0]] = parts[1:]
    return values


def go_string_constants(repo, package_dir, qualifier):
    constants = {}
    root = repo / package_dir
    if not root.is_dir():
        return constants
    for path in sorted(root.glob("*.go")):
        if path.name.endswith("_test.go"):
            continue
        text = GO_COMMENT_OR_STRING.sub(lambda match: match[1] or " ", path.read_text(encoding="utf-8"))
        for name, value in re.findall(rf"\b([A-Z]\w*)\s*=\s*({GO_STRING})", text):
            constants[f"{qualifier}.{name}"] = literal(value)
    return constants


def go_map(text, name, constants=None):
    body = find(rf"\b{name}\s*(?::=|=)\s*map\[string\]string\s*\{{([^}}]*)\}}", text, name)
    constants = constants or {}
    entries = {}
    key_pat = rf"(?:{GO_STRING}|[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)"
    for raw_key, raw_value in re.findall(rf"({key_pat})\s*:\s*({GO_STRING})", body):
        if re.fullmatch(GO_STRING, raw_key):
            key = literal(raw_key)
        elif raw_key in constants:
            key = constants[raw_key]
        else:
            raise ValueError(f"could not resolve constant key {raw_key} in {name}")
        entries[key] = literal(raw_value)
    return entries


def go_arguments(text, start):
    # Read one Go call's arguments, respecting nested calls, composites and strings.
    tokens = re.compile(rf"{GO_STRING}|'(?:[^'\\]|\\.)*'|[(),{{}}\[\]]")
    depth = 0
    parts = []
    for token in tokens.finditer(text, start):
        value = token[0]
        if value in ("(", "[", "{"):
            depth += 1
        elif value in (")", "]", "}"):
            if depth == 0 and value == ")":
                if part := text[start:token.start()].strip():
                    parts.append(part)
                return parts
            depth -= 1
        elif value == "," and depth == 0:
            parts.append(text[start:token.start()].strip())
            start = token.end()
    raise ValueError("unterminated Go flag declaration")


def cli_options(main):
    options = {}
    for call in re.finditer(r"\bflag\.[A-Z]\w*\s*\(", main):
        args = go_arguments(main, call.end())
        if len(args) < 3:
            continue
        # flag.*Var has a target pointer as its first argument.
        name, default, usage = args[-3:]
        if not re.fullmatch(GO_STRING, name) or literal(usage).startswith("internal:"):
            continue
        option = "--" + literal(name)
        if match := re.match(r"^env(?:Or|Int|Bool)\s*\(\s*(\"FK115_[A-Z_]+\")\s*,\s*(.+)\)$", default, re.S):
            env, default = literal(match[1]), match[2]
        else:
            env = ""
        if option in options:
            raise ValueError(f"duplicate Go flag declaration: {option}")
        options[option] = env, literal(default)
    if not options:
        raise ValueError("no public flag declarations found in cmd/server/main.go")
    return options


class Report:
    def __init__(self):
        self.errors = []
        self.checked = 0

    def compare(self, name, docs, actual):
        self.checked += 1
        if docs != actual:
            self.errors.append(f"{name}: docs={docs!r}; Go/source={actual!r}")

    def same_keys(self, name, documented, actual):
        for missing in sorted(actual.keys() - documented.keys()):
            self.errors.append(f"{name}: missing documentation for {missing}")
        for extra in sorted(documented.keys() - actual.keys()):
            self.errors.append(f"{name}: no source option for {extra}")


def check_settings(repo, markdown, report):
    documented = keyed_table(markdown, r"[a-z][a-z0-9_]+", 4)
    store = source(repo, "internal/database/store.go")
    defaults = {key: value for key, value in go_map(store, "defaults").items()
                if key in documented or key not in UNLISTED_DATABASE_DEFAULTS}
    if not defaults:
        raise ValueError("no user-facing database defaults found in ensureDefaults")

    kobo_constants = go_string_constants(repo, "internal/kobo", "kobo")
    kobo = go_map(source(repo, "internal/httpserver/kobo_admin.go"), "koboSettingDefaults",
                  constants=kobo_constants)
    if not kobo:
        raise ValueError("no Kobo settings found in koboSettingDefaults")
    bandwidth = source(repo, "internal/database/low_bandwidth.go")
    policy_key = literal(find(rf"\bLowBandwidthPolicyKey\s*=\s*({GO_STRING})", bandwidth, "policy key"))
    switch = find(r"func NormalizeLowBandwidthPolicy\b([\s\S]+?)(?=\nfunc |\Z)", bandwidth, "policy normalizer")
    policy = literal(find(rf"\bdefault\s*:\s*return\s+({GO_STRING})", switch, "low bandwidth default"))
    defaults |= kobo | {policy_key: policy}

    report.same_keys("settings", documented, defaults)
    for key in sorted(documented.keys() & defaults.keys()):
        values = code_spans(documented[key][0])
        report.compare(f"settings {key}", literal(values[0]) if len(values) == 1 else None, defaults[key])
    if policy_key in documented:
        branches = re.findall(r"\bcase\s+([^:]+):", switch)
        policies = {policy, *(literal(value) for branch in branches for value in re.findall(GO_STRING, branch))}
        report.compare("settings low bandwidth policies", sorted(code_spans(documented[policy_key][1])),
                       sorted(policies))

    low = source(repo, "internal/httpserver/low_bandwidth.go")
    width = find(r"\blowBandwidthWidth\s*=\s*([0-9_]+)", low, "low bandwidth width")
    pixels = find(r"\bmaxResamplePixels\s*=\s*([0-9_]+)", low, "low bandwidth decode limit")
    quality = find(r"\bjpeg\.Options\s*\{\s*Quality\s*:\s*([0-9_]+)", low, "low bandwidth JPEG quality")
    minutes = find(r"\blowBandwidthCacheAge\s*=\s*([0-9_]+)\s*\*\s*time\.Minute", low, "low bandwidth cache age")
    threads = re.search(r"\bmax\(\s*(\d+)\s*,\s*min\(\s*(\d+)\s*,\s*runtime\.NumCPU\(\)", low)
    if not threads:
        raise ValueError("could not locate low bandwidth worker bounds in source")
    claims = {f"{literal(width)}px", f"{int(literal(pixels)):,}", f"{literal(quality)}%",
              f"{literal(minutes)} 分钟", f"{threads[1]}~{threads[2]}"}
    policy_rows = [row for row in table_rows(markdown) if len(row) == 3 and row[0] == "`default_on`"]
    spans = set(code_spans(policy_rows[0][2])) if policy_rows else set()
    for claim in sorted(claims):
        report.compare(f"settings low bandwidth policy contains `{claim}`", claim if claim in spans else None, claim)


def check_cli(repo, markdown, report):
    main = source(repo, "cmd/server/main.go")
    options = cli_options(main)
    documented = keyed_table(markdown, r"--[a-z][a-z0-9-]*", 4)
    report.same_keys("CLI", documented, options)
    for option in sorted(options.keys() & documented.keys()):
        env, default = options[option]
        doc_env, doc_default, _ = documented[option]
        spans = code_spans(doc_default)

        if option == "--data-dir" and default == "" and not env:
            datadir = source(repo, "cmd/server/datadir.go")
            env = literal(find(rf"\bdir\s*=\s*deps\.getenv\s*\(\s*({GO_STRING})", datadir, "data-dir environment"))
            unix = literal(find(rf"\bdir\s*=\s*({GO_STRING})\s+if goos\s*==\s*\"windows\"", datadir, "Unix data-dir default"))
            portable = literal(find(rf"filepath\.Join\(filepath\.Dir\(exe\),\s*({GO_STRING})\)", datadir,
                                    "portable Windows data-dir default"))
            container = find(rf"\b{re.escape(env)}=([^\s\\]+)", (repo / "Dockerfile").read_text(encoding="utf-8"),
                             "container data-dir default")
            report.compare(f"CLI {option} defaults", spans, [f"<exeDir>\\{portable}", unix, container])
        elif option == "--open-browser" and default.replace(" ", "") == 'runtime.GOOS=="windows"':
            report.compare(f"CLI {option} default", spans, ["true", "false"])
        elif option == "--trusted-proxies" and default == "":
            security = source(repo, "internal/httpserver/security.go")
            raw = find(r"\bdefaultTrustedProxyCIDRs\s*=\s*\[\]string\s*\{([^}]+)\}", security,
                       "default trusted proxy CIDRs")
            actual_cidrs = sorted(literal(value) for value in re.findall(GO_STRING, raw))
            proxy_section = re.search(r"(?m)^### .*可信反向代理默认范围[^\n]*\n([\s\S]*?)(?=^#{1,3} |\Z)", markdown)
            doc_cidrs = sorted(value for line in (proxy_section[1].splitlines() if proxy_section else [])
                               if line.startswith("- ") for value in code_spans(line))
            report.compare("CLI trusted proxy CIDRs", doc_cidrs, actual_cidrs)
        else:
            doc_value = spans[0] if len(spans) == 1 else None
            if option == "--version" and doc_default == "—":
                doc_value = "false"
            report.compare(f"CLI {option} default", doc_value, default)
        env_values = code_spans(doc_env)
        report.compare(f"CLI {option} environment",
                       env_values[0] if len(env_values) == 1 else "" if doc_env == "—" else None, env)

    supplementary = keyed_table(markdown, r"FK115_[A-Z_]+|TZ", 3)
    updater = source(repo, "internal/updater/updater.go")
    # TZ is resolved by Go's time.Local; supplemental FK115 variables are explicit reads.
    actual_env = {"TZ": True}
    actual_env.update({name: True for name in re.findall(r'os\.Getenv\(\s*"(FK115_[A-Z_]+)"\s*\)', main + updater)
                       if name not in {env for env, _ in options.values()}})
    ssrf_path = repo / "internal/netguard/ssrf.go"
    if ssrf_path.is_file():
        ssrf_src = source(repo, "internal/netguard/ssrf.go")
        for name in re.findall(r'\bEnv[A-Za-z0-9_]*\s*=\s*"(FK115_[A-Z_]+)"', ssrf_src):
            if name not in {env for env, _ in options.values()}:
                actual_env[name] = True
    report.same_keys("environment", supplementary, actual_env)


def check_drift(source_repo, docs=DOCS):
    report = Report()
    for path, check in ((SETTINGS_PAGE, check_settings), (CLI_PAGE, check_cli)):
        try:
            check(source_repo, (docs / path).read_text(encoding="utf-8"), report)
        except (OSError, ValueError) as error:
            detail = error.filename if isinstance(error, OSError) and error.filename else str(error)
            report.errors.append(f"{path.as_posix()}: {detail}")
    return report


def print_report(report):
    if report.errors:
        print(f"Documentation drift detected ({len(report.errors)} issues):")
        for error in report.errors:
            print(f"- {error}")
        return 1
    print(f"Documentation drift check passed ({report.checked} comparisons).")
    return 0


def self_test():
    from drift_fixture import write_fixture

    with tempfile.TemporaryDirectory(prefix="mangaalpha-drift-") as temp:
        root = Path(temp)
        repo, docs = write_fixture(root)
        passing = check_drift(repo, docs)
        if passing.errors:
            return print_report(passing)
        path = repo / "internal/database/store.go"
        path.write_text(path.read_text(encoding="utf-8").replace('"1200"', '"999"'), encoding="utf-8")
        failing = check_drift(repo, docs)
        if len(failing.errors) != 1 or "settings downurl_ttl_seconds" not in failing.errors[0]:
            print("Drift checker self-test failed to detect the changed Go default.", file=sys.stderr)
            return 1
    print("Drift checker self-test passed (matching and drifted Go defaults).")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-repo", type=Path, help="local MangaAlpha Go source checkout")
    modes.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    return print_report(check_drift(args.source_repo))


if __name__ == "__main__":
    sys.exit(main())
