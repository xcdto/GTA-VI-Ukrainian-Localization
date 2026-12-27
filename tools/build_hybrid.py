"""
Build a clean hybrid Ukrainian LAR1 pack:
  - Base: PS5 ELF (tools/elf_uk_extracted.tsv) filtered to drop broken tags and Russian-only letters
  - Overlay: Our Gemini 3.1 Flash-Lite UI + speaker_name pack (tools/ukr_translated.tsv)

Writes: ukr_data/ukr_strings_hybrid.bin
"""

import csv
import os
import re
import struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EN_PATH = os.path.join(ROOT, "gta6-text-lang-main", "en-US.tsv")
ELF_PATH = os.path.join(ROOT, "tools", "elf_uk_extracted.tsv")
OURS_PATH = os.path.join(ROOT, "tools", "ukr_translated.tsv")
OUT_PACK = os.path.join(ROOT, "ukr_data", "ukr_strings_hybrid.bin")

TAG_RE = re.compile(r"~[^~\n]{1,220}~|%\d*\.?\d*[sdifuxX%]|\{[A-Za-z0-9_]+\}")
# Tags that MUST match en-US strictly (ignore subtitle timing/color/emphasis tags that ELF
# legitimately adjusts or adds for Ukrainian reading speed and foreign dialogue).
IGNORE_TAG_PREFIXES = ("~sl:",)
IGNORE_TAG_EXACT = {
    "~COLOR_SUBTITLE_FOREIGN_DIALOGUE~",
    "~s~", "~t~", "~lr~", "~rp~", "~m~", "~tone~", "~Tone~", "~b~",
}
def critical_tags(text: str) -> list[str]:
    return sorted(
        t for t in TAG_RE.findall(text)
        if not t.startswith(IGNORE_TAG_PREFIXES) and t not in IGNORE_TAG_EXACT
    )

RU_RE = re.compile(r"[ёыэъЁЫЭЪ]")

# Consistent Ukrainian proper-noun normalization across ELF + Gemini
NAME_FIXES = [
    (re.compile(r"\bЛюсі([яюєїй])"), r"Лусі\1"),
    (re.compile(r"\bлюсі([яюєїй])"), r"лусі\1"),
    (re.compile(r"\bЛЮСІ([ЯЮЄЇЙ])"), r"ЛУСІ\1"),
    (re.compile(r"\bБрайан(\w*)"), r"Браян\1"),
    (re.compile(r"\bБРАЙАН(\w*)"), r"БРАЯН\1"),
    (re.compile(r"\bВайс Сіті\b"), "Вайс-Сіті"),
    (re.compile(r"\bВАЙС СІТІ\b"), "ВАЙС-СІТІ"),
    (re.compile(r"\bВайс-Сити\b"), "Вайс-Сіті"),
    (re.compile(r"\bЛеонид([аиіуою]\w*)"), r"Леонід\1"),
    (re.compile(r"\bДре'куан(\w*)"), r"Дре'Куан\1"),
    (re.compile(r"\bГалифакс(\w*)"), r"Галіфакс\1"),
    (re.compile(r"\bХенк(\w*)"), r"Генк\1"),
    (re.compile(r"\bУейд(\w*)"), r"Вейд\1"),
    (re.compile(r"\bБуби\b"), "Бубі"),
    (re.compile(r"\bВіккі\b"), "Вікі"),
    (re.compile(r"\bПорт-Ґеллгорн(\w*)"), r"Порт-Геллгорн\1"),
    (re.compile(r"\bПОРТ-ҐЕЛЛГОРН(\w*)"), r"ПОРТ-ГЕЛЛГОРН\1"),
    (re.compile(r"\bУ Бізнес-окрузі\b"), "У Даунтауні"),
    (re.compile(r"\bу Бізнес-окрузі\b"), "у Даунтауні"),
]

# Unambiguous Russianism / surzhyk fixes (case-preserving via helper)
SURZHYK_FIXES = [
    ("хватить", "досить"),
    ("достало", "дістало"),
    ("блин", "блін"),
    ("щас", "зараз"),
    ("ладно", "гаразд"),
    ("хорошо", "добре"),
    ("капец", "капець"),
    ("вообще", "взагалі"),
    ("пожалуйста", "будь ласка"),
    ("конечно", "звісно"),
    ("отлично", "чудово"),
    ("спасибо", "дякую"),
    ("привет", "привіт"),
    ("потому что", "тому що"),
    ("тряпка", "ганчірка"),
    ("тряпки", "ганчірки"),
    ("тряпку", "ганчірку"),
    ("тряпкою", "ганчіркою"),
    ("угонщик", "автовикрадач"),
    ("угонщика", "автовикрадача"),
    ("угонщики", "автовикрадачі"),
    ("угонщиків", "автовикрадачів"),
    ("забей", "забий"),
    ("забейте", "забийте"),
    ("пофиг", "пофіг"),
    ("нафиг", "нафіг"),
    ("черт", "чорт"),
    ("сейчас", "зараз"),
    ("всегда", "завжди"),
    ("здесь", "тут"),
    ("только", "тільки"),
    ("ничего", "нічого"),
    ("пошли", "пішли"),
    ("хватит", "досить"),
    ("офигеть", "офігіти"),
    ("офигенно", "офігенно"),
    ("офигенный", "офігенний"),
    ("офигенная", "офігенна"),
    ("офигенные", "офігенні"),
    ("офигел", "офігів"),
    ("офигела", "офігіла"),
    ("офигели", "офігіли"),
]

def _match_case(src: str, repl: str) -> str:
    if src.isupper():
        return repl.upper()
    if src[0].isupper():
        return repl[0].upper() + repl[1:]
    return repl

