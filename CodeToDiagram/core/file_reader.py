from pathlib import Path


class FileReader:

    SUPPORTED_EXTENSIONS = {
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".c": "c",
        ".h": "c",
        ".hpp": "cpp",
        ".py": "python",
        ".java": "java"
    }

    def read(self, file_path):
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        language = self.SUPPORTED_EXTENSIONS.get(path.suffix.lower())

        if language is None:
            raise ValueError(f"Unsupported file extension: {path.suffix}")

        source_code = path.read_text(encoding="utf-8")

        return language, source_code