"""compose / pipe — функцияларды бір-бірімен тіркеу (Лаба №7)."""

from functools import reduce
from typing import Callable


def compose(*funcs: Callable) -> Callable:
    """compose(f, g, h)(x) == f(g(h(x))) — оңнан солға орындалады."""

    def composed(value):
        return reduce(lambda acc, func: func(acc), reversed(funcs), value)

    return composed


def pipe(*funcs: Callable) -> Callable:
    """pipe(f, g, h)(x) == h(g(f(x))) — солдан оңға орындалады."""

    def piped(value):
        return reduce(lambda acc, func: func(acc), funcs, value)

    return piped
