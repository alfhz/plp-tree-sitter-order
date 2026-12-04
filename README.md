# plp-tree-sitter-order

Latihan Semantic Analysis (PLP) pada program Order Management System.

- `no1-3_treesitter/`: parse tree dengan Tree-sitter dan analisis semantik (No. 1-3)
- `no4_dsllark/`: DSL untuk memeriksa tipe numerik (int/float) dengan Lark (No. 4)

## struktur

```
plp-tree-sitter-order/
├── README.md
├── requirements.txt
├── no1-3_treesitter/
│   ├── parse_tree.py
│   ├── analyzer.py
│   ├── src/          (kode sumber, satu class satu file, plus full.py)
│   └── hasil/        (hasil parse tree dan analisis, dibuat otomatis)
└── no4_dsllark/
    ├── main.py
    ├── source/       (kode sumber yang diperiksa)
    ├── treesitter/   (parser.py, extractor.py)
    ├── dsl/          (grammar.lark, parser.py, interpreter.py)
    ├── rules/        (numeric_types.dsl, uji.dsl)
    └── reports/      (result.py, hasil_dsl.txt)
```

## install requirements

Dari root repo:

```
python -m venv .venv
.venv\Scripts\activate          # Windows (Mac/Linux: source .venv/bin/activate)
python -m pip install -r requirements.txt
```

Satu virtual environment di root dipakai untuk kedua folder.

## no 1-3: parse tree dan semantic analysis

Jalankan dari dalam folder `no1-3_treesitter`:

```
cd no1-3_treesitter
```

### membuat parse tree (No. 1)

```
python parse_tree.py
```

Parse tree tiap file tersimpan di `hasil/`.

### semantic analysis (No. 3)

```
python analyzer.py
python -m pyflakes src\full.py
python -m pylint src\full.py --disable=all --enable=E
python -m mypy --check-untyped-defs src\full.py
```

- `analyzer.py` adalah analyzer buatan sendiri yang membaca parse tree Tree-sitter. Hasilnya di `hasil/analisis.txt`.
- `pyflakes`, `pylint`, dan `mypy` adalah tool bawaan sebagai pembanding. Ketiganya dijalankan pada `src\full.py` (gabungan semua class dalam satu file).

## no 4: DSL untuk pemeriksaan tipe numerik

Jalankan dari dalam folder `no4_dsllark`:

```
cd no4_dsllark
python main.py
```

Alurnya: Tree-sitter → extractor → DSL (Lark) → interpreter → evaluator → laporan PASS / FAIL / ERROR. Aturan yang diperiksa ada di `rules/numeric_types.dsl`, dan laporannya tersimpan di `reports/hasil_dsl.txt`.

Untuk uji variasi aturan, arahkan pembacaan aturan di `main.py` ke `rules/uji.dsl`, lalu kembalikan ke `rules/numeric_types.dsl` setelah selesai.

## catatan

- Jalankan perintah dari folder masing-masing, karena path `src/`, `source/`, dan `rules/` bersifat relatif.
- `no4_dsllark/source/` adalah salinan dari kode sumber. Jika kode diubah, ubah di kedua folder.
- `src/full.py` hanya dipakai untuk tool bawaan (pyflakes, pylint, mypy), bukan untuk parse tree per file.