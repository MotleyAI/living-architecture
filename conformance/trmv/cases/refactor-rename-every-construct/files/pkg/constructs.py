import sys
from collections.abc import Callable
from typing import Annotated

a = b = c = d = y = user = "x"
w = 3


def mark(value: object = "") -> str:
    return str(value)


class Base:
    def __init_subclass__(cls, x: str = "", **kw: object) -> None:
        super().__init_subclass__(**kw)


class Meta(type):
    pass


def kwonly(*, m: str = mark("(host)")) -> str:
    return m


def annotated(p: Annotated[str | None, mark("t")] = None) -> str:
    return mark(p)


async def probe(p: Annotated[str | None, mark(value="param text")] = None) -> str:
    """Docstring text."""
    return mark(p)


def returns() -> Annotated[str, mark("(")]:
    return mark()


def star(*s: Annotated[str, mark("(")], **k: Annotated[str, mark(")")]) -> str:
    return mark(s)


def emoji(s: str = "😀", p: Annotated[str | None, mark("(")] = None) -> Annotated[str, "é("]:
    return mark(s)


f: Callable[..., str] = lambda e, /, g=mark(")"), *h, i=mark("("), **j: mark(e)
n = mark(f"{d}" "(")
(checks,) = (
    mark(
        "SELECT count() FROM system.query_log WHERE type = 'QueryFinish' "
        f"AND user = '{mark(user)}' "
        "AND query LIKE '%getSetting(%readonly%'"
    ),
)
o = f"{mark(a)!r:>{w}} {b=} {f'{mark(c)}('}" ")" "é("


class A(Base, metaclass=Meta, x=mark(")")):
    pass


try:
    t1 = mark("(")
except ValueError:
    t2 = mark(")")
else:
    t3 = mark("(")
finally:
    t4 = mark(")")

r = mark(rb"(" + Rb"(" + bR")" + br")")


def trampoline(body: str) -> str:
    return f"#!/bin/sh\n'''exec' '{mark(sys.executable)}' \"$0\" \"$@\"\n' '''\n{body}"


q = f'{mark(a)}"""{b}'
s = f"'''{mark(y)}" + f"{y}'''" + f"{y}'''{y}" + f"'''" + f'"""{a}' + f'{a}"""'
t = f"""{mark(a)}'''{b}""" + f'''{a}"""{mark(b)}'''
u = "'''" f"{mark(y)}" "'''" + rf"'''{a}" + Rf'{a}"""' + fR"""{mark(a)}'''""" + F"'''{a}" + RF'{mark(a)}"""'
v = f"{{'''}} {mark(y)}" + f"{a}""" + (f"{mark(a)}"  # """ ''' " '
     """x""")
x = f"""
'''{mark(a)}
'''
""" + f"\"\"\"{mark(a)}" + f'\'\'\'{a}\''
