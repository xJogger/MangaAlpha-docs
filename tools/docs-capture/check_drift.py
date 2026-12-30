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
LOCALE_SPECS = (
    ("zh", Path(".")),
    ("en", Path("en")),
)
TRUSTED_PROXY_HEADING_PATTERNS = {
    "zh": r"(?m)^### .*可信反向代理默认范围[^\n]*\n([\s\S]*?)(?=^#{1,3} |\Z)",
    "en": r"(?m)^### .*Default Trusted Reverse-Proxy Ranges[^\n]*\n([\s\S]*?)(?=^#{1,3} |\Z)",
}
UNLISTED_DATABASE_DEFAULTS = {
    "page_prefetch_count", "rar_index_block_size", "rar_max_dictionary_size", "show_nsfw",
    "volume_index_prefetch_enabled", "volume_index_prefetch_remaining_pages",
}
# Pure internal test / subprocess handshake / internal debug FK115_* variables that
# intentionally stay out of user-facing docs. NEVER add operator-facing variables here;
# every entry must map the variable name to a concise internal-only rationale.
UNLISTED_INTERNAL_ENV_VARS = {}

ENV_VAR_PATTERN = r"FK115_[A-Z0-9]+(?:_[A-Z0-9]+)*"
ENV_VAR_RE = re.compile(rf"^{ENV_VAR_PATTERN}$")
PRODUCTION_GO_ROOTS = ("cmd", "internal", "mobile", "pkg")
GO_INTERPRETED_STRING = r'"(?:[^"\\\n]|\\.)*"'
GO_RAW_STRING = r"`[^`]*`"
GO_RUNE = r"'(?:[^'\\\n]|\\.)*'"
GO_STRING = rf"{GO_INTERPRETED_STRING}|{GO_RAW_STRING}"
GO_TOKEN = re.compile(
    rf"({GO_INTERPRETED_STRING}|{GO_RAW_STRING})|({GO_RUNE})|//[^\n]*|/\*[\s\S]*?\*/"
)


def strip_go_comments(text):
    """Strip Go // and /* ... */ comments while preserving string and rune literals."""
    return GO_TOKEN.sub(lambda match: match[1] or match[2] or " ", text)


def source(repo, relative):
    return strip_go_comments((repo / relative).read_text(encoding="utf-8"))


def iter_production_go_files(repo):
    """Yield non-test production .go files recursively under cmd/, internal/, mobile/, and pkg/."""
    for top in PRODUCTION_GO_ROOTS:
        root = repo / top
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.go")):
            if not path.is_file() or path.name.endswith("_test.go"):
                continue
            if path.name.startswith(".") or path.name.startswith("_"):
                continue
            rel_dirs = path.relative_to(root).parts[:-1]
            if any(part == "testdata" or part.startswith(".") or part.startswith("_") for part in rel_dirs):
                continue
            yield path


def extract_go_env_vars(text):
    """Extract FK115_* env var names from Go source after lexing out comments and runes."""
    found = set()
    for match in GO_TOKEN.finditer(text):
        token = match[1]
        if not token:
            continue
        candidate = token[1:-1]
        if ENV_VAR_RE.fullmatch(candidate):
            found.add(candidate)
    return found


def scan_production_env_vars(repo):
    """Collect FK115_* environment variables across cmd/** and internal/** production .go files."""
    discovered = {}
    for path in iter_production_go_files(repo):
        rel = path.relative_to(repo).as_posix()
        for name in extract_go_env_vars(path.read_text(encoding="utf-8")):
            discovered.setdefault(name, []).append(rel)
    return discovered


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
        text = strip_go_comments(path.read_text(encoding="utf-8"))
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
    tokens = re.compile(rf"{GO_STRING}|{GO_RUNE}|[(),{{}}\[\]]")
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
        env = ""
        if match := re.match(rf"^env(?:Or|Int|Bool)\s*\(\s*({GO_STRING})\s*,\s*(.+)\)$", default, re.S):
            candidate_env = literal(match[1])
            if ENV_VAR_RE.fullmatch(candidate_env):
                env, default = candidate_env, match[2]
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


def _low_bandwidth_cache_age_candidates(minutes_str, locale):
    if locale == "zh":
        expected = f"{minutes_str} 分钟"
        return expected, {expected}
    if locale == "en":
        expected = f"{minutes_str} minutes" if minutes_str != "1" else "1 minute"
        accepted = {f"{minutes_str} minutes", f"{minutes_str} min"}
        if minutes_str == "1":
            accepted.add("1 minute")
        return expected, accepted
    raise ValueError(f"unsupported locale for low-bandwidth cache age check: {locale!r}")


