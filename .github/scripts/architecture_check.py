import ast
import re
from graphlib import TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path


class ArchitectureCheck:
    ROOTS = ("src/codex_harness", "installers", ".github/scripts", "docs/quality")

    def __init__(self) -> None:
        self.modules = {
            path: ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for root in self.ROOTS
            for path in Path(root).rglob("*.py")
        }
        self.errors: list[str] = []

    def run(self) -> None:
        components = self._components()
        graph: TopologicalSorter[str] = TopologicalSorter()
        for path, tree in self.modules.items():
            classes = [
                node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)
            ]
            if len(classes) > 1:
                self.errors.append(f"{path}: define one class per module")
            for owner in classes:
                self._class(path, owner, components)
            self._imports(path, tree, graph)
        graph.prepare()
        if self.errors:
            raise SystemExit("\n".join(self.errors))
        print(f"Architecture checked in {len(self.modules)} Python modules")

    def _components(self) -> set[str]:
        classes = {
            node.name: node
            for tree in self.modules.values()
            for node in tree.body
            if isinstance(node, ast.ClassDef)
        }
        values = {
            "BaseModel",
            "TypedDict",
            "StrEnum",
            "Protocol",
            "RuntimeError",
            "ValueError",
            "FileLock",
        }
        for name, owner in classes.items():
            if any(
                ast.unparse(d).startswith("dataclass") for d in owner.decorator_list
            ):
                values.add(name)
        pending = set(classes) - values
        while derived := {
            name
            for name in pending
            if any(ast.unparse(base) in values for base in classes[name].bases)
        }:
            values.update(derived)
            pending -= derived
        return pending

    def _class(self, path: Path, owner: ast.ClassDef, components: set[str]) -> None:
        if path.stem != self._filename(owner.name):
            self.errors.append(f"{path}: expected {self._filename(owner.name)}.py")
        methods = [
            node
            for node in owner.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        previous: set[str] = set()
        group = 0
        for method in methods:
            current = self._group(method)
            if current < group:
                self.errors.append(
                    f"{path}: order constructor, instance, class and static methods"
                )
            if current != group:
                previous.clear()
                group = current
            for node in ast.walk(method):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id in components
                ):
                    self.errors.append(
                        f"{path}:{node.lineno}: declare {node.func.id} on {owner.name} or inject it"
                    )
                if not isinstance(node, ast.Attribute) or not isinstance(
                    node.value, ast.Name
                ):
                    continue
                receiver = node.value.id
                if receiver == owner.name:
                    self.errors.append(
                        f"{path}:{node.lineno}: use self or cls for {node.attr}"
                    )
                if receiver in {"self", "cls"} and node.attr in previous:
                    self.errors.append(
                        f"{path}:{node.lineno}: place {method.name} above {node.attr}"
                    )
            previous.add(method.name)

    def _imports(
        self, path: Path, tree: ast.Module, graph: TopologicalSorter[str]
    ) -> None:
        for scope in ast.walk(tree):
            if isinstance(scope, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                for node in ast.walk(scope):
                    if isinstance(node, (ast.ImportFrom, ast.Import)) or (
                        isinstance(node, ast.Call)
                        and ast.unparse(node.func)
                        in {"__import__", "import_module", "importlib.import_module"}
                    ):
                        self.errors.append(
                            f"{path}:{node.lineno}: import at module scope"
                        )
        if path.parts[0] != "src":
            return
        module = ".".join(path.with_suffix("").parts[1:]).removesuffix(".__init__")
        package = ".".join(path.parent.parts[1:])
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                target = resolve_name("." * node.level + (node.module or ""), package)
                if target != module:
                    graph.add(module, target)
                graph.add(module, *(f"{target}.{alias.name}" for alias in node.names))
            elif isinstance(node, ast.Import):
                graph.add(module, *(alias.name for alias in node.names))

    @staticmethod
    def _filename(name: str) -> str:
        words = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
        return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", words).lower()

    @staticmethod
    def _group(method: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
        decorators = {ast.unparse(d) for d in method.decorator_list}
        if "staticmethod" in decorators:
            return 3
        if "classmethod" in decorators:
            return 2
        return 0 if method.name == "__init__" else 1


if __name__ == "__main__":
    ArchitectureCheck().run()
