import { useState } from 'react'
import { checkCode } from '../autocheck/runner'
import { useApp } from '../App'
import type { CheckResult } from '../types'

const PROBLEM_TEXT: Record<string, string> = {
  input: 'Программа ждёт ещё ввода. Добавьте строки в поле «Ввод».',
  timeout: 'Программа работает слишком долго и была остановлена.',
  load: 'Не удалось загрузить Python. Проверьте интернет.',
}

// Runs someone's program in this browser, with the input lines typed in advance.
export default function RunPython({ code, sampleInput = '', fixedInput = false }: { code: string; sampleInput?: string; fixedInput?: boolean }) {
  const { lang } = useApp()
  const [typed, setInput] = useState(sampleInput)
  const input = fixedInput ? sampleInput : typed
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<CheckResult | null>(null)

  const run = async () => {
    setBusy(true)
    const lines = input.replace(/\r\n/g, '\n').split('\n')
    if (lines.length && lines[lines.length - 1] === '') lines.pop()
    setResult(await checkCode(code, { cases: [{ input: lines }] }, lang))
    setBusy(false)
  }

  const run0 = result?.cases[0]
  const problems = [...(result?.problems ?? []), ...(run0?.problems ?? [])]
  return (
    <div className="run-python">
      {!fixedInput && <label className="run-input">
        Ввод (каждая строка — один ответ на input())
        <textarea value={input} onChange={(event) => setInput(event.target.value)} rows={3} spellCheck={false} />
      </label>}
      <button className="ghost-button small" onClick={run} disabled={busy}>
        {busy ? 'Запускаем…' : '▶ Запустить'}
      </button>
      {result && (
        <>
          <pre className="run-output" data-no-translate>{run0?.output || '(программа ничего не вывела)'}</pre>
          {problems.map((problem, index) => (
            <p key={index} className="inline-error">
              {problem.kind === 'error'
                ? <><span>Ошибка:</span> <code data-no-translate>{problem.detail}</code></>
                : PROBLEM_TEXT[problem.kind] ?? problem.kind}
            </p>
          ))}
        </>
      )}
    </div>
  )
}
