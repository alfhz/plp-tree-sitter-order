from pathlib import Path
from lark import Lark

GRAMMAR = Path(__file__).with_name("grammar.lark")
_parser = Lark.open(str(GRAMMAR), parser="lalr")


def read_rules(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_dsl(dsl_code):
    return _parser.parse(dsl_code)