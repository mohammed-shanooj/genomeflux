"""Differential checks against trusted, hand-written CPython functions.

Only test-owned code is run with the host interpreter. The subject engine
receives its source and data through the same public AST probe interface.
"""
import ast
import inspect
import random
import textwrap
import unittest

from genomeflux.interpreter import evaluate
from genomeflux.model import tagged


def math_rule(total, fee=3, *, threshold=50):
    adjusted = total + fee
    if adjusted >= threshold:
        return {"price": adjusted, "free": True}
    return {"price": adjusted + 5, "free": False}


def list_rule(values, low=0):
    total = 0
    count = 0
    for value in values:
        if value < low:
            continue
        total += value
        count += 1
    return (count, total, min(values) if values else None)


class DifferentialTests(unittest.TestCase):
    def check(self, fn, args, kwargs):
        tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
        outcome = evaluate(tree, fn.__name__, args, kwargs)
        self.assertEqual(outcome.status, "returned", outcome.detail)
        self.assertEqual(outcome.signature, tagged(fn(*args, **kwargs)))

    def test_150_pricing_inputs(self):
        rng = random.Random(712)
        for _ in range(150):
            args = [rng.randrange(-200, 200), rng.randrange(-10, 20)]
            self.check(math_rule, args, {"threshold": rng.randrange(-20, 100)})

    def test_150_sequence_inputs(self):
        rng = random.Random(415)
        for _ in range(150):
            args = [[rng.randrange(-30, 30) for _ in range(rng.randrange(0, 30))],
                    rng.randrange(-15, 15)]
            self.check(list_rule, args, {})


if __name__ == "__main__":
    unittest.main()