def check_settings(repo, markdown, report, locale="zh"):
    prefix = f"[{locale}] "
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

    cover_policy_path = repo / "internal/database/cover_policy.go"
    if cover_policy_path.is_file():
        cover_src = cover_policy_path.read_text(encoding="utf-8")
        cp_key = literal(find(rf"\bDefaultCoverPolicyKey\s*=\s*({GO_STRING})", cover_src, "default cover policy key"))
        cp_def = literal(find(rf"\bCoverPolicyMetadataFirst\s*=\s*({GO_STRING})", cover_src, "default cover policy value"))
        offload_key = literal(find(rf"\bEinkServerOffloadEnabledKey\s*=\s*({GO_STRING})", cover_src, "eink offload key"))
        defaults[cp_key] = cp_def
        defaults[offload_key] = "true"

    cover_preset_path = repo / "internal/database/cover_preset.go"
    preset_key = None
    preset_values = None
    if cover_preset_path.is_file():
        preset_src = source(repo, "internal/database/cover_preset.go")
        preset_key = literal(find(rf"\bCoverSizePresetKey\s*=\s*({GO_STRING})", preset_src, "cover size preset key"))
        preset_def = literal(find(rf"\bCoverSizePresetHD\s*=\s*({GO_STRING})", preset_src, "cover size preset default"))
        preset_compact = literal(find(rf"\bCoverSizePresetCompact\s*=\s*({GO_STRING})", preset_src, "cover size preset compact"))
        preset_uhd = literal(find(rf"\bCoverSizePresetUHD\s*=\s*({GO_STRING})", preset_src, "cover size preset uhd"))
        epoch_key = literal(find(rf"\bCoverPresetEpochKey\s*=\s*({GO_STRING})", preset_src, "cover preset epoch key"))
        defaults[preset_key] = preset_def
        defaults[epoch_key] = "0"
        preset_values = {preset_compact, preset_def, preset_uhd}

    report.same_keys(f"{prefix}settings", documented, defaults)
    for key in sorted(documented.keys() & defaults.keys()):
        values = code_spans(documented[key][0])
        report.compare(f"{prefix}settings {key}", literal(values[0]) if len(values) == 1 else None, defaults[key])
    if preset_key and preset_key in documented and preset_values is not None:
        report.compare(f"{prefix}settings cover size presets", sorted(code_spans(documented[preset_key][1])),
                       sorted(preset_values))
    if policy_key in documented:
        branches = re.findall(r"\bcase\s+([^:]+):", switch)
        policies = {policy, *(literal(value) for branch in branches for value in re.findall(GO_STRING, branch))}
        report.compare(f"{prefix}settings low bandwidth policies", sorted(code_spans(documented[policy_key][1])),
                       sorted(policies))

    low = source(repo, "internal/httpserver/low_bandwidth.go")
    width = find(r"\blowBandwidthWidth\s*=\s*([0-9_]+)", low, "low bandwidth width")
    pixels = find(r"\bmaxResamplePixels\s*=\s*([0-9_]+)", low, "low bandwidth decode limit")
    quality = find(r"\bjpeg\.Options\s*\{\s*Quality\s*:\s*([0-9_]+)", low, "low bandwidth JPEG quality")
    minutes = find(r"\blowBandwidthCacheAge\s*=\s*([0-9_]+)\s*\*\s*time\.Minute", low, "low bandwidth cache age")
    threads = re.search(r"\bmax\(\s*(\d+)\s*,\s*min\(\s*(\d+)\s*,\s*runtime\.NumCPU\(\)", low)
    if threads:
        min_workers, max_workers = threads[1], threads[2]
    else:
        min_w = re.search(r"\btranscodeWorkersMin\s*=\s*(\d+)", low)
        max_w = re.search(r"\btranscodeWorkersMax\s*=\s*(\d+)", low)
        if not (min_w and max_w):
            raise ValueError("could not locate low bandwidth worker bounds in source")
        min_workers, max_workers = min_w[1], max_w[1]
    claims = {f"{literal(width)}px", f"{int(literal(pixels)):,}", f"{literal(quality)}%",
              f"{min_workers}~{max_workers}"}
    policy_rows = [row for row in table_rows(markdown) if len(row) == 3 and row[0] == "`default_on`"]
    spans = set(code_spans(policy_rows[0][2])) if policy_rows else set()
    for claim in sorted(claims):
        report.compare(f"{prefix}settings low bandwidth policy contains `{claim}`", claim if claim in spans else None, claim)
    age_expected, age_accepted = _low_bandwidth_cache_age_candidates(literal(minutes), locale)
    matched_age = age_expected if any(cand in spans for cand in age_accepted) else None
    report.compare(f"{prefix}settings low bandwidth policy cache age (`{age_expected}`)", matched_age, age_expected)


