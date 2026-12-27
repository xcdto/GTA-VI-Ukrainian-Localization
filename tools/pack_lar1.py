"""
Pack Ukrainian localization TSV files into a binary LAR1 pack (LTR, flags=0)
for `gta6_ukr.dll` (VODKA / LarpMoreBetter / LarpCity).

Format (`LAR1`):
  Header (16 bytes): b"LAR1", version=1u32, count=u32, flags=0u32 (LTR)
  Index  (12 * count bytes): (hash: u32, offset: u32, len: u32) sorted strictly ascending by hash
  Blob   (UTF-8 NUL-terminated strings)

Usage examples:
  # Pack a single translated TSV (supports gta6-text-lang format OR <hash>\\t<text>):
  python tools/pack_lar1.py --input ukr_test.tsv --out ukr_data/ukr_strings_packed.bin

  # Merge multiple TSVs (later files override earlier ones by hash):
  python tools/pack_lar1.py --input ui_uk.tsv --input dialogue_uk.tsv --out ukr_data/ukr_strings_packed.bin

  # Inspect/verify an existing LAR1 pack:
  python tools/pack_lar1.py --verify ukr_data/ukr_strings_packed.bin
"""

import argparse
import csv
import os
import struct
import sys

LAR1_MAGIC = b"LAR1"
LAR1_VERSION = 1


def joaat(s: str) -> int:
    h = 0
    for b in s.lower().encode("utf-8"):
        h = (h + b) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


def parse_hash(raw: str) -> int:
    s = raw.strip()
    if not s:
        raise ValueError("empty hash/label")
    if s.startswith(("0x", "0X")):
        return int(s, 16)
    if len(s) == 8:
        try:
            return int(s, 16)
        except ValueError:
            pass
    return joaat(s)


def unescape_tsv_text(text: str) -> str:
    """Convert literal \\n, \\t, \\r, \\\\ sequences from gta6-text-lang TSVs into real chars."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
            if nxt == "t":
                out.append("\t")
                i += 2
                continue
            if nxt == "r":
                out.append("\r")
                i += 2
                continue
            if nxt == "\\":
                out.append("\\")
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def load_tsv_entries(path: str, entries: dict[int, str], only_categories: set[str] | None = None) -> int:
    loaded = 0
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.readline()
        f.seek(0)
        if not sample:
            return 0
        cols = sample.rstrip("\r\n").split("\t")
        has_header = any(c in ("hash", "text", "id", "category", "uk", "ukr", "label") for c in cols)
        if has_header:
            reader = csv.DictReader(f, delimiter="\t")
            for row in reader:
                if only_categories and row.get("category") and row["category"] not in only_categories:
                    continue
                h_raw = (row.get("hash") or "").strip()
                if not h_raw:
                    lbl = (row.get("label") or "").strip()
                    if not lbl:
                        continue
                    h = joaat(lbl)
                else:
                    h = parse_hash(h_raw)
                txt = row.get("text")
                if txt is None:
                    txt = row.get("uk") or row.get("ukr") or ""
                if txt == "":
                    continue
                entries[h] = unescape_tsv_text(txt)
                loaded += 1
        else:
            reader = csv.reader(f, delimiter="\t")
            for row in reader:
                if len(row) < 2:
                    continue
                h_raw = row[0].strip()
                if not h_raw or h_raw.startswith("#"):
                    continue
                txt = row[1]
                if txt == "":
                    continue
                entries[parse_hash(h_raw)] = unescape_tsv_text(txt)
                loaded += 1
    return loaded


def write_lar1(entries: dict[int, str], out_path: str, shape_rtl: bool = False) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    sorted_items = sorted(entries.items(), key=lambda kv: kv[0])
    index = bytearray()
    blob = bytearray()
    for h, text in sorted_items:
        encoded = text.encode("utf-8")
        offset = len(blob)
        length = len(encoded)
        index += struct.pack("<III", h & 0xFFFFFFFF, offset, length)
        blob += encoded
        blob.append(0)

    flags = 1 if shape_rtl else 0
    header = struct.pack("<4sIII", LAR1_MAGIC, LAR1_VERSION, len(sorted_items), flags)
    with open(out_path, "wb") as f:
        f.write(header)
        f.write(index)
        f.write(blob)

    total_mb = (len(header) + len(index) + len(blob)) / (1024 * 1024)
    print(f"Wrote {out_path}: {len(sorted_items):,} entries, {total_mb:.2f} MiB (shape_rtl={shape_rtl})")


def verify_lar1(path: str) -> None:
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 16 or data[:4] != LAR1_MAGIC:
        raise SystemExit(f"INVALID LAR1 header in {path}")
    version, count, flags = struct.unpack_from("<III", data, 4)
    blob_start = 16 + count * 12
    if version != 1 or blob_start > len(data):
        raise SystemExit(f"INVALID LAR1 metadata: version={version}, count={count}")
    prev = -1
    blob_len = len(data) - blob_start
    for i in range(count):
        h, off, ln = struct.unpack_from("<III", data, 16 + i * 12)
        if h <= prev:
            raise SystemExit(f"Hash order error at slot {i}: {prev:#x} -> {h:#x}")
        if off + ln >= blob_len or data[blob_start + off + ln] != 0:
            raise SystemExit(f"Missing NUL terminator at slot {i} (hash={h:#x})")
        prev = h
    print(f"OK: {path} — version={version}, entries={count:,}, flags={flags} ({'RTL' if flags & 1 else 'LTR'}), bytes={len(data):,}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Pack TSV localization files into LAR1 .bin")
    ap.add_argument("--input", "-i", action="append", help="Input TSV file (can repeat; later overrides earlier)")
    ap.add_argument("--out", "-o", help="Output .bin path")
    ap.add_argument("--category", "-c", action="append", help="Optional category filter (speaker_name, ui, social, dialogue)")
    ap.add_argument("--verify", help="Verify an existing LAR1 .bin pack")
    args = ap.parse_args()

    if args.verify:
        verify_lar1(args.verify)
        return 0

    if not args.input or not args.out:
        ap.error("--input and --out are required unless using --verify")

    cats = set(args.category) if args.category else None
    entries: dict[int, str] = {}
    for path in args.input:
        n = load_tsv_entries(path, entries, only_categories=cats)
        print(f"Loaded {n:,} entries from {path}")

    if not entries:
        print("ERROR: no entries loaded", file=sys.stderr)
        return 1

    write_lar1(entries, args.out, shape_rtl=False)
    verify_lar1(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
