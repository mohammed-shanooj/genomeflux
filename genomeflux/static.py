"""Syntax fingerprints and a conservative inventory of direct call sites."""

from __future__ import annotations

import ast
import copy
from typing import Any

from .model import digest


def parse(source: str, path: str) -> ast.Module:
    return ast.parse(source, filename=path)


class StripDocstrings(ast.NodeTransformer):
    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        self.generic_visit(node)
        if node.body and isinstance(node.body[0], ast.Expr):
            first = node.body[0].value
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                node.body = node.body[1:] or [ast.Pass()]
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        return self.visit_FunctionDef(node)


def fingerprint(fn: ast.AST) -> str:
    clean = StripDocstrings().visit(copy.deepcopy(fn))
    return digest(["python-ast-v1", ast.dump(clean, annotate_fields=True,
                                             include_attributes=False)])


class DirectCalls(ast.NodeVisitor):
    def __init__(self) -> None:
        self.names: set[str] = set()

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            self.names.add(node.func.id)
        elif isinstance(node.func, ast.Attribute):
            self.names.add(ast.unparse(node.func))
        else:
            self.names.add("<dynamic>")
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        pass

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        pass

    def visit_Lambda(self, node: ast.Lambda) -> None:
        pass


def inventory(module: ast.Module, path: str) -> list[dict[str, Any]]:
    results = []

    def visit(body: list[ast.stmt], prefix: str = "") -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = prefix + node.name
                calls = DirectCalls()
                for statement in node.body:
                    calls.visit(statement)
                results.append({"symbol": f"{path}:{name}", "path": path,
                                "function": name, "line": node.lineno,
                                "fingerprint": fingerprint(node),
                                "direct_calls": sorted(calls.names)})
                visit(node.body, name + ".<locals>.")
            elif isinstance(node, ast.ClassDef):
                visit(node.body, prefix + node.name + ".")

    visit(module.body)
    return sorted(results, key=lambda s: (s["symbol"], s["line"]))
