"""GFG-style educational execution slides for a deliberately supported C++ subset.

This is a source-level teaching tracer, not a native debugger. It currently handles
scalar and fixed-size array declarations, array element updates, if/else, for loops, break, cout and return statements.
Unsupported statements are reported instead of being silently simulated.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from datetime import datetime, timezone
import json
import re
import time

from PIL import Image, ImageDraw, ImageFont


@dataclass
class TraceStep:
    number: int
    line: int
    kind: str
    code: str
    explanation: str
    variables: dict
    output: str
    decision: str = ""
    elapsed_seconds: float = 0.0
    arrays: dict = None
    array_focus: dict = None


class CppSubsetTracer:
    def __init__(self, source: str):
        self.source = source
        self.lines = source.splitlines()
        self.variables = {}
        self.arrays = {}
        self.output = ""
        self.steps = []
        self.clock = 0.0
        self.returned = False
        self.broken = False

    def _record(self, line, kind, explanation, decision=""):
        self.clock += 0.35
        code = self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""
        focus = {}
        for array_name, index_expr in re.findall(r"\b(\w+)\s*\[([^\]]+)\]", code):
            if array_name in self.arrays:
                try:
                    focus[array_name] = int(self._eval_value(index_expr))
                except Exception:
                    pass
        self.steps.append(TraceStep(len(self.steps) + 1, line, kind, code,
            explanation, dict(self.variables), self.output, decision, self.clock,
            {k: list(v) for k, v in self.arrays.items()}, focus))

    def _safe_eval(self, expr, variables):
        expr = expr.strip()
        expr = re.sub(r"(\w+)\s*\[([^\]]+)\]", lambda m: repr(self.arrays[m.group(1)][int(self._eval_value(m.group(2)))]) if m.group(1) in self.arrays else m.group(0), expr)
        expr = expr.replace("&&", " and ").replace("||", " or ")
        expr = re.sub(r"(?<![=!<>])!(?!=)", " not ", expr)
        if not re.fullmatch(r"[\w\s.+*/%()<>=!'\"-]+", expr):
            raise ValueError(f"Unsupported condition: {expr}")
        return bool(eval(expr, {"__builtins__": {}}, dict(variables)))

    def _matching_brace(self, start):
        depth = 0
        for i in range(start, len(self.lines)):
            depth += self.lines[i].count("{")
            depth -= self.lines[i].count("}")
            if depth == 0 and i >= start:
                return i
        raise ValueError(f"Unmatched block starting at line {start + 1}")

    def _block_end(self, open_line):
        return self._matching_brace(open_line)

    def _process_range(self, start, end):
        i = start
        while i < end and not self.returned and not self.broken:
            raw = self.lines[i]
            s = raw.strip()
            line_no = i + 1
            if not s or s.startswith("//") or s in {"{", "}"}:
                i += 1
                continue
            if s.startswith("#") or s.startswith("using ") or s.startswith("int main") or s.startswith("void main"):
                i += 1
                continue

            if re.match(r"^(if|else\s+if)\s*\(.*\)\s*\{?\s*$", s):
                m = re.match(r"^(?:if|else\s+if)\s*\((.*)\)", s)
                cond = m.group(1)
                open_i = i if "{" in s else i + 1
                close_i = self._block_end(open_i)
                result = self._safe_eval(cond, self.variables)
                self._record(line_no, "condition", f"Evaluate {cond}. Result: {'TRUE' if result else 'FALSE'}.", "TRUE" if result else "FALSE")
                if result:
                    self._process_range(open_i + 1, close_i)
                    i = close_i + 1
                    # skip a following else block
                    if i < end and self.lines[i].strip().startswith("else"):
                        else_open = i if "{" in self.lines[i] else i + 1
                        i = self._block_end(else_open) + 1
                else:
                    i = close_i + 1
                    if i < end and self.lines[i].strip().startswith("else"):
                        else_line = i
                        else_open = i if "{" in self.lines[i] else i + 1
                        else_close = self._block_end(else_open)
                        self._record(else_line + 1, "branch", "The if condition is false; enter the else branch.", "ELSE")
                        self._process_range(else_open + 1, else_close)
                        i = else_close + 1
                continue

            if re.match(r"^for\s*\(.*\)\s*\{?\s*$", s):
                m = re.match(r"^for\s*\((.*);(.*);(.*)\)", s)
                if not m:
                    raise ValueError(f"Unsupported for-loop header at line {line_no}")
                init, cond, update = [x.strip() for x in m.groups()]
                open_i = i if "{" in s else i + 1
                close_i = self._block_end(open_i)
                dm = re.match(r"(?:int|long|short|unsigned|size_t)\s+(\w+)\s*=\s*(.+)", init)
                if dm:
                    self.variables[dm.group(1)] = int(eval(dm.group(2), {"__builtins__": {}}, self.variables))
                else:
                    self._execute_assignment(init)
                self._record(line_no, "initialization", f"Initialize loop: {init}.")
                iterations = 0
                while self._safe_eval(cond, self.variables):
                    self._record(line_no, "loop_condition", f"Check {cond}: TRUE. Start iteration {iterations + 1}.", "TRUE")
                    self._process_range(open_i + 1, close_i)
                    if self.returned or self.broken:
                        self.broken = False
                        break
                    self._execute_assignment(update)
                    self._record(line_no, "loop_update", f"Apply loop update: {update}.")
                    iterations += 1
                    if iterations > 1000:
                        raise RuntimeError("Safety stop: more than 1000 loop iterations")
                else:
                    self._record(line_no, "loop_condition", f"Check {cond}: FALSE. Exit loop.", "FALSE")
                i = close_i + 1
                continue

            if s.startswith("break"):
                self._record(line_no, "break", "break terminates the nearest loop immediately.", "BREAK")
                self.broken = True
                return
            if re.match(r"^(return)\b", s):
                self._record(line_no, "return", "Return from the current function; execution ends.", "RETURN")
                self.returned = True
                return

            # Fixed-size C++ array initialization: int a[] = {1, 2, 3}; or int a[3] = {...};
            am = re.match(r"^(?:const\s+)?(?:int|long|short|float|double|bool|char)\s+(\w+)\s*\[(.*?)\]\s*=\s*\{(.*?)\}\s*;?$", s)
            if am:
                name, size_expr, values_expr = am.groups()
                values = [self._eval_value(x.strip()) for x in values_expr.split(",") if x.strip()]
                if size_expr.strip():
                    size = int(self._eval_value(size_expr.strip()))
                    if len(values) > size:
                        raise ValueError(f"Array {name} has more initializers than its declared size")
                    values += [0] * (size - len(values))
                self.arrays[name] = values
                self._record(line_no, "array_initialization", f"Initialize array {name} with {len(values)} elements.")
                i += 1
                continue

            # Array element assignment, e.g. a[i] = 9;
            ax = re.match(r"^(\w+)\s*\[(.+?)\]\s*=\s*(.+?)\s*;?$", s)
            if ax and ax.group(1) in self.arrays:
                name, index_expr, value_expr = ax.groups()
                index = int(self._eval_value(index_expr))
                value = self._eval_value(value_expr)
                if index < 0 or index >= len(self.arrays[name]):
                    raise IndexError(f"Array index {index} is out of range for {name}")
                self.arrays[name][index] = value
                self._record(line_no, "array_update", f"Update {name}[{index}] to {value}.")
                i += 1
                continue

            dm = re.match(r"^(?:const\s+)?(?:int|long|short|float|double|bool|char|auto)\s+(\w+)\s*=\s*(.+?);?$", s)
            if dm:
                name, expr = dm.groups()
                expr = expr.rstrip(";").strip()
                val = self._eval_value(expr)
                self.variables[name] = val
                self._record(line_no, "assignment", f"Create variable {name} and assign {val}.")
                i += 1
                continue

            if "cout" in s and "<<" in s:
                parts = s.rstrip(";").split("<<")[1:]
                emitted = ""
                for part in parts:
                    part = part.strip()
                    if part in {"endl", "std::endl"}:
                        emitted += "\n"
                    elif (part.startswith('"') and part.endswith('"')) or (part.startswith("'") and part.endswith("'")):
                        emitted += part[1:-1]
                    else:
                        emitted += str(self._eval_value(part))
                self.output += emitted
                self._record(line_no, "output", f"Write {emitted!r} to standard output.")
                i += 1
                continue

            # Ignore function closing braces and harmless declarations; reject unknown executable syntax.
            if s in {";", "}"}:
                i += 1
                continue
            raise ValueError(f"Unsupported C++ statement at line {line_no}: {s}")
        return

    def _eval_value(self, expr):
        expr = expr.strip().rstrip(";")
        expr = re.sub(r"(\w+)\s*\[([^\]]+)\]", lambda m: repr(self.arrays[m.group(1)][int(self._eval_value(m.group(2)))]) if m.group(1) in self.arrays else m.group(0), expr)
        if expr in self.variables:
            return self.variables[expr]
        ix = re.fullmatch(r"(\w+)\s*\[(.+)\]", expr)
        if ix and ix.group(1) in self.arrays:
            index = int(self._eval_value(ix.group(2)))
            return self.arrays[ix.group(1)][index]
        if re.fullmatch(r"-?\d+", expr):
            return int(expr)
        if expr in {"true", "false"}:
            return expr == "true"
        if re.fullmatch(r"[\w\s.+*/%()<>!=-]+", expr):
            return eval(expr, {"__builtins__": {}}, dict(self.variables))
        raise ValueError(f"Unsupported expression: {expr}")

    def _execute_assignment(self, statement):
        m = re.match(r"\s*(\w+)\s*(\+\+|--|[+\-*/]?=)\s*(.*?)\s*$", statement)
        if not m:
            raise ValueError(f"Unsupported assignment: {statement}")
        name, op, rhs = m.groups()
        if op == "++": self.variables[name] += 1
        elif op == "--": self.variables[name] -= 1
        elif op == "=": self.variables[name] = self._eval_value(rhs)
        else:
            left = self.variables[name]
            right = self._eval_value(rhs)
            self.variables[name] = {"+=": left + right, "-=": left - right, "*=": left * right, "/=": left / right}[op]

    def trace(self):
        # Locate main's outer body and execute only its statements.
        main_i = next((i for i, line in enumerate(self.lines) if re.search(r"\bmain\s*\(", line)), None)
        if main_i is None:
            raise ValueError("No main() function found. The educational tracer currently targets C++ main().")
        open_i = next((i for i in range(main_i, len(self.lines)) if "{" in self.lines[i]), None)
        if open_i is None:
            raise ValueError("Could not find main() body")
        close_i = self._block_end(open_i)
        self._process_range(open_i + 1, close_i)
        if not self.steps:
            raise ValueError("No supported executable statements found")
        return self.steps


class GFGVisualizer:
    WIDTH = 1600
    HEIGHT = 900
    BG = "#F5F7FB"
    NAVY = "#14243A"
    BLUE = "#2463EB"
    GREEN = "#15803D"
    AMBER = "#B45309"
    RED = "#B91C1C"
    MUTED = "#64748B"
    BORDER = "#D9E1EC"

    def __init__(self):
        self.font_dir = Path("/usr/share/fonts/truetype/dejavu")
        self.regular = self._font("DejaVuSans.ttf", 22)
        self.small = self._font("DejaVuSans.ttf", 17)
        self.bold = self._font("DejaVuSans-Bold.ttf", 23)
        self.heading = self._font("DejaVuSans-Bold.ttf", 31)
        self.code_font = self._font("DejaVuSansMono.ttf", 19)
        self.code_bold = self._font("DejaVuSansMono-Bold.ttf", 19)

    def _font(self, name, size):
        p = self.font_dir / name
        try: return ImageFont.truetype(str(p), size)
        except OSError: return ImageFont.load_default()

    def _rounded(self, draw, box, radius=18, fill="#FFFFFF", outline=None, width=1):
        draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

    def _wrap(self, draw, text, font, max_width):
        words, lines, current = text.split(), [], ""
        for word in words:
            candidate = word if not current else current + " " + word
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                current = candidate
            else:
                if current: lines.append(current)
                current = word
        if current: lines.append(current)
        return lines

    def render_step(self, source_lines, step, total, output_path, title="Algorithm Execution"):
        im = Image.new("RGB", (self.WIDTH, self.HEIGHT), self.BG)
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, self.WIDTH, 92), fill=self.NAVY)
        d.text((55, 25), title, font=self.heading, fill="#FFFFFF")
        d.text((1240, 31), f"STEP {step.number:02d} / {total:02d}", font=self.bold, fill="#DCE8FF")

        # Code panel
        self._rounded(d, (45, 125, 825, 735), 20, "#FFFFFF", self.BORDER, 2)
        d.text((75, 150), "SOURCE CODE", font=self.bold, fill=self.NAVY)
        d.line((75, 190, 795, 190), fill=self.BORDER, width=2)
        start = max(1, step.line - 10)
        end = min(len(source_lines), start + 21)
        y = 215
        for no in range(start, end + 1):
            if no == step.line:
                d.rounded_rectangle((65, y - 3, 805, y + 29), radius=7, fill="#E5EEFF")
                d.rectangle((65, y - 3, 71, y + 29), fill=self.BLUE)
            d.text((83, y), f"{no:>3}", font=self.code_font, fill=self.MUTED)
            code = source_lines[no - 1].expandtabs(4)
            d.text((135, y), code[:62], font=self.code_bold if no == step.line else self.code_font,
                   fill=self.BLUE if no == step.line else "#26364A")
            y += 23

        # Execution state panel
        self._rounded(d, (855, 125, 1555, 420), 20, "#FFFFFF", self.BORDER, 2)
        d.text((885, 150), "EXECUTION STATE", font=self.bold, fill=self.NAVY)
        d.line((885, 190, 1525, 190), fill=self.BORDER, width=2)
        d.text((885, 207), "VARIABLES", font=self.small, fill=self.MUTED)
        x, y = 885, 245
        if step.variables:
            for name, value in step.variables.items():
                label = f"{name} = {value}"
                tw = d.textbbox((0, 0), label, font=self.bold)[2] + 34
                if x + tw > 1515:
                    x, y = 885, y + 57
                d.rounded_rectangle((x, y, x + tw, y + 43), radius=10, fill="#EEF4FF", outline="#BBD0FF", width=1)
                d.text((x + 15, y + 8), label, font=self.bold, fill=self.BLUE)
                x += tw + 12
        else:
            d.text((885, 247), "No variables initialized", font=self.regular, fill=self.MUTED)
        d.text((885, 355), f"CONTROL: {step.kind.replace('_', ' ').upper()}", font=self.small, fill=self.AMBER)
        if step.decision:
            d.rounded_rectangle((1280, 344, 1515, 385), radius=10,
                fill="#DCFCE7" if step.decision == "TRUE" else "#FEE2E2")
            d.text((1300, 352), step.decision, font=self.bold,
                fill=self.GREEN if step.decision == "TRUE" else self.RED)

        # Output panel
        self._rounded(d, (855, 445, 1555, 735), 20, "#FFFFFF", self.BORDER, 2)
        d.text((885, 470), "PROGRAM OUTPUT", font=self.bold, fill=self.NAVY)
        d.line((885, 510, 1525, 510), fill=self.BORDER, width=2)
        d.rounded_rectangle((885, 530, 1525, 705), radius=12, fill="#101827")
        out = step.output if step.output else "(no output yet)"
        d.text((910, 555), out[-420:], font=self.code_font, fill="#B7F7C5")

        # Data-structure panel: draw current array contents as GFG-style indexed cells.
        self._rounded(d, (855, 445, 1555, 735), 20, "#FFFFFF", self.BORDER, 2)
        d.text((885, 470), "DATA STRUCTURE STATE", font=self.bold, fill=self.NAVY)
        d.line((885, 510, 1525, 510), fill=self.BORDER, width=2)
        if step.arrays:
            y_arr = 545
            for array_name, values in step.arrays.items():
                d.text((885, y_arr + 9), array_name, font=self.bold, fill=self.NAVY)
                cell_w = min(78, 560 // max(1, len(values)))
                x_arr = 1000
                for idx, value in enumerate(values[:8]):
                    active = step.array_focus and step.array_focus.get(array_name) == idx
                    d.rounded_rectangle((x_arr, y_arr, x_arr + cell_w - 5, y_arr + 48), radius=7,
                                        fill="#DCFCE7" if active else "#E8F1FF",
                                        outline="#16A34A" if active else "#8FB4F5", width=3 if active else 2)
                    d.text((x_arr + 8, y_arr + 7), str(value)[:7], font=self.bold,
                           fill="#166534" if active else self.BLUE)
                    d.text((x_arr + 15, y_arr + 52), str(idx), font=self.small, fill=self.MUTED)
                    x_arr += cell_w
                if step.array_focus and array_name in step.array_focus:
                    d.text((1000, y_arr + 76), f"ACTIVE INDEX: {step.array_focus[array_name]}", font=self.small, fill=self.GREEN)
                if len(values) > 8:
                    d.text((1000, y_arr + 76), f"... {len(values)-8} more elements", font=self.small, fill=self.MUTED)
                y_arr += 100
        else:
            d.text((885, 545), "No array currently initialized", font=self.regular, fill=self.MUTED)
            d.text((885, 595), "Program output", font=self.small, fill=self.MUTED)
            out = step.output if step.output else "(no output yet)"
            for j, line in enumerate(out[-160:].splitlines()[-3:]):
                d.text((885, 625 + j * 25), line[:65], font=self.code_font, fill="#26364A")

        # Explanation/footer
        self._rounded(d, (45, 755, 1555, 855), 17, "#FFFFFF", self.BORDER, 2)
        d.text((75, 775), "WHAT HAPPENS IN THIS STEP", font=self.small, fill=self.MUTED)
        wrapped = self._wrap(d, step.explanation, self.bold, 1360)
        for j, line in enumerate(wrapped[:2]):
            d.text((75, 803 + j * 27), line, font=self.bold, fill=self.NAVY)
        stamp = f"Elapsed: {step.elapsed_seconds:.2f}s  |  Frame: {step.number:03d}"
        d.text((1190, 865), stamp, font=self.small, fill=self.MUTED)
        im.save(output_path, quality=95)
        return im

    def export(self, source, steps, output_dir, title="Algorithm Execution", gif_duration=900):
        out = Path(output_dir)
        frames_dir = out / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)
        source_lines = source.splitlines()
        frames, manifest = [], []
        created = datetime.now().astimezone().isoformat(timespec="seconds")
        for step in steps:
            path = frames_dir / f"step_{step.number:03d}_t{step.elapsed_seconds:06.2f}s.png"
            image = self.render_step(source_lines, step, len(steps), path, title)
            frames.append(image.copy())
            record = asdict(step)
            record["image"] = str(path.as_posix())
            record["timestamp"] = created
            manifest.append(record)
        if frames:
            gif_path = out / "execution.gif"
            frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=gif_duration,
                           loop=0, optimize=True)
        else:
            gif_path = None
        log_path = out / "execution_log.json"
        log_path.write_text(json.dumps({"created_at": created, "step_count": len(manifest),
            "steps": manifest}, indent=2), encoding="utf-8")
        return {"frames": str(frames_dir), "gif": str(gif_path) if gif_path else None,
                "log": str(log_path), "count": len(frames)}
