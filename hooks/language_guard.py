#!/usr/bin/env python3
"""language_guard.py - Stop hook: make the final reply come back in the user's language.

Configure in config.json: {"language": {"code": "zh", "min_ratio": 0.5, "min_units": 30}}
Supported codes: zh, ja, ko, ru, uk, el, ar, he, th, hi, en (Latin).
Code blocks, inline code, URLs and file paths are ignored. If the share of letters in the target
script (CJK characters vs. foreign words x2) is below min_ratio, the stop is blocked once with an instruction to rewrite the reply.
`stop_hook_active` is respected, so the guard can never loop.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import config, emit_block, read_input  # noqa: E402

SCRIPTS = {
    "zh": r"[㐀-䶿一-鿿]",
    "ja": r"[぀-ヿ㐀-䶿一-鿿]",
    "ko": r"[가-힯ᄀ-ᇿ]",
    "ru": r"[Ѐ-ӿ]", "uk": r"[Ѐ-ӿ]",
    "el": r"[Ͱ-Ͽ]", "ar": r"[؀-ۿ]", "he": r"[֐-׿]",
    "th": r"[฀-๿]", "hi": r"[ऀ-ॿ]",
    "en": r"[A-Za-z]",
}
NAMES = {"zh": "Chinese", "ja": "Japanese", "ko": "Korean", "ru": "Russian", "uk": "Ukrainian", "el": "Greek",
         "ar": "Arabic", "he": "Hebrew", "th": "Thai", "hi": "Hindi", "en": "English"}


def prose(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"(?:~|\.{0,2})?/[\w.\-/]+", " ", text)
    return text


def ratio(text, code):
    """Share of the reply written in the target script, counted in comparable units.

    For CJK targets one character is roughly one Latin word's worth of meaning / 2, so each foreign
    word counts as 2 units and each target character as 1. Elsewhere words are counted.
    Returns (ratio, units)."""
    t = prose(text)
    words = re.findall(r"[^\W\d_]+", t)
    rx = re.compile(SCRIPTS[code])
    if code in ("zh", "ja", "ko"):
        tgt = len(rx.findall(t))
        other = 2 * sum(1 for w in words if not rx.search(w))
    else:
        tgt = sum(1 for w in words if rx.search(w))
        other = len(words) - tgt
    total = tgt + other
    return (tgt / total if total else 1.0), total


def main():
    inp = read_input()
    if inp.get("stop_hook_active"):
        return
    lc = config()["language"]
    code = lc.get("code", "zh")
    if code not in SCRIPTS:
        return
    msg = inp.get("last_assistant_message") or ""
    r, n = ratio(msg, code)
    if n < int(lc.get("min_units", 30)) or r >= float(lc.get("min_ratio", 0.5)):
        return
    emit_block("Your last reply is mostly not in %s (%.0f%% by weight). The user reads %s: rewrite the reply in %s. "
               "Keep code, commands, file names and URLs as they are." % (NAMES[code], r * 100, NAMES[code], NAMES[code]))


if __name__ == "__main__":
    main()
