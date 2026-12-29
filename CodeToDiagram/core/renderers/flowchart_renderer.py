
from pathlib import Path
from collections import defaultdict, deque
from xml.sax.saxutils import escape
import math
import textwrap

from PIL import Image, ImageDraw, ImageFont


class FlowchartRenderer:

    NODE_WIDTH = 190
    NODE_HEIGHT = 65
    H_GAP = 85
    V_GAP = 105
    MARGIN = 100

    BACKGROUND = "#FFFFFF"
    NODE_FILL = "#F4F7FB"
    NODE_OUTLINE = "#26364A"
    TEXT_COLOR = "#172334"
    EDGE_COLOR = "#536579"
    DECISION_FILL = "#FFF4D6"
    ENTRY_FILL = "#DDF5E5"
    EXIT_FILL = "#FCE2E2"

    def __init__(self):
        self.positions = {}
        self.dimensions = {}
        self.nodes = {}
        self.edges = []
        self.feedback_edges = set()
        self.canvas_width = 0
        self.canvas_height = 0

    # --------------------------------------------------
    # PUBLIC API
    # --------------------------------------------------

    def render(self, cfg, png_path=None, svg_path=None):

        self.nodes = {
            node["id"]: node
            for node in cfg.nodes
        }

        self.edges = [
            edge for edge in cfg.edges
            if edge["from"] in self.nodes
            and edge["to"] in self.nodes
        ]

        if not self.nodes:
            raise ValueError("CFG contains no nodes.")

        self.calculate_layout()

        files = {
            "png": None,
            "svg": None,
            "width": self.canvas_width,
            "height": self.canvas_height
        }

        if png_path:
            self.render_png(png_path)
            files["png"] = str(png_path)

        if svg_path:
            self.render_svg(svg_path)
            files["svg"] = str(svg_path)

        return files

    # --------------------------------------------------
    # GRAPH HELPERS
    # --------------------------------------------------

    def adjacency(self):

        graph = defaultdict(list)

        for edge in self.edges:
            graph[edge["from"]].append(edge["to"])

        return graph

    def identify_feedback_edges(self):

        graph = self.adjacency()

        visited = set()
        active = set()
        feedback = set()

        def dfs(node):

            visited.add(node)
            active.add(node)

            for target in graph[node]:

                if target in active:
                    feedback.add((node, target))

                elif target not in visited:
                    dfs(target)

            active.remove(node)

        for node in self.nodes:
            if node not in visited:
                dfs(node)

        return feedback

    # --------------------------------------------------
    # LAYERED GRAPH LAYOUT
    # --------------------------------------------------

    def calculate_layout(self):

        node_ids = list(self.nodes)

        self.feedback_edges = self.identify_feedback_edges()

        graph = defaultdict(list)
        reverse_graph = defaultdict(list)
        indegree = {node: 0 for node in node_ids}

        for edge in self.edges:

            source = edge["from"]
            target = edge["to"]

            if (source, target) in self.feedback_edges:
                continue

            graph[source].append(target)
            reverse_graph[target].append(source)
            indegree[target] += 1

        # Topological ordering
        queue = deque(
            node for node in node_ids
            if indegree[node] == 0
        )

        order = []

        while queue:

            node = queue.popleft()
            order.append(node)

            for target in graph[node]:

                indegree[target] -= 1

                if indegree[target] == 0:
                    queue.append(target)

        # Handle remaining cyclic nodes
        for node in node_ids:
            if node not in order:
                order.append(node)

        # Assign ranks
        ranks = {node: 0 for node in node_ids}

        for node in order:

            for target in graph[node]:

                ranks[target] = max(
                    ranks[target],
                    ranks[node] + 1
                )

        layers = defaultdict(list)

        for node in node_ids:
            layers[ranks[node]].append(node)

        layer_numbers = sorted(layers)

        # Initial ordering
        for rank in layer_numbers:
            layers[rank].sort(
                key=lambda node: self.nodes[node].get("line", 0)
            )

        # Barycentric ordering to reduce edge crossings
        for _ in range(4):

            for rank in layer_numbers[1:]:

                previous = layers[rank - 1]
                positions = {
                    node: i for i, node in enumerate(previous)
                }

                def barycenter(node):

                    parents = [
                        parent
                        for parent in reverse_graph[node]
                        if parent in positions
                    ]

                    if not parents:
                        return len(previous)

                    return sum(
                        positions[parent] for parent in parents
                    ) / len(parents)

                layers[rank].sort(key=barycenter)

            for rank in reversed(layer_numbers[:-1]):

                following = layers[rank + 1]
                positions = {
                    node: i for i, node in enumerate(following)
                }

                def child_barycenter(node):

                    children = [
                        child
                        for child in graph[node]
                        if child in positions
                    ]

                    if not children:
                        return len(following)

                    return sum(
                        positions[child] for child in children
                    ) / len(children)

                layers[rank].sort(key=child_barycenter)

        # Node dimensions
        for node_id, node in self.nodes.items():

            width, height = self.get_node_dimensions(node)

            self.dimensions[node_id] = (width, height)

        # Position nodes
        self.positions = {}

        max_width = 0
        max_height = 0

        for rank in layer_numbers:

            layer = layers[rank]

            layer_width = sum(
                self.dimensions[node][0] for node in layer
            )

            layer_width += max(0, len(layer) - 1) * self.H_GAP

            max_width = max(max_width, layer_width)

            current_x = self.MARGIN

            for node in layer:

                width, height = self.dimensions[node]

                self.positions[node] = (
                    current_x + width / 2,
                    self.MARGIN + rank * self.V_GAP
                    + rank * self.NODE_HEIGHT
                    + height / 2
                )

                current_x += width + self.H_GAP

                max_height = max(
                    max_height,
                    self.positions[node][1] + height / 2
                )

        # Center each layer
        for rank in layer_numbers:

            layer = layers[rank]

            if not layer:
                continue

            layer_width = sum(
                self.dimensions[node][0] for node in layer
            ) + max(0, len(layer) - 1) * self.H_GAP

            offset = (max_width - layer_width) / 2

            for node in layer:

                x, y = self.positions[node]
                self.positions[node] = (x + offset, y)

        # Feedback routing lanes
        self.feedback_lanes = {}

        for index, edge in enumerate(
            edge for edge in self.edges
            if (edge["from"], edge["to"]) in self.feedback_edges
        ):
            self.feedback_lanes[
                (edge["from"], edge["to"])
            ] = index

        max_feedback = len(self.feedback_lanes)

        self.canvas_width = int(
            max_width + 2 * self.MARGIN
            + max_feedback * 35
        )

        self.canvas_height = int(
            max_height + self.MARGIN * 2
        )

    # --------------------------------------------------
    # NODE DIMENSIONS
    # --------------------------------------------------

    def get_node_dimensions(self, node):

        label = str(node.get("label", ""))

        lines = self.wrap_label(label, 24)

        width = max(
            self.NODE_WIDTH,
            min(320, max(len(line) for line in lines) * 9 + 45)
        )

        height = max(
            self.NODE_HEIGHT,
            len(lines) * 23 + 28
        )

        if node.get("type") == "condition":
            width = max(width, 170)
            height = max(height, 100)

        return width, height

    def wrap_label(self, label, width=24):

        result = []

        for part in str(label).splitlines() or [""]:

            result.extend(
                textwrap.wrap(
                    part,
                    width=width,
                    break_long_words=True
                ) or [""]
            )

        return result

    # --------------------------------------------------
    # EDGE ROUTING
    # --------------------------------------------------

    def edge_points(self, edge):

        source = edge["from"]
        target = edge["to"]

        sx, sy = self.positions[source]
        tx, ty = self.positions[target]

        sw, sh = self.dimensions[source]
        tw, th = self.dimensions[target]

        if (source, target) in self.feedback_edges:

            lane = self.feedback_lanes[(source, target)]

            left = min(sx - sw / 2, tx - tw / 2)
            route_x = left - 35 - lane * 30

            return [
                (sx - sw / 2, sy),
                (route_x, sy),
                (route_x, ty),
                (tx - tw / 2, ty)
            ]

        # Normal downward connector
        start = (sx, sy + sh / 2)
        end = (tx, ty - th / 2)

        middle_y = (start[1] + end[1]) / 2

        return [
            start,
            (start[0], middle_y),
            (end[0], middle_y),
            end
        ]

    # --------------------------------------------------
    # PNG EXPORT
    # --------------------------------------------------

    def render_png(self, path):

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        image = Image.new(
            "RGB",
            (self.canvas_width, self.canvas_height),
            self.BACKGROUND
        )

        draw = ImageDraw.Draw(image)

        font = self.load_font(15)
        small_font = self.load_font(13)

        # Draw edges first
        for edge in self.edges:

            points = self.edge_points(edge)

            draw.line(
                points,
                fill=self.EDGE_COLOR,
                width=2,
                joint="curve"
            )

            self.draw_png_arrow(draw, points[-2], points[-1])

            label = edge.get("label", "")

            if label:

                x = sum(p[0] for p in points) / len(points)
                y = sum(p[1] for p in points) / len(points)

                bbox = draw.textbbox(
                    (0, 0),
                    label,
                    font=small_font
                )

                w = bbox[2] - bbox[0]
                h = bbox[3] - bbox[1]

                draw.rounded_rectangle(
                    (
                        x - w / 2 - 5,
                        y - h / 2 - 4,
                        x + w / 2 + 5,
                        y + h / 2 + 4
                    ),
                    radius=5,
                    fill="white"
                )

                draw.text(
                    (x - w / 2, y - h / 2),
                    label,
                    fill=self.TEXT_COLOR,
                    font=small_font
                )

        # Draw nodes
        for node_id, node in self.nodes.items():

            x, y = self.positions[node_id]
            width, height = self.dimensions[node_id]

            bounds = (
                x - width / 2,
                y - height / 2,
                x + width / 2,
                y + height / 2
            )

            node_type = node.get("type", "statement")

            fill = self.NODE_FILL

            if node_type == "entry":
                fill = self.ENTRY_FILL

            elif node_type == "exit":
                fill = self.EXIT_FILL

            elif node_type in {
                "condition",
                "loop_condition"
            }:
                fill = self.DECISION_FILL

            if node_type in {"entry", "exit"}:

                draw.ellipse(
                    bounds,
                    fill=fill,
                    outline=self.NODE_OUTLINE,
                    width=2
                )

            elif node_type in {
                "condition",
                "loop_condition"
            }:

                cx, cy = x, y

                points = [
                    (cx, cy - height / 2),
                    (cx + width / 2, cy),
                    (cx, cy + height / 2),
                    (cx - width / 2, cy)
                ]

                draw.polygon(
                    points,
                    fill=fill,
                    outline=self.NODE_OUTLINE
                )

                draw.line(
                    points + [points[0]],
                    fill=self.NODE_OUTLINE,
                    width=2
                )

            else:

                draw.rounded_rectangle(
                    bounds,
                    radius=12,
                    fill=fill,
                    outline=self.NODE_OUTLINE,
                    width=2
                )

            lines = self.wrap_label(
                node.get("label", ""),
                max(12, int(width / 9))
            )

            self.draw_centered_text(
                draw,
                x,
                y,
                lines,
                font,
                self.TEXT_COLOR
            )

        image.save(path)

    def draw_centered_text(
        self,
        draw,
        x,
        y,
        lines,
        font,
        fill
    ):

        line_height = 22
        total_height = len(lines) * line_height

        current_y = y - total_height / 2

        for line in lines:

            bbox = draw.textbbox(
                (0, 0),
                line,
                font=font
            )

            width = bbox[2] - bbox[0]

            draw.text(
                (x - width / 2, current_y),
                line,
                font=font,
                fill=fill
            )

            current_y += line_height

    def draw_png_arrow(self, draw, start, end):

        x1, y1 = start
        x2, y2 = end

        angle = math.atan2(y2 - y1, x2 - x1)

        size = 11

        left = (
            x2 - size * math.cos(angle - math.pi / 6),
            y2 - size * math.sin(angle - math.pi / 6)
        )

        right = (
            x2 - size * math.cos(angle + math.pi / 6),
            y2 - size * math.sin(angle + math.pi / 6)
        )

        draw.polygon(
            [(x2, y2), left, right],
            fill=self.EDGE_COLOR
        )

    def load_font(self, size):

        candidates = [
            "arial.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/segoeui.ttf"
        ]

        for candidate in candidates:

            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue

        return ImageFont.load_default()

    # --------------------------------------------------
    # SVG EXPORT
    # --------------------------------------------------

    def render_svg(self, path):

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{self.canvas_width}" '
            f'height="{self.canvas_height}" '
            f'viewBox="0 0 {self.canvas_width} {self.canvas_height}">',
            f'<rect width="100%" height="100%" fill="{self.BACKGROUND}"/>'
        ]

        # Edges
        for edge in self.edges:

            points = self.edge_points(edge)

            point_string = " ".join(
                f"{x},{y}" for x, y in points
            )

            parts.append(
                f'<polyline points="{point_string}" '
                f'fill="none" stroke="{self.EDGE_COLOR}" '
                f'stroke-width="2" '
                f'stroke-linejoin="round" '
                f'marker-end="url(#arrow)"/>'
            )

            label = edge.get("label", "")

            if label:

                x = sum(p[0] for p in points) / len(points)
                y = sum(p[1] for p in points) / len(points)

                parts.append(
                    f'<text x="{x}" y="{y - 5}" '
                    f'text-anchor="middle" font-size="13" '
                    f'fill="{self.TEXT_COLOR}">'
                    f'{escape(str(label))}</text>'
                )

        # Nodes
        for node_id, node in self.nodes.items():

            x, y = self.positions[node_id]
            width, height = self.dimensions[node_id]

            node_type = node.get("type", "statement")

            fill = self.NODE_FILL

            if node_type == "entry":
                fill = self.ENTRY_FILL

            elif node_type == "exit":
                fill = self.EXIT_FILL

            elif node_type in {
                "condition",
                "loop_condition"
            }:
                fill = self.DECISION_FILL

            if node_type in {"entry", "exit"}:

                parts.append(
                    f'<ellipse cx="{x}" cy="{y}" '
                    f'rx="{width / 2}" ry="{height / 2}" '
                    f'fill="{fill}" stroke="{self.NODE_OUTLINE}" '
                    f'stroke-width="2"/>'
                )

            elif node_type in {
                "condition",
                "loop_condition"
            }:

                points = [
                    (x, y - height / 2),
                    (x + width / 2, y),
                    (x, y + height / 2),
                    (x - width / 2, y)
                ]

                point_string = " ".join(
                    f"{px},{py}" for px, py in points
                )

                parts.append(
                    f'<polygon points="{point_string}" '
                    f'fill="{fill}" stroke="{self.NODE_OUTLINE}" '
                    f'stroke-width="2"/>'
                )

            else:

                parts.append(
                    f'<rect x="{x - width / 2}" '
                    f'y="{y - height / 2}" '
                    f'width="{width}" height="{height}" '
                    f'rx="12" fill="{fill}" '
                    f'stroke="{self.NODE_OUTLINE}" '
                    f'stroke-width="2"/>'
                )

            lines = self.wrap_label(
                node.get("label", ""),
                max(12, int(width / 9))
            )

            line_height = 21
            start_y = y - (len(lines) - 1) * line_height / 2

            for index, line in enumerate(lines):

                parts.append(
                    f'<text x="{x}" '
                    f'y="{start_y + index * line_height + 5}" '
                    f'text-anchor="middle" '
                    f'font-family="Arial" font-size="15" '
                    f'fill="{self.TEXT_COLOR}">'
                    f'{escape(line)}</text>'
                )

        parts.insert(
            2,
            '<defs><marker id="arrow" markerWidth="10" '
            'markerHeight="10" refX="8" refY="3" '
            'orient="auto" markerUnits="strokeWidth">'
            '<path d="M0,0 L0,6 L9,3 z" '
            f'fill="{self.EDGE_COLOR}"/>'
            '</marker></defs>'
        )

        parts.append("</svg>")

        path.write_text(
            "\n".join(parts),
            encoding="utf-8"
        )
