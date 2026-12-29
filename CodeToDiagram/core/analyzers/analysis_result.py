from dataclasses import dataclass, field


@dataclass
class AnalysisResult:
    functions: list = field(default_factory=list)
    variables: list = field(default_factory=list)
    loops: list = field(default_factory=list)
    conditionals: list = field(default_factory=list)
    classes: list = field(default_factory=list)
    return_statements: list = field(default_factory=list)
    function_calls: list = field(default_factory=list)
    syntax_errors: list = field(default_factory=list)
    has_errors: bool = False