# -*- coding: utf-8 -*-
"""把 TXT 回寫到 StringsDB。

用法：
    python StringsDB_insert.py <原StringsDB> <譯文.txt> <輸出StringsDB> [--encoding utf-8|cp932] [--rewrite-all]

TXT 用 UTF-8 讀取，可帶 BOM。每行：
    ●字串偏移●文字

規則：
    - 以原檔為底，只改 TXT 裡出現的字串欄，key 和筆數不動。
    - 文字和原字串相同時，保留原來的位元組。
    - 文字有改動時，預設寫成 UTF-8。日文原文若要維持 CP932，加 --encoding cp932。
    - --rewrite-all 會把 TXT 裡的每一筆都按指定編碼重寫，即使文字沒變。
      用來把「工作室」「地下室」這類文字相同、但原本是 CP932 的字串改成 UTF-8。
    - 每筆字串最多 27 bytes，另加結尾 NUL。
    - 沒寫進 TXT 的項目保持原樣。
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


def load_db(path: Path) -> bytearray:
    data = path.read_bytes()
    if data.startswith(b"DSC FORMAT"):
        raise SystemExit(f"{path} 是 DSC 壓縮檔。請先解壓成未壓縮的 StringsDB 再回寫。")
    if len(data) < 4:
        raise SystemExit(f"{path} 太短，不是 StringsDB。")
    count = struct.unpack_from("<I", data, 0)[0]
    expect = 4 + count * 32
    if count <= 0 or len(data) != expect:
        raise SystemExit(
            f"{path} 長度不符：筆數 {count}，應為 {expect} bytes，實際 {len(data)} bytes。"
        )
    return bytearray(data)


def parse_txt(path: Path) -> dict[int, str]:
    text = path.read_text(encoding="utf-8-sig")
    rows: dict[int, str] = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if not line.startswith("●"):
            raise SystemExit(f"{path}:{lineno} 不是 ●偏移●文字 格式。")
        rest = line[1:]
        pos = rest.find("●")
        if pos < 0:
            raise SystemExit(f"{path}:{lineno} 缺少第二個 ●。")
        ident = rest[:pos]
        body = rest[pos + 1:]
        if not ident.isdigit():
            raise SystemExit(f"{path}:{lineno} 偏移不是數字：{ident}")
        off = int(ident)
        if off in rows:
            raise SystemExit(f"{path}:{lineno} 偏移 {off:06d} 重複。")
        rows[off] = body
    return rows


def insert(src: Path, txt: Path, dst: Path, encoding: str, rewrite_all: bool = False) -> tuple[int, int]:
    data = load_db(src)
    count = struct.unpack_from("<I", data, 0)[0]
    slots = {}
    for i in range(count):
        off = 4 + i * 32
        slots[off + 4] = off

    rows = parse_txt(txt)
    changed = 0
    for text_off, body in rows.items():
        if text_off not in slots:
            raise SystemExit(f"TXT 偏移 {text_off:06d} 不是 StringsDB 的字串位置。")
        off = slots[text_off]
        old_raw = bytes(data[text_off:off + 32])
        old_text = decode_slot(old_raw)
        if body == old_text and not rewrite_all:
            continue
        try:
            new = body.encode(encoding)
        except UnicodeEncodeError as exc:
            raise SystemExit(f"偏移 {text_off:06d} 無法用 {encoding} 編碼：{body}") from exc
        if len(new) > 27:
            raise SystemExit(
                f"偏移 {text_off:06d} 太長：{body} 是 {len(new)} bytes，上限 27 bytes。"
            )
        if b"\x00" in new:
            raise SystemExit(f"偏移 {text_off:06d} 含有 NUL。")
        data[text_off:off + 32] = new + b"\x00" * (28 - len(new))
        changed += 1

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    return len(rows), changed


def main() -> None:
    args = sys.argv[1:]
    encoding = "utf-8"
    rewrite_all = "--rewrite-all" in args
    if rewrite_all:
        args.remove("--rewrite-all")
    if "--encoding" in args:
        i = args.index("--encoding")
        if i + 1 >= len(args):
            raise SystemExit("--encoding 後面要接 utf-8 或 cp932。")
        encoding = args[i + 1].lower()
        del args[i:i + 2]
    if encoding not in ("utf-8", "cp932"):
        raise SystemExit("--encoding 只能是 utf-8 或 cp932。")
    if len(args) != 3:
        print("用法: python StringsDB_insert.py <原StringsDB> <譯文.txt> <輸出StringsDB> [--encoding utf-8|cp932] [--rewrite-all]")
        raise SystemExit(1)
    src, txt, dst = map(Path, args)
    n, changed = insert(src, txt, dst, encoding, rewrite_all)
    print(f"{dst}  讀入 {n} 行，改寫 {changed} 筆，編碼 {encoding}")


if __name__ == "__main__":
    main()
