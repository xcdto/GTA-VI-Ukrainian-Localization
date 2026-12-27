"""
Retranslate the ~2,795 rows that were dropped from the ELF base due to Russian-only
characters (ё/ы/э/ъ), using Gemini API and our existing translate_batch helpers.
Saves into tools/cache/elf_ru_fixes.jsonl.
"""

import csv
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import translate_batch as tb

EN_PATH = os.path.join(ROOT, "gta6-text-lang-main", "en-US.tsv")
ELF_PATH = os.path.join(ROOT, "tools", "elf_uk_extracted.tsv")
CACHE_PATH = os.path.join(ROOT, "tools", "cache", "elf_ru_fixes.jsonl")
RU_RE = re.compile(r"[ёыэъЁЫЭЪ]")


def main() -> int:
    tb.load_dotenv(os.path.join(ROOT, ".env"))
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY missing in .env", file=sys.stderr)
        return 1

    # Always prefer working model (2.5-flash-lite is 404 for new users)
    model = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    if model == "gemini-2.5-flash-lite":
        print("Note: gemini-2.5-flash-lite returns 404 for new users -> using gemini-3.1-flash-lite")
        model = "gemini-3.1-flash-lite"

    en_by_hash = {}
    with open(EN_PATH, "r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            en_by_hash[r["hash"]] = r["text"]

    cache = tb.load_cache(CACHE_PATH)
    todo = []
    seen = set()
    with open(ELF_PATH, "r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if not RU_RE.search(r["text"]):
                continue
            en_t = en_by_hash.get(r["hash"], "")
            if not en_t or en_t in cache or en_t in seen or not tb.needs_translation(en_t):
                continue
            seen.add(en_t)
            todo.append(en_t)

    print(f"elf_ru_fixes | model='{model}' | cached={len(cache):,} | remaining={len(todo):,}")
    if not todo:
        print("Nothing to translate!")
        return 0

    hint = "Контекст: ігрові діалоги, підказки та репліки GTA VI. Без жодної російської літери (ё, ы, э, ъ)."
    batch_size = 60
    done = 0
    tag_fb = 0
    t0 = time.time()
    for i in range(0, len(todo), batch_size):
        batch = todo[i : i + batch_size]
        translated = tb.translate_with_split(api_key, model, batch, hint, retries=2)
        pairs = []
        for en_s, uk_s in zip(batch, translated):
            if tb.extract_tags(en_s) != tb.extract_tags(uk_s) or RU_RE.search(uk_s):
                tag_fb += 1
                pairs.append((en_s, en_s))
            else:
                pairs.append((en_s, uk_s))
        tb.append_cache(CACHE_PATH, pairs)
        for en_s, uk_s in pairs:
            cache[en_s] = uk_s
        done += len(batch)
        elapsed = time.time() - t0
        print(f"  [{done:,}/{len(todo):,}] {done/elapsed:.1f} str/s | fallbacks={tag_fb} | elapsed={elapsed:.1f}s")
        time.sleep(0.15)

    print(f"DONE! Translated {done:,} Russian-letter replacement strings in {time.time()-t0:.1f}s (fallbacks={tag_fb}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
