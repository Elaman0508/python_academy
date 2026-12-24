import { useEffect, useRef } from 'react'

type TelegramUser = Record<string, unknown>

declare global {
  interface Window {
    onTelegramAuth?: (user: TelegramUser) => void
  }
}

// Telegram's official Login Widget. It needs the bot's domain set in @BotFather (/setdomain).
export default function TelegramLogin({ bot, onAuth }: { bot: string; onAuth: (user: TelegramUser) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const callback = useRef(onAuth)
  callback.current = onAuth

  useEffect(() => {
    const node = box.current
    if (!node || !bot) return
    window.onTelegramAuth = (user) => callback.current(user)
    const script = document.createElement('script')
    script.async = true
    script.src = 'https://telegram.org/js/telegram-widget.js?22'
    script.setAttribute('data-telegram-login', bot)
    script.setAttribute('data-size', 'large')
    script.setAttribute('data-radius', '10')
    script.setAttribute('data-request-access', 'write')
    script.setAttribute('data-onauth', 'onTelegramAuth(user)')
    node.replaceChildren(script)
    return () => {
      node.replaceChildren()
      delete window.onTelegramAuth
    }
  }, [bot])

  return <div ref={box} className="telegram-login" data-no-translate />
}
