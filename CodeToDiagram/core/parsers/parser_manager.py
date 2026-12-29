from core.parsers.cpp.cpp_parser import CppParser
from core.parsers.c.c_parser import CParser
from core.parsers.python.python_parser import PythonParser
from core.parsers.java.java_parser import JavaParser


class ParserManager:

    def __init__(self):
        self.parsers = {
            "cpp": CppParser(),
            "c": CParser(),
            "python": PythonParser(),
            "java": JavaParser()
        }

    def parse(self, language, source_code):
        language = language.lower()

        if language not in self.parsers:
            raise ValueError(f"Unsupported language: {language}")

        return self.parsers[language].parse(source_code)

    def check_errors(self, language, tree):
        language = language.lower()

        if language not in self.parsers:
            raise ValueError(f"Unsupported language: {language}")

        return self.parsers[language].has_errors(tree)