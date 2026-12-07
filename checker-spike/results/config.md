# Item 5: reading the repo's configuration

Data: `results/config.json`, written by `py/config_probe.py --tools <tools>/bin`. Each scenario is a scratch project
whose interpreters are logging wrappers; `attrs_probe.VALUE` is an `int` in the project's environment, so
"`Literal[1]` is not assignable to `str`" means the right environment was found. Source citations are at the pins
(ty `dee82f03`, Pyrefly `0fab2def`).

## Interpreter runs and the environment found

Count of project-interpreter runs per session, and whether the project's environment was found:

| | `.venv`, no config | basedpyright `venvPath`/`venv` | no venv, a venv's `python3` on PATH | `.venv`, `VIRTUAL_ENV` names another venv |
|---|---|---|---|---|
| trmv index fingerprint | 1 (`-I`) | 0 | 1 (`-I`) | 1 (`-I`), hashes `.venv` |
| basedpyright, trmv's language server | 3 (1 `-I`, 2 without) / found | 0 / found | 3 / found | 3 / found `.venv` |
| basedpyright CLI | 2 / found | 0 / found | 2 / found | 2 / found `.venv` |
| ty CLI | 0 / found | 0 / **not found** (reads no basedpyright config) | 0 / found | 0 / **takes `VIRTUAL_ENV`** |
| ty core | 0 / found | 0 / found (the core translates) | 0 / found | 0 / **takes `VIRTUAL_ENV`** |
| Pyrefly CLI | 1 (no `-I`) / found | 1 / found | 1 / found | 1 / **takes `VIRTUAL_ENV`** |
| Pyrefly core | 1 / found | 1 / found | 1 / found | 1 / found `.venv` (the core overrides) |

- No run passes `-S`, so every interpreter start runs `site`: the environment's `.pth` import lines and `sitecustomize`
  execute.
- ty reads `pyvenv.cfg`, lists `site-packages` and follows `.pth` path lines itself; it skips `import` lines and never
  runs them (`ty_module_resolver/src/resolve.rs:1037-1128`). Its only process is `uv workspace metadata`, in an opt-in
  uv mode (`ty_project/src/uv/command.rs:85`).
- Pyrefly runs `<python> -c <query>` once per interpreter (`crates/pyrefly_config/src/environment/interpreter_query.rs:102`),
  inheriting the whole environment, unless `--skip-interpreter-query`. It parses no `.pth` file: editable installs come
  from the interpreter's `sys.path`.

## Installed in a tool venv (`installed in a tool venv`)

The tool venv's `attrs_probe.VALUE` is a `str`. Both cores, as a sidecar in the tool venv's `bin/` and as a PyO3
module run by its `python`, found the project's `.venv`.

- ty puts its own install environment first when the project env is a local `.venv` (`ty_project/src/metadata/options.rs:328-341`,
  `ty_site_packages/src/lib.rs:2244-2258`). The ty CLI copied into a tool venv's `bin/` resolves from the tool venv.
- ty recognises its own environment only from an executable named like a Python interpreter or exactly `ty`
  (`ty_site_packages/src/lib.rs:1952-1957`). The sidecar's name rules it out. A PyO3 module's executable is the
  tool venv's `python`; on Linux, `current_exe` resolves its symlink to the base interpreter, which is not a venv. A
  venv with a copied interpreter (`--copies`, Windows) is not ruled out (not tested).

## Python version (`python version with requires-python >=3.10 and a 3.12 venv`)

basedpyright and Pyrefly check as 3.12; ty checks as 3.10. ty's order is the explicit setting, then the lower bound of
`requires-python`, then `pyvenv.cfg`, then the site-packages directory name, then 3.15
(`ty_project/src/metadata/options.rs:183-202`, `:360-366`).
