#!/usr/bin/env python3
"""Headless dual-viewport (desktop/mobile) x light/dark UI layout & form geometry gate.

Features:
- Smart --changed-only fast-skip (<0.1s, pure stdlib, zero playwright/node imports)
  for pure Markdown changes without <style> / inline-style / Vue markup edits.
- Transparent Playwright Python discovery via MA_PLAYWRIGHT_PYTHON / playwright-python
  on PATH without hardcoding any user-specific absolute paths.
- Local ephemeral-port (127.0.0.1:0) static HTTP server with VitePress cleanUrls support.
- Offline API & third-party request interception with zero tolerance for same-origin
  static resource HTTP >= 400 errors.
- Four hard assertions:
  1. Zero runtime errors (console.error == 0, pageerror == 0, same-origin HTTP >= 400 == 0)
  2. Zero horizontal overflow (documentElement.scrollWidth <= innerWidth + 2)
  3. Form control bounding-box geometry sanity (inputs/selects, textareas, buttons)
  4. Bilingual typography polish (no leaked "**", no English mid-word breaks on interactive
     controls/nav/badges, and line-count budgets for top-bar nav items, badges, and action buttons)
"""

from __future__ import annotations

import argparse
import base64
import http.server
import importlib.util
import json
import mimetypes
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_ROUTES = (
    "/",
    "/feedback",
    "/clients/koreader",
    "/en/",
    "/en/feedback",
    "/en/clients/koreader",
)

VIEWPORTS: tuple[tuple[str, int, int], ...] = (
    ("desktop", 1440, 900),
    ("mobile", 390, 844),
)

THEMES: tuple[str, ...] = ("light", "dark")

DRY_RUN_TRIGGER_EXIT_CODE = 10

_UI_EXACT_PATHS = frozenset(
    {
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "scripts/verify-ui-layout.py",
    }
)

_UI_PATH_PREFIXES = (
    "docs/.vitepress/theme/",
    "docs/.vitepress/config",
)

_UI_EXTENSIONS = (".vue", ".css", ".scss", ".sass", ".less")

# Detects <style>, <script>, native form HTML tags, inline style/class attributes,
# or Vue template directives in changed Markdown diff lines without false-triggering
# on plain prose or <PageMetaBar />.
_MD_STYLE_OR_VUE_RE = re.compile(
    r"<\s*/?\s*(?:style|script|input|select|textarea|button|form)\b"
    r"|(?:\bv-bind:|:)?\bstyle\s*=\s*['\"]"
    r"|(?:\bv-bind:|:)class\s*=\s*['\"]"
    r"|<[A-Za-z][\w-]*\b[^>]*\bclass\s*=\s*['\"]"
    r"|\bv-(?:if|else-if|for|model|show|html)\s*=",
    re.IGNORECASE,
)

# 1x1 transparent GIF for offline stubbing of cross-origin images.
_TRANSPARENT_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)

_MOCK_AVATAR_SVG_DATA_URI = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48'>"
    "<rect width='48' height='48' rx='24' fill='%23245bc3'/></svg>"
)

ZERO_GIT_SHA = "0" * 40

