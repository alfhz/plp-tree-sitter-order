"""Code analyzer semantik (Python + Tree-sitter) untuk Order Management System.

Alur (sama dengan materi): Parse Tree -> Symbol Table -> Binding (Name Resolution)
-> Scope -> Type Checking -> Function Call Validation -> Semantic Error.

Cara pakai (jalankan dari folder tree_sitter_order):
    python analyzer.py
Hasil ditampilkan di layar dan disimpan ke hasil/analisis.txt
"""
import re
from pathlib import Path
import tree_sitter_python as tspython
from tree_sitter import Language, Parser

PARSER = Parser(Language(tspython.language()))

# Urutan file (nomor baris = nomor baris asli di tiap file, jadi selisihnya 0).
FILES = [("product.py", 0), ("order.py", 0), ("order_service.py", 0), ("pricing.py", 0), ("main.py", 0)]

# Asumsi tipe elemen list yang tidak tertulis di kode (lihat catatan di laporan).
ASUMSI = {("calculate_bulk_price", "products"): "Product"}

# Pemetaan temuan ke nomor Error di Excel (sheet 7): (baris, tag) -> nomor
NOMOR_ERROR = {(25, "attr"): 1, (40, "undeclared"): 2, (19, "argtype"): 3,
               (5, "attr"): 4, (10, "binop"): 5, (10, "return"): 6}

UNK = "?"                      # tipe belum diketahui / akibat error sebelumnya
NUM = {"int", "float"}
LIST_METHODS = {"append", "extend", "pop", "remove", "insert", "sort",
                "clear", "index", "count", "copy", "reverse"}


def txt(n):
    return re.sub(r"\s+", " ", n.text.decode())


def lit_type(n):
    return {"integer": "int", "float": "float", "string": "str", "list": "list",
            "dictionary": "dict", "true": "bool", "false": "bool",
            "none": "None"}.get(n.type, UNK)


def compat(declared, actual):
    if UNK in (declared, actual) or declared is None:
        return True
    if declared == actual or (declared == "float" and actual == "int"):
        return True
    if "|" in declared:
        return actual in [x.strip() for x in declared.split("|")]
    return False


def widen(old, new):
    if old == UNK:
        return new
    if new == UNK:
        return old
    if {old, new} <= NUM:
        return "float" if "float" in (old, new) else "int"
    return new


class Func:
    def __init__(self, node, off, cls):
        self.node, self.off, self.cls = node, off, cls
        self.name = txt(node.child_by_field_name("name"))
        self.line = node.start_point[0] + 1 + off
        self.params = []
        for p in node.child_by_field_name("parameters").named_children:
            if p.type == "identifier":
                self.params.append((txt(p), None))
            elif p.type == "typed_parameter":
                self.params.append((txt(p.named_children[0]), txt(p.child_by_field_name("type"))))
        r = node.child_by_field_name("return_type")
        self.ret = txt(r) if r else None
        self.inferred = []
        self.locals = {}

    @property
    def label(self):
        return f"{self.cls}.{self.name}" if self.cls else self.name

    def ret_type(self):
        if self.ret:
            return self.ret
        if self.inferred or self.locals:
            ts = sorted(set(self.inferred) or {"None"}, key=lambda x: x == "None")
            return " | ".join(ts)
        return UNK

    def sig(self):
        ps = ", ".join(f"{n}: {t}" if t else n for n, t in self.params)
        return f"({ps}) -> {self.ret_type()}"


class Ctx:
    def __init__(self, f, off):
        self.f, self.off = f, off
        self.cls = f.cls if f else None
        self.label = f.label if f else "Global"
        self.locals = f.locals if f else {}