def check_cli(repo, markdown, report, internal_env_vars=None, locale="zh"):
    prefix = f"[{locale}] "
    if internal_env_vars is None:
        internal_env_vars = UNLISTED_INTERNAL_ENV_VARS
    main = source(repo, "cmd/server/main.go")
    options = cli_options(main)
    documented = keyed_table(markdown, r"--[a-z][a-z0-9-]*", 4)
    report.same_keys(f"{prefix}CLI", documented, options)
    cli_envs = {env for env, _ in options.values() if env}
    datadir_info = None
    if "--data-dir" in options and options["--data-dir"] == ("", ""):
        datadir = source(repo, "cmd/server/datadir.go")
        datadir_env = literal(find(rf"\bdir\s*=\s*deps\.getenv\s*\(\s*({GO_STRING})", datadir, "data-dir environment"))
        unix = literal(find(rf"\bdir\s*=\s*({GO_STRING})\s+if goos\s*==\s*\"windows\"", datadir, "Unix data-dir default"))
        portable = literal(find(rf"filepath\.Join\(filepath\.Dir\(exe\),\s*({GO_STRING})\)", datadir,
                                "portable Windows data-dir default"))
        container = find(rf"\b{re.escape(datadir_env)}=([^\s\\]+)", (repo / "Dockerfile").read_text(encoding="utf-8"),
                         "container data-dir default")
        datadir_info = (datadir_env, [f"<exeDir>\\{portable}", unix, container])
        cli_envs.add(datadir_env)

    for option in sorted(options.keys() & documented.keys()):
        env, default = options[option]
        doc_env, doc_default, _ = documented[option]
        spans = code_spans(doc_default)

        if option == "--data-dir" and datadir_info is not None:
            env, expected_defaults = datadir_info
            report.compare(f"{prefix}CLI {option} defaults", spans, expected_defaults)
        elif option == "--open-browser" and default.replace(" ", "") == 'runtime.GOOS=="windows"':
            report.compare(f"{prefix}CLI {option} default", spans, ["true", "false"])
        elif option == "--trusted-proxies" and default == "":
            security = source(repo, "internal/httpserver/security.go")
            raw = find(r"\bdefaultTrustedProxyCIDRs\s*=\s*\[\]string\s*\{([^}]+)\}", security,
                       "default trusted proxy CIDRs")
            actual_cidrs = sorted(literal(value) for value in re.findall(GO_STRING, raw))
            heading_pattern = TRUSTED_PROXY_HEADING_PATTERNS.get(locale)
            if not heading_pattern:
                raise ValueError(f"unsupported locale for trusted proxy heading: {locale!r}")
            proxy_section = re.search(heading_pattern, markdown)
            doc_cidrs = sorted(value for line in (proxy_section[1].splitlines() if proxy_section else [])
                               if line.startswith("- ") for value in code_spans(line))
            report.compare(f"{prefix}CLI trusted proxy CIDRs", doc_cidrs, actual_cidrs)
        else:
            doc_value = spans[0] if len(spans) == 1 else None
            if option == "--version" and doc_default == "—":
                doc_value = "false"
            report.compare(f"{prefix}CLI {option} default", doc_value, default)
        env_values = code_spans(doc_env)
        report.compare(f"{prefix}CLI {option} environment",
                       env_values[0] if len(env_values) == 1 else "" if doc_env == "—" else None, env)

    supplementary = keyed_table(markdown, rf"{ENV_VAR_PATTERN}|TZ", 3)
    # TZ is resolved by Go's time.Local; FK115_* variables are recursively scanned across cmd/ and internal/.
    discovered_env = scan_production_env_vars(repo)
    actual_env = {"TZ": True}
    for name in sorted(discovered_env):
        if name in cli_envs:
            continue
        if name in internal_env_vars and name not in supplementary:
            continue
        actual_env[name] = True
    report.same_keys(f"{prefix}environment", supplementary, actual_env)


