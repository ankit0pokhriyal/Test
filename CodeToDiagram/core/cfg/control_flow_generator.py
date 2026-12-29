
class CFGGenerator:

    FUNCTION_TYPES = {
        "function_definition",
        "method_declaration",
        "constructor_declaration"
    }

    LOOP_TYPES = {
        "for_statement",
        "while_statement",
        "do_statement",
        "enhanced_for_statement"
    }

    def __init__(self):
        self.result = None
        self.counter = 0
        self.exit_id = None

    # --------------------------------------------------
    # BASIC HELPERS
    # --------------------------------------------------

    def new_id(self):
        self.counter += 1
        return f"N{self.counter}"

    def field(self, node, name):
        if node is None:
            return None
        return node.child_by_field_name(name)

    def text(self, node):
        if node is None:
            return ""

        return node.text.decode("utf-8", errors="replace").strip()

    def line(self, node):
        return node.start_point.row + 1 if node else 0

    def end_line(self, node):
        return node.end_point.row + 1 if node else 0

    def named_children(self, node):
        if node is None:
            return []
        return list(node.named_children)

    def add_node(self, label, node_type, source=None):
        node_id = self.new_id()

        self.result.add_node(
            node_id,
            label,
            node_type,
            self.line(source),
            self.end_line(source),
            None
        )

        return node_id

    def connect(self, source, target, label=""):
        self.result.add_edge(source, target, label)

    # --------------------------------------------------
    # ENTRY POINT
    # --------------------------------------------------

    def generate(self, tree):

        self.result = __import__(
            "core.cfg.cfg_result",
            fromlist=["CFGResult"]
        ).CFGResult()

        self.counter = 0
        root = tree.root_node

        functions = self.find_functions(root)

        if functions:
            for function in functions:
                self.generate_function(function)
        else:
            self.generate_module(root)

        return self.result

    # --------------------------------------------------
    # FUNCTION DISCOVERY
    # --------------------------------------------------

    def find_functions(self, root):

        functions = []

        def visit(node):

            if node.type in self.FUNCTION_TYPES:

                body = self.field(node, "body")

                if body is None:
                    for child in self.named_children(node):
                        if child.type in {
                            "block",
                            "compound_statement",
                            "block_statement"
                        }:
                            body = child
                            break

                if body is not None:
                    functions.append(node)
                    return

            for child in self.named_children(node):
                visit(child)

        visit(root)
        return functions

    def generate_function(self, function):

        entry = self.add_node(
            "START",
            "entry",
            function
        )

        exit_node = self.add_node(
            "END",
            "exit",
            function
        )

        previous_exit = self.exit_id
        self.exit_id = exit_node

        body = self.field(function, "body")

        if body is None:
            for child in self.named_children(function):
                if child.type in {
                    "block",
                    "compound_statement",
                    "block_statement"
                }:
                    body = child
                    break

        if body:
            first = self.build_statement(
                body,
                exit_node,
                None,
                None
            )

            self.connect(entry, first)

        else:
            self.connect(entry, exit_node)

        self.exit_id = previous_exit

    def generate_module(self, root):

        entry = self.add_node("START", "entry", root)
        exit_node = self.add_node("END", "exit", root)

        self.exit_id = exit_node

        first = self.build_sequence(
            self.named_children(root),
            exit_node,
            None,
            None
        )

        self.connect(entry, first)

    # --------------------------------------------------
    # SEQUENCE BUILDER
    # --------------------------------------------------

    def build_sequence(
        self,
        statements,
        next_node,
        break_target,
        continue_target
    ):

        current = next_node

        for statement in reversed(statements):

            current = self.build_statement(
                statement,
                current,
                break_target,
                continue_target
            )

        return current

    # --------------------------------------------------
    # STATEMENT DISPATCHER
    # --------------------------------------------------

    def build_statement(
        self,
        node,
        next_node,
        break_target,
        continue_target
    ):

        if node is None:
            return next_node

        node_type = node.type

        # Blocks
        if node_type in {
            "block",
            "compound_statement",
            "block_statement",
            "program"
        }:

            return self.build_sequence(
                self.named_children(node),
                next_node,
                break_target,
                continue_target
            )

        # Conditions
        if node_type in {
            "if_statement",
            "elif_clause"
        }:

            return self.build_if(
                node,
                next_node,
                break_target,
                continue_target
            )

        # Loops
        if node_type in self.LOOP_TYPES:

            return self.build_loop(
                node,
                next_node,
                break_target,
                continue_target
            )

        # Switch
        if node_type == "switch_statement":
            return self.build_switch(
                node,
                next_node,
                break_target,
                continue_target
            )

        # Return
        if node_type == "return_statement":
            return self.build_return(node)

        # Break
        if node_type == "break_statement":

            node_id = self.add_node("break", "statement", node)

            if break_target:
                self.connect(node_id, break_target)

            return node_id

        # Continue
        if node_type == "continue_statement":

            node_id = self.add_node(
                "continue",
                "statement",
                node
            )

            if continue_target:
                self.connect(node_id, continue_target)

            return node_id

        # Else wrappers
        if node_type == "else_clause":

            return self.build_sequence(
                self.named_children(node),
                next_node,
                break_target,
                continue_target
            )

        # Case/default wrappers
        if node_type in {
            "case_statement",
            "default_statement"
        }:
            return self.build_case(
                node,
                next_node,
                break_target,
                continue_target
            )

        # Generic wrapper nodes
        if node_type in {
            "expression_statement",
            "declaration_list",
            "statement",
            "block_item"
        }:

            children = self.named_children(node)

            if len(children) == 1:
                return self.build_statement(
                    children[0],
                    next_node,
                    break_target,
                    continue_target
                )

        # Ignore comments
        if "comment" in node_type:
            return next_node

        # Ordinary statement
        node_id = self.add_node(
            self.text(node) or node_type,
            "statement",
            node
        )

        self.connect(node_id, next_node)

        return node_id

    # --------------------------------------------------
    # IF / ELSE
    # --------------------------------------------------

    def build_if(
        self,
        node,
        next_node,
        break_target,
        continue_target
    ):

        condition = self.field(node, "condition")
        consequence = self.field(node, "consequence")
        alternative = self.field(node, "alternative")

        # Python and grammar fallback
        children = self.named_children(node)

        if condition is None and children:
            condition = children[0]

        if consequence is None and len(children) > 1:
            consequence = children[1]

        if alternative is None and len(children) > 2:
            alternative = children[2]

        condition_id = self.add_node(
            self.text(condition) or "Condition",
            "condition",
            condition or node
        )

        true_entry = next_node

        if consequence:
            true_entry = self.build_statement(
                consequence,
                next_node,
                break_target,
                continue_target
            )

        false_entry = next_node

        if alternative:
            false_entry = self.build_statement(
                alternative,
                next_node,
                break_target,
                continue_target
            )

        self.connect(condition_id, true_entry, "YES")
        self.connect(condition_id, false_entry, "NO")

        return condition_id

    # --------------------------------------------------
    # LOOPS
    # --------------------------------------------------

    def build_loop(
        self,
        node,
        next_node,
        break_target,
        continue_target
    ):

        node_type = node.type

        body = self.field(node, "body")

        if body is None:
            for child in reversed(self.named_children(node)):
                if child.type in {
                    "block",
                    "compound_statement",
                    "block_statement"
                }:
                    body = child
                    break

        condition = self.field(node, "condition")

        if condition is None:
            condition = self.field(node, "right")

        if condition is None:
            condition = self.field(node, "value")

        condition_id = self.add_node(
            self.text(condition) or "Loop condition",
            "loop_condition",
            condition or node
        )

        # For-loop initialization and update
        initializer = self.field(node, "initializer")
        update = self.field(node, "update")

        # Python for-loop
        if node_type in {
            "for_statement",
            "enhanced_for_statement"
        } and condition is None:

            left = self.field(node, "left")
            right = self.field(node, "right")

            if left and right:
                label = f"{self.text(left)} in {self.text(right)}"
                self.result.nodes[-1]["label"] = label

        # Do-while: body executes before condition
        if node_type == "do_statement":

            body_entry = self.build_statement(
                body,
                condition_id,
                next_node,
                condition_id
            ) if body else condition_id

            self.connect(condition_id, body_entry, "YES")
            self.connect(condition_id, next_node, "NO")

            return body_entry

        # For other loops, update executes before condition
        continue_destination = condition_id

        if update:
            update_id = self.add_node(
                self.text(update),
                "statement",
                update
            )

            self.connect(update_id, condition_id)
            continue_destination = update_id

        body_entry = self.build_statement(
            body,
            continue_destination,
            next_node,
            continue_destination
        ) if body else continue_destination

        self.connect(condition_id, body_entry, "YES")
        self.connect(condition_id, next_node, "NO")

        # Initialization
        if initializer:

            init_id = self.add_node(
                self.text(initializer),
                "statement",
                initializer
            )

            self.connect(init_id, condition_id)
            return init_id

        return condition_id

    # --------------------------------------------------
    # SWITCH / CASE
    # --------------------------------------------------

    def build_switch(
        self,
        node,
        next_node,
        break_target,
        continue_target
    ):

        value = self.field(node, "condition")

        if value is None:
            value = self.field(node, "value")

        switch_id = self.add_node(
            f"Switch: {self.text(value) or self.text(node)}",
            "condition",
            node
        )

        cases = []

        def collect_cases(current):

            for child in self.named_children(current):

                if child.type in {
                    "case_statement",
                    "default_statement"
                }:
                    cases.append(child)

                elif child.type in {
                    "compound_statement",
                    "switch_body",
                    "block"
                }:
                    collect_cases(child)

        collect_cases(node)

        if not cases:
            self.connect(switch_id, next_node, "NO CASE")
            return switch_id

        current = next_node
        case_entries = []

        for case in reversed(cases):

            entry = self.build_case(
                case,
                current,
                next_node,
                continue_target
            )

            case_entries.append((case, entry))
            current = entry

        default_found = False

        for case, entry in reversed(case_entries):

            label = self.case_label(case)

            if "default" in case.type:
                label = "DEFAULT"
                default_found = True

            self.connect(switch_id, entry, label)

        if not default_found:
            self.connect(switch_id, next_node, "NO MATCH")

        return switch_id

    def case_label(self, node):

        children = self.named_children(node)

        if not children:
            return "CASE"

        first = children[0]

        if first.type in {
            "expression_statement",
            "block",
            "compound_statement"
        }:
            return "CASE"

        return self.text(first) or "CASE"

    def build_case(
        self,
        node,
        next_node,
        break_target,
        continue_target
    ):

        children = self.named_children(node)

        statements = []

        for child in children:

            if child.type in {
                "block",
                "compound_statement"
            }:
                statements.extend(self.named_children(child))

            elif child.type not in {
                "number_literal",
                "integer_literal",
                "identifier",
                "string_literal",
                "char_literal"
            }:
                statements.append(child)

        return self.build_sequence(
            statements,
            next_node,
            break_target,
            continue_target
        )

    # --------------------------------------------------
    # RETURN
    # --------------------------------------------------

    def build_return(self, node):

        value = self.text(node)

        node_id = self.add_node(
            value or "return",
            "statement",
            node
        )

        if self.exit_id:
            self.connect(node_id, self.exit_id)

        return node_id
