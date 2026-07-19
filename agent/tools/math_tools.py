from __future__ import annotations

import ast
import operator
import re

OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}


class MathTool:
    """Safe arithmetic evaluator for simple math expressions."""

    def _eval_expr(self, expr: str) -> float:
        """Parse and evaluate a single expression string."""

        node = ast.parse(expr, mode="eval").body
        return self._eval_node(node)

    def _eval_node(self, node: ast.AST) -> float:
        """Recursively evaluate supported AST nodes."""

        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            return OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -self._eval_node(node.operand)
        raise ValueError("Unsupported expression")

    def compute_from_text(self, question: str) -> str:
        """Extract and compute an arithmetic expression from question text."""

        question = question or ""
        expr_match = re.search(r"([-+*/().\d\s]{3,})", question)
        if not expr_match:
            return ""

        expr = expr_match.group(1).strip()
        if not expr:
            return ""

        try:
            value = self._eval_expr(expr)
        except Exception:
            return ""

        if value.is_integer():
            return str(int(value))
        return str(value)