def check_drift(source_repo, docs=DOCS, internal_env_vars=None, locales=LOCALE_SPECS):
    report = Report()
    for locale, rel_root in locales:
        checks = (
            (rel_root / SETTINGS_PAGE, lambda repo, md, rep, loc=locale: check_settings(repo, md, rep, locale=loc)),
            (
                rel_root / CLI_PAGE,
                lambda repo, md, rep, loc=locale: check_cli(
                    repo, md, rep, internal_env_vars=internal_env_vars, locale=loc
                ),
            ),
        )
        for path, check in checks:
            try:
                check(source_repo, (docs / path).read_text(encoding="utf-8"), report)
            except (OSError, ValueError) as error:
                detail = error.filename if isinstance(error, OSError) and error.filename else str(error)
                report.errors.append(f"[{locale}] {path.as_posix()}: {detail}")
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

    def fail(message, report=None):
        print(f"Drift checker self-test failed: {message}", file=sys.stderr)
        if report is not None:
            for error in report.errors:
                print(f"  - {error}", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="mangaalpha-drift-") as temp:
        root = Path(temp)
        repo, docs = write_fixture(root)

        # 1. Baseline fixture passes with zero drift.
        passing = check_drift(repo, docs)
        if passing.errors:
            return print_report(passing)

        # 2. Mutating a Go database default is detected across both zh and en docs.
        store_path = repo / "internal/database/store.go"
        original_store = store_path.read_text(encoding="utf-8")
        store_path.write_text(original_store.replace('"1200"', '"999"'), encoding="utf-8")
        failing = check_drift(repo, docs)
        if (
            len(failing.errors) != 2
            or not any("[zh] settings downurl_ttl_seconds" in e for e in failing.errors)
            or not any("[en] settings downurl_ttl_seconds" in e for e in failing.errors)
        ):
            return fail("failed to detect the changed Go default in both zh and en", failing)
        store_path.write_text(original_store, encoding="utf-8")

        # 3. Recursive subdirectory discovery under internal/foo/bar.go catches undocumented
        #    FK115_* reads & Env* constants across both zh and en, while preserving // and /* inside strings and runes.
        foo_dir = repo / "internal/foo"
        foo_dir.mkdir(parents=True, exist_ok=True)
        bar_go = foo_dir / "bar.go"
        bar_go.write_text(
            'package foo\n'
            'const EnvSubdirConst = "FK115_SUBDIR_CONST"\n'
            'func probe() {\n'
            '    _ = os.Getenv("FK115_SUBDIR_UNLISTED")\n'
            '    _ = "https://example.com//not-a-comment"; _ = os.LookupEnv("FK115_AFTER_URL_SLASH")\n'
            '    _ = `/* not a block comment`; _ = envOr(`FK115_AFTER_RAW_BLOCK`, "x")\n'
            '    _ = \'"\'; _ = os.Getenv("FK115_AFTER_QUOTE_RUNE")\n'
            '}\n',
            encoding="utf-8",
        )
        subdir_report = check_drift(repo, docs)
        missing_vars = (
            "FK115_SUBDIR_CONST",
            "FK115_SUBDIR_UNLISTED",
            "FK115_AFTER_URL_SLASH",
            "FK115_AFTER_RAW_BLOCK",
            "FK115_AFTER_QUOTE_RUNE",
        )
        expected_missing = {
            f"[{loc}] environment: missing documentation for {name}"
            for loc in ("zh", "en")
            for name in missing_vars
        }
        if set(subdir_report.errors) != expected_missing:
            return fail("recursive subdirectory FK115_* scan mismatch", subdir_report)

        # 4. Line comments and block comments containing FK115_FAKE do not cause false positives.
        bar_go.write_text(
            'package foo\n'
            '// Example only: os.Getenv("FK115_FAKE")\n'
            '/*\n'
            ' * const EnvBlockFake = "FK115_FAKE_BLOCK"\n'
            ' */\n'
            'const sampleURL = "https://example.com//still-a-string"\n'
            'const sampleRaw = `// raw string with /* comment syntax */`\n',
            encoding="utf-8",
        )
        comment_report = check_drift(repo, docs)
        if comment_report.errors:
            return fail("comments caused false positive FK115_* drift", comment_report)

        # 5. *_test.go files are ignored even when referencing undocumented FK115_* variables.
        bar_test_go = foo_dir / "bar_test.go"
        bar_test_go.write_text(
            'package foo\n'
            'const EnvTestOnly = "FK115_TEST_ONLY_CONST"\n'
            'func TestOnly() { _ = os.Getenv("FK115_TEST_ONLY_VAR") }\n',
            encoding="utf-8",
        )
        test_file_report = check_drift(repo, docs)
        if test_file_report.errors:
            return fail("*_test.go file caused false positive FK115_* drift", test_file_report)

        # 6. Whitelisted internal-only variables in UNLISTED_INTERNAL_ENV_VARS are exempted,
        #    while non-whitelisted variables fail in both locales.
        handshake_go = foo_dir / "handshake.go"
        handshake_go.write_text(
            'package foo\n'
            'func childHandshake() string { return os.Getenv("FK115_INTERNAL_HANDSHAKE") }\n',
            encoding="utf-8",
        )
        unlisted_report = check_drift(repo, docs)
        if unlisted_report.errors != [
            "[zh] environment: missing documentation for FK115_INTERNAL_HANDSHAKE",
            "[en] environment: missing documentation for FK115_INTERNAL_HANDSHAKE",
        ]:
            return fail("non-whitelisted FK115_INTERNAL_HANDSHAKE did not trigger drift in both locales", unlisted_report)
        whitelisted_report = check_drift(
            repo,
            docs,
            internal_env_vars={
                **UNLISTED_INTERNAL_ENV_VARS,
                "FK115_INTERNAL_HANDSHAKE": "self-test fixture private subprocess handshake",
            },
        )
        if whitelisted_report.errors:
            return fail("whitelisted internal variable was not exempted", whitelisted_report)
        handshake_go.unlink()

        # 7. English-only setting default drift is caught under [en].
        en_settings_path = docs / "en" / SETTINGS_PAGE
        original_en_settings = en_settings_path.read_text(encoding="utf-8")
        en_settings_path.write_text(original_en_settings.replace("`1200`", "`999`"), encoding="utf-8")
        en_default_drift = check_drift(repo, docs)
        if len(en_default_drift.errors) != 1 or "[en] settings downurl_ttl_seconds" not in en_default_drift.errors[0]:
            return fail("failed to detect English-only settings default drift", en_default_drift)
        en_settings_path.write_text(original_en_settings, encoding="utf-8")

        # 8. English-only low-bandwidth cache duration drift is caught under [en].
        en_settings_path.write_text(original_en_settings.replace("`5 minutes`", "`10 minutes`"), encoding="utf-8")
        en_age_drift = check_drift(repo, docs)
        if len(en_age_drift.errors) != 1 or "[en] settings low bandwidth policy cache age" not in en_age_drift.errors[0]:
            return fail("failed to detect English-only low-bandwidth cache age drift", en_age_drift)
        # Alternate accepted English wording (`5 min`) passes cleanly.
        en_settings_path.write_text(original_en_settings.replace("`5 minutes`", "`5 min`"), encoding="utf-8")
        if check_drift(repo, docs).errors:
            return fail("valid English shorthand `5 min` caused false positive drift")
        en_settings_path.write_text(original_en_settings, encoding="utf-8")

        # 9. English-only missing trusted proxy CIDR is caught under [en].
        en_cli_path = docs / "en" / CLI_PAGE
        original_en_cli = en_cli_path.read_text(encoding="utf-8")
        en_cli_path.write_text(original_en_cli.replace("- Loopback: `127.0.0.0/8`", "- Loopback: none"), encoding="utf-8")
        en_cidr_drift = check_drift(repo, docs)
        if len(en_cidr_drift.errors) != 1 or "[en] CLI trusted proxy CIDRs" not in en_cidr_drift.errors[0]:
            return fail("failed to detect missing English trusted proxy CIDR", en_cidr_drift)
        en_cli_path.write_text(original_en_cli, encoding="utf-8")

        # 10. English-only missing FK115_* environment variable is caught under [en].
        en_cli_path.write_text(
            "\n".join(line for line in original_en_cli.splitlines() if "FK115_IN_DOCKER" not in line) + "\n",
            encoding="utf-8",
        )
        en_env_drift = check_drift(repo, docs)
        if en_env_drift.errors != ["[en] environment: missing documentation for FK115_IN_DOCKER"]:
            return fail("failed to detect English-only missing FK115_* env var", en_env_drift)
        en_cli_path.write_text(original_en_cli, encoding="utf-8")

    print(
        "Drift checker self-test passed (bilingual zh+en matching/drifted defaults, "
        "English CIDR/cache-age/env drift, recursive FK115_* scan, comment stripping, whitelist, and *_test.go exclusion)."
    )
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