_DOM_AUDIT_JS = r"""
() => {
  const docEl = document.documentElement;
  const scrollWidth = docEl ? docEl.scrollWidth : 0;
  const innerWidth = window.innerWidth;

  function buildSelector(el) {
    if (!el || el.nodeType !== 1) return 'unknown';
    const parts = [];
    let cur = el;
    let depth = 0;
    while (cur && cur.nodeType === 1 && depth < 4) {
      let part = cur.tagName.toLowerCase();
      if (cur.id) {
        part += '#' + cur.id;
        parts.unshift(part);
        break;
      }
      if (cur.classList && cur.classList.length > 0) {
        const classes = Array.from(cur.classList)
          .filter((c) => c && !c.startsWith('data-v-'))
          .slice(0, 2);
        if (classes.length > 0) {
          part += '.' + classes.join('.');
        }
      }
      if (cur === el) {
        const typeAttr = cur.getAttribute('type');
        const nameAttr = cur.getAttribute('name');
        if (typeAttr) part += `[type="${typeAttr}"]`;
        if (nameAttr) part += `[name="${nameAttr}"]`;
      }
      const parent = cur.parentElement;
      if (parent) {
        const sameTag = Array.from(parent.children).filter(
          (child) => child.tagName === cur.tagName
        );
        if (sameTag.length > 1) {
          part += `:nth-of-type(${sameTag.indexOf(cur) + 1})`;
        }
      }
      parts.unshift(part);
      cur = parent;
      depth += 1;
    }
    return parts.join(' > ');
  }

  function isVisuallyHidden(el, style, rect) {
    if (el.closest('.visually-hidden, .sr-only')) {
      return true;
    }
    if (style.clip === 'rect(0px, 0px, 0px, 0px)' || style.clipPath === 'inset(50%)') {
      return true;
    }
    if (
      (style.position === 'absolute' || style.position === 'fixed') &&
      rect.width > 0 &&
      rect.width <= 1.5 &&
      rect.height > 0 &&
      rect.height <= 1.5 &&
      style.overflow === 'hidden'
    ) {
      return true;
    }
    return false;
  }

  function isInsideClosedDetails(el) {
    let cur = el.parentElement;
    while (cur && cur !== document.documentElement) {
      if (cur.tagName === 'DETAILS' && !cur.open) {
        const summary = cur.querySelector(':scope > summary');
        if (!summary || !summary.contains(el)) {
          return true;
        }
      }
      cur = cur.parentElement;
    }
    return false;
  }

  function isElementVisible(el) {
    const dlg = el.closest('dialog');
    if (dlg && !dlg.open) return false;
    if (isInsideClosedDetails(el)) return false;

    const style = window.getComputedStyle(el);
    if (typeof el.checkVisibility === 'function') {
      if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) {
        return false;
      }
    } else {
      if (style.display === 'none') return false;
      if (style.visibility === 'hidden' || style.visibility === 'collapse') return false;
      if (parseFloat(style.opacity || '1') <= 0) return false;

      let ancestor = el.parentElement;
      while (ancestor && ancestor !== document.documentElement) {
        const aStyle = window.getComputedStyle(ancestor);
        if (
          aStyle.display === 'none' ||
          aStyle.visibility === 'hidden' ||
          aStyle.visibility === 'collapse' ||
          parseFloat(aStyle.opacity || '1') <= 0
        ) {
          return false;
        }
        ancestor = ancestor.parentElement;
      }
    }

    const rect = el.getBoundingClientRect();
    if (isVisuallyHidden(el, style, rect)) return false;
    return true;
  }

  function roundRect(rect) {
    return {
      x: Math.round(rect.x * 10) / 10,
      y: Math.round(rect.y * 10) / 10,
      width: Math.round(rect.width * 10) / 10,
      height: Math.round(rect.height * 10) / 10,
    };
  }

  function countDistinctTextLines(rects) {
    const tops = [];
    for (const r of rects) {
      if (r.width <= 0.5 || r.height <= 0.5) continue;
      if (!tops.some((t) => Math.abs(t - r.top) <= 2)) {
        tops.push(r.top);
      }
    }
    return tops.length;
  }

  function isSkippedTypographyNode(el) {
    if (!el || el.nodeType !== 1) return true;
    const tag = el.tagName;
    if (tag === 'SVG' || tag === 'SCRIPT' || tag === 'STYLE' || tag === 'NOSCRIPT') {
      return true;
    }
    return !isElementVisible(el);
  }

  function measureElementTextLines(el) {
    const allRects = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode();
    while (node) {
      if ((node.nodeValue || '').trim()) {
        const parent = node.parentElement;
        if (parent && !isSkippedTypographyNode(parent)) {
          const range = document.createRange();
          range.selectNodeContents(node);
          for (const r of range.getClientRects()) {
            allRects.push(r);
          }
        }
      }
      node = walker.nextNode();
    }
    return countDistinctTextLines(allRects);
  }

  function findSplitEnglishWords(el) {
    const splitWords = [];
    const skipWordTags = new Set(['CODE', 'PRE', 'KBD', 'SAMP', 'SVG']);
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode();
    while (node) {
      const val = node.nodeValue || '';
      const parent = node.parentElement;
      if (val && parent && !isSkippedTypographyNode(parent)) {
        let cur = parent;
        let inCode = false;
        while (cur && cur !== el.parentElement) {
          if (skipWordTags.has(cur.tagName)) {
            inCode = true;
            break;
          }
          cur = cur.parentElement;
        }
        if (!inCode) {
          const wordRe = /[A-Za-z]{2,}/g;
          let m;
          while ((m = wordRe.exec(val)) !== null) {
            const range = document.createRange();
            range.setStart(node, m.index);
            range.setEnd(node, m.index + m[0].length);
            const lines = countDistinctTextLines(range.getClientRects());
            if (lines > 1) {
              splitWords.push(`${m[0]}(${lines}L)`);
            }
          }
        }
      }
      node = walker.nextNode();
    }
    return splitWords;
  }

  function hasForbiddenEnglishWrapStyle(el) {
    const checkOne = (node) => {
      const st = window.getComputedStyle(node);
      if (st.wordBreak === 'break-all') return 'word-break: break-all';
      if (st.overflowWrap === 'anywhere' || st.wordWrap === 'anywhere') {
        return 'overflow-wrap: anywhere';
      }
      return '';
    };
    const own = checkOne(el);
    if (own) return own;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode();
    while (node) {
      if (/[A-Za-z]{2,}/.test(node.nodeValue || '')) {
        const parent = node.parentElement;
        if (parent && parent !== el && !isSkippedTypographyNode(parent)) {
          const childStyle = checkOne(parent);
          if (childStyle) return childStyle;
        }
      }
      node = walker.nextNode();
    }
    return '';
  }

  let overflowCulprit = null;
  if (scrollWidth > innerWidth + 2) {
    let worstRight = innerWidth + 2;
    const candidates = document.querySelectorAll('body *');
    for (const el of candidates) {
      if (el.offsetWidth <= 0 || el.offsetHeight <= 0) continue;
      const r = el.getBoundingClientRect();
      if (r.right > worstRight) {
        worstRight = r.right;
        overflowCulprit = {
          selector: buildSelector(el),
          rect: roundRect(r),
        };
      }
    }
  }

  const violations = [];
  let controlsChecked = 0;
  let inputSelectControlsChecked = 0;
  let textareaControlsChecked = 0;

  // 1. Single-line inputs & selects: width >= 32px, 24px <= height <= 72px
  const singleLineSelector =
    'input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="file"]), select';
  for (const el of document.querySelectorAll(singleLineSelector)) {
    if (!isElementVisible(el)) continue;
    controlsChecked += 1;
    inputSelectControlsChecked += 1;
    const rect = el.getBoundingClientRect();
    const measured = roundRect(rect);
    const tag = el.tagName.toLowerCase();
    const rule = tag === 'select' ? 'select_geometry' : 'input_geometry';
    const problems = [];
    if (rect.width < 32) {
      problems.push(`width ${measured.width}px < 32px`);
    }
    if (rect.height < 24 || rect.height > 72) {
      problems.push(`height ${measured.height}px outside [24, 72]px`);
    }
    if (problems.length > 0) {
      violations.push({
        rule,
        selector: buildSelector(el),
        measured_rect: measured,
        detail: problems.join('; '),
      });
    }
  }

  // 2. Textareas: width >= 32px, 64px <= height <= 480px
  for (const el of document.querySelectorAll('textarea')) {
    if (!isElementVisible(el)) continue;
    controlsChecked += 1;
    textareaControlsChecked += 1;
    const rect = el.getBoundingClientRect();
    const measured = roundRect(rect);
    const problems = [];
    if (rect.width < 32) {
      problems.push(`width ${measured.width}px < 32px`);
    }
    if (rect.height < 64 || rect.height > 480) {
      problems.push(`height ${measured.height}px outside [64, 480]px`);
    }
    if (problems.length > 0) {
      violations.push({
        rule: 'textarea_geometry',
        selector: buildSelector(el),
        measured_rect: measured,
        detail: problems.join('; '),
      });
    }
  }

  // 3. Buttons: distinguish media/lightbox wrappers, primary text action buttons, and compact/icon buttons
  for (const el of document.querySelectorAll('button')) {
    if (!isElementVisible(el)) continue;
    controlsChecked += 1;
    const rect = el.getBoundingClientRect();
    const measured = roundRect(rect);
    const style = window.getComputedStyle(el);
    const text = (el.innerText || el.textContent || '').trim();
    const hasMediaChild = Boolean(el.querySelector('img, picture, video, canvas'));

    // Media/image lightbox trigger buttons (e.g., ThemedShot / ThemedDiagram zoom wrappers)
    // intentionally size to their wrapped image rather than a form button height cap.
    if (hasMediaChild && text.length === 0) {
      if (rect.width < 20 || rect.height < 20) {
        violations.push({
          rule: 'button_media_geometry',
          selector: buildSelector(el),
          measured_rect: measured,
          detail: `media wrapper button too small (${measured.width}x${measured.height}px)`,
        });
      }
      continue;
    }

    const inNavOrHeader = Boolean(
      el.closest('header, nav, .VPNav, .VPNavBar, .VPLocalNav, .VPNavScreen')
    );
    const isSwitchOrSeg =
      el.getAttribute('role') === 'switch' ||
      el.classList.contains('ma-font-seg__btn') ||
      el.classList.contains('ma-fb-claim-toggle') ||
      el.classList.contains('ma-fb-badge-inline');
    const hasFormContext =
      Boolean(el.closest('form')) ||
      el.getAttribute('type') === 'submit' ||
      el.getAttribute('type') === 'reset';
    const isBareInlineLinkBtn =
      (style.backgroundColor === 'rgba(0, 0, 0, 0)' || style.backgroundColor === 'transparent') &&
      parseFloat(style.borderTopWidth || '0') === 0 &&
      parseFloat(style.paddingTop || '0') === 0 &&
      parseFloat(style.paddingBottom || '0') === 0;

    const isPrimaryTextButton =
      text.length > 0 &&
      (hasFormContext || (!inNavOrHeader && !isSwitchOrSeg && !isBareInlineLinkBtn));

    const problems = [];
    if (isPrimaryTextButton) {
      if (rect.width < 32) {
        problems.push(`width ${measured.width}px < 32px`);
      }
      if (rect.height < 24 || rect.height > 96) {
        problems.push(`height ${measured.height}px outside [24, 96]px`);
      }
      if (problems.length > 0) {
        violations.push({
          rule: 'button_primary_geometry',
          selector: buildSelector(el),
          measured_rect: measured,
          detail: problems.join('; '),
        });
      }
      const isStructuredCardBtn =
        el.classList.contains('ma-fb-kpi-btn') || el.classList.contains('ma-fb-kpi');
      if (!isStructuredCardBtn) {
        const maxBtnLines = innerWidth >= 768 ? 1 : 2;
        const btnLines = measureElementTextLines(el);
        if (btnLines > maxBtnLines) {
          violations.push({
            rule: 'button_line_budget',
            selector: buildSelector(el),
            measured_rect: measured,
            detail: `primary action button wrapped to ${btnLines} lines (max ${maxBtnLines} on ${innerWidth}px viewport): ${JSON.stringify(text.slice(0, 60))}`,
          });
        }
      }
    } else {
      if (rect.width < 20) {
        problems.push(`width ${measured.width}px < 20px`);
      }
      if (rect.height < 16 || rect.height > 120) {
        problems.push(`height ${measured.height}px outside [16, 120]px`);
      }
      if (problems.length > 0) {
        violations.push({
          rule: 'button_geometry',
          selector: buildSelector(el),
          measured_rect: measured,
          detail: problems.join('; '),
        });
      }
    }
  }

  // 4. Leaked raw Markdown bold emphasis (**) in visible non-code prose
  const skipEmphasisTags = new Set([
    'CODE', 'PRE', 'SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE',
    'TEXTAREA', 'INPUT', 'SELECT', 'OPTION', 'KBD', 'SAMP', 'SVG',
  ]);
  if (document.body) {
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let textNode = walker.nextNode();
    while (textNode) {
      const textVal = textNode.nodeValue || '';
      if (textVal.includes('**')) {
        const parent = textNode.parentElement;
        if (parent && isElementVisible(parent)) {
          let cur = parent;
          let insideSkipped = false;
          while (cur && cur !== document.documentElement) {
            if (skipEmphasisTags.has(cur.tagName)) {
              insideSkipped = true;
              break;
            }
            cur = cur.parentElement;
          }
          if (!insideSkipped) {
            violations.push({
              rule: 'leaked_markdown_emphasis',
              selector: buildSelector(parent),
              measured_rect: roundRect(parent.getBoundingClientRect()),
              detail: `unparsed "**" marker in rendered text: ${JSON.stringify(textVal.trim().slice(0, 80))}`,
            });
          }
        }
      }
      textNode = walker.nextNode();
    }
  }

  // 5. Top navbar primary items & badges/pills line-count budget (single visual line)
  const navSeen = new Set();
  const navSelector =
    '.VPNavBarMenu a, .VPNavBarMenu button, .VPNavBar .VPNavBarMenuLink, .VPNavBar .VPNavBarMenuGroup > button, header nav a, header nav button';
  for (const el of document.querySelectorAll(navSelector)) {
    if (navSeen.has(el)) continue;
    navSeen.add(el);
    if (el.closest('.VPNavScreen, .VPMenu, .VPSidebar')) continue;
    if (!isElementVisible(el)) continue;
    const text = (el.innerText || el.textContent || '').trim();
    if (!text) continue;
    const lines = measureElementTextLines(el);
    if (lines > 1) {
      violations.push({
        rule: 'nav_item_line_budget',
        selector: buildSelector(el),
        measured_rect: roundRect(el.getBoundingClientRect()),
        detail: `top navbar item wrapped to ${lines} lines (max 1): ${JSON.stringify(text.slice(0, 60))}`,
      });
    }
  }

  const badgeSeen = new Set();
  const badgeSelector =
    '.VPBadge, .ma-fb-badge, .ma-fb-badge-chip, .ma-fb-status-pill, .ma-fb-cat-tag, [role="tab"]';
  for (const el of document.querySelectorAll(badgeSelector)) {
    if (badgeSeen.has(el)) continue;
    badgeSeen.add(el);
    if (!isElementVisible(el)) continue;
    const text = (el.innerText || el.textContent || '').trim();
    if (!text) continue;
    const lines = measureElementTextLines(el);
    if (lines > 1) {
      violations.push({
        rule: 'badge_line_budget',
        selector: buildSelector(el),
        measured_rect: roundRect(el.getBoundingClientRect()),
        detail: `badge/tab wrapped to ${lines} lines (max 1): ${JSON.stringify(text.slice(0, 60))}`,
      });
    }
  }

  // 6. English UI anti-midword-break check on visible interactive buttons, nav items, tabs, and badges
  const isEnglishPage =
    Boolean(docEl && (docEl.lang || '').toLowerCase().startsWith('en')) ||
    /^\/en(?:\/|$)/.test(window.location.pathname || '');
  if (isEnglishPage) {
    const enControlSeen = new Set();
    const enControlSelector =
      'button, a.VPNavBarMenuLink, .VPNavBarMenu a, .VPNavBarMenu button, .VPNavBar a, .VPNavScreenMenu a, .VPNavScreenMenuGroup button, header nav a, header nav button, .VPBadge, .ma-fb-badge, .ma-fb-badge-chip, .ma-fb-status-pill, .ma-fb-cat-tag, [role="tab"]';
    for (const el of document.querySelectorAll(enControlSelector)) {
      if (enControlSeen.has(el)) continue;
      enControlSeen.add(el);
      if (!isElementVisible(el)) continue;
      const text = (el.innerText || el.textContent || '').trim();
      if (!text || !/[A-Za-z]{2,}/.test(text)) continue;
      const forbiddenCss = hasForbiddenEnglishWrapStyle(el);
      const splitWords = findSplitEnglishWords(el);
      if (forbiddenCss || splitWords.length > 0) {
        const reasons = [];
        if (forbiddenCss) reasons.push(`forbidden CSS (${forbiddenCss})`);
        if (splitWords.length > 0) reasons.push(`mid-word break in [${splitWords.slice(0, 4).join(', ')}]`);
        violations.push({
          rule: 'en_midword_break',
          selector: buildSelector(el),
          measured_rect: roundRect(el.getBoundingClientRect()),
          detail: `English interactive control typography violation: ${reasons.join('; ')} (${JSON.stringify(text.slice(0, 60))})`,
        });
      }
    }
  }

  return {
    scrollWidth,
    innerWidth,
    overflowCulprit,
    controlsChecked,
    inputSelectControlsChecked,
    textareaControlsChecked,
    violations,
  };
}
"""


