UNK = "?"
NUM = {"int", "float"}
LITERAL = {"integer": "int", "float": "float", "string": "str", "true": "bool",
           "false": "bool", "none": "None", "list": "list", "dictionary": "dict"}


class Extractor:
    def __init__(self):
        self.info = {"classes": {}, "functions": {}, "calls": [], "arith": []}

    def txt(self, node):
        return self.src[node.start_byte:node.end_byte].decode()

    def line(self, node):
        return node.start_point[0] + 1

    # ---- tahap A: kumpulkan signature class dan fungsi
    def collect(self, fname, src, tree):
        self.src = src
        for node in tree.root_node.named_children:
            if node.type == "class_definition":
                cname = self.txt(node.child_by_field_name("name"))
                cls = self.info["classes"].setdefault(cname, {"attrs": {}})
                for m in node.child_by_field_name("body").named_children:
                    if m.type == "function_definition":
                        f = self.signature(m, fname, cname)
                        if f["name"] == "__init__":
                            self.collect_attrs(m, f, cls)
            elif node.type == "function_definition":
                self.signature(node, fname, None)

    def signature(self, node, fname, cname):
        name = self.txt(node.child_by_field_name("name"))
        params = []
        for p in node.child_by_field_name("parameters").named_children:
            if p.type == "identifier":
                params.append({"name": self.txt(p), "type": None})
            elif p.type == "typed_parameter":
                params.append({"name": self.txt(p.named_children[0]),
                               "type": self.txt(p.child_by_field_name("type"))})
        r = node.child_by_field_name("return_type")
        key = f"{cname}.{name}" if cname else name
        f = {"name": name, "class": cname, "file": fname, "line": self.line(node),
             "params": params, "return_type": self.txt(r) if r else None,
             "returns": [], "node": node}
        self.info["functions"][key] = f
        return f

    def collect_attrs(self, node, f, cls):
        ptypes = {p["name"]: p["type"] for p in f["params"]}

        def walk(n):
            if n.type == "assignment":
                l, r = n.child_by_field_name("left"), n.child_by_field_name("right")
                if l.type == "attribute" and self.txt(l.child_by_field_name("object")) == "self":
                    t = ptypes.get(self.txt(r)) if r.type == "identifier" else LITERAL.get(r.type)
                    cls["attrs"][self.txt(l.child_by_field_name("attribute"))] = t or UNK
            for c in n.children:
                walk(c)
        walk(node.child_by_field_name("body"))

    # ---- tahap B: telusuri isi tiap fungsi
    def analyze_all(self, sources):
        for fname, src, tree in sources:
            self.src, self.fname = src, fname
            for node in tree.root_node.named_children:
                if node.type == "class_definition":
                    cname = self.txt(node.child_by_field_name("name"))
                    for m in node.child_by_field_name("body").named_children:
                        if m.type == "function_definition":
                            mname = self.txt(m.child_by_field_name("name"))
                            self.body(self.info["functions"][f"{cname}.{mname}"])
                elif node.type == "function_definition":
                    self.body(self.info["functions"][self.txt(node.child_by_field_name("name"))])

    def body(self, f):
        self.cur = f
        self.env = {p["name"]: (f["class"] if p["name"] == "self" else (p["type"] or UNK))
                    for p in f["params"]}
        self.stmt(f["node"].child_by_field_name("body"))

    def stmt(self, n):
        t = n.type
        if t == "assignment":
            rt = self.expr(n.child_by_field_name("right"))
            l = n.child_by_field_name("left")
            if l.type == "identifier":
                self.env[self.txt(l)] = rt
        elif t == "augmented_assignment":
            rt = self.expr(n.child_by_field_name("right"))
            lt = self.expr(n.child_by_field_name("left"))
            op = self.txt(n.child_by_field_name("operator"))[:-1]
            res = self.arith(op, lt, rt, n)
            l = n.child_by_field_name("left")
            if l.type == "identifier" and res in NUM and self.env.get(self.txt(l)) in NUM:
                self.env[self.txt(l)] = res
        elif t == "return_statement":
            v = n.named_children[0] if n.named_children else None
            self.cur["returns"].append({"line": self.line(n), "type": self.expr(v) if v else "None",
                                        "text": self.txt(n)})
        elif t == "for_statement":
            self.expr(n.child_by_field_name("right"))
            self.env[self.txt(n.child_by_field_name("left"))] = UNK   # tipe elemen tidak tertulis
            self.stmt(n.child_by_field_name("body"))
        elif t in ("if_statement", "elif_clause"):
            cond = n.child_by_field_name("condition")
            self.expr(cond)
            for c in n.named_children:
                if c.id != cond.id:
                    self.stmt(c)
        elif t in ("block", "else_clause", "expression_statement", "raise_statement"):
            for c in n.named_children:
                self.stmt(c)
        else:
            self.expr(n)

    # ---- inferensi tipe ekspresi
    def expr(self, n):
        t = n.type
        if t in LITERAL:
            return LITERAL[t]
        if t == "identifier":
            return self.env.get(self.txt(n), UNK)
        if t == "attribute":
            obj = self.expr(n.child_by_field_name("object"))
            return self.attr_type(obj, self.txt(n.child_by_field_name("attribute")))
        if t == "parenthesized_expression":
            return self.expr(n.named_children[0])
        if t == "binary_operator":
            lt = self.expr(n.child_by_field_name("left"))
            rt = self.expr(n.child_by_field_name("right"))
            return self.arith(self.txt(n.child_by_field_name("operator")), lt, rt, n)
        if t in ("comparison_operator", "boolean_operator"):
            for c in n.named_children:
                self.expr(c)
            return "bool"
        if t == "call":
            return self.call(n)
        if t in ("dictionary", "list"):
            for c in n.named_children:
                for cc in (c.named_children if c.type == "pair" else [c]):
                    if cc.type != "string":
                        self.expr(cc)
            return LITERAL[t]
        return UNK

    def attr_type(self, obj, attr):
        cls = self.info["classes"].get(obj)
        return cls["attrs"].get(attr, UNK) if cls else UNK

    def arith(self, op, lt, rt, node):
        self.info["arith"].append({"function": self.key(), "file": self.fname,
                                   "line": self.line(node), "op": op,
                                   "left": lt, "right": rt, "text": self.txt(node)})
        if UNK in (lt, rt):
            return UNK
        if lt in NUM and rt in NUM:
            return "float" if "float" in (lt, rt) or op == "/" else "int"
        if op == "+" and lt == rt == "str":
            return "str"
        # operator tidak valid: tipe hasil mengikuti operand kiri bila str
        return "str" if lt == "str" else UNK

    def key(self):
        f = self.cur
        return f"{f['class']}.{f['name']}" if f["class"] else f["name"]

    def call(self, n):
        fn, args = n.child_by_field_name("function"), n.child_by_field_name("arguments")
        callee, ret = None, UNK
        if fn.type == "identifier":
            name = self.txt(fn)
            if name in self.info["classes"]:
                callee, ret = f"{name}.__init__", name
            elif name in self.info["functions"]:
                callee = name
        elif fn.type == "attribute":
            ot = self.expr(fn.child_by_field_name("object"))
            m = f"{ot}.{self.txt(fn.child_by_field_name('attribute'))}"
            if m in self.info["functions"]:
                callee = m
        arg_nodes = args.named_children
        types = [self.expr(a) for a in arg_nodes]
        if callee:
            target = self.info["functions"].get(callee)
            if target and not callee.endswith("__init__"):
                ret = target["return_type"] or UNK
            self.info["calls"].append({
                "caller": self.key(), "callee": callee, "file": self.fname,
                "line": self.line(n), "text": self.txt(n),
                "args": [{"pos": i + 1, "type": t, "text": self.txt(a)}
                         for i, (a, t) in enumerate(zip(arg_nodes, types))]})
        return ret


def extract_info(sources):
    """sources: list of (nama_file, bytes, tree). Mengembalikan program_info."""
    ex = Extractor()
    for fname, src, tree in sources:
        ex.collect(fname, src, tree)
    ex.analyze_all(sources)
    for f in ex.info["functions"].values():
        f.pop("node", None)
    return ex.info