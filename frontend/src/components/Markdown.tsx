import type { ReactNode } from 'react'

/**
 * Small Markdown subset used by the lessons: headings, quotes, lists,
 * fenced code, inline code and bold. Builds React elements only, so lesson
 * text can never inject HTML.
 */
function inline(text: string): ReactNode[] {
  return text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).map((part, index) => {
    if (part.length > 2 && part.startsWith('`') && part.endsWith('`')) return <code key={index}>{part.slice(1, -1)}</code>
    if (part.length > 4 && part.startsWith('**') && part.endsWith('**')) return <strong key={index}>{part.slice(2, -2)}</strong>
    return part
  })
}

const BULLET = /^\s*[-*]\s+/
const NUMBER = /^\s*\d+[.)]\s+/
const BLOCK_START = /^(\s*```|#{1,6}\s|>|\s*[-*]\s+|\s*\d+[.)]\s+)/

export default function Markdown({ text }: { text: string }) {
  const lines = text.replace(/\r\n/g, '\n').split('\n')
  const blocks: ReactNode[] = []
  let i = 0

  const takeWhile = (test: (line: string) => boolean) => {
    const taken: string[] = []
    while (i < lines.length && test(lines[i])) taken.push(lines[i++])
    return taken
  }

  while (i < lines.length) {
    const line = lines[i]
    const key = blocks.length
    const heading = line.match(/^(#{1,6})\s+(.*)$/)

    if (!line.trim()) {
      i += 1
    } else if (line.trim().startsWith('```')) {
      const isOutput = line.trim() === '```text'
      i += 1
      const code = takeWhile((item) => !item.trim().startsWith('```'))
      i += 1
      blocks.push(<pre key={key} className={isOutput ? 'prose-output' : undefined}><code>{code.join('\n')}</code></pre>)
    } else if (heading) {
      i += 1
      blocks.push(heading[1].length <= 2
        ? <h3 key={key}>{inline(heading[2])}</h3>
        : <h4 key={key}>{inline(heading[2])}</h4>)
    } else if (line.startsWith('>')) {
      const quote = takeWhile((item) => item.startsWith('>')).map((item) => item.replace(/^>\s?/, ''))
      blocks.push(<blockquote key={key}>{inline(quote.join(' '))}</blockquote>)
    } else if (BULLET.test(line)) {
      const items = takeWhile((item) => BULLET.test(item))
      blocks.push(<ul key={key}>{items.map((item, n) => <li key={n}>{inline(item.replace(BULLET, ''))}</li>)}</ul>)
    } else if (NUMBER.test(line)) {
      const items = takeWhile((item) => NUMBER.test(item))
      blocks.push(<ol key={key}>{items.map((item, n) => <li key={n}>{inline(item.replace(NUMBER, ''))}</li>)}</ol>)
    } else {
      i += 1
      const rest = takeWhile((item) => Boolean(item.trim()) && !BLOCK_START.test(item))
      blocks.push(<p key={key}>{inline([line, ...rest].join(' '))}</p>)
    }
  }

  return <div className="prose" data-no-translate>{blocks}</div>
}