@dataclass(frozen=True)
class LayoutViolation:
    route: str
    viewport: str
    theme: str
    rule: str
    selector: str
    measured_rect: dict[str, Any] | None
    detail: str


def normalize_repo_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def is_ui_impacting_path(path: str) -> bool:
    norm = normalize_repo_path(path)
    if not norm:
        return False
    if norm in _UI_EXACT_PATHS:
        return True
    if any(norm.startswith(prefix) for prefix in _UI_PATH_PREFIXES):
        return True
    lower = norm.lower()
    return any(lower.endswith(ext) for ext in _UI_EXTENSIONS)


def diff_contains_md_style_or_vue_change(diff_text: str) -> bool:
    """Return True if added/removed unified diff lines touch <style>, inline CSS, or Vue markup."""
    if not diff_text:
        return False
    for line in diff_text.splitlines():
        if not line:
            continue
        if line.startswith(("+++", "---", "@@", "diff --git ")):
            continue
        if line[0] not in ("+", "-"):
            continue
        payload = line[1:]
        if _MD_STYLE_OR_VUE_RE.search(payload):
            return True
    return False


def evaluate_changed_files(
    changed_files: Sequence[str],
    diff_by_file: Mapping[str, str] | None = None,
    raw_diff_text: str = "",
) -> tuple[bool, list[str]]:
    """Decide whether UI layout verification must run for the given changed file list.

    Returns (should_run, reasons).
    """
    reasons: list[str] = []
    normalized_files = [normalize_repo_path(f) for f in changed_files if normalize_repo_path(f)]

    for path in normalized_files:
        if is_ui_impacting_path(path):
            reasons.append(f"path:{path}")

    if reasons:
        return True, reasons

    md_files = [p for p in normalized_files if p.lower().endswith(".md")]
    if not md_files:
        return False, []

    if diff_by_file:
        for path in md_files:
            file_diff = diff_by_file.get(path, "")
            if diff_contains_md_style_or_vue_change(file_diff):
                reasons.append(f"md-style-or-vue:{path}")

    if not reasons and raw_diff_text:
        if diff_contains_md_style_or_vue_change(raw_diff_text):
            reasons.append(f"md-style-or-vue:{md_files[0]}")

    return bool(reasons), reasons


_GIT_SIMPLE_ESCAPES: dict[str, int] = {
    "a": 0x07,
    "b": 0x08,
    "f": 0x0C,
    "n": 0x0A,
    "r": 0x0D,
    "t": 0x09,
    "v": 0x0B,
    "\\": ord("\\"),
    '"': ord('"'),
}


def _unquote_git_path(raw: str) -> str:
    s = raw.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        inner = s[1:-1]
        buf = bytearray()
        i = 0
        n = len(inner)
        while i < n:
            ch = inner[i]
            if ch == "\\" and i + 1 < n:
                nxt = inner[i + 1]
                if nxt in _GIT_SIMPLE_ESCAPES:
                    buf.append(_GIT_SIMPLE_ESCAPES[nxt])
                    i += 2
                    continue
                if i + 3 < n and all(c in "01234567" for c in inner[i + 1 : i + 4]):
                    buf.append(int(inner[i + 1 : i + 4], 8) & 0xFF)
                    i += 4
                    continue
            buf.extend(ch.encode("utf-8"))
            i += 1
        return buf.decode("utf-8", errors="replace")
    return s


def _strip_diff_prefix(path: str) -> str:
    unquoted = _unquote_git_path(path)
    if unquoted.startswith(("a/", "b/")):
        unquoted = unquoted[2:]
    return normalize_repo_path(unquoted)


