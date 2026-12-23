import { Fragment } from 'react'
import type { CheckProblem, CheckResult } from '../types'

const LABELS: Record<CheckProblem['kind'], string> = {
  input: 'Программа просит ввод больше раз, чем есть в примере.',
  error: 'Ошибка при запуске:',
  output: 'Ожидался вывод:',
  missing: 'В выводе не найдено:',
  absent: 'В выводе не должно быть:',
  lines: 'Слишком мало строк вывода. Нужно не меньше:',
  file_missing: 'Файл не создан:',
  file_text: 'В файле не найдено:',
  code: 'В коде нужно использовать:',
  timeout: 'Программа работает слишком долго. Возможно, цикл никогда не заканчивается.',
  load: 'Не удалось запустить Python в браузере. Проверьте интернет и попробуйте ещё раз.',
}

function Problem({ problem }: { problem: CheckProblem }) {
  const multiline = problem.kind === 'output' || problem.kind === 'error'
  return (
    <li>
      <span>{LABELS[problem.kind]}</span>
      {problem.detail && problem.kind !== 'load' && (multiline
        ? <pre data-no-translate>{problem.detail}</pre>
        : <> <code data-no-translate>{problem.detail}</code></>)}
    </li>
  )
}

export function autoCheckSummary(result: CheckResult) {
  if (result.manual) return 'Это задание проверяет только учитель'
  if (result.passed) return 'Автопроверка пройдена'
  const ok = result.cases.filter((item) => item.ok).length
  return result.cases.length && !result.problems.length
    ? `Автопроверка: пройдено ${ok} из ${result.cases.length}`
    : 'Автопроверка не пройдена'
}

export default function AutoCheckReport({ result, compact = false }: { result: CheckResult; compact?: boolean }) {
  const state = result.manual ? 'manual' : result.passed ? 'ok' : 'bad'
  return (
    <div className={`autocheck ${state}`}>
      <strong className="autocheck-title">
        {`${state === 'ok' ? '✓ ' : state === 'bad' ? '✕ ' : ''}${autoCheckSummary(result)}`}
      </strong>
      {result.problems.length > 0 && (
        <ul className="autocheck-problems">
          {result.problems.map((problem, index) => <Problem key={index} problem={problem} />)}
        </ul>
      )}
      {result.cases.map((item, index) => (compact && item.ok ? null : (
        <div key={index} className={`autocheck-case ${item.ok ? 'ok' : 'bad'}`}>
          <div className="autocheck-case-head">
            <span>{`${item.ok ? '✓' : '✕'} Пример ${index + 1}`}</span>
            {item.input.length > 0 && (
              <span className="muted">
                Ввод:{' '}
                {item.input.slice(0, 6).map((line, n) => (
                  <Fragment key={n}><code data-no-translate>{line || '⏎'}</code> </Fragment>
                ))}
                {item.input.length > 6 && '…'}
              </span>
            )}
          </div>
          {!item.ok && (
            <>
              <span className="muted small">Вывод программы:</span>
              <pre data-no-translate>{item.output.trimEnd() || ' '}</pre>
              <ul className="autocheck-problems">
                {item.problems.map((problem, n) => <Problem key={n} problem={problem} />)}
              </ul>
            </>
          )}
        </div>
      )))}
    </div>
  )
}
