"""Tree-sitter: parse tiap file di folder src/ dan cetak parse tree lengkap.

Cara pakai:
    python parse_tree.py                  # semua file di src/
    python parse_tree.py src/order.py     # satu file saja
Hasil juga disimpan ke folder hasil/ (satu .txt per file).
"""
import sys
from pathlib import Path
import tree_sitter_python as tspython
from tree_sitter import Language, Parser

parser = Parser(Language(tspython.language()))

# Selisih nomor baris supaya L di pohon sama dengan L di sheet "Kode" (Excel).
# Contoh: baris 1 di order.py adalah L7 di sheet Kode.
OFFSET = {}
offset_aktif = 0


def cetak(node, lines, depth=0, nama_field=None):
    """Satu baris per node: [field:] tipe (baris) 'teks' (teks hanya untuk daun)."""
    prefix = "  " * depth
    field = f"{nama_field}: " if nama_field else ""
    tipe = node.type if node.is_named else f"'{node.type}'"   # token anonim diberi kutip
    posisi = f"L{node.start_point[0] + 1 + offset_aktif}"
    if node.child_count == 0:
        lines.append(f"{prefix}{field}{tipe} [{posisi}] = {node.text.decode()!r}")
    else:
        lines.append(f"{prefix}{field}{tipe} [{posisi}]")
    for i, anak in enumerate(node.children):
        cetak(anak, lines, depth + 1, node.field_name_for_child(i))


def proses(path: Path):
    global offset_aktif
    offset_aktif = OFFSET.get(path.name, 0)
    kode = path.read_bytes()
    tree = parser.parse(kode)
    lines = []
    cetak(tree.root_node, lines)
    hasil = "\n".join(lines)
    print(f"\n{'=' * 70}\n{path.name}  |  syntax error: {tree.root_node.has_error}\n{'=' * 70}")
    print(hasil)
    Path("hasil").mkdir(exist_ok=True)
    (Path("hasil") / f"{path.stem}.txt").write_text(hasil, encoding="utf-8")
    return tree


if __name__ == "__main__":
    daftar = [Path(a) for a in sys.argv[1:]] or sorted(Path("src").glob("*.py"))
    for f in daftar:
        proses(f)
