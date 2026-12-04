from lark import Transformer

NUM = {"int", "float"}


# ---------- interpreter: parse tree DSL -> objek aturan
class RuleBuilder(Transformer):
    def param_rule(self, items):
        return {"type": "param", "name": str(items[0]), "expect": str(items[1])}

    def return_rule(self, items):
        return {"type": "return", "expect": str(items[0])}

    def argument_rule(self, items):
        return {"type": "argument", "position": int(items[0]), "expect": str(items[1])}

    def operands_rule(self, items):
        return {"type": "operands"}

    def requirement(self, items):
        return items[0]

    def check_block(self, items):
        return {"function": str(items[0]), "requirements": list(items[1:])}

    def start(self, items):
        return list(items)


def execute_rules(dsl_tree):
    return RuleBuilder().transform(dsl_tree)


def describe(rule):
    t = rule["type"]
    if t == "param":
        return f"PARAM {rule['name']} TYPE {rule['expect']}"
    if t == "return":
        return f"RETURN TYPE {rule['expect']}"
    if t == "argument":
        return f"ARGUMENT {rule['position']} TYPE {rule['expect']}"
    return "OPERANDS NUMERIC"


# ---------- evaluator
def accepts(expected, actual):
    """int boleh dipakai di tempat float."""
    if expected in ("numeric", "float"):
        return actual in NUM
    return actual == expected


def func_key(func):
    return f"{func['class']}.{func['name']}" if func["class"] else func["name"]


def evaluate(rule, func, info):
    t = rule["type"]

    if t == "param":
        p = next((p for p in func["params"] if p["name"] == rule["name"]), None)
        if p is None:
            return "FAIL", f"parameter '{rule['name']}' tidak ada", []
        if p["type"] is None:
            return "FAIL", f"parameter '{rule['name']}' tidak punya type hint", []
        ok = p["type"] == rule["expect"] or (rule["expect"] == "numeric" and p["type"] in NUM)
        return ("PASS" if ok else "FAIL"), f"tipe parameter '{rule['name']}' = {p['type']}", []

    if t == "return":
        bad, unknown, where = [], [], []
        decl = func["return_type"]
        if decl and not (decl == rule["expect"] or (rule["expect"] == "numeric" and decl in NUM)):
            bad.append(f"tipe return yang dideklarasikan {decl}")
        if not func["returns"]:
            return "FAIL", "tidak ada return statement", []
        for r in func["returns"]:
            loc = f"{func['file']}:{r['line']}"
            if r["type"] == "?":
                unknown.append(loc)
            elif not accepts(rule["expect"], r["type"]):
                bad.append(f"{loc} mengembalikan {r['type']} ({r['text']})")
                where.append(loc)
        if bad:
            return "FAIL", "; ".join(bad), where
        if unknown:
            return "ERROR", "tipe nilai return tidak diketahui di " + ", ".join(unknown), unknown
        return "PASS", f"semua return sesuai ({decl or 'tanpa type hint'})", []

    if t == "argument":
        calls = [c for c in info["calls"] if c["callee"] == func_key(func)]
        if not calls:
            return "ERROR", "tidak ada pemanggilan yang bisa diperiksa", []
        bad, unknown, where = [], [], []
        for c in calls:
            a = next((a for a in c["args"] if a["pos"] == rule["position"]), None)
            loc = f"{c['file']}:{c['line']}"
            if a is None:
                bad.append(f"{loc} tidak punya argumen ke-{rule['position']}")
            elif a["type"] == "?":
                unknown.append(loc)
            elif not accepts(rule["expect"], a["type"]):
                bad.append(f"{loc} argumen {a['text']} bertipe {a['type']}")
                where.append(loc)
        if bad:
            return "FAIL", "; ".join(bad), where
        if unknown:
            return "ERROR", "tipe argumen tidak diketahui di " + ", ".join(unknown), unknown
        return "PASS", f"{len(calls)} pemanggilan dicek, argumen ke-{rule['position']} sesuai", []

    if t == "operands":
        ops = [a for a in info["arith"] if a["function"] == func_key(func)]
        bad, unknown, where = [], [], []
        for a in ops:
            loc = f"{a['file']}:{a['line']}"
            if "?" in (a["left"], a["right"]):
                unknown.append(loc)
            elif a["left"] not in NUM or a["right"] not in NUM:
                bad.append(f"{loc} operator {a['op']} pada ({a['left']}, {a['right']}): {a['text']}")
                where.append(loc)
        if bad:
            extra = f" (+ {len(unknown)} operasi dengan operand tanpa tipe)" if unknown else ""
            return "FAIL", "; ".join(bad) + extra, where
        if unknown:
            return "ERROR", "operand tanpa tipe di " + ", ".join(unknown), unknown
        return "PASS", f"{len(ops)} operasi aritmatika, semua operand numerik", []

    raise ValueError(f"Unknown rule: {t}")


def evaluate_all(rules, program_info):
    results = []
    for block in rules:
        name = block["function"]
        func = program_info["functions"].get(name)
        for rule in block["requirements"]:
            if func is None:
                status, detail, where = "ERROR", f"fungsi '{name}' tidak ditemukan di source code", []
            else:
                status, detail, where = evaluate(rule, func, program_info)
            results.append({"function": name, "rule": describe(rule), "status": status,
                            "detail": detail, "where": where})
    return results