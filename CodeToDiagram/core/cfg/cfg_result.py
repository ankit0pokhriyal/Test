from dataclasses import dataclass, field


@dataclass
class CFGResult:
    nodes: list = field(default_factory=list)
    edges: list = field(default_factory=list)

    def add_node(self, node_id, label, node_type, line, end_line, function):
        self.nodes.append({
            "id": node_id,
            "label": label,
            "type": node_type,
            "line": line,
            "end_line": end_line,
            "function": function
        })

    def add_edge(self, source, target, label=""):
        if source is not None and target is not None:
            self.edges.append({
                "from": source,
                "to": target,
                "label": label
            })