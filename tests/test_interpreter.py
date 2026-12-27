import ast
import unittest

from genomeflux.interpreter import evaluate
from genomeflux.model import relation
from genomeflux.static import fingerprint, inventory


def run(code, *args, name="f", kwargs=None, steps=10000):
    return evaluate(ast.parse(code), name, list(args), kwargs or {}, steps)


class InterpreterTests(unittest.TestCase):
    def assert_value(self, code, expected, *args, **kwargs):
        result = run(code, *args, **kwargs)
        self.assertEqual(result.status, "returned", result.detail)
        self.assertEqual(result.value, expected)

    def test_arithmetic_branch_and_default(self):
        code = "RATE = 2\ndef f(x, *, fee=3):\n    return x * RATE + fee if x >= 0 else None"
        self.assert_value(code, 11, 4)
        self.assert_value(code, 14, 4, kwargs={"fee": 6})
        self.assert_value(code, None, -1)

    def test_helpers_and_recursion(self):
        self.assert_value("def g(x):\n    return x * 2\ndef f(x):\n    return g(x) + 1", 9, 4)
        self.assert_value("def f(x):\n    return 1 if x == 0 else x * f(x-1)", 120, 5)

    def test_loops_and_break_continue(self):
        self.assert_value(
            "def f(n):\n    total = 0\n    for i in range(n):\n        if i == 1:\n            continue\n        if i == 4:\n            break\n        total += i\n    else:\n        total += 99\n    return total",
            5, 10)
        self.assert_value("def f(n):\n    x = 0\n    while n > 0:\n        x += n\n        n -= 1\n    return x", 6, 3)

    def test_values_slices_keywords(self):
        self.assert_value("def f(x, /, y=2):\n    return {'last': x[::-1], 'ok': y is not None}", {"last": [3,2,1], "ok": True}, [1,2,3])
        self.assert_value("def f():\n    return (min(5,2), max([1,3]), sum([2,3]), len('abc'))", (2,3,5,3))

    def test_short_circuit(self):
        self.assert_value("def f(x):\n    return x and outside()", 0, 0)
        self.assert_value("def f(x):\n    return x or outside()", 4, 4)
        self.assert_value("def f():\n    return 1 > 2 > outside()", False)

    def test_unsupported_external_calls_and_effects(self):
        for code in (
            "import os\ndef f():\n    return os.system('echo no')",
            "def f():\n    return open('/etc/passwd')",
            "print('never executed')\ndef f():\n    return 2",
            "def f():\n    return [x for x in [1,2]]",
            "def f():\n    x = []\n    x.append(1)\n    return x",
            "def f():\n    return '__class__'.__class__",
            "def f():\n    return 2**100000000",
            "def f(x=[]):\n    return x",
            "def f():\n    return eval('1+1')",
        ):
            with self.subTest(code=code):
                self.assertEqual(run(code).status, "unsupported")

    def test_shadowed_builtins_and_locals(self):
        self.assertEqual(run("import math as len\ndef f():\n    return len([])").status, "unsupported")
        self.assertEqual(run("def f():\n    return len([])\n    len = 3").status, "unsupported")
        self.assertEqual(run("x = 2\ndef f():\n    return x\n    x = 4").signature, "UnboundLocalError")

    def test_budget_bounds(self):
        for code in (
            "def f():\n    while True:\n        pass",
            "def f():\n    return f()",
            "def f():\n    return 'a' * 10000000",
            "def f():\n    return [1] * 10000000",
            "def f():\n    return sum(range(100000000))",
        ):
            with self.subTest(code=code):
                self.assertEqual(run(code, steps=100).status, "budget")

    def test_observed_exception_and_unknown(self):
        a = run("def f(x):\n    return 1/x", 0)
        b = run("def f(x):\n    return 2/x", 0)
        self.assertEqual(a.signature, "ZeroDivisionError")
        self.assertEqual(relation(a, b), "match")
        self.assertEqual(relation(a, run("def f(x):\n    return x", 0)), "changed")
        self.assertEqual(relation(a, run("def f(x):\n    return outside()", 0)), "unknown")

    def test_type_aware_boolean_tuple_and_float(self):
        outcome = lambda expr: run("def f():\n    return " + expr)
        for x, y in (("True", "1"), ("1", "1.0"), ("[1]", "(1,)"), ("0.0", "-0.0"),
                     ("{'a': 1, 'b': 2}", "{'b': 2, 'a': 1}")):
            self.assertEqual(relation(outcome(x), outcome(y)), "changed")

    def test_missing_and_invalid_input_signature(self):
        self.assertEqual(run("def other():\n    return 3").status, "missing")
        self.assertEqual(run("def f(x):\n    return x").signature, "TypeError")

    def test_docstring_and_format_hashing(self):
        a = ast.parse("def f(x):\n    return x+1").body[0]
        b = ast.parse("# comment\n\ndef f(x):\n    'doc'\n    return x + 1").body[0]
        c = ast.parse("def f(x):\n    return x+2").body[0]
        self.assertEqual(fingerprint(a), fingerprint(b))
        self.assertNotEqual(fingerprint(a), fingerprint(c))

    def test_inventory_nested_and_calls(self):
        tree = ast.parse("class A:\n    def f(self):\n        print('hi')\n        def inner():\n            return 1\n        return inner()")
        result = inventory(tree, "sample.py")
        self.assertEqual([r["function"] for r in result], ["A.f", "A.f.<locals>.inner"])
        self.assertEqual(result[0]["direct_calls"], ["inner", "print"])


if __name__ == "__main__":
    unittest.main()
