import type { CheckResult, TaskChecks } from '../types'

const BOOT_TIMEOUT = 90_000
const RUN_TIMEOUT = 6_000

let worker: Worker | null = null
let nextId = 1
let queue: Promise<unknown> = Promise.resolve()

function failed(kind: 'timeout' | 'load', detail?: string): CheckResult {
  return { manual: false, passed: false, cases: [], problems: [{ kind, detail }] }
}

function call(message: Record<string, unknown>, timeout: number): Promise<CheckResult | null> {
  worker ??= new Worker(new URL('./runner.worker.ts', import.meta.url), { type: 'module' })
  const current = worker
  const id = nextId++
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(() => {
      current.terminate()
      if (worker === current) worker = null
      reject(new Error('timeout'))
    }, timeout)
    const onMessage = (event: MessageEvent) => {
      if (event.data.id !== id) return
      window.clearTimeout(timer)
      current.removeEventListener('message', onMessage)
      if (event.data.error) reject(new Error(event.data.error))
      else resolve(event.data.result)
    }
    current.addEventListener('message', onMessage)
    current.postMessage({ id, ...message })
  })
}

async function runNow(code: string, checks: TaskChecks, lang: string): Promise<CheckResult> {
  try {
    await call({ type: 'boot' }, BOOT_TIMEOUT)
  } catch (error) {
    return failed('load', (error as Error).message)
  }
  try {
    return (await call({ type: 'check', code, checks, lang }, RUN_TIMEOUT)) as CheckResult
  } catch (error) {
    const message = (error as Error).message
    return message === 'timeout' ? failed('timeout') : failed('load', message)
  }
}

/** Check code against a task's examples; calls run one after another. */
export function checkCode(code: string, checks: TaskChecks, lang: string): Promise<CheckResult> {
  if (checks.manual) return Promise.resolve({ manual: true, passed: null, cases: [], problems: [] })
  const result = queue.then(() => runNow(code, checks, lang))
  queue = result.catch(() => undefined)
  return result
}
