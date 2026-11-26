import sys
from collections.abc import Callable
from typing import Annotated

a = b = c = d = y = user = "x"
w = 3


def tag(value: object = "") -> str:
    return str(value)


class Base:
    def __init_subclass__(cls, x: str = "", **kw: object) -> None:
        super().__init_subclass__(**kw)


class Meta(type):
    pass


def kwonly(*, m: str = tag("(host)")) -> str:
    return m


def annotated(p: Annotated[str | None, tag("t")] = None) -> str:
    return tag(p)


async def probe(p: Annotated[str | None, tag(value="param text")] = None) -> str:
    """Docstring text."""
    return tag(p)


def returns() -> Annotated[str, tag("(")]:
    return tag()


def star(*s: Annotated[str, tag("(")], **k: Annotated[str, tag(")")]) -> str:
    return tag(s)


def emoji(s: str = "😀", p: Annotated[str | None, tag("(")] = None) -> Annotated[str, "é("]:
    return tag(s)


f: Callable[..., str] = lambda e, /, g=tag(")"), *h, i=tag("("), **j: tag(e)
n = tag(f"{d}" "(")
(checks,) = (
    tag(
        "SELECT count() FROM system.query_log WHERE type = 'QueryFinish' "
        f"AND user = '{tag(user)}' "
        "AND query LIKE '%getSetting(%readonly%'"
    ),
)
o = f"{tag(a)!r:>{w}} {b=} {f'{tag(c)}('}" ")" "é("


class A(Base, metaclass=Meta, x=tag(")")):
    pass


try:
    t1 = tag("(")
except ValueError:
    t2 = tag(")")
else:
    t3 = tag("(")
finally:
    t4 = tag(")")

r = tag(rb"(" + Rb"(" + bR")" + br")")


def trampoline(body: str) -> str:
    return f"#!/bin/sh\n'''exec' '{tag(sys.executable)}' \"$0\" \"$@\"\n' '''\n{body}"


q = f'{tag(a)}"""{b}'
s = f"'''{tag(y)}" + f"{y}'''" + f"{y}'''{y}" + f"'''" + f'"""{a}' + f'{a}"""'
t = f"""{tag(a)}'''{b}""" + f'''{a}"""{tag(b)}'''
u = "'''" f"{tag(y)}" "'''" + rf"'''{a}" + Rf'{a}"""' + fR"""{tag(a)}'''""" + F"'''{a}" + RF'{tag(a)}"""'
v = f"{{'''}} {tag(y)}" + f"{a}""" + (f"{tag(a)}"  # """ ''' " '
     """x""")
x = f"""
'''{tag(a)}
'''
""" + f"\"\"\"{tag(a)}" + f'\'\'\'{a}\''
