from pathlib import Path


def generate_report(results, out_path=None):
    lines = ["STATIC CODE ANALYSIS - PEMERIKSAAN TIPE NUMERIK (int / float)", ""]
    current = None
    for r in results:
        if r["function"] != current:
            current = r["function"]
            lines.append(f"[{current}]")
        lines.append(f"  {r['status']:<5} {r['rule']}")
        if r["status"] != "PASS":
            lines.append(f"        -> {r['detail']}")
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    error = sum(1 for r in results if r["status"] == "ERROR")
    lines += ["", f"Final result: {passed}/{len(results)} rules passed ({failed} FAIL, {error} ERROR)"]
    text = "\n".join(lines)
    print(text)
    if out_path:
        Path(out_path).parent.mkdir(exist_ok=True)
        Path(out_path).write_text(text, encoding="utf-8")
    return text