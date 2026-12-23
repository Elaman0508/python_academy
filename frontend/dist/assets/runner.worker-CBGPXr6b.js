var c=`"""Run a student's program on a task's examples and compare the output.

The same file runs in the browser (Pyodide, see runner.worker.ts) and in the
Django tests, which check every task's examples against its reference answer.

A task's checks look like this (all keys optional):
    {"manual": true}                      -- only the teacher can check it
    {"code": ["#"],                       -- text the code must contain
     "cases": [{
        "input": ["Аза"],                 -- lines returned by input()
        "input_ky": ["..."],              -- other input for the Kyrgyz UI
        "files": {"a.txt": "..."},        -- files that exist before the run
        "output": ["Привет, Аза!", "Салам, Аза!"],   -- one of these exactly
        "contains": ["хлеб", "35.00|35"], -- each must appear (| = or)
        "absent": ["не|эмес"],            -- none of these may appear
        "lines": 3,                       -- at least this many lines
        "file": {"name": "a.txt", "contains": ["..."]},
     }]}
Without cases the program is run once and must finish without an error.
Comparison ignores spaces, empty lines, punctuation and the kind of dash.
"""
import builtins
import io
import os
import re
import sys
import tempfile
import traceback

_PUNCT = re.compile(r"[!?;:«»\\"'\`]|(?<!\\d)[.,]|[.,](?!\\d)")


class _NoMoreInput(Exception):
    pass


def normalize(text):
    text = text.replace("ё", "е").replace("Ё", "Е")
    text = re.sub("[—–]", "-", text)
    text = re.sub("[×хХ]", "x", text)
    lines = []
    for line in text.split("\\n"):
        line = " ".join(_PUNCT.sub(" ", line).split())
        if line:
            lines.append(line)
    return "\\n".join(lines)


def _has(text, token):
    haystack = normalize(text).lower()
    return any(normalize(part).lower() in haystack for part in token.split("|"))


def run(code, inputs=(), files=None, read=None):
    """Execute code; return stdout, an error message and the file to read."""
    lines = iter(inputs)

    def fake_input(prompt=""):
        try:
            return next(lines)
        except StopIteration:
            raise _NoMoreInput() from None

    folder = tempfile.mkdtemp()
    previous = os.getcwd()
    os.chdir(folder)
    for name, text in (files or {}).items():
        with open(name, "w", encoding="utf-8") as handle:
            handle.write(text)
    out = io.StringIO()
    old_out, old_err, old_input = sys.stdout, sys.stderr, builtins.input
    sys.stdout = sys.stderr = out
    builtins.input = fake_input
    error = None
    try:
        exec(compile(code, "main.py", "exec"), {"__name__": "__main__", "__builtins__": builtins})
    except SystemExit:
        pass
    except _NoMoreInput:
        error = "input"
    except SyntaxError as exc:
        error = f"{exc.__class__.__name__} (строка {exc.lineno}): {exc.msg}"
    except BaseException as exc:  # the student's code may raise anything
        line = ""
        for frame in traceback.extract_tb(exc.__traceback__):
            if frame.filename == "main.py":
                line = f" (строка {frame.lineno})"
        error = f"{exc.__class__.__name__}{line}: {exc}"
    finally:
        sys.stdout, sys.stderr, builtins.input = old_out, old_err, old_input
    content = None
    if read and os.path.exists(read):
        with open(read, encoding="utf-8") as handle:
            content = handle.read()
    os.chdir(previous)
    return out.getvalue(), error, content


def check_case(code, case, lang="ru"):
    inputs = case.get("input_ky") if lang == "ky" and "input_ky" in case else case.get("input", [])
    target = case.get("file") or {}
    output, error, content = run(code, inputs, case.get("files"), target.get("name"))
    problems = []
    if error == "input":
        problems.append({"kind": "input"})
    elif error:
        problems.append({"kind": "error", "detail": error})
    else:
        expected = case.get("output")
        if expected and normalize(output) not in [normalize(item) for item in expected]:
            problems.append({"kind": "output", "detail": expected[0]})
        for token in case.get("contains", []):
            if not _has(output, token):
                problems.append({"kind": "missing", "detail": token.split("|")[0]})
        for token in case.get("absent", []):
            if _has(output, token):
                problems.append({"kind": "absent", "detail": token.split("|")[0]})
        if len(normalize(output).split("\\n")) < case.get("lines", 0) or (
            case.get("lines") and not normalize(output)
        ):
            problems.append({"kind": "lines", "detail": str(case["lines"])})
        if target:
            if content is None:
                problems.append({"kind": "file_missing", "detail": target["name"]})
            else:
                for token in target.get("contains", []):
                    if not _has(content, token):
                        problems.append({"kind": "file_text", "detail": token.split("|")[0]})
    return {"input": list(inputs), "output": output, "ok": not problems, "problems": problems}


def check(code, checks=None, lang="ru"):
    checks = checks or {}
    if checks.get("manual"):
        return {"manual": True, "passed": None, "cases": [], "problems": []}
    problems = [
        {"kind": "code", "detail": token.split("|")[0]}
        for token in checks.get("code", [])
        if not any(part in code for part in token.split("|"))
    ]
    cases = [check_case(code, case, lang) for case in checks.get("cases") or [{}]]
    passed = not problems and all(case["ok"] for case in cases)
    return {"manual": False, "passed": passed, "cases": cases, "problems": problems}
`;const o="https://cdn.jsdelivr.net/pyodide/v0.29.3/full/";let t=null;async function d(){const e=await(await import(`${o}pyodide.mjs`)).loadPyodide({indexURL:o});return e.FS.writeFile("/home/pyodide/academy_harness.py",c),e.runPython(`import json, sys
sys.path.insert(0, "/home/pyodide")
import academy_harness`),e}self.onmessage=async s=>{const{id:e,type:a,code:i,checks:r,lang:p}=s.data;try{t??(t=d());const n=await t;if(a==="boot"){self.postMessage({id:e,result:null});return}n.globals.set("payload",JSON.stringify({code:i,checks:r,lang:p}));const l=n.runPython(`p = json.loads(payload)
json.dumps(academy_harness.check(p["code"], p["checks"], p["lang"]))`);self.postMessage({id:e,result:JSON.parse(l)})}catch(n){t=null,self.postMessage({id:e,error:String(n)})}};
