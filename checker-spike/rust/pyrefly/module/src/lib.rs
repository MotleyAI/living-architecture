//! The pyrefly core as a PyO3 module: `Core(workspace)`, `Core.info` and `Core.call(method, params)`, answering
//! with Python objects of the sidecar protocol's shapes; `Core.core_seconds` is the time the last call spent in the
//! core, before its answer became Python objects.

use checker_spike_contract::{Core as _, Info};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::{PyAny, PyDict, PyList};
use serde_json::Value;

#[pyclass(name = "Core", unsendable)]
struct PyCore {
    core_seconds: f64,
    core: pyrefly_core::PyreflyCore,
    info: Info,
}

fn to_py<'py>(py: Python<'py>, value: &Value) -> PyResult<Bound<'py, PyAny>> {
    Ok(match value {
        Value::Null => py.None().into_bound(py),
        Value::Bool(b) => b.into_pyobject(py)?.to_owned().into_any(),
        Value::Number(n) => match n.as_i64() {
            Some(i) => i.into_pyobject(py)?.into_any(),
            None => n.as_f64().unwrap_or_default().into_pyobject(py)?.into_any(),
        },
        Value::String(s) => s.into_pyobject(py)?.into_any(),
        Value::Array(items) => {
            let list = PyList::empty(py);
            for item in items {
                list.append(to_py(py, item)?)?;
            }
            list.into_any()
        }
        Value::Object(map) => {
            let dict = PyDict::new(py);
            for (k, v) in map {
                dict.set_item(k, to_py(py, v)?)?;
            }
            dict.into_any()
        }
    })
}

fn from_py(value: &Bound<'_, PyAny>) -> PyResult<Value> {
    if value.is_none() {
        return Ok(Value::Null);
    }
    if let Ok(b) = value.extract::<bool>() {
        return Ok(Value::Bool(b));
    }
    if let Ok(i) = value.extract::<i64>() {
        return Ok(Value::from(i));
    }
    if let Ok(s) = value.extract::<String>() {
        return Ok(Value::String(s));
    }
    if let Ok(dict) = value.cast::<PyDict>() {
        let mut map = serde_json::Map::new();
        for (k, v) in dict.iter() {
            map.insert(k.extract::<String>()?, from_py(&v)?);
        }
        return Ok(Value::Object(map));
    }
    let mut items = Vec::new();
    for item in value.try_iter()? {
        items.push(from_py(&item?)?);
    }
    Ok(Value::Array(items))
}

#[pymethods]
impl PyCore {
    #[new]
    fn new(workspace: &str) -> PyResult<Self> {
        let (core, info) = pyrefly_core::PyreflyCore::initialize(workspace).map_err(PyRuntimeError::new_err)?;
        Ok(PyCore { core_seconds: 0.0, core, info })
    }

    #[getter]
    fn core_seconds(&self) -> f64 {
        self.core_seconds
    }

    #[getter]
    fn info<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        to_py(py, &serde_json::to_value(&self.info).unwrap_or(Value::Null))
    }

    fn call<'py>(&mut self, py: Python<'py>, method: &str, params: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
        let params = from_py(params)?;
        let started = std::time::Instant::now();
        let answer = self.core.call(method, params);
        self.core_seconds = started.elapsed().as_secs_f64();
        to_py(py, &answer.map_err(PyRuntimeError::new_err)?)
    }
}

#[pymodule]
fn checker_spike_pyrefly(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyCore>()
}
