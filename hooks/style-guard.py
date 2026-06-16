#!/usr/bin/env python3
"""
se-comms style-guard (PostToolUse hook).

Enforces the house output style on customer-facing artefacts produced by the
se-comms skills:
  - no em-dash (U+2014) or en-dash (U+2013)
  - no emojis
  - no AI-telltale banned words (configurable via config.json -> voice.banned_words)
  - HTML body text should be black (#000000); other colours are warned, not blocked

Design (matches the aross plugin convention):
  - reads the tool event as JSON on stdin
  - inspects only the *content being written* (write/edit/multi_edit)
  - scoped to generated output files only; never touches plugin source/docs
  - blocks via {"decision":"block","reason":...}; warns via
    {"decision":"approve","additionalContext":...}; otherwise silent
  - FAIL-OPEN: any parse/runtime error -> exit 0 with no output
"""
import json
import os
import re
import sys

TARGET_EXTS = {".html", ".htm", ".md", ".txt"}

# Paths/filenames that are plugin internals, never generated artefacts.
SKIP_PATH_MARKERS = ("/plugins/", "/.claude/skills/", "/.snowflake/cortex/")
SKIP_BASENAMES = {
    "SKILL.md", "README.md", "CHANGELOG.md",
    "plugin.json", "config.json", "hooks.json",
}

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"   # symbols, pictographs, emoji extensions
    "\U00002600-\U000027BF"   # misc symbols + dingbats
    "\U0001F1E6-\U0001F1FF"   # regional indicators (flags)
    "\U00002190-\U000021FF"   # arrows (often pasted as decoration)
    "\U0000FE00-\U0000FE0F"   # variation selectors
    "\U00002B00-\U00002BFF"   # misc symbols and arrows
    "]",
    flags=re.UNICODE,
)

DEFAULT_BANNED = ["delve", "leverage", "robust", "seamless"]


def load_config():
    root = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.environ.get("CORTEX_PLUGIN_ROOT")
    cfg = {}
    if root:
        try:
            with open(os.path.join(root, "config.json"), "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
        except Exception:
            cfg = {}
    voice = cfg.get("voice", {}) if isinstance(cfg, dict) else {}
    banned = voice.get("banned_words") or DEFAULT_BANNED
    return {
        "banned": [str(w).lower() for w in banned],
        "no_emojis": bool(voice.get("no_emojis", True)),
        "html_color": str(voice.get("html_text_color", "#000000")).lower(),
    }


def extract(tool_name, tool_input):
    """Return (content, file_path) for the bytes being written."""
    if not isinstance(tool_input, dict):
        return "", ""
    fp = tool_input.get("file_path") or tool_input.get("path") or ""
    if tool_name == "write":
        return tool_input.get("content", "") or "", fp
    if tool_name == "edit":
        return tool_input.get("new_string", "") or "", fp
    if tool_name == "multi_edit":
        edits = tool_input.get("edits", []) or []
        joined = "\n".join(e.get("new_string", "") for e in edits if isinstance(e, dict))
        return joined, fp
    return "", fp


def in_scope(file_path):
    if not file_path:
        return False
    norm = file_path.replace("\\", "/")
    base = os.path.basename(norm)
    if base in SKIP_BASENAMES:
        return False
    if any(marker in norm for marker in SKIP_PATH_MARKERS):
        return False
    _, ext = os.path.splitext(norm)
    return ext.lower() in TARGET_EXTS


def line_of(content, idx):
    return content.count("\n", 0, idx) + 1


def main():
    raw = sys.stdin.read()
    data = json.loads(raw)  # fail-open if not JSON

    tool_name = data.get("tool_name", "")
    content, file_path = extract(tool_name, data.get("tool_input", {}))
    if not content or not in_scope(file_path):
        return  # silent pass

    cfg = load_config()
    errors = []
    warnings = []

    for m in re.finditer("[\u2014\u2013]", content):
        ch = "em-dash" if m.group() == "\u2014" else "en-dash"
        errors.append(f"line {line_of(content, m.start())}: {ch} found - use a comma, period, or ' - '.")
        break  # one report is enough to trigger a fix

    if cfg["no_emojis"]:
        em = EMOJI_RE.search(content)
        if em:
            errors.append(f"line {line_of(content, em.start())}: emoji found - remove it (house style: no emojis).")

    low = content.lower()
    for word in cfg["banned"]:
        for m in re.finditer(r"\b" + re.escape(word) + r"\b", low):
            errors.append(f"line {line_of(content, m.start())}: banned AI-telltale word '{word}'.")
            break

    # HTML colour check is advisory (warn) to avoid false positives on assets.
    _, ext = os.path.splitext(file_path.lower())
    if ext in (".html", ".htm"):
        for m in re.finditer(r"color\s*:\s*(#[0-9a-fA-F]{3,6}|[a-z]+)", content):
            val = m.group(1).lower()
            if val not in ("#000", "#000000", "black", "inherit"):
                warnings.append(f"line {line_of(content, m.start())}: text colour '{val}' - house style is black ({cfg['html_color']}).")

    if errors:
        reason = "BLOCKED by se-comms style-guard.\n\nERRORS:\n" + "\n".join("  - " + e for e in errors)
        if warnings:
            reason += "\n\nWARNINGS:\n" + "\n".join("  - " + w for w in warnings)
        reason += "\n\nFix and re-write the file."
        print(json.dumps({"decision": "block", "reason": reason}))
        return

    if warnings:
        print(json.dumps({
            "decision": "approve",
            "additionalContext": "se-comms style-guard warnings:\n" + "\n".join("  - " + w for w in warnings),
        }))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Fail open: never block on hook error.
        sys.exit(0)
