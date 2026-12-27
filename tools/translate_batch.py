"""
Batch Ukrainian translator for gta6-text-lang-main using Gemini REST API.
Zero external dependencies (Python stdlib only).

Features:
- Loads GEMINI_API_KEY and GEMINI_MODEL from .env (never prints keys)
- Deduplicates identical en-US strings before calling the API (~15-20% token savings)
- Injects compact glossary (glossary_speakers.tsv) into the system instruction
- Preserves & validates all RAGE tags (~INPUT_*~, ~sl:...~, ~1~, ~b~, ~s~, %s, etc.)
- Incremental JSONL cache/checkpointing (safe to Ctrl+C and resume)
- Exports clean TSV compatible with tools/pack_lar1.py

Usage:
  # 1) Quick test on 40 UI strings:
  python tools/translate_batch.py --category ui --limit 40 --model gemini-3.1-flash-lite

  # 2) Full UI translation:
  python tools/translate_batch.py --category ui --model gemini-2.5-flash-lite

  # 3) Export translated TSV (merging glossary_speakers + cache) for pack_lar1.py:
  python tools/translate_batch.py --export-tsv tools/ukr_translated.tsv
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANG_DIR = os.path.join(ROOT, "gta6-text-lang-main")
TOOLS_DIR = os.path.join(ROOT, "tools")
CACHE_DIR = os.path.join(TOOLS_DIR, "cache")
ENV_PATH = os.path.join(ROOT, ".env")

TAG_RE = re.compile(r"~[^~\n]{1,220}~|%\d*\.?\d*[sdifuxX%]|\{[A-Za-z0-9_]+\}")

SYSTEM_PROMPT = """Ти професійний локалізатор відеоігор на українську мову (GTA VI, дія у Vice City / Leonida).
Твоє завдання — точно, живо та природно перекласти JSON-масив рядків з англійської українською.

