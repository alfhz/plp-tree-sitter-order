import tree_sitter_python as tspython
from tree_sitter import Language, Parser

_parser = Parser(Language(tspython.language()))


def read_source(path):
    with open(path, "rb") as f:
        return f.read()


def parse_source(source: bytes):
    return _parser.parse(source)