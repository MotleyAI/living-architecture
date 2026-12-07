from pkg.defs import Called, Model, Sub, pick, spread

m = Model(field=1, name="x")
s = Sub(1, tag="t")
v = spread(1, delta=2)
p = pick("a", kind="k")
d = Called()(depth=3)
h = Called()
e = h(depth=4)
