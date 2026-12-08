"""Deterministic calculator tool.

Security note for students:
This intentionally avoids Python's eval(). Even in the build section, we should
model safer implementation habits for tools that execute user-provided input.
"""

from __future__ import annotations

import ast
import operator
from typing import Any


class CalculatorError(ValueError):
    """Raised when the calculator receives an unsupported expression."""


_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_ALLOWED_FUNCTIONS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
}

# _MAX_EXPONENT = 1000

class _SafeCalculator(ast.NodeVisitor):
    def visit_Expression(self, node: ast.Expression) -> float:
        return self.visit(node.body)

    def visit_Constant(self, node: ast.Constant) -> float:
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise CalculatorError("Only numeric values are supported.")
        return node.value

    def visit_BinOp(self, node: ast.BinOp) -> float:
        operator_type = type(node.op)
        if operator_type not in _ALLOWED_OPERATORS:
            raise CalculatorError(f"Unsupported operator: {operator_type.__name__}")
        left = self.visit(node.left)
        right = self.visit(node.right)
        # if operator_type is ast.Pow and abs(right) > _MAX_EXPONENT:
        #     raise CalculatorError(f"Exponent magnitude cannot exceed {_MAX_EXPONENT}.")
        return _ALLOWED_OPERATORS[operator_type](left, right)

    def visit_UnaryOp(self, node: ast.UnaryOp) -> float:
        operator_type = type(node.op)
        if operator_type not in _ALLOWED_OPERATORS:
            raise CalculatorError(f"Unsupported unary operator: {operator_type.__name__}")
        return _ALLOWED_OPERATORS[operator_type](self.visit(node.operand))

    def visit_Call(self, node: ast.Call) -> float:
        if not isinstance(node.func, ast.Name):
            raise CalculatorError("Only simple function calls are supported.")
        function_name = node.func.id
        if function_name not in _ALLOWED_FUNCTIONS:
            raise CalculatorError(f"Unsupported function: {function_name}")
        args = [self.visit(argument) for argument in node.args]
        if node.keywords:
            raise CalculatorError("Keyword arguments are not supported.")
        if not args:
            raise CalculatorError(f"Function '{function_name}' requires at least one argument.")
        if function_name == "round" and len(args) == 2 and not isinstance(args[1], int):
            raise CalculatorError("Second argument to round() must be an integer.")
        return _ALLOWED_FUNCTIONS[function_name](*args)

    def generic_visit(self, node: ast.AST) -> Any:
        raise CalculatorError(f"Unsupported expression element: {type(node).__name__}")


def calculate(expression: str) -> dict[str, Any]:
    """Evaluate a small arithmetic expression and return a structured result."""
    if not isinstance(expression, str):
        raise CalculatorError("Expression must be a string.")

    cleaned_expression = expression.strip()
    if not cleaned_expression:
        raise CalculatorError("Expression is required.")

    try:
        parsed_expression = ast.parse(cleaned_expression, mode="eval")
        result = _SafeCalculator().visit(parsed_expression)
    except ZeroDivisionError as exc:
        raise CalculatorError("Division by zero is not allowed.") from exc
    except OverflowError as exc:
        raise CalculatorError("Result is too large.") from exc
    except SyntaxError as exc:
        raise CalculatorError("Invalid calculator expression.") from exc

    return {
        "expression": cleaned_expression,
        "result": result,
        "note": "Calculated locally using the deterministic calculator tool.",
    }