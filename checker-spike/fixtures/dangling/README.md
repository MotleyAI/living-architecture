# Dangling-reference fixture (a reconstruction)

`Store.fetch` was renamed to `load` at its declaration only, leaving six references in `pkg/use.py`: five a checker
can see (lines 9, 13, 17, 21, 25; line 17 through `make`'s inferred return) and one it cannot (line 30, a `getattr`
string). The original fixture of DEV-2327's notes could not be found; this one is rebuilt to its recorded shape and
checked by `py/dangling_check.py`.
