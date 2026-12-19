import ast


class SymbolIndex(ast.NodeVisitor):
    def __init__(self, tree: ast.AST) -> None:
        self._stack: list[str] = []
        self._functions: dict[ast.FunctionDef | ast.AsyncFunctionDef, str] = {}
        self._classes: dict[ast.ClassDef, str] = {}
        self.visit(tree)

    def lookup(self, line: int, *, enclosing: bool = False) -> str | None:
        for node, name in reversed(self._functions.items()):
            if line == node.lineno:
                return name
            end = node.end_lineno
            if enclosing and end is not None and node.lineno < line <= end:
                return name
        if not enclosing:
            return None
        for class_node, name in reversed(self._classes.items()):
            end = class_node.end_lineno
            if end is not None and class_node.lineno <= line <= end:
                return name
        return "<module>"

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._stack.append(node.name)
        self._classes[node] = ".".join(self._stack)
        self.generic_visit(node)
        self._stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._stack.append(node.name)
        self._functions[node] = ".".join(self._stack)
        self.generic_visit(node)
        self._stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef
