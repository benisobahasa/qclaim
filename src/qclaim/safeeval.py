"""Safe parsing of numeric amplitude expressions.

Passages and claim files are untrusted input, so nothing here calls eval().
Only numbers, + - * / **, parentheses, the constants i/j/pi and the
functions sqrt/exp are accepted.
"""

from __future__ import annotations

import ast
import cmath
import math
import operator

from .claims import ClaimError

_BIN = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UN = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"sqrt": cmath.sqrt, "exp": cmath.exp}
_CONSTS = {"i": 1j, "j": 1j, "pi": math.pi}
_MAX_LEN = 200


def _eval(node: ast.AST) -> complex:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, complex)) \
            and not isinstance(node.value, bool):
        return complex(node.value)
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return complex(_CONSTS[node.id])
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UN:
        return _UN[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 64:
            raise ClaimError("exponent too large")
        try:
            return complex(_BIN[type(node.op)](left, right))
        except ZeroDivisionError as exc:
            raise ClaimError("division by zero") from exc
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCS and len(node.args) == 1 and not node.keywords):
        return complex(_FUNCS[node.func.id](_eval(node.args[0])))
    raise ClaimError(f"unsupported expression element: {ast.dump(node)[:60]}")


def parse_complex(value) -> complex:
    """Parse a number, [re, im] pair, or restricted expression string."""
    if isinstance(value, bool):
        raise ClaimError("boolean is not a number")
    if isinstance(value, (int, float, complex)):
        return complex(value)
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return complex(float(value[0]), float(value[1]))
    if isinstance(value, str):
        text = value.strip()
        if not text or len(text) > _MAX_LEN:
            raise ClaimError("empty or overlong expression")
        try:
            tree = ast.parse(text, mode="eval")
        except SyntaxError as exc:
            raise ClaimError(f"cannot parse expression {text!r}") from exc
        return _eval(tree.body)
    raise ClaimError(f"cannot interpret {value!r} as a number")