ПРАВИЛА:
1. Повертай ТІЛЬКИ валідний JSON-масив рядків тієї ж довжини і в тому ж порядку, без markdown і пояснень.
2. Зберігай БЕЗ ЗМІН усі RAGE-теги та плейсхолдери (~INPUT_*~, ~BLIP_*~, ~COLOR_*~, ~sl:...~, ~1~, ~n~, ~b~, ~s~, ~o~, ~e~, %s, %d, {var} тощо), а також екрановані \\n / \\t.
3. Не залишай русизмів; використовуй природну живу українську мову (для UI — коротко і чітко, як у меню ігор; для діалогів — відповідний тон, сленг і характер).
4. Імена, бренди та локації передавай послідовно (Jason→Джейсон, Lucia→Лусія, Vice City→Вайс-Сіті, Leonida→Леоніда).
5. Якщо рядок — це чисто тег, число, @handle, #hashtag або порожній текст, поверни його без змін.
6. Для слів повністю у ВЕЛИКОМУ РЕГІСТРІ пиши українську велику «Ґ» замість «ґ»."""


def load_dotenv(path: str) -> None:
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


def load_glossary_speakers(path: str) -> dict[str, str]:
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            uk = (row.get("uk-UA") or "").strip()
            en = (row.get("en-US") or "").strip()
            h = (row.get("hash") or "").strip()
            if h and uk:
                out[h] = uk
            if en and uk and en not in out:
                pass
    return out


def extract_tags(s: str) -> list[str]:
    return sorted(TAG_RE.findall(s))


def fix_caps_g(s: str) -> str:
    """If a string is effectively ALL CAPS, ensure Ukrainian 'ґ' is uppercased to 'Ґ'."""
    if "ґ" in s:
        letters = [c for c in s if c.isalpha()]
        if letters and all(c.isupper() or c == "ґ" for c in letters):
            return s.replace("ґ", "Ґ")
    return s


def call_gemini(api_key: str, model: str, texts: list[str], extra_context: str = "", timeout: int = 45) -> list[str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    sys_text = SYSTEM_PROMPT
    if extra_context:
        sys_text += "\n\n" + extra_context

    payload = {
        "system_instruction": {"parts": [{"text": sys_text}]},
        "contents": [
            {
                "role": "user",
                "parts": [{"text": json.dumps(texts, ensure_ascii=False)}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))

    cand = body["candidates"][0]["content"]["parts"][0]["text"]
    result = json.loads(cand)
    if not isinstance(result, list) or len(result) != len(texts):
        raise ValueError(f"Expected JSON list of len {len(texts)}, got {type(result).__name__} len={len(result) if isinstance(result, list) else 'N/A'}")
    return [fix_caps_g(str(x)) for x in result]


def load_cache(cache_path: str) -> dict[str, str]:
    cache: dict[str, str] = {}
    if not os.path.exists(cache_path):
        return cache
    with open(cache_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                cache[obj["en"]] = obj["uk"]
            except Exception:
                continue
    return cache


def append_cache(cache_path: str, pairs: list[tuple[str, str]]) -> None:
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    with open(cache_path, "a", encoding="utf-8") as f:
        for en, uk in pairs:
            f.write(json.dumps({"en": en, "uk": uk}, ensure_ascii=False) + "\n")


def needs_translation(s: str) -> bool:
    if not s or not s.strip():
        return False
    stripped = TAG_RE.sub("", s)
    stripped = stripped.replace("\\n", "").replace("\\t", "").replace("\\r", "")
    return any(ch.isalpha() for ch in stripped)


def export_tsv(out_path: str) -> None:
    en_path = os.path.join(LANG_DIR, "en-US.tsv")
    speaker_by_hash = load_glossary_speakers(os.path.join(TOOLS_DIR, "glossary_speakers.tsv"))

    merged_cache: dict[str, str] = {}
    if os.path.isdir(CACHE_DIR):
        for fn in sorted(os.listdir(CACHE_DIR)):
            if fn.endswith(".jsonl"):
                merged_cache.update(load_cache(os.path.join(CACHE_DIR, fn)))

    written = 0
    with open(en_path, "r", encoding="utf-8", newline="") as fin, \
         open(out_path, "w", encoding="utf-8", newline="") as fout:
        w = csv.writer(fout, delimiter="\t")
        w.writerow(["hash", "label", "category", "text"])
        for row in csv.DictReader(fin, delimiter="\t"):
            h = row["hash"]
            if h in speaker_by_hash:
                w.writerow([h, row["label"], row["category"], speaker_by_hash[h]])
                written += 1
                continue
            en_t = row["text"]
            if en_t in merged_cache:
                w.writerow([h, row["label"], row["category"], merged_cache[en_t]])
                written += 1
    print(f"Exported {written:,} translated rows -> {out_path} (unique cached={len(merged_cache):,}, speakers={len(speaker_by_hash)})")


def translate_with_split(
    api_key: str,
    model: str,
    batch: list[str],
    extra_context: str,
    retries: int = 2,
) -> list[str]:
    """Translate a batch; on JSON/length mismatch, recursively split in half so we never stall."""
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            return call_gemini(api_key, model, batch, extra_context=extra_context)
        except urllib.error.HTTPError as e:
            last_err = e
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")[:200]
            except Exception:
                pass
            print(f"  HTTP {e.code} (len={len(batch)}, try {attempt+1}): {err_body}", file=sys.stderr)
            time.sleep(5 * (attempt + 1) if e.code == 429 else 2 * (attempt + 1))
        except Exception as e:
            last_err = e
            print(f"  Retry (len={len(batch)}, try {attempt+1}): {e}", file=sys.stderr)
            time.sleep(1.5 * (attempt + 1))

    if len(batch) > 1:
        mid = len(batch) // 2
        print(f"  Splitting batch {len(batch)} -> {mid} + {len(batch) - mid}", file=sys.stderr)
        left = translate_with_split(api_key, model, batch[:mid], extra_context, retries=2)
        right = translate_with_split(api_key, model, batch[mid:], extra_context, retries=2)
        return left + right

    print(f"  Fallback to English for 1 stubborn string: {last_err}", file=sys.stderr)
    return [batch[0]]


def main() -> int:
    load_dotenv(ENV_PATH)
    ap = argparse.ArgumentParser()
    ap.add_argument("--category", "-c", choices=["ui", "social", "dialogue"], help="Category to translate")
    ap.add_argument("--model", default=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash-lite"))
    ap.add_argument("--batch-size", type=int, default=60)
    ap.add_argument("--limit", type=int, default=0, help="Stop after translating N new unique strings (0 = all)")
    ap.add_argument("--max-len", type=int, default=0, help="Optional filter: only strings with len <= max-len")
    ap.add_argument("--delay", type=float, default=0.35, help="Delay between requests in seconds")
    ap.add_argument("--export-tsv", help="Export all cached translations + glossary_speakers to TSV and exit")
    args = ap.parse_args()

    if args.export_tsv:
        export_tsv(args.export_tsv)
        return 0

    if not args.category:
        ap.error("--category is required unless using --export-tsv")

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        print("ERROR: GEMINI_API_KEY missing in .env", file=sys.stderr)
        return 1

    cache_path = os.path.join(CACHE_DIR, f"{args.category}.jsonl")
    cache = load_cache(cache_path)

    en_path = os.path.join(LANG_DIR, "en-US.tsv")
    todo: list[str] = []
    seen: set[str] = set()
    with open(en_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row["category"] != args.category:
                continue
            t = row["text"]
            if t in cache or t in seen or not needs_translation(t):
                continue
            if args.max_len and len(t) > args.max_len:
                continue
            seen.add(t)
            todo.append(t)

    print(f"Category='{args.category}' | model='{args.model}' | cached={len(cache):,} | remaining={len(todo):,}")
    if args.limit > 0:
        todo = todo[: args.limit]
        print(f"Limiting this run to {len(todo):,} strings.")

    if not todo:
        print("Nothing to translate!")
        return 0

    cat_hint = {
        "ui": "Контекст: елементи інтерфейсу, меню, кнопки, підказки, налаштування, телефон. Перекладай максимально лаконічно і чітко.",
        "social": "Контекст: пости та коментарі в ігрових соцмережах (сленг, меми, емоджі-теги).",
        "dialogue": "Контекст: живі ігрові діалоги, катсцени, радіо, коментарі NPC.",
    }[args.category]

    done = 0
    tag_fallbacks = 0
    t0 = time.time()
    i = 0
    while i < len(todo):
        batch = todo[i : i + args.batch_size]
        translated = translate_with_split(api_key, args.model, batch, cat_hint, retries=2)
        pairs: list[tuple[str, str]] = []
        for en_s, uk_s in zip(batch, translated):
            if extract_tags(en_s) != extract_tags(uk_s):
                tag_fallbacks += 1
                pairs.append((en_s, en_s))
            else:
                pairs.append((en_s, uk_s))
        append_cache(cache_path, pairs)
        for en_s, uk_s in pairs:
            cache[en_s] = uk_s
        done += len(batch)

        i += len(batch)
        elapsed = time.time() - t0
        rate = done / elapsed if elapsed > 0 else 0
        print(f"  [{done:,}/{len(todo):,}] {rate:.1f} str/s | tag_fallbacks={tag_fallbacks} | elapsed={elapsed:.1f}s")
        if args.delay > 0 and i < len(todo):
            time.sleep(args.delay)

    print(f"DONE! Translated {done:,} new strings in {time.time() - t0:.1f}s (tag_fallbacks={tag_fallbacks}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
