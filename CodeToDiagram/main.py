from core.file_reader import FileReader
from core.parsers.parser_manager import ParserManager
from core.analyzers.static_analyzer import StaticAnalyzer
from core.cfg.control_flow_generator import CFGGenerator
from core.renderers.flowchart_renderer import FlowchartRenderer


def main():

    reader = FileReader()
    parser = ParserManager()
    analyzer = StaticAnalyzer()
    cfg_generator = CFGGenerator()
    renderer = FlowchartRenderer()

    # 1. Read source code
    language, code = reader.read("input/test.cpp")

    # 2. Parse source code
    tree = parser.parse(language, code)

    # 3. Static analysis
    analysis = analyzer.analyze(tree)

    print("\n========== STATIC ANALYSIS ==========")
    print("LANGUAGE:", language)
    print("FUNCTIONS:", analysis.functions)
    print("VARIABLES:", analysis.variables)
    print("LOOPS:", analysis.loops)
    print("CONDITIONALS:", analysis.conditionals)
    print("CLASSES:", analysis.classes)
    print("FUNCTION CALLS:", analysis.function_calls)
    print("SYNTAX ERRORS:", analysis.syntax_errors)

    # 4. Generate CFG
    cfg = cfg_generator.generate(tree)

    print("\n========== CONTROL FLOW GRAPH ==========")

    print("\nNODES:")
    for node in cfg.nodes:
        print(node)

    print("\nEDGES:")
    for edge in cfg.edges:
        print(edge)

    # 5. Render flowchart
    files = renderer.render(
        cfg,
        png_path="output/images/flowchart.png",
        svg_path="output/images/flowchart.svg"
    )

    print("\n========== FLOWCHART EXPORT ==========")
    print("PNG:", files["png"])
    print("SVG:", files["svg"])
    print("Dimensions:", files["width"], "x", files["height"])


if __name__ == "__main__":
    main()