class Analyzer:
    def __init__(self):
        self.units, self.classes, self.funcs = [], {}, {}
        self.elem = {}                       # (kelas, atribut) -> tipe elemen list
        self.log, self.errors = [], []

    # ------------------------------------------------------------ util
    def out(self, s=""):
        self.log.append(s)

    def err(self, ctx, node, tag, instr, kind, reason):
        line = node.start_point[0] + 1 + ctx.off
        chain, p = [node.type], node.parent
        while p is not None and len(chain) < 4 and p.type not in ("block", "module"):
            chain.append(p.type)
            p = p.parent
        self.errors.append(dict(line=line, scope=ctx.label, node=" < ".join(chain),
                                code=txt(node), instr=instr, kind=kind, reason=reason,
                                no=NOMOR_ERROR.get((line, tag))))
        self.out(f"      => SEMANTIC ERROR: {kind}")

    # ------------------------------------------------------------ pass 1
    def collect(self):
        for fn, off in FILES:
            tree = PARSER.parse((Path("src") / fn).read_bytes())
            self.units.append((fn, off, tree))
            for node in tree.root_node.named_children:
                if node.type == "class_definition":
                    name = txt(node.child_by_field_name("name"))
                    info = dict(line=node.start_point[0] + 1 + off, attrs={}, methods={})
                    self.classes[name] = info
                    for m in node.child_by_field_name("body").named_children:
                        if m.type == "function_definition":
                            f = Func(m, off, name)
                            info["methods"][f.name] = f
                            if f.name == "__init__":
                                self.collect_attrs(f, info)
                elif node.type == "function_definition":
                    f = Func(node, off, None)
                    self.funcs[f.name] = f

    def collect_attrs(self, f, info):
        ptypes = dict(f.params)

        def walk(n):
            if n.type == "assignment":
                l, r = n.child_by_field_name("left"), n.child_by_field_name("right")
                if l.type == "attribute" and txt(l.child_by_field_name("object")) == "self":
                    t = ptypes.get(txt(r)) if r.type == "identifier" else lit_type(r)
                    info["attrs"][txt(l.child_by_field_name("attribute"))] = (
                        t or UNK, n.start_point[0] + 1 + f.off)
            for c in n.children:
                walk(c)
        walk(f.node.child_by_field_name("body"))

    # ------------------------------------------------------------ pass 2
    def run(self):
        self.collect()
        for fn, off, tree in self.units:
            self.out(f"\n##### FILE {fn} #####")
            for node in tree.root_node.named_children:
                if node.type == "class_definition":
                    cname = txt(node.child_by_field_name("name"))
                    for f in self.classes[cname]["methods"].values():
                        self.analyze(f)
                elif node.type == "function_definition":
                    self.analyze(self.funcs[txt(node.child_by_field_name("name"))])
                elif node.type in ("import_from_statement", "import_statement"):
                    self.out(f"[L{node.start_point[0] + 1 + off}] D import '{txt(node)}' "
                             f"(nama terikat ke scope Global file ini)")
                else:
                    ctx = Ctx(None, off)
                    self.out(f"\n--- Scope: Global (statement di L{node.start_point[0] + 1 + off}) ---")
                    self.visit(node, ctx)

    def analyze(self, f):
        ctx = Ctx(f, f.off)
        self.out(f"\n--- Scope: {f.label} (L{f.line}) ---")
        for n, t in f.params:
            ty = f.cls if n == "self" else (t or UNK)
            f.locals[n] = dict(type=ty, line=f.line, declared=True,
                               kind="Parameter")
            note = " (implisit)" if n == "self" else ""
            self.out(f"[L{f.line}] D parameter '{n}' : {ty}{note}")

        def prep(n):                         # semua nama yang diberi nilai = scope fungsi
            if n.type == "assignment" and n.child_by_field_name("left").type == "identifier":
                nm = txt(n.child_by_field_name("left"))
                f.locals.setdefault(nm, dict(type=UNK, line=n.start_point[0] + 1 + f.off,
                                             declared=False, kind="Variable"))
            if n.type == "for_statement":
                nm = txt(n.child_by_field_name("left"))
                f.locals.setdefault(nm, dict(type=UNK, line=n.start_point[0] + 1 + f.off,
                                             declared=False, kind="Variable"))
            for c in n.children:
                prep(c)
        body = f.node.child_by_field_name("body")
        prep(body)
        self.visit(body, ctx)
        self.out(f"[L{f.line}] R tipe kembalian {f.label}: {f.ret_type()}"
                 + ("" if f.ret else " (disimpulkan dari return, tidak ada type hint)"))

    # ------------------------------------------------------------ statements
    def visit(self, n, ctx):
        t = n.type
        if t == "assignment":
            self.assign(n, ctx)
        elif t == "augmented_assignment":
            self.aug(n, ctx)
        elif t == "for_statement":
            self.for_(n, ctx)
        elif t == "return_statement":
            self.ret(n, ctx)
        elif t in ("if_statement", "elif_clause"):
            cond = n.child_by_field_name("condition")
            self.expr(cond, ctx)
            for c in n.named_children:
                if c.id != cond.id:
                    self.visit(c, ctx)
        elif t in ("module", "block", "else_clause", "expression_statement", "raise_statement"):
            for c in n.named_children:
                self.visit(c, ctx)
        else:
            self.expr(n, ctx)

    def declare(self, ctx, node, nm, ty, extra=""):
        loc = ctx.locals[nm]
        line = node.start_point[0] + 1 + ctx.off
        if not loc["declared"]:
            loc.update(declared=True, type=ty, line=line)
            self.out(f"[L{line}] D variabel '{nm}' : {ty}  (scope fungsi {ctx.label}){extra}")
        else:
            loc["type"] = widen(loc["type"], ty)
            self.out(f"[L{line}] D assign ulang '{nm}' : {ty}  (sudah dideklarasikan di L{loc['line']}; "
                     f"scope Python = fungsi, bukan blok){extra}")

    def assign(self, n, ctx):
        l, r = n.child_by_field_name("left"), n.child_by_field_name("right")
        rt = self.expr(r, ctx)
        if l.type == "identifier":
            self.declare(ctx, n, txt(l), rt)
        elif l.type == "attribute":
            kind, info = self.member(self.expr(l.child_by_field_name("object"), ctx),
                                     txt(l.child_by_field_name("attribute")), l, ctx)
            if kind == "Attribute":
                ok = compat(info, rt)
                self.out(f"[L{n.start_point[0] + 1 + ctx.off}] T assignment '{txt(n)}' : "
                         f"kiri {info}, kanan {rt} => {'OK' if ok else 'ERROR'}")
                if not ok:
                    self.err(ctx, n, "assign", "4 (Type Checking)", "Type mismatch pada assignment",
                             f"Atribut bertipe {info} diberi nilai bertipe {rt}.")

    def aug(self, n, ctx):
        l, r = n.child_by_field_name("left"), n.child_by_field_name("right")
        op = txt(n.child_by_field_name("operator"))[:-1]
        rt, lt = self.expr(r, ctx), self.expr(l, ctx)
        res = self.binop(op, lt, rt, n, ctx)
        if l.type == "identifier":
            loc = ctx.locals[txt(l)]
            loc["type"] = widen(loc["type"], res)

    def for_(self, n, ctx):
        l, r = n.child_by_field_name("left"), n.child_by_field_name("right")
        self.expr(r, ctx)
        elem, ket = UNK, ""
        if r.type == "attribute" and txt(r.child_by_field_name("object")) == "self":
            key = (ctx.cls, txt(r.child_by_field_name("attribute")))
            elem = self.elem.get(key, UNK)
            ket = f" (elemen {txt(r)}, diisi {elem} lewat append)"
        elif r.type == "identifier" and (ctx.f.name, txt(r)) in ASUMSI:
            elem = ASUMSI[(ctx.f.name, txt(r))]
            ket = (f"\n      ASUMSI: tipe elemen '{txt(r)}' tidak tertulis (hanya list), "
                   f"diasumsikan {elem}")
        self.declare(ctx, n, txt(l), elem, ket)
        self.visit(n.child_by_field_name("body"), ctx)

    def ret(self, n, ctx):
        v = n.named_children[0] if n.named_children else None
        vt = self.expr(v, ctx) if v else "None"
        f, line = ctx.f, n.start_point[0] + 1 + ctx.off
        if f.ret:
            ok = compat(f.ret, vt)
            self.out(f"[L{line}] T return '{txt(n)}' : deklarasi {f.ret}, nilai {vt} => "
                     f"{'OK' if ok else 'ERROR'}")
            if not ok:
                self.err(ctx, n, "return", "4 (Type Checking)", "Return type mismatch",
                         f"Fungsi dideklarasikan -> {f.ret} tetapi mengembalikan nilai bertipe {vt}.")
        else:
            f.inferred.append(vt)
            self.out(f"[L{line}] T return '{txt(n)}' : nilai {vt} (tanpa type hint)")

    # ------------------------------------------------------------ expressions
    def expr(self, n, ctx):
        t = n.type
        if t == "identifier":
            s = self.resolve(n, ctx)
            return s["type"] if s else UNK
        if t == "attribute":
            kind, info = self.member(self.expr(n.child_by_field_name("object"), ctx),
                                     txt(n.child_by_field_name("attribute")), n, ctx)
            return info if kind == "Attribute" else UNK
        if t == "call":
            return self.call(n, ctx)
        if t == "binary_operator":
            lt = self.expr(n.child_by_field_name("left"), ctx)
            rt = self.expr(n.child_by_field_name("right"), ctx)
            return self.binop(txt(n.child_by_field_name("operator")), lt, rt, n, ctx)
        if t == "comparison_operator":
            return self.compare(n, ctx)
        if t == "boolean_operator":
            types = [self.expr(c, ctx) for c in n.named_children]
            ok = all(x in ("bool", UNK) for x in types)
            self.out(f"[L{n.start_point[0] + 1 + ctx.off}] T logika '{txt(n)}' : operand {types} "
                     f"=> {'OK' if ok else 'ERROR'}")
            return "bool"
        if t == "parenthesized_expression":
            return self.expr(n.named_children[0], ctx)
        if t == "dictionary":
            for p in n.named_children:
                if p.type == "pair":
                    self.expr(p.child_by_field_name("value"), ctx)
            return "dict"
        if t == "list":
            for c in n.named_children:
                self.expr(c, ctx)
            return "list"
        return lit_type(n)

    def resolve(self, n, ctx):
        nm, line = txt(n), n.start_point[0] + 1 + ctx.off
        if nm == "self" and ctx.cls:
            return dict(type=ctx.cls)
        self.out(f"[L{line}] U '{nm}'  (dipakai di scope {ctx.label})")
        steps, sym = [], None
        if ctx.f is not None:
            loc = ctx.locals.get(nm)
            steps.append((f"scope method {ctx.label}", loc))
            if loc:
                sym = dict(type=loc["type"], where=f"{loc['kind'].lower()} lokal, L{loc['line']}")
            if not sym and ctx.cls:
                info = self.classes[ctx.cls]
                found = nm in info["attrs"] or nm in info["methods"]
                steps.append((f"scope class  {ctx.cls}", found))
                if found:
                    sym = dict(type=UNK, where="anggota class")
        if not sym:
            if nm in self.classes:
                steps.append(("scope Global", True))
                sym = dict(type="class", ref=nm, kind="Class",
                           where=f"Class, L{self.classes[nm]['line']}")
            elif nm in self.funcs:
                steps.append(("scope Global", True))
                sym = dict(type="function", ref=nm, kind="Function",
                           where=f"Function, L{self.funcs[nm].line}")
            else:
                steps.append(("scope Global", False))
        if not sym:
            b = {"print": ("builtin_func", "Builtin function"), "ValueError": ("builtin_class", "Builtin class"),
                 "__name__": ("str", "Builtin variable")}.get(nm)
            steps.append(("scope Builtin", bool(b)))
            if b:
                sym = dict(type=b[0], kind="Builtin", where=b[1])
        for label, hit in steps:
            self.out(f"      - {label:<38}: {'ADA' if hit else 'tidak ada'}")
        if sym:
            self.out(f"      => BINDING: use '{nm}' -> {sym['where']} (tipe {sym['type']})")
            return sym
        self.err(ctx, n, "undeclared", "2 (Identifier Resolution) + 6 (Scope Analysis)",
                 "Undeclared identifier (binding gagal)",
                 f"'{nm}' tidak ditemukan di scope method, class, Global, maupun Builtin.")
        return None

    def member(self, ot, name, node, ctx):
        line, text = node.start_point[0] + 1 + ctx.off, txt(node)
        if ot in self.classes:
            info = self.classes[ot]
            self.out(f"[L{line}] A '{text}' : objek bertipe {ot}; '{name}' dicari di class {ot}")
            if name in info["attrs"]:
                t, dl = info["attrs"][name]
                self.out(f"      => ADA: atribut {name} : {t} (L{dl})")
                return "Attribute", t
            if name in info["methods"]:
                m = info["methods"][name]
                self.out(f"      => ADA: method {name} (L{m.line})")
                return "Method", m
            self.out(f"      - isi class {ot}: atribut {sorted(info['attrs'])}, method {sorted(info['methods'])}")
            self.err(ctx, node, "attr", "3 (Attribute Resolution)",
                     "Undefined attribute (atribut tidak ada di class)",
                     f"Class {ot} tidak punya atribut atau method '{name}'.")
            return None, UNK
        if ot == "list":
            ok = name in LIST_METHODS
            self.out(f"[L{line}] A '{text}' : objek bertipe list; '{name}' => "
                     f"{'ADA (method bawaan list)' if ok else 'TIDAK ADA'}")
            return ("ListMethod", None) if ok else (None, UNK)
        self.out(f"[L{line}] A '{text}' : tipe objek {ot}, tidak dicek (tipe belum diketahui/bawaan)")
        return None, UNK

    def binop(self, op, lt, rt, node, ctx):
        line, text = node.start_point[0] + 1 + ctx.off, txt(node)
        if UNK in (lt, rt):
            self.out(f"[L{line}] T '{text}' : dilewati (ada operand tanpa tipe, akibat error sebelumnya)")
            return UNK
        if lt in NUM and rt in NUM:
            res = "float" if "float" in (lt, rt) or op == "/" else "int"
            self.out(f"[L{line}] T '{text}' : kiri {lt}, kanan {rt} -> operator {op} valid (Number, Number) -> {res}")
            return res
        if op == "+" and lt == rt == "str":
            self.out(f"[L{line}] T '{text}' : (str, str) -> str")
            return "str"
        self.out(f"[L{line}] T '{text}' : kiri {lt}, kanan {rt} -> operator {op} TIDAK valid untuk ({lt}, {rt})")
        self.err(ctx, node, "binop", "4 (Type Checking)", "Type mismatch pada operator",
                 f"Operator {op} tidak valid untuk ({lt}, {rt}).")
        return lt if lt == "str" else UNK

    def compare(self, n, ctx):
        ops = [txt(c) for c in n.children if not c.is_named]
        types = [self.expr(c, ctx) for c in n.named_children]
        line = n.start_point[0] + 1 + ctx.off
        if UNK in types:
            self.out(f"[L{line}] T '{txt(n)}' : dilewati (ada operand tanpa tipe, akibat error sebelumnya)")
            return "bool"
        a, b = types[0], types[1]
        ok = (a in NUM and b in NUM) or a == b or ops[0] in ("==", "!=")
        self.out(f"[L{line}] T '{txt(n)}' : kiri {a}, kanan {b} -> perbandingan "
                 f"{'valid -> bool' if ok else 'TIDAK valid'}")
        if not ok:
            self.err(ctx, n, "cmp", "4 (Type Checking)", "Type mismatch pada perbandingan",
                     f"Perbandingan {ops[0]} tidak valid untuk ({a}, {b}).")
        return "bool"

    def call(self, n, ctx):
        fn, args = n.child_by_field_name("function"), n.child_by_field_name("arguments")
        line, text = n.start_point[0] + 1 + ctx.off, txt(n)
        params, ret, label = None, UNK, ""
        if fn.type == "identifier":
            s = self.resolve(fn, ctx)
            if s and s.get("kind") == "Class":
                init = self.classes[s["ref"]]["methods"].get("__init__")
                params = init.params[1:] if init else []
                ret, label = s["ref"], f"{s['ref']}.__init__ (L{init.line if init else '-'})"
            elif s and s.get("kind") == "Function":
                f = self.funcs[s["ref"]]
                params, ret, label = f.params, f.ret_type(), f"{f.name} (L{f.line})"
            elif s and s.get("kind") == "Builtin":
                ret, label = ("None" if s["type"] == "builtin_func" else "ValueError"), f"{txt(fn)} (bawaan)"
        elif fn.type == "attribute":
            ot = self.expr(fn.child_by_field_name("object"), ctx)
            kind, m = self.member(ot, txt(fn.child_by_field_name("attribute")), fn, ctx)
            if kind == "Method":
                params, ret, label = m.params[1:], m.ret_type(), f"{m.label} (L{m.line})"
            elif kind == "ListMethod":
                ret, label = "None", "list.append (bawaan)"
        arg_nodes = args.named_children
        ats = [self.expr(a, ctx) for a in arg_nodes]
        if not label:
            self.out(f"[L{line}] C '{text}' : definisi tujuan tidak ditemukan, validasi dilewati")
            return ret
        if params is None:
            self.out(f"[L{line}] C '{text}' -> {label}: jumlah dan tipe argumen bebas => OK")
        else:
            self.out(f"[L{line}] C '{text}' -> {label}")
            ps = ", ".join(f"{a}: {b}" for a, b in params) or "(tanpa parameter)"
            same = len(ats) == len(params)
            self.out(f"      parameter: {ps}; jumlah argumen {len(ats)} vs parameter {len(params)} -> "
                     f"{'COCOK' if same else 'TIDAK COCOK'}")
            if not same:
                self.err(ctx, n, "argcount", "5 (Function Call Validation)", "Jumlah argumen tidak cocok",
                         f"Diberikan {len(ats)} argumen, parameter ada {len(params)}.")
            for i, (a, at) in enumerate(zip(arg_nodes, ats)):
                if i >= len(params):
                    break
                pn, pt = params[i]
                ok = compat(pt, at)
                self.out(f"      argumen {i + 1}: {txt(a)} ({at}) vs {pn}: {pt} -> "
                         f"{'COCOK' if ok else 'TIDAK COCOK'}")
                if not ok:
                    self.err(ctx, a, "argtype", "4 (Type Checking) + 5 (Function Call Validation)",
                             "Type mismatch pada argumen",
                             f"Argumen {txt(a)} bertipe {at}, tetapi parameter {pn} bertipe {pt} ({label}).")
        if (fn.type == "attribute" and txt(fn.child_by_field_name("attribute")) == "append"
                and fn.child_by_field_name("object").type == "attribute"
                and txt(fn.child_by_field_name("object").child_by_field_name("object")) == "self"
                and ats and ats[0] in self.classes):
            key = (ctx.cls, txt(fn.child_by_field_name("object").child_by_field_name("attribute")))
            self.elem[key] = ats[0]
        return ret

    # ------------------------------------------------------------ laporan
    def symbol_table_awal(self):
        L = ["Global:"]
        for c, i in self.classes.items():
            L.append(f"  {c:<22} Class      L{i['line']}")
        for f in self.funcs.values():
            L.append(f"  {f.name:<22} Function   L{f.line}  params ({', '.join(f'{n}: {t}' for n, t in f.params)})")
        L.append("  print, ValueError, __name__   Builtin")
        for c, i in self.classes.items():
            L.append(f"\nClass {c}:")
            for a, (t, dl) in i["attrs"].items():
                L.append(f"  atribut {a:<14}: {t:<8} L{dl}")
            for m in i["methods"].values():
                ps = ", ".join(f"{n}: {t}" if t else n for n, t in m.params)
                L.append(f"  method  {m.name:<14}: ({ps}) -> {m.ret or '(tanpa type hint, disimpulkan saat analisis)'}  L{m.line}")
        return "\n".join(L)

    def symbol_table_lokal(self):
        L = [f"{'Scope':<30}{'Nama':<16}{'Kind':<11}{'Tipe':<14}Baris"]
        allf = [m for i in self.classes.values() for m in i["methods"].values()] + list(self.funcs.values())
        for f in allf:
            for nm, v in f.locals.items():
                L.append(f"{f.label:<30}{nm:<16}{v['kind']:<11}{v['type']:<14}L{v['line']}")
        return "\n".join(L)

    def ringkasan(self):
        L = []
        for e in sorted(self.errors, key=lambda e: (e["line"], e["no"] or 99)):
            no = f"Error {e['no']}" if e["no"] else "Error (tambahan)"
            L.append(f"[{no}] L{e['line']} | scope {e['scope']}\n"
                     f"   node parse tree : {e['node']}\n"
                     f"   kode            : {e['code']}\n"
                     f"   instruksi       : {e['instr']}\n"
                     f"   jenis           : {e['kind']}\n"
                     f"   alasan          : {e['reason']}")
        L.append(f"\nTotal error semantik: {len(self.errors)}")
        return "\n".join(L)


if __name__ == "__main__":
    a = Analyzer()
    a.run()
    bagian = [
        "ASUMSI: tipe elemen 'products' di calculate_bulk_price tidak tertulis -> diasumsikan Product",
        "Kode: U = penggunaan identifier, D = deklarasi, A = atribut, T = type check, "
        "C = pemanggilan fungsi, R = tipe kembalian",
        "\n=== TAHAP 1: SYMBOL TABLE (Global & Class, hasil membaca Parse Tree) ===\n" + a.symbol_table_awal(),
        "\n=== TAHAP 2: BINDING + SCOPE + TYPE CHECKING + CALL VALIDATION (per scope) ===" + "\n".join(a.log),
        "\n=== TAHAP 3: SYMBOL TABLE VARIABEL LOKAL (terisi selama analisis) ===\n" + a.symbol_table_lokal(),
        "\n=== TAHAP 4: SEMANTIC ERROR DETECTION ===\n" + a.ringkasan(),
    ]
    hasil = "\n".join(bagian)
    print(hasil)
    Path("hasil").mkdir(exist_ok=True)
    Path("hasil/analisis.txt").write_text(hasil, encoding="utf-8")