def _is_zero_sha(ref: str | None) -> bool:
    if not ref:
        return False
    s = ref.strip()
    return len(s) >= 40 and set(s) == {"0"}


def _run_git(repo_root: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout


def _git_rev_parse(repo_root: Path, ref: str) -> str | None:
    cleaned = ref.strip()
    if not cleaned or cleaned.startswith("-") or _is_zero_sha(cleaned):
        return None
    target = cleaned if cleaned.endswith("^{commit}") else f"{cleaned}^{{commit}}"
    rc, out = _run_git(repo_root, "rev-parse", "--verify", "--quiet", target)
    if rc == 0:
        sha = out.strip()
        return sha or None
    return None


def detect_repo_root(explicit_repo_root: str | None = None) -> Path:
    if explicit_repo_root:
        return Path(explicit_repo_root).resolve()
    rc, out = _run_git(Path.cwd(), "rev-parse", "--show-toplevel")
    if rc == 0 and out.strip():
        return Path(out.strip()).resolve()
    return Path(__file__).resolve().parent.parent


def infer_base_ref(
    repo_root: Path,
    explicit_base_ref: str | None = None,
    head_ref: str = "HEAD",
) -> str | None:
    if explicit_base_ref is not None:
        cleaned = explicit_base_ref.strip()
        if not cleaned:
            return None
        # Fail-closed: never silently fall back to HEAD~1 when an explicit base ref
        # cannot be resolved to a real local commit object.
        return cleaned if _git_rev_parse(repo_root, cleaned) else None

    head_sha = _git_rev_parse(repo_root, head_ref)
    if head_sha is None:
        return None

    candidates: list[str] = []
    if head_ref == "HEAD":
        candidates.append("@{u}")
    candidates.append("origin/main")

    for candidate in candidates:
        cand_sha = _git_rev_parse(repo_root, candidate)
        if cand_sha and cand_sha != head_sha:
            return candidate

    parent_ref = f"{head_sha}~1" if head_ref != "HEAD" else "HEAD~1"
    parent_sha = _git_rev_parse(repo_root, parent_ref)
    if parent_sha and parent_sha != head_sha:
        return parent_ref

    # Never fall back to HEAD (or an upstream ref equal to HEAD): fail-closed instead.
    return None


def _parse_diff_git_header_path(line: str) -> str | None:
    rest = line[len("diff --git ") :].strip()
    if not rest:
        return None
    tokens: list[str] = []
    i = 0
    n = len(rest)
    while i < n and len(tokens) < 2:
        while i < n and rest[i] == " ":
            i += 1
        if i >= n:
            break
        if rest[i] == '"':
            j = i + 1
            while j < n:
                if rest[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if rest[j] == '"':
                    j += 1
                    break
                j += 1
            tokens.append(rest[i:j])
            i = j
        else:
            if len(tokens) == 0:
                m = re.search(r' (?:"b/|b/)', rest[i:])
                if m:
                    tokens.append(rest[i : i + m.start()])
                    i = i + m.start() + 1
                else:
                    tokens.append(rest[i:])
                    i = n
            else:
                tokens.append(rest[i:])
                i = n
    if len(tokens) >= 2:
        return _strip_diff_prefix(tokens[1])
    if tokens:
        return _strip_diff_prefix(tokens[0])
    return None


def parse_unified_diff_by_file(diff_text: str) -> dict[str, str]:
    per_file: dict[str, list[str]] = {}
    current_file: str | None = None
    expecting_headers = False
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            current_file = _parse_diff_git_header_path(line)
            expecting_headers = True
            if current_file is not None:
                per_file.setdefault(current_file, [])
            continue
        if expecting_headers and line.startswith("+++ "):
            raw_target = line[4:].split("\t", 1)[0].strip()
            if raw_target != "/dev/null":
                refined = _strip_diff_prefix(raw_target)
                if refined:
                    if current_file is not None and current_file != refined:
                        prev_lines = per_file.pop(current_file, [])
                        per_file.setdefault(refined, []).extend(prev_lines)
                    else:
                        per_file.setdefault(refined, [])
                    current_file = refined
            expecting_headers = False
        elif line.startswith("@@ "):
            expecting_headers = False
        if current_file is not None:
            per_file[current_file].append(line)
    return {k: "\n".join(v) for k, v in per_file.items()}


def collect_git_changes(
    repo_root: Path,
    base_ref: str | None = None,
    head_ref: str | None = None,
) -> tuple[bool, list[str], dict[str, str], str]:
    """Collect changed files and Markdown diffs from Git.

    Returns (resolved_ok, changed_files, md_diff_by_file, effective_base).
    When a safe baseline cannot be confirmed, returns resolved_ok=False (fail-closed).
    """
    target_head = head_ref.strip() if head_ref is not None else "HEAD"
    head_sha = _git_rev_parse(repo_root, target_head)
    if head_sha is None:
        return False, [], {}, ""

    resolved_base = infer_base_ref(repo_root, base_ref, head_ref=target_head)
    if resolved_base is None:
        return False, [], {}, ""

    base_sha = _git_rev_parse(repo_root, resolved_base)
    if base_sha is None:
        return False, [], {}, ""

    rc_mb, mb_out = _run_git(repo_root, "merge-base", base_sha, head_sha)
    if rc_mb != 0 or not mb_out.strip():
        return False, [], {}, resolved_base
    diff_base = mb_out.strip()

    changed_set: set[str] = set()
    untracked_set: set[str] = set()

    if head_ref is None:
        rc_untracked, untracked_out = _run_git(
            repo_root, "ls-files", "--others", "--exclude-standard"
        )
        if rc_untracked != 0:
            return False, [], {}, resolved_base
        for line in untracked_out.splitlines():
            norm = normalize_repo_path(_unquote_git_path(line))
            if norm:
                untracked_set.add(norm)
                changed_set.add(norm)
        rc_names, names_out = _run_git(repo_root, "diff", "--name-only", diff_base)
    else:
        rc_names, names_out = _run_git(
            repo_root, "diff", "--name-only", diff_base, head_sha
        )

    if rc_names != 0:
        return False, sorted(changed_set), {}, resolved_base
    for line in names_out.splitlines():
        norm = normalize_repo_path(_unquote_git_path(line))
        if norm:
            changed_set.add(norm)

    changed_files = sorted(changed_set)
    # Short-circuit: skip fetching Markdown diffs if a path rule already triggers UI check.
    if any(is_ui_impacting_path(p) for p in changed_files):
        return True, changed_files, {}, resolved_base

    md_files = [p for p in changed_files if p.lower().endswith(".md")]
    md_diff_by_file: dict[str, str] = {}
    if md_files:
        tracked_mds = [p for p in md_files if p not in untracked_set]
        if tracked_mds:
            if head_ref is None:
                rc_diff, diff_out = _run_git(
                    repo_root, "diff", "-U0", diff_base, "--", *tracked_mds
                )
            else:
                rc_diff, diff_out = _run_git(
                    repo_root, "diff", "-U0", diff_base, head_sha, "--", *tracked_mds
                )
            if rc_diff != 0:
                return False, changed_files, {}, resolved_base
            if diff_out:
                md_diff_by_file.update(parse_unified_diff_by_file(diff_out))

        for path in md_files:
            if path in untracked_set:
                abs_path = repo_root / path
                if abs_path.is_file():
                    try:
                        text = abs_path.read_text(encoding="utf-8", errors="ignore")
                        md_diff_by_file[path] = "\n".join(
                            "+" + ln for ln in text.splitlines()
                        )
                    except OSError:
                        return False, changed_files, {}, resolved_base

    return True, changed_files, md_diff_by_file, resolved_base


def resolve_playwright_python() -> str:
    return (
        os.environ.get("MA_PLAYWRIGHT_PYTHON")
        or shutil.which("playwright-python")
        or sys.executable
    )


def has_playwright_module() -> bool:
    try:
        return importlib.util.find_spec("playwright.sync_api") is not None
    except ModuleNotFoundError:
        return False


def maybe_reexec_with_playwright_python(argv: Sequence[str]) -> None:
    """Transparently re-exec into Playwright-capable Python when current Python lacks it."""
    if has_playwright_module():
        return
    if os.environ.get("_MA_UI_LAYOUT_REEXEC") == "1":
        return

    candidate = resolve_playwright_python()
    if not candidate:
        return
    if os.sep not in candidate and (os.altsep is None or os.altsep not in candidate):
        candidate = shutil.which(candidate) or ""
    if not candidate:
        return

    # Preserve symlinks via abspath (never realpath) so venv pyvenv.cfg activation works.
    cand_abs = os.path.abspath(candidate)
    cur_abs = os.path.abspath(sys.executable)
    if cand_abs == cur_abs or not os.path.isfile(cand_abs) or not os.access(cand_abs, os.X_OK):
        return

    env = dict(os.environ)
    env["_MA_UI_LAYOUT_REEXEC"] = "1"
    os.execve(cand_abs, [cand_abs, os.path.abspath(__file__), *argv], env)


def _make_static_handler(dist_dir: Path, verbose: bool = False) -> type[http.server.SimpleHTTPRequestHandler]:
    root_resolved = dist_dir.resolve()
    extra_types = {
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".ico": "image/x-icon",
        ".woff": "font/woff",
        ".woff2": "font/woff2",
        ".txt": "text/plain; charset=utf-8",
        ".xml": "application/xml; charset=utf-8",
    }

    class CleanUrlStaticHandler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**mimetypes.types_map, **extra_types}

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, directory=str(root_resolved), **kwargs)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            if verbose:
                super().log_message(format, *args)

        def list_directory(self, path: str | os.PathLike[str]) -> None:
            self.send_error(http.HTTPStatus.NOT_FOUND, "Directory listing disabled")
            return None

        def translate_path(self, path: str) -> str:
            raw_path = urllib.parse.urlsplit(path).path
            decoded = urllib.parse.unquote(raw_path)
            normalized = posixpath.normpath(decoded)
            if normalized.startswith(".."):
                return str(root_resolved / "__forbidden_404__")

            rel = normalized.lstrip("/")
            candidates: list[Path] = []
            if not rel:
                candidates.append(root_resolved / "index.html")
            else:
                direct = root_resolved / rel
                candidates.append(direct)
                if raw_path.endswith("/"):
                    candidates.append(direct / "index.html")
                    candidates.append(root_resolved / f"{rel.rstrip('/')}.html")
                else:
                    # Try cleanUrl `<rel>.html` unconditionally after direct file check so
                    # dotted routes like `/changelog/v4.8.0` resolve to `changelog/v4.8.0.html`.
                    candidates.append(root_resolved / f"{rel}.html")
                    candidates.append(direct / "index.html")

            for cand in candidates:
                try:
                    resolved = cand.resolve()
                    resolved.relative_to(root_resolved)
                except (OSError, ValueError):
                    continue
                if resolved.is_file():
                    return str(resolved)

            return str(root_resolved / "__not_found_404__")

    return CleanUrlStaticHandler


