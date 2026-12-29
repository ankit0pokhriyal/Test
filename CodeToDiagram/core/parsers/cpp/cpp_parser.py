import tree_sitter_cpp
from tree_sitter import Language, Parser

from core.parsers.base_parser import BaseParser


class CppParser(BaseParser):

    def __init__(self):
        language = Language(tree_sitter_cpp.language())
        self.parser = Parser(language)

    def parse(self, source_code):
        return self.parser.parse(bytes(source_code, "utf8"))