/// <reference lib="webworker" />
// Runs student code with Pyodide (Python compiled to WebAssembly) in the browser,
// so the code never touches the server. The page kills this worker on a timeout.
import harness from './harness.py?raw'

const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.29.3/full/'

type Pyodide = {
  runPython: (code: string) => string
  globals: { set: (name: string, value: unknown) => void }
  FS: { writeFile: (path: string, data: string) => void }
}

let ready: Promise<Pyodide> | null = null

async function boot(): Promise<Pyodide> {
  const module = await import(/* @vite-ignore */ `${PYODIDE}pyodide.mjs`)
  const pyodide: Pyodide = await module.loadPyodide({ indexURL: PYODIDE })
  pyodide.FS.writeFile('/home/pyodide/academy_harness.py', harness)
  pyodide.runPython('import json, sys\nsys.path.insert(0, "/home/pyodide")\nimport academy_harness')
  return pyodide
}

self.onmessage = async (event: MessageEvent) => {
  const { id, type, code, checks, lang } = event.data
  try {
    ready ??= boot()
    const pyodide = await ready
    if (type === 'boot') {
      self.postMessage({ id, result: null })
      return
    }
    pyodide.globals.set('payload', JSON.stringify({ code, checks, lang }))
    const output = pyodide.runPython(
      'p = json.loads(payload)\njson.dumps(academy_harness.check(p["code"], p["checks"], p["lang"]))',
    )
    self.postMessage({ id, result: JSON.parse(output) })
  } catch (error) {
    ready = null
    self.postMessage({ id, error: String(error) })
  }
}
