# -*- coding: utf-8 -*-
"""把 StringsDB 解成 TXT。

用法：
    python StringsDB_dump.py <StringsDB> [輸出.txt]

TXT 為 UTF-8 帶 BOM，每行：
    ●字串偏移●文字

格式：檔案開頭 4 bytes 是筆數，之後每筆 32 bytes。
每筆前 4 bytes 是 key，後 28 bytes 是字串欄。
字串若是合法 UTF-8 就按 UTF-8 讀，否則按 CP932 讀。
"""
import struct
import sys
from pathlib import Path


def decode_slot(raw: bytes) -> str:
    raw = raw.split(b"\x00", 1)[0]
    if not raw:
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp932")


def load_db(path: Path) -> bytes:
    data = path.read_bytes()
    if data.startswith(b"DSC FORMAT"):
        raise SystemExit(f"{path} 是 DSC 壓縮檔。請先解壓成未壓縮的 StringsDB 再解出。")
    if len(data) < 4:
        raise SystemExit(f"{path} 太短，不是 StringsDB。")
    count = struct.unpack_from("<I", data, 0)[0]
    expect = 4 + count * 32
    if count <= 0 or len(data) != expect:
        raise SystemExit(
            f"{path} 長度不符：筆數 {count}，應為 {expect} bytes，實際 {len(data)} bytes。"
        )
    return data


def dump(src: Path, dst: Path) -> int:
    data = load_db(src)
    count = struct.unpack_from("<I", data, 0)[0]
    lines = []
    for i in range(count):
        off = 4 + i * 32
        text_off = off + 4
        text = decode_slot(data[text_off:off + 32])
        if "\n" in text or "\r" in text:
            raise SystemExit(f"偏移 {text_off:#x} 的字串含有換行，無法寫成單行 TXT。")
        lines.append(f"●{text_off:06d}●{text}")
    dst.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return count


def main() -> None:
    if len(sys.argv) not in (2, 3):
        print("用法: python StringsDB_dump.py <StringsDB> [輸出.txt]")
        raise SystemExit(1)
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2]) if len(sys.argv) == 3 else src.with_name(src.name + ".txt")
    n = dump(src, dst)
    print(f"{src} -> {dst}  {n} 行")


if __name__ == "__main__":
    main()
