import ast


class SymbolIndex(ast.NodeVisitor):
    def __init__(self, tree: ast.AST) -> None:
        self._stack: list[str] = []
        self._functions: dict[ast.FunctionDef | ast.AsyncFunctionDef, str] = {}
        self.visit(tree)

    def lookup(self, line: int, *, enclosing: bool = False) -> str | None:
        for node, name in reversed(self._functions.items()):
            if line == node.lineno:
                return name
            end = node.end_lineno
            if enclosing and end is not None and node.lineno < line <= end:
                return name
        return None

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._stack.append(node.name)
        self.generic_visit(node)
        self._stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._stack.append(node.name)
        self._functions[node] = ".".join(self._stack)
        self.generic_visit(node)
        self._stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef
