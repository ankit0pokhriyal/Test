import tree_sitter_python
from tree_sitter import Language, Parser

from core.parsers.base_parser import BaseParser


class PythonParser(BaseParser):

    def __init__(self):
        language = Language(tree_sitter_python.language())
        self.parser = Parser(language)

    def parse(self, source_code):
        return self.parser.parse(bytes(source_code, "utf8"))