class StaticSiteServer:
    def __init__(self, dist_dir: Path, verbose: bool = False) -> None:
        self.dist_dir = dist_dir.resolve()
        self.verbose = verbose
        self._httpd: http.server.ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url: str = ""

    def __enter__(self) -> StaticSiteServer:
        handler_cls = _make_static_handler(self.dist_dir, verbose=self.verbose)
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        httpd.daemon_threads = True
        port = httpd.server_address[1]
        self._httpd = httpd
        self.base_url = f"http://127.0.0.1:{port}"
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None


def _sanitize_route_slug(route: str) -> str:
    cleaned = route.strip("/")
    if not cleaned:
        return "home"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", cleaned)


def _normalize_routes(raw_routes: str) -> list[str]:
    routes: list[str] = []
    for item in raw_routes.split(","):
        r = item.strip()
        if not r:
            continue
        if not r.startswith("/"):
            r = "/" + r
        routes.append(r)
    return routes or list(DEFAULT_ROUTES)


def _origin_of(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def _is_same_origin_api(url: str, base_origin: str) -> bool:
    if _origin_of(url) != base_origin:
        return False
    path = urllib.parse.urlsplit(url).path
    return path == "/api" or path.startswith("/api/")


def run_build(repo_root: Path) -> int:
    npm_bin = shutil.which("npm")
    if not npm_bin:
        print("[verify-ui-layout] ERROR: npm not found on PATH; cannot run `npm run docs:build`.", file=sys.stderr)
        return 2
    print("[verify-ui-layout] Running `npm run docs:build`...", flush=True)
    proc = subprocess.run([npm_bin, "run", "docs:build"], cwd=str(repo_root), check=False)
    if proc.returncode != 0:
        print(f"[verify-ui-layout] ERROR: `npm run docs:build` failed with exit code {proc.returncode}.", file=sys.stderr)
    return proc.returncode


def _is_feedback_route(route_path: str) -> bool:
    normalized = route_path.rstrip("/")
    return (
        normalized == "/feedback"
        or re.fullmatch(r"/[a-z]{2}(?:-[A-Za-z]{2})?/feedback", normalized) is not None
    )


def _build_feedback_me_mock(*, authenticated: bool, is_maintainer: bool = False) -> dict[str, Any]:
    if not authenticated:
        return {
            "ok": True,
            "authenticated": False,
            "turnstileSiteKey": "",
        }
    available_badges = [
        {
            "slug": "core_user",
            "nameZh": "核心用户",
            "nameEn": "Core User",
            "descriptionZh": "由维护者认证授予的 MangaAlpha 核心用户",
            "category": "special",
            "tier": 3,
            "iconKey": "star",
            "ruleType": "manual_grant",
        },
        {
            "slug": "code_contributor",
            "nameZh": "代码贡献者",
            "nameEn": "Contributor",
            "descriptionZh": "向 MangaAlpha 贡献代码或文档 PR",
            "category": "contribution",
            "tier": 3,
            "iconKey": "contributor",
            "ruleType": "manual_grant",
        },
    ]
    user_badges = [
        {
            "slug": "maintainer",
            "nameZh": "项目维护者",
            "nameEn": "Maintainer",
            "descriptionZh": "MangaAlpha 核心维护者",
            "tier": 4,
            "iconKey": "maintainer",
            "awardedAt": "2025-01-01T00:00:00Z",
            "isFeatured": True,
        },
        {
            "slug": "core_user",
            "nameZh": "核心用户",
            "nameEn": "Core User",
            "descriptionZh": "由维护者认证授予的 MangaAlpha 核心用户",
            "tier": 3,
            "iconKey": "star",
            "awardedAt": "2025-06-01T00:00:00Z",
            "isFeatured": False,
        },
    ]
    return {
        "ok": True,
        "authenticated": True,
        "turnstileSiteKey": "",
        "isMaintainer": is_maintainer,
        "user": {
            "githubId": 10001,
            "githubLogin": "ma-maintainer",
            "githubAvatarUrl": _MOCK_AVATAR_SVG_DATA_URI,
            "githubCreatedAt": "2020-01-01T00:00:00Z",
            "displayName": "MangaAlpha 维护者",
            "accountOrigin": "github",
            "accountAgeDays": 1825,
            "status": "active",
            "banReason": None,
            "tier": "regular",
            "submittedCount": 3,
            "adoptedCount": 2,
            "rejectedCount": 0,
            "activePending": 1,
            "limits": {
                "tier": "regular",
                "maxPending": 5,
                "maxPerDay": 5,
                "maxPerHour": 3,
                "maxImages": 3,
                "maxImageBytes": 3145728,
                "minDescChars": 10,
                "maxDescChars": 4000,
            },
        },
        "activeCode": {
            "id": "code_mock_01",
            "codeTail": "9A7F",
            "maskedCode": "MAFB-••••-••••-9A7F",
            "issuedBy": "self",
            "autoTelemetryDefault": True,
            "telemetryAllowed": True,
            "telemetryExpiresAt": None,
            "lastTelemetryAt": "2026-01-01T08:00:00Z",
            "boundClientHint": "MangaAlpha v4.8.0 (linux/amd64)",
            "lastVerifiedAt": "2026-01-01T08:00:00Z",
            "lastSubmittedAt": "2026-01-01T08:00:00Z",
            "createdAt": "2025-12-01T00:00:00Z",
        },
        "badges": user_badges,
        "featuredBadgeSlug": "maintainer",
        "availableBadges": available_badges if is_maintainer else [],
        "badgeCatalog": [
            *available_badges,
            {
                "slug": "first_blood",
                "nameZh": "初露锋芒",
                "nameEn": "First Blood",
                "descriptionZh": "首次提交获得采纳的反馈",
                "category": "feedback",
                "tier": 1,
                "iconKey": "sparkles",
                "ruleType": "auto_threshold",
                "targetMetric": "adopted_count",
                "targetCount": 1,
            },
        ],
        "submissions": [
            {
                "id": "fb_mock_001",
                "category": "bug",
                "title": "离线排版门禁模拟反馈条目",
                "description": "用于验证已登录反馈中心与维护者签发台在双视口明暗主题下的排版与表单包围盒几何。",
                "appVersion": "v4.8.0",
                "os": "linux",
                "arch": "amd64",
                "hasEinkProbe": False,
                "hasDiagnostics": False,
                "diagRawBytes": 0,
                "diagGzBytes": 0,
                "artifactsPurged": False,
                "status": "adopted",
                "isAdopted": True,
                "maintainerReply": "已完成离线夹具核验。",
                "githubIssueUrl": "",
                "createdAt": "2026-01-01T08:00:00Z",
                "updatedAt": "2026-01-01T09:00:00Z",
                "reviewedAt": "2026-01-01T09:00:00Z",
                "attachments": [],
            }
        ],
    }


def _build_feedback_maintainer_codes_mock() -> dict[str, Any]:
    return {
        "ok": True,
        "items": [
            {
                "codeId": "mc_mock_01",
                "githubId": 0,
                "accountOrigin": "maintainer_issued",
                "githubLogin": "",
                "displayName": "核心内测用户",
                "codeTail": "4B2E",
                "maskedCode": "MAFB-••••-••••-4B2E",
                "status": "active",
                "issuedBy": "maintainer",
                "badges": [
                    {
                        "slug": "core_user",
                        "nameZh": "核心用户",
                        "nameEn": "Core User",
                        "descriptionZh": "由维护者认证授予的 MangaAlpha 核心用户",
                        "tier": 3,
                        "iconKey": "star",
                    }
                ],
                "autoTelemetryDefault": True,
                "telemetryAllowed": True,
                "telemetryExpiresAt": None,
                "lastTelemetryAt": "2026-01-01T08:00:00Z",
                "lastVerifiedAt": "2026-01-01T08:00:00Z",
                "lastSubmittedAt": None,
                "boundClientHint": "MangaAlpha v4.8.0 (linux/amd64)",
                "maintainerNote": "离线排版门禁测试夹具",
                "telemetryCount": 12,
                "createdAt": "2025-12-20T00:00:00Z",
            }
        ],
    }


_LAZY_IMAGE_SETTLE_JS = r"""
async () => {
  const imgs = Array.from(document.querySelectorAll('img'));
  for (const img of imgs) {
    const src = img.currentSrc || img.getAttribute('src') || '';
    if (!src) continue;
    if (typeof img.checkVisibility === 'function' && !img.checkVisibility()) continue;
    if (!img.complete || (img.loading === 'lazy' && img.naturalWidth === 0)) {
      img.scrollIntoView({ behavior: 'instant', block: 'center' });
      await new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))
      );
    }
  }
  const maxScroll = Math.max(
    document.documentElement ? document.documentElement.scrollHeight : 0,
    document.body ? document.body.scrollHeight : 0
  );
  if (maxScroll > window.innerHeight) {
    window.scrollTo(0, maxScroll);
    await new Promise((resolve) =>
      requestAnimationFrame(() => requestAnimationFrame(resolve))
    );
  }
  const pending = imgs.filter((img) => {
    const src = img.currentSrc || img.getAttribute('src') || '';
    if (!src) return false;
    if (typeof img.checkVisibility === 'function' && !img.checkVisibility()) return false;
    return !img.complete;
  });
  if (pending.length > 0) {
    await Promise.race([
      Promise.all(
        pending.map(
          (img) =>
            new Promise((resolve) => {
              if (img.complete) return resolve();
              img.addEventListener('load', resolve, { once: true });
              img.addEventListener('error', resolve, { once: true });
            })
        )
      ),
      new Promise((resolve) => setTimeout(resolve, 4000)),
    ]);
  }
  window.scrollTo(0, 0);
  await new Promise((resolve) =>
    requestAnimationFrame(() => requestAnimationFrame(resolve))
  );
}
"""


def run_browser_checks(
    dist_dir: Path,
    routes: Sequence[str],
    screenshot_dir: Path,
    verbose: bool = False,
) -> tuple[list[LayoutViolation], dict[str, Any]]:
    from playwright.sync_api import sync_playwright  # Deferred import for fast-skip path

    screenshot_dir.mkdir(parents=True, exist_ok=True)
    violations: list[LayoutViolation] = []
    total_controls = 0
    total_input_select_controls = 0
    total_textarea_controls = 0
    total_checks = 0

    with StaticSiteServer(dist_dir, verbose=verbose) as server:
        base_url = server.base_url
        base_origin = _origin_of(base_url)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for vp_name, vp_w, vp_h in VIEWPORTS:
                    vp_label = f"{vp_name}({vp_w}x{vp_h})"
                    for theme in THEMES:
                        context = browser.new_context(
                            viewport={"width": vp_w, "height": vp_h},
                            color_scheme=theme,
                            reduced_motion="reduce",
                        )
                        context.add_init_script(
                            f"""
                            (() => {{
                              try {{
                                localStorage.setItem('vitepress-theme-appearance', {json.dumps(theme)});
                              }} catch {{}}
                              const applyTheme = () => {{
                                if (document.documentElement) {{
                                  document.documentElement.classList.toggle('dark', {json.dumps(theme == 'dark')});
                                }}
                              }};
                              applyTheme();
                              document.addEventListener('DOMContentLoaded', applyTheme, {{ once: true }});
                            }})();
                            """
                        )

                        auth_state = {"mode": "guest"}

                        def _handle_route(route_obj: Any) -> None:
                            req = route_obj.request
                            url = req.url
                            parsed = urllib.parse.urlsplit(url)
                            if parsed.scheme in ("data", "blob", "about"):
                                route_obj.continue_()
                                return

                            req_origin = _origin_of(url)
                            if req_origin == base_origin:
                                if _is_same_origin_api(url, base_origin):
                                    api_path = parsed.path.rstrip("/")
                                    if api_path == "/api/feedback/v1/me":
                                        is_maint = auth_state["mode"] == "maintainer"
                                        body = json.dumps(
                                            _build_feedback_me_mock(
                                                authenticated=is_maint,
                                                is_maintainer=is_maint,
                                            )
                                        )
                                    elif api_path in (
                                        "/api/feedback/v1/maintainer/codes",
                                        "/api/feedback/v1/maintainer/issuances",
                                    ):
                                        body = json.dumps(_build_feedback_maintainer_codes_mock())
                                    elif "/attachments/" in api_path:
                                        route_obj.fulfill(
                                            status=200,
                                            content_type="image/gif",
                                            body=_TRANSPARENT_GIF,
                                        )
                                        return
                                    else:
                                        body = json.dumps({"ok": True, "items": []})
                                    route_obj.fulfill(
                                        status=200,
                                        content_type="application/json; charset=utf-8",
                                        body=body,
                                    )
                                    return
                                # Same-origin static assets pass through to local server
                                # with zero tolerance for HTTP >= 400.
                                route_obj.continue_()
                                return

                            # External / third-party requests (e.g. api.malpha.cc, analytics,
                            # Turnstile): fulfill cleanly offline so headless CI never flakes.
                            rtype = req.resource_type
                            if rtype in ("fetch", "xhr") or "api." in parsed.netloc.lower() or "/api/" in parsed.path:
                                route_obj.fulfill(
                                    status=200,
                                    content_type="application/json; charset=utf-8",
                                    body='{"ok": true, "authenticated": false}',
                                )
                            elif rtype == "script":
                                route_obj.fulfill(
                                    status=200,
                                    content_type="application/javascript; charset=utf-8",
                                    body="",
                                )
                            elif rtype == "stylesheet":
                                route_obj.fulfill(
                                    status=200,
                                    content_type="text/css; charset=utf-8",
                                    body="",
                                )
                            elif rtype == "image":
                                route_obj.fulfill(
                                    status=200,
                                    content_type="image/gif",
                                    body=_TRANSPARENT_GIF,
                                )
                            else:
                                route_obj.fulfill(
                                    status=200,
                                    content_type="text/plain; charset=utf-8",
                                    body="",
                                )

                        context.route("**/*", _handle_route)

                        try:
                            for route_path in routes:
                                if _is_feedback_route(route_path):
                                    scenarios = [
                                        ("guest", route_path, ""),
                                        ("maintainer", f"{route_path} [maintainer]", "__maintainer"),
                                    ]
                                else:
                                    scenarios = [("guest", route_path, "")]

                                for auth_mode, route_label, shot_suffix in scenarios:
                                    auth_state["mode"] = auth_mode
                                    total_checks += 1
                                    page = context.new_page()
                                    console_errors: list[str] = []
                                    page_errors: list[str] = []
                                    http_errors: list[tuple[str, str]] = []

                                    def _on_console(msg: Any) -> None:
                                        if msg.type == "error":
                                            console_errors.append(msg.text)

                                    def _on_pageerror(err: Any) -> None:
                                        page_errors.append(str(err))

                                    def _on_response(resp: Any) -> None:
                                        r_url = resp.url
                                        if _origin_of(r_url) != base_origin:
                                            return
                                        if _is_same_origin_api(r_url, base_origin):
                                            return
                                        if resp.status >= 400:
                                            r_path = urllib.parse.urlsplit(r_url).path or "/"
                                            http_errors.append((r_path, f"HTTP {resp.status} {r_url}"))

                                    def _on_requestfailed(req: Any) -> None:
                                        r_url = req.url
                                        if _origin_of(r_url) != base_origin:
                                            return
                                        if _is_same_origin_api(r_url, base_origin):
                                            return
                                        failure = req.failure or "request failed"
                                        r_path = urllib.parse.urlsplit(r_url).path or "/"
                                        http_errors.append((r_path, f"requestfailed ({failure}) {r_url}"))

                                    page.on("console", _on_console)
                                    page.on("pageerror", _on_pageerror)
                                    page.on("response", _on_response)
                                    page.on("requestfailed", _on_requestfailed)

                                    target_url = base_url + route_path
                                    try:
                                        page.goto(target_url, wait_until="load", timeout=30000)
                                        try:
                                            page.wait_for_load_state("networkidle", timeout=5000)
                                        except Exception:
                                            pass
                                        page.evaluate(
                                            """
                                            async (theme) => {
                                              if (document.documentElement) {
                                                document.documentElement.classList.toggle('dark', theme === 'dark');
                                                document.documentElement.style.colorScheme = theme;
                                              }
                                              if (document.fonts && document.fonts.ready) {
                                                try {
                                                  await Promise.race([
                                                    document.fonts.ready,
                                                    new Promise((resolve) => setTimeout(resolve, 2000)),
                                                  ]);
                                                } catch {}
                                              }
                                              await new Promise((resolve) =>
                                                requestAnimationFrame(() => requestAnimationFrame(resolve))
                                              );
                                            }
                                            """,
                                            theme,
                                        )
                                        # Wait briefly if async loading placeholder (e.g. FeedbackCenter) is settling.
                                        try:
                                            page.wait_for_function(
                                                "() => !document.querySelector('.ma-fb-loading')",
                                                timeout=3000,
                                            )
                                        except Exception:
                                            pass

                                        if auth_mode == "maintainer":
                                            try:
                                                page.wait_for_function(
                                                    "() => !document.querySelector('.ma-fb-root') || Boolean(document.querySelector('.ma-fb-maintainer-card, .ma-fb-claim-toggle, input, select'))",
                                                    timeout=3000,
                                                )
                                            except Exception:
                                                pass
                                            claim_toggle = page.locator(".ma-fb-claim-toggle").first
                                            if claim_toggle.count() > 0 and page.locator(".ma-fb-claim-panel").count() == 0:
                                                try:
                                                    claim_toggle.click(timeout=2000)
                                                    page.locator(".ma-fb-claim-panel").first.wait_for(
                                                        state="visible", timeout=2000
                                                    )
                                                except Exception:
                                                    pass
                                            try:
                                                page.wait_for_function(
                                                    "() => !document.querySelector('.ma-fb-maintainer-card') || Boolean(document.querySelector('.ma-fb-m-row'))",
                                                    timeout=2000,
                                                )
                                            except Exception:
                                                pass
                                            edit_btn = page.locator(
                                                '.ma-fb-m-row button[data-ma-fb-action="edit"]'
                                            ).first
                                            if edit_btn.count() == 0:
                                                edit_btn = page.locator(".ma-fb-m-row button").filter(
                                                    has_text=re.compile(r"^(?:编辑|Edit)$")
                                                ).first
                                            if edit_btn.count() > 0 and page.locator(".ma-fb-m-edit").count() == 0:
                                                try:
                                                    edit_btn.click(timeout=2000)
                                                    page.locator(".ma-fb-m-edit").first.wait_for(
                                                        state="visible", timeout=2000
                                                    )
                                                except Exception:
                                                    pass
                                            page.evaluate(
                                                "() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))"
                                            )

                                        # Scroll through the full page to trigger below-the-fold loading="lazy"
                                        # images before DOM audit and full-page screenshot.
                                        page.evaluate(_LAZY_IMAGE_SETTLE_JS)
                                        try:
                                            page.wait_for_load_state("networkidle", timeout=3000)
                                        except Exception:
                                            pass

                                        audit = page.evaluate(_DOM_AUDIT_JS)
                                        total_controls += int(audit.get("controlsChecked", 0))
                                        route_input_select_controls = int(
                                            audit.get("inputSelectControlsChecked", 0)
                                        )
                                        total_input_select_controls += route_input_select_controls
                                        total_textarea_controls += int(
                                            audit.get("textareaControlsChecked", 0)
                                        )

                                        scroll_w = int(audit.get("scrollWidth", 0))
                                        inner_w = int(audit.get("innerWidth", vp_w))
                                        if scroll_w > inner_w + 2:
                                            culprit = audit.get("overflowCulprit") or {}
                                            culprit_sel = culprit.get("selector") or "html"
                                            measured_overflow: dict[str, Any] = {
                                                "scrollWidth": scroll_w,
                                                "innerWidth": inner_w,
                                                "overflow": scroll_w - inner_w,
                                            }
                                            if culprit.get("rect"):
                                                measured_overflow["culpritRect"] = culprit["rect"]
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule="horizontal_overflow",
                                                    selector=culprit_sel,
                                                    measured_rect=measured_overflow,
                                                    detail=(
                                                        f"scrollWidth {scroll_w}px > innerWidth + 2 ({inner_w + 2}px)"
                                                    ),
                                                )
                                            )

                                        for v in audit.get("violations", []):
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule=str(v["rule"]),
                                                    selector=str(v["selector"]),
                                                    measured_rect=v.get("measured_rect"),
                                                    detail=str(v["detail"]),
                                                )
                                            )

                                        if auth_mode == "maintainer" and route_input_select_controls < 1:
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule="missing_form_controls",
                                                    selector="input, select",
                                                    measured_rect={"inputSelectControlsChecked": 0},
                                                    detail=(
                                                        f"Expected >= 1 visible <input>/<select> form control "
                                                        f"on {route_path} in authenticated maintainer state, got 0"
                                                    ),
                                                )
                                            )

                                        shot_name = (
                                            f"{_sanitize_route_slug(route_path)}{shot_suffix}__{vp_name}__{theme}.png"
                                        )
                                        page.screenshot(
                                            path=str(screenshot_dir / shot_name),
                                            full_page=True,
                                        )
                                        try:
                                            page.wait_for_load_state("networkidle", timeout=1500)
                                        except Exception:
                                            pass

                                        # Finalize console/page/HTTP errors AFTER full-page scroll and
                                        # screenshot so below-the-fold lazy image 404s are always captured.
                                        for err_text in console_errors:
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule="console_error",
                                                    selector="window",
                                                    measured_rect=None,
                                                    detail=err_text,
                                                )
                                            )
                                        for err_text in page_errors:
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule="page_error",
                                                    selector="window",
                                                    measured_rect=None,
                                                    detail=err_text,
                                                )
                                            )
                                        for req_path, detail in http_errors:
                                            violations.append(
                                                LayoutViolation(
                                                    route=route_label,
                                                    viewport=vp_label,
                                                    theme=theme,
                                                    rule="same_origin_http_error",
                                                    selector=req_path,
                                                    measured_rect=None,
                                                    detail=detail,
                                                )
                                            )
                                    finally:
                                        page.close()
                        finally:
                            context.close()
            finally:
                browser.close()

    summary = {
        "status": "pass" if not violations else "fail",
        "checks": total_checks,
        "routes": list(routes),
        "viewports": [f"{n}({w}x{h})" for n, w, h in VIEWPORTS],
        "themes": list(THEMES),
        "controls_checked": total_controls,
        "input_select_controls_checked": total_input_select_controls,
        "textarea_controls_checked": total_textarea_controls,
        "failure_count": len(violations),
        "failures": [asdict(v) for v in violations],
    }
    return violations, summary


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify MangaAlpha-docs dual-viewport Light/Dark layout and form control geometry."
    )
    parser.add_argument(
        "--changed-only",
        action="store_true",
        help="Fast-skip pure Markdown changes without starting Node or Playwright.",
    )
    parser.add_argument(
        "--base-ref",
        default=None,
        help="Base git ref for --changed-only diff (auto-infers @{u} / origin/main / HEAD~1).",
    )
    parser.add_argument(
        "--head-ref",
        default=None,
        help="Target git commit ref for --changed-only diff (default: HEAD + working tree).",
    )
    parser.add_argument(
        "--diff-files",
        default=None,
        help="Comma-separated changed file paths injected directly (primarily for unit tests).",
    )
    parser.add_argument(
        "--diff-content",
        default="",
        help="Inline unified diff text injected with --diff-files (primarily for unit tests).",
    )
    parser.add_argument(
        "--diff-patch",
        default=None,
        help="Path to unified diff patch file (or '-' for stdin) injected with --diff-files.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="With --changed-only: exit 0 on fast-skip or exit 10 when UI check is required.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force full headless UI verification even if --changed-only is set.",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Override repository root directory.",
    )
    parser.add_argument(
        "--dist-dir",
        default=None,
        help="Static HTML directory to serve (default: docs/.vitepress/dist).",
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip `npm run docs:build` and serve --dist-dir directly.",
    )
    parser.add_argument(
        "--routes",
        default=",".join(DEFAULT_ROUTES),
        help=f"Comma-separated routes to check (default: {','.join(DEFAULT_ROUTES)}).",
    )
    parser.add_argument(
        "--save-screenshots",
        default=None,
        help=(
            "Directory to save screenshots (default: /tmp/ma-docs-ui-verify-<ts>-<pid>; "
            "auto-cleaned on pass when not explicitly provided, preserved on failure)."
        ),
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print verbose HTTP server logs.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_arg_parser()
    args = parser.parse_args(raw_argv)

    repo_root: Path | None = None
    is_reexec = os.environ.get("_MA_UI_LAYOUT_REEXEC") == "1"

    # 1. Smart change-aware fast-skip (strictly pure stdlib, zero Playwright/Node imports).
    # When re-exec'd into Playwright Python, the parent already confirmed UI verification is
    # required; skip re-running change detection so stdin (e.g. --diff-patch -) is never read twice.
    if args.changed_only and not args.force and not is_reexec:
        if args.diff_files is not None:
            injected_files = [
                _unquote_git_path(f.strip()) for f in args.diff_files.split(",") if f.strip()
            ]
            patch_text = args.diff_content or ""
            if args.diff_patch:
                if args.diff_patch == "-":
                    patch_text = "\n".join(filter(None, [patch_text, sys.stdin.read()]))
                else:
                    patch_text = "\n".join(
                        filter(
                            None,
                            [patch_text, Path(args.diff_patch).read_text(encoding="utf-8", errors="ignore")],
                        )
                    )
            diff_map = parse_unified_diff_by_file(patch_text) if "diff --git " in patch_text else {}
            should_run, reasons = evaluate_changed_files(
                injected_files,
                diff_by_file=diff_map,
                raw_diff_text="" if diff_map else patch_text,
            )
        else:
            repo_root = detect_repo_root(args.repo_root)
            resolved_ok, changed_files, md_diff_map, _effective_base = collect_git_changes(
                repo_root, args.base_ref, head_ref=args.head_ref
            )
            if not resolved_ok:
                should_run, reasons = True, ["git-diff-unresolved"]
            else:
                should_run, reasons = evaluate_changed_files(
                    changed_files, diff_by_file=md_diff_map
                )

        if not should_run:
            print("[verify-ui-layout] pure markdown change, fast-skip.")
            return 0

        if args.dry_run:
            print(f"[verify-ui-layout] UI-impacting changes detected: {', '.join(reasons)}")
            return DRY_RUN_TRIGGER_EXIT_CODE

    elif args.dry_run:
        print("[verify-ui-layout] UI check forced (--force).")
        return DRY_RUN_TRIGGER_EXIT_CODE

    if repo_root is None:
        repo_root = detect_repo_root(args.repo_root)

    # 2. Transparently route into Playwright-capable Python interpreter if needed
    maybe_reexec_with_playwright_python(raw_argv)
    if not has_playwright_module():
        print(
            "[verify-ui-layout] ERROR: Playwright Python module not available. "
            "Set MA_PLAYWRIGHT_PYTHON, install `playwright-python` on PATH, or run "
            "`python3 -m pip install playwright && python3 -m playwright install chromium`.",
            file=sys.stderr,
        )
        return 2

    # 3. Build VitePress dist unless --skip-build
    dist_dir = (
        Path(args.dist_dir).resolve()
        if args.dist_dir
        else (repo_root / "docs" / ".vitepress" / "dist").resolve()
    )
    if not args.skip_build:
        build_rc = run_build(repo_root)
        if build_rc != 0:
            return build_rc

    if not dist_dir.is_dir():
        print(
            f"[verify-ui-layout] ERROR: static dist directory not found: {dist_dir}",
            file=sys.stderr,
        )
        return 2

    explicit_screenshots = args.save_screenshots is not None
    if explicit_screenshots:
        screenshot_dir = Path(args.save_screenshots).resolve()
    else:
        ts = time.strftime("%Y%m%d-%H%M%S")
        screenshot_dir = Path(tempfile.gettempdir()) / f"ma-docs-ui-verify-{ts}-{os.getpid()}"

    routes = _normalize_routes(args.routes)
    violations, summary = run_browser_checks(
        dist_dir=dist_dir,
        routes=routes,
        screenshot_dir=screenshot_dir,
        verbose=args.verbose,
    )

    if violations:
        summary["screenshots_dir"] = str(screenshot_dir)
        print(
            f"[verify-ui-layout] FAIL: {len(violations)} violation(s) across {summary['checks']} checks.",
            file=sys.stderr,
        )
        for v in violations:
            rect_str = json.dumps(v.measured_rect, ensure_ascii=False) if v.measured_rect is not None else "null"
            print(
                f"  - route={v.route} viewport={v.viewport} theme={v.theme} "
                f"rule={v.rule} selector={v.selector} measured_rect={rect_str} detail={v.detail}",
                file=sys.stderr,
            )
        print(f"[verify-ui-layout] Screenshots preserved at: {screenshot_dir}", file=sys.stderr)
        print(json.dumps(summary, ensure_ascii=False))
        return 1

    if not explicit_screenshots:
        shutil.rmtree(screenshot_dir, ignore_errors=True)
    else:
        summary["screenshots_dir"] = str(screenshot_dir)

    print(
        f"[verify-ui-layout] PASS: {len(routes)} route(s) x {len(VIEWPORTS)} viewports x "
        f"{len(THEMES)} themes ({summary['checks']} checks, {summary['controls_checked']} controls, "
        f"{summary['input_select_controls_checked']} input/select), 0 failures."
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
