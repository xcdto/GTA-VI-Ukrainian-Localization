"""
Extract the embedded Ukrainian localization pack (`UAZ1`) from
GTA6-Ukrainian-v1.0.0.elf and convert it directly to a clean LTR `LAR1` pack
for `gta6_ukr.dll` (VODKA / LarpMoreBetter / LarpCity).
"""

import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELF_PATH = os.path.join(ROOT, "GTA6-Ukrainian-v1.0.0.elf")
OUT_PACK = os.path.join(ROOT, "ukr_data", "ukr_strings_elf.bin")
OUT_TSV = os.path.join(ROOT, "tools", "elf_uk_extracted.tsv")

RODATA_OFF = 0x14E00
HASHES_OFF = RODATA_OFF + 0x3400
N_HASHES = 563859
UAZ1_OFF = RODATA_OFF + 0x23B1B0


def main() -> int:
    with open(ELF_PATH, "rb") as f:
        f.seek(HASHES_OFF)
        hashes = struct.unpack(f"<{N_HASHES}I", f.read(N_HASHES * 4))

        # Verify strictly ascending hash order
        for i in range(1, len(hashes)):
            if hashes[i] <= hashes[i - 1]:
                raise RuntimeError(f"Hash order broken at {i}: {hashes[i-1]:#x} -> {hashes[i]:#x}")
        print(f"Verified {len(hashes):,} strictly ascending joaat hashes.")

        f.seek(UAZ1_OFF)
        magic, n_chunks, total_len, chunk_size, expected_crc = struct.unpack("<4sIQII", f.read(24))
        assert magic == b"UAZ1", f"Bad magic: {magic!r}"
        sizes = struct.unpack(f"<{n_chunks}I", f.read(n_chunks * 4))
        print(f"Decompressing UAZ1: {n_chunks} chunks -> {total_len:,} bytes ({total_len/1024/1024:.2f} MiB)...")

        blob = bytearray()
        for idx, sz in enumerate(sizes):
            raw = f.read(sz)
            blob += zlib.decompress(raw, -15)
        assert len(blob) == total_len, f"Size mismatch: {len(blob)} != {total_len}"

        actual_crc = zlib.crc32(blob) & 0xFFFFFFFF
        print(f"CRC32: actual={actual_crc:#010x} expected={expected_crc:#010x} ({'MATCH!' if actual_crc == expected_crc else 'DIFF'})")

    # Entry table: N * (offset: u32, length: u32)
    table_end = N_HASHES * 8
    entries = []
    skipped = 0
    for i, h in enumerate(hashes):
        off, ln = struct.unpack_from("<II", blob, i * 8)
        if off < table_end or off + ln > len(blob) or ln == 0:
            skipped += 1
            continue
        raw_s = bytes(blob[off : off + ln])
        try:
            txt = raw_s.decode("utf-8")
        except UnicodeDecodeError:
            skipped += 1
            continue
        entries.append((h, txt))

    print(f"Extracted {len(entries):,} valid UTF-8 Ukrainian strings (skipped empty/invalid={skipped:,}).")

    # Print sample strings
    print("\n--- SAMPLE UKRAINIAN STRINGS FROM ELF ---")
    step = max(1, len(entries) // 18)
    for i in range(0, len(entries), step):
        h, s = entries[i]
        preview = s.replace("\n", "\\n")[:110]
        print(f"  {h:08x}: {preview}")

    # Write LAR1 (flags=0, LTR)
    os.makedirs(os.path.dirname(OUT_PACK), exist_ok=True)
    index = bytearray()
    out_blob = bytearray()
    for h, txt in entries:
        enc = txt.encode("utf-8")
        index += struct.pack("<III", h, len(out_blob), len(enc))
        out_blob += enc
        out_blob.append(0)
    header = struct.pack("<4sIII", b"LAR1", 1, len(entries), 0)
    with open(OUT_PACK, "wb") as f:
        f.write(header)
        f.write(index)
        f.write(out_blob)
    print(f"\nWrote LAR1 pack: {OUT_PACK} ({len(entries):,} entries, {(len(header)+len(index)+len(out_blob))/1024/1024:.2f} MiB)")

    # Write TSV dump for inspection / merging with our Gemini UI pack
    with open(OUT_TSV, "w", encoding="utf-8", newline="\n") as f:
        f.write("hash\ttext\n")
        for h, txt in entries:
            esc = txt.replace("\\", "\\\\").replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
            f.write(f"{h:08x}\t{esc}\n")
    print(f"Wrote TSV dump:  {OUT_TSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
