"""
Extract a compact glossary seed from gta6-text-lang-main (en-US + pl-PL + ru-RU)
so character names, speaker names, factions, places, and core UI terms are
translated consistently BEFORE running batch translation.

Outputs:
  tools/glossary_speakers.tsv   — all 109 speaker_name rows (en, pl, ru, uk)
  tools/glossary_ui_top.tsv     — most frequently repeated UI strings/terms
"""

import collections
import csv
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANG_DIR = os.path.join(ROOT, "gta6-text-lang-main")
OUT_DIR = os.path.join(ROOT, "tools")


def read_tsv_rows(path: str):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print("Reading en-US, pl-PL, ru-RU...")
    en = read_tsv_rows(os.path.join(LANG_DIR, "en-US.tsv"))
    pl = read_tsv_rows(os.path.join(LANG_DIR, "pl-PL.tsv"))
    ru = read_tsv_rows(os.path.join(LANG_DIR, "ru-RU.tsv"))

    speakers_path = os.path.join(OUT_DIR, "glossary_speakers.tsv")
    sp_count = 0
    with open(speakers_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["hash", "label", "en-US", "pl-PL", "ru-RU", "uk-UA"])
        for r_en, r_pl, r_ru in zip(en, pl, ru):
            if r_en["category"] == "speaker_name" and r_en["text"]:
                w.writerow([r_en["hash"], r_en["label"], r_en["text"], r_pl["text"], r_ru["text"], ""])
                sp_count += 1
    print(f"Wrote {sp_count} speaker names -> {speakers_path}")

    ui_freq = collections.Counter()
    ui_samples: dict[str, tuple[str, str, str]] = {}
    for r_en, r_pl, r_ru in zip(en, pl, ru):
        if r_en["category"] == "ui" and r_en["text"]:
            t = r_en["text"]
            if 2 <= len(t) <= 45 and "~" not in t:
                ui_freq[t] += 1
                if t not in ui_samples:
                    ui_samples[t] = (r_pl["text"], r_ru["text"], r_en["hash"])

    ui_path = os.path.join(OUT_DIR, "glossary_ui_top.tsv")
    with open(ui_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["count", "hash", "en-US", "pl-PL", "ru-RU", "uk-UA"])
        for term, cnt in ui_freq.most_common(400):
            t_pl, t_ru, h = ui_samples[term]
            w.writerow([cnt, h, term, t_pl, t_ru, ""])
    print(f"Wrote top 400 repeated UI terms -> {ui_path}")


if __name__ == "__main__":
    main()
