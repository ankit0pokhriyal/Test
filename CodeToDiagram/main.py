import argparse
from pathlib import Path

from core.file_reader import FileReader
from core.visualizers.gfg_visualizer import CppSubsetTracer, GFGVisualizer


def main():
    cli = argparse.ArgumentParser(description="Static code analysis and GFG-style execution visualization")
    cli.add_argument("--source", default="input/test.cpp", help="Source file to analyze")
    cli.add_argument("--output", default="output/images", help="Output directory")
    cli.add_argument("--skip-static", action="store_true", help="Only generate educational execution frames")
    args = cli.parse_args()

    reader = FileReader()
    language, code = reader.read(args.source)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    if not args.skip_static:
        from core.parsers.parser_manager import ParserManager
        from core.analyzers.static_analyzer import StaticAnalyzer
        from core.cfg.control_flow_generator import CFGGenerator
        from core.renderers.flowchart_renderer import FlowchartRenderer

        parser = ParserManager()
        analyzer = StaticAnalyzer()
        cfg_generator = CFGGenerator()
        renderer = FlowchartRenderer()
        tree = parser.parse(language, code)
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

        cfg = cfg_generator.generate(tree)
        print("\n========== CONTROL FLOW GRAPH ==========")
        print("NODES:")
        for node in cfg.nodes:
            print(node)
        print("EDGES:")
        for edge in cfg.edges:
            print(edge)

        files = renderer.render(cfg, png_path=output / "flowchart.png", svg_path=output / "flowchart.svg")
        print("\n========== FLOWCHART EXPORT ==========")
        print("PNG:", files["png"])
        print("SVG:", files["svg"])
        print("Dimensions:", files["width"], "x", files["height"])

    if language != "cpp":
        print("\nEducational execution frames currently support C++ only.")
        print("Static analysis and flowchart generation remain available for C, C++, Java and Python.")
        return

    tracer = CppSubsetTracer(code)
    steps = tracer.trace()
    visualizer = GFGVisualizer()
    result = visualizer.export(code, steps, output / "execution", title=Path(args.source).name)

    print("\n========== GFG-STYLE EXECUTION EXPORT ==========")
    print("Frames:", result["count"])
    print("PNG directory:", result["frames"])
    print("Animated GIF:", result["gif"])
    print("Execution log:", result["log"])


if __name__ == "__main__":
    main()
