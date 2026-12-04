from pathlib import Path

from treesitter.parser import read_source, parse_source
from treesitter.extractor import extract_info
from dsl.parser import read_rules, parse_dsl
from dsl.interpreter import execute_rules, evaluate_all
from reports.result import generate_report

# 1. Parse semua file Python (satu class satu file)
sources = []
for path in sorted(Path("source").glob("*.py")):
    src = read_source(path)
    sources.append((path.name, src, parse_source(src)))

# 2. Ekstraksi informasi tipe dari CST
program_info = extract_info(sources)

# 3. Baca dan parse DSL
dsl_code = read_rules("rules/numeric_types.dsl")
dsl_tree = parse_dsl(dsl_code)

# 4. Interpret dan evaluasi
rules = execute_rules(dsl_tree)
results = evaluate_all(rules, program_info)

# 5. Laporan
generate_report(results, "reports/hasil_dsl.txt")