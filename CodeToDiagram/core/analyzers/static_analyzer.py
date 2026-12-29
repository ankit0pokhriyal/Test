from core.analyzers.analysis_result import AnalysisResult


class StaticAnalyzer:

    FUNCTION_TYPES = {
        "function_definition",
        "function_declaration",
        "method_declaration",
        "constructor_declaration"
    }

    VARIABLE_TYPES = {
        "declaration",
        "variable_declaration",
        "local_variable_declaration",
        "field_declaration"
    }

    DECLARATOR_TYPES = {
        "init_declarator",
        "variable_declarator",
        "pointer_declarator",
        "array_declarator",
        "reference_declarator",
        "parenthesized_declarator",
        "attributed_declarator"
    }

    LOOP_TYPES = {
        "for_statement",
        "while_statement",
        "do_statement",
        "enhanced_for_statement"
    }

    CONDITIONAL_TYPES = {
        "if_statement",
        "elif_clause",
        "else_clause",
        "switch_statement",
        "switch_expression",
        "conditional_expression"
    }

    CLASS_TYPES = {
        "class_declaration",
        "class_definition",
        "class_specifier",
        "struct_specifier",
        "interface_declaration",
        "enum_declaration"
    }

    CALL_TYPES = {
        "call_expression",
        "call",
        "method_invocation"
    }

    PARAMETER_TYPES = {
        "formal_parameter",
        "spread_parameter",
        "parameter_declaration",
        "optional_parameter",
        "typed_parameter",
        "default_parameter",
        "identifier"
    }

    # --------------------------------------------------
    # MAIN ANALYSIS
    # --------------------------------------------------

    def analyze(self, tree):

        result = AnalysisResult()

        root = tree.root_node
        result.has_errors = root.has_error

        def traverse(node):

            node_type = node.type

            line = node.start_point.row + 1
            end_line = node.end_point.row + 1

            # Functions and methods
            if node_type in self.FUNCTION_TYPES:

                name_node = self.get_field(node, "name")

                if name_node is None:
                    declarator = self.get_field(node, "declarator")
                    name_node = self.find_identifier(declarator)

                parameters = self.get_field(node, "parameters")
                return_type = self.get_field(node, "type")

                result.functions.append({
                    "name": self.get_text(name_node) or "unknown",
                    "parameters": self.get_text(parameters),
                    "parameter_details": self.extract_parameters(parameters),
                    "return_type": self.get_text(return_type) or "unknown",
                    "line": line,
                    "end_line": end_line
                })

            # Variable declarations in C, C++ and Java
            if node_type in self.VARIABLE_TYPES:

                type_node = self.get_field(node, "type")
                data_type = self.get_text(type_node) or "unknown"

                for variable in self.extract_declarators(node):

                    result.variables.append({
                        "name": self.get_text(variable),
                        "data_type": data_type,
                        "line": variable.start_point.row + 1,
                        "end_line": variable.end_point.row + 1
                    })

            # Python assignments
            if node_type in {
                "assignment",
                "annotated_assignment",
                "augmented_assignment"
            }:

                left = self.get_field(node, "left")
                annotation = self.get_field(node, "type")
                right = self.get_field(node, "right")

                data_type = self.get_text(annotation)

                if not data_type:
                    data_type = self.infer_type(right)

                for variable in self.extract_assignment_targets(left):

                    result.variables.append({
                        "name": self.get_text(variable),
                        "data_type": data_type,
                        "line": variable.start_point.row + 1,
                        "end_line": variable.end_point.row + 1
                    })

            # Loops
            if node_type in self.LOOP_TYPES:

                result.loops.append({
                    "type": node_type,
                    "line": line,
                    "end_line": end_line
                })

            # Conditions, including else and elif
            if node_type in self.CONDITIONAL_TYPES:

                result.conditionals.append({
                    "type": node_type,
                    "line": line,
                    "end_line": end_line
                })

            # Classes, structures and interfaces
            if node_type in self.CLASS_TYPES:

                name_node = self.get_field(node, "name")

                result.classes.append({
                    "name": self.get_text(name_node) or "anonymous",
                    "type": node_type,
                    "line": line,
                    "end_line": end_line
                })

            # Return statements
            if node_type == "return_statement":

                value = node.named_children

                result.return_statements.append({
                    "value": self.get_text(value[0]) if value else "",
                    "line": line,
                    "end_line": end_line
                })

            # Function and method calls
            if node_type in self.CALL_TYPES:

                function_node = (
                    self.get_field(node, "function")
                    or self.get_field(node, "name")
                )

                if function_node is not None:

                    result.function_calls.append({
                        "name": self.get_text(function_node),
                        "line": line,
                        "end_line": end_line
                    })

            # Syntax errors
            if node_type == "ERROR" or getattr(node, "is_missing", False):

                result.syntax_errors.append({
                    "type": node_type,
                    "line": line,
                    "end_line": end_line,
                    "text": self.get_text(node)
                })

            # Recursive traversal: handles nested structures
            for child in node.children:
                traverse(child)

        traverse(root)

        return result

    # --------------------------------------------------
    # GENERAL HELPERS
    # --------------------------------------------------

    def get_field(self, node, field_name):

        if node is None:
            return None

        return node.child_by_field_name(field_name)

    def get_text(self, node):

        if node is None:
            return ""

        return node.text.decode("utf-8", errors="replace")

    def find_identifier(self, node):

        if node is None:
            return None

        if node.type in {"identifier", "field_identifier"}:
            return node

        declarator = self.get_field(node, "declarator")

        if declarator is not None:
            found = self.find_identifier(declarator)

            if found is not None:
                return found

        for child in node.children:

            found = self.find_identifier(child)

            if found is not None:
                return found

        return None

    # --------------------------------------------------
    # VARIABLE EXTRACTION
    # --------------------------------------------------

    def extract_declarators(self, node):

        variables = []
        seen = set()

        def add_variable(candidate):

            if candidate is None:
                return

            identifier = self.find_identifier(candidate)

            if identifier is None:
                return

            key = (
                identifier.start_point.row,
                identifier.start_point.column
            )

            if key not in seen:
                seen.add(key)
                variables.append(identifier)

        def search_declarator(current):

            if current is None:
                return

            if current.type == "variable_declarator":

                add_variable(self.get_field(current, "name"))
                return

            if current.type == "init_declarator":

                add_variable(self.get_field(current, "declarator"))
                return

            if current.type in self.DECLARATOR_TYPES:

                declarator = self.get_field(current, "declarator")

                if declarator is not None:
                    search_declarator(declarator)
                    return

                add_variable(current)
                return

            for child in current.children:

                if child.type in self.DECLARATOR_TYPES:
                    search_declarator(child)

        # Handle first declarator field
        declarator = self.get_field(node, "declarator")

        if declarator is not None:
            search_declarator(declarator)

        # Handle additional declarators
        for child in node.children:

            if child.type in self.DECLARATOR_TYPES:
                search_declarator(child)

        return variables

    def extract_assignment_targets(self, node):

        if node is None:
            return []

        if node.type in {
            "identifier",
            "attribute",
            "field_expression"
        }:
            return [node]

        targets = []

        for child in node.named_children:
            targets.extend(self.extract_assignment_targets(child))

        return targets

    # --------------------------------------------------
    # PYTHON TYPE INFERENCE
    # --------------------------------------------------

    def infer_type(self, node):

        if node is None:
            return "inferred"

        node_type = node.type

        types = {
            "integer": "int",
            "float": "float",
            "string": "str",
            "concatenated_string": "str",
            "true": "bool",
            "false": "bool",
            "list": "list",
            "dictionary": "dict",
            "tuple": "tuple",
            "set": "set"
        }

        if node_type in types:
            return types[node_type]

        if node_type == "none":
            return "None"

        return "inferred"

    # --------------------------------------------------
    # FUNCTION PARAMETERS
    # --------------------------------------------------

    def extract_parameters(self, parameters):

        if parameters is None:
            return []

        details = []

        def traverse(node):

            if node.type in self.PARAMETER_TYPES:

                # Avoid treating a nested identifier inside a
                # parameter as a separate parameter.
                if node.type == "identifier":
                    return

                name = self.get_field(node, "name")
                parameter_type = self.get_field(node, "type")

                if name is None:
                    name = self.find_identifier(node)

                details.append({
                    "name": self.get_text(name) or self.get_text(node),
                    "data_type": self.get_text(parameter_type) or "unknown",
                    "line": node.start_point.row + 1
                })

                return

            for child in node.named_children:
                traverse(child)

        for child in parameters.named_children:
            traverse(child)

        return details