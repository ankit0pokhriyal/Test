# Code-to-Diagram / Educational Execution Visualizer

This project retains the original static-analysis and control-flow flowchart pipeline and adds a first GFG-style, step-by-step execution-slide exporter.

## Run

Install the existing dependencies (Python 3.10+ recommended):

```bash
python -m pip install -r requirements.txt
python main.py
```

Choose another source file:

```bash
python main.py --source input/test.cpp
```

Generate only the educational execution frames (skip the existing Tree-sitter static analysis):

```bash
python main.py --source input/test.cpp --skip-static
```

Change the output directory:

```bash
python main.py --source input/test.cpp --output output/images
```

## New output

`output/images/execution/` contains:

- `frames/step_XXX_tX.XXs.png` — one complete instructional slide per traced step.
- `execution.gif` — all slides in sequence.
- `execution_log.json` — line number, event, explanation, variable snapshot, output, decision and elapsed trace time for every step.

Each slide contains the source code with the active line highlighted, current variables, program output, a plain-language explanation, the step number and elapsed trace time.

## Current tracing scope — important

The new educational tracer is an **interpreter for a limited C++ teaching subset**, not a native debugger and not a general C++ runtime tracer. The first supported subset is:

- scalar declarations and simple expressions;
- `if` / `else` conditions;
- `for` loops with a simple initializer, condition and update;
- `break` and `return`;
- basic `cout` output.

The supplied `input/test.cpp` is supported, including its nested condition, loop and `break`. Unsupported C++ statements raise a descriptive error rather than silently producing misleading frames. Static parsing/analysis and flowchart generation remain separate and retain their existing Tree-sitter requirements.

The elapsed value is a deterministic teaching timeline (0.35 seconds per recorded event), not measured CPU execution time. A later native-runtime tracing layer is needed for arbitrary C++ features, pointers, arrays, heap state, recursion and exact runtime timing.


## Array visualization demo

Run the included array example into a separate output folder:

```bash
python main.py --source input/test_array.cpp --skip-static --output output/array_demo
```

This creates timestamped PNG frames, an animated GIF and a JSON trace under `output/array_demo/execution/`. The current array cell is highlighted, and each frame shows the array values and indices.

`--skip-static` does not require Tree-sitter; the parser imports are loaded only when static analysis is enabled.