SURZHYK_PATTERNS = [
    (re.compile(rf"\b{re.escape(src)}\b", re.IGNORECASE), repl)
    for src, repl in SURZHYK_FIXES
]

# Fix dynamic `~1~` prompt templates where the game inserts a standalone nominative noun
# (e.g. "Кава") — adding a colon avoids awkward "НАЛИТИ КАВА" / "ПОПОВНИТИ КАВА".
PROMPT_OVERRIDES = {
    0x18884C46: " Налити: ~1~",
    0x79AEE608: " Поповнити: ~1~",
    0x77D989F1: " Поповнити: ~1~ (~2$~)",
    0x5F7C319E: "Купіть абонемент у спортзал готелю Y у Вашингтон-Біч.",
    # Standalone UI "Flip" (object/notepad inspect prompt) was mistranslated as "Сальто"
    0x0300CDE5: "Перевернути",
    0x79C301D7: "Перевернути",
    0x987984E1: "Перевернути",
    0xE6BC1781: "Перевернути",
    0xF5446E7C: "Перевернути",
    0xFE4B00CA: "Перевернути",
    # Shower prompt "Scrub" was mistranslated as slang "Нікчема"
    0xA95C247B: "Терти",
}


def normalize_uk(txt: str) -> str:
    for pat, repl in NAME_FIXES:
        txt = pat.sub(repl, txt)
    for pat, repl in SURZHYK_PATTERNS:
        txt = pat.sub(lambda m, r=repl: _match_case(m.group(0), r), txt)
    return txt


def unescape_tsv(text: str) -> str:
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "n":
                out.append("\n"); i += 2; continue
            if nxt == "t":
                out.append("\t"); i += 2; continue
            if nxt == "r":
                out.append("\r"); i += 2; continue
            if nxt == "\\":
                out.append("\\"); i += 2; continue
        out.append(ch)
        i += 1
    return "".join(out)


def main() -> int:
    print("Loading en-US reference tags...")
    en_tags: dict[int, list[str]] = {}
    en_text: dict[int, str] = {}
    with open(EN_PATH, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            h = int(row["hash"], 16)
            t = unescape_tsv(row["text"])
            en_text[h] = t
            en_tags[h] = critical_tags(t)

    entries: dict[int, str] = {}
    elf_kept = 0
    elf_drop_tag = 0
    elf_drop_ru = 0
    with open(ELF_PATH, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            h = int(row["hash"], 16)
            txt = unescape_tsv(row["text"])
            if not txt:
                continue
            if RU_RE.search(txt):
                elf_drop_ru += 1
                continue
            if h in en_tags and critical_tags(txt) != en_tags[h]:
                elf_drop_tag += 1
                continue
            entries[h] = txt
            elf_kept += 1

    print(f"ELF base: kept={elf_kept:,}, dropped_tag_mismatch={elf_drop_tag:,}, dropped_ru_chars={elf_drop_ru:,}")

    # Fill back retranslated Russian-letter rows from tools/cache/elf_ru_fixes.jsonl (if present)
    ru_fixes_path = os.path.join(ROOT, "tools", "cache", "elf_ru_fixes.jsonl")
    if os.path.exists(ru_fixes_path):
        import json
        ru_map = {}
        with open(ru_fixes_path, "r", encoding="utf-8") as rf:
            for line in rf:
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                ru_map[obj["en"]] = obj["uk"]
        filled_ru = 0
        for h, et in en_text.items():
            if h not in entries and et in ru_map:
                uk = unescape_tsv(ru_map[et])
                if uk and not RU_RE.search(uk) and critical_tags(uk) == en_tags[h]:
                    entries[h] = uk
                    filled_ru += 1
        print(f"Gemini elf_ru_fixes filled: {filled_ru:,}")

    ours_applied = 0
    ours_skipped = 0
    with open(OURS_PATH, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            h = int(row["hash"], 16)
            txt = unescape_tsv(row["text"])
            if not txt:
                continue
            if RU_RE.search(txt):
                ours_skipped += 1
                continue
            if h in en_tags and critical_tags(txt) != en_tags[h]:
                ours_skipped += 1
                continue
            entries[h] = txt
            ours_applied += 1

    print(f"Gemini UI+speakers overlay: applied={ours_applied:,}, skipped={ours_skipped:,}")

    # Apply name normalization & prompt overrides
    fixed_names = 0
    for h, txt in list(entries.items()):
        new_t = normalize_uk(txt)
        if new_t != txt:
            entries[h] = new_t
            fixed_names += 1
    for h, val in PROMPT_OVERRIDES.items():
        if h in entries:
            entries[h] = val
    print(f"Normalized names in {fixed_names:,} entries; applied {len(PROMPT_OVERRIDES)} dynamic prompt fixes.")
    print(f"Final hybrid total entries: {len(entries):,} (vs {len(en_text):,} en-US hashes)")

    # Write LAR1 (flags=0, LTR)
    sorted_items = sorted(entries.items(), key=lambda kv: kv[0])
    index = bytearray()
    blob = bytearray()
    for h, txt in sorted_items:
        enc = txt.encode("utf-8")
        index += struct.pack("<III", h, len(blob), len(enc))
        blob += enc
        blob.append(0)
    header = struct.pack("<4sIII", b"LAR1", 1, len(sorted_items), 0)
    os.makedirs(os.path.dirname(OUT_PACK), exist_ok=True)
    with open(OUT_PACK, "wb") as f:
        f.write(header)
        f.write(index)
        f.write(blob)

    size_mb = (len(header) + len(index) + len(blob)) / (1024 * 1024)
    print(f"Wrote {OUT_PACK}: {len(sorted_items):,} entries, {size_mb:.2f} MiB (LTR)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
