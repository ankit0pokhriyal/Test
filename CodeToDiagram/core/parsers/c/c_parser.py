import tree_sitter_c
from tree_sitter import Language, Parser

from core.parsers.base_parser import BaseParser


class CParser(BaseParser):

    def __init__(self):
        language = Language(tree_sitter_c.language())
        self.parser = Parser(language)

    def parse(self, source_code):
        return self.parser.parse(bytes(source_code, "utf8"))