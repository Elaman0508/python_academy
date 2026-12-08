import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../App'
import Avatar from '../components/Avatar'

const AVATAR_SIZE = 256

// Center-crops the picture to a square and shrinks it to 256×256 JPEG,
// so uploads stay small (~20–40 KB) whatever the phone camera produced.
async function resizeImage(file: File): Promise<string> {
  const url = URL.createObjectURL(file)
  try {
    const image = await new Promise<HTMLImageElement>((resolve, reject) => {
      const img = new Image()
      img.onload = () => resolve(img)
      img.onerror = () => reject(new Error('Не удалось открыть изображение'))
      img.src = url
    })
    const side = Math.min(image.naturalWidth, image.naturalHeight)
    const canvas = document.createElement('canvas')
    canvas.width = AVATAR_SIZE
    canvas.height = AVATAR_SIZE
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Браузер не поддерживает обработку изображений')
    context.drawImage(
      image,
      (image.naturalWidth - side) / 2,
      (image.naturalHeight - side) / 2,
      side,
      side,
      0,
      0,
      AVATAR_SIZE,
      AVATAR_SIZE,
    )
    return canvas.toDataURL('image/jpeg', 0.85)
  } finally {
    URL.revokeObjectURL(url)
  }
}

function PhotoSection() {
  const { user, refresh } = useApp()
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const onFile = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    if (!file.type.startsWith('image/')) {
      setError('Выберите файл изображения')
      return
    }
    setBusy(true)
    setError('')
    try {
      await api.uploadAvatar(await resizeImage(file))
      await refresh()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const remove = async () => {
    setBusy(true)
    setError('')
    try {
      await api.deleteAvatar()
      await refresh()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="photo-section">
      <Avatar name={user.display_name} url={user.avatar_url} size="xl" />
      <div className="photo-actions">
        <input ref={input} type="file" accept="image/*" hidden onChange={onFile} />
        <button type="button" className="primary-button small" disabled={busy} onClick={() => input.current?.click()}>
          {busy ? 'Загружаем…' : user.avatar_url ? 'Сменить фото' : 'Загрузить фото'}
        </button>
        {user.avatar_url && (
          <button type="button" className="ghost-button small" disabled={busy} onClick={remove}>
            Удалить фото
          </button>
        )}
        <small className="muted">JPG, PNG или WebP. Фото обрежется до квадрата.</small>
        {error && <div className="inline-error">{error}</div>}
      </div>
    </div>
  )
}

function ProfileForm() {
  const { user, refresh } = useApp()
  const [firstName, setFirstName] = useState(user.first_name)
  const [lastName, setLastName] = useState(user.last_name)
  const [bio, setBio] = useState(user.bio)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    setDone(false)
    try {
      await api.updateProfile({ first_name: firstName, last_name: lastName, bio })
      await refresh()
      setDone(true)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={submit}>
      <div className="name-row">
        <label>
          Имя
          <input value={firstName} onChange={(e) => setFirstName(e.target.value)} maxLength={60} required />
        </label>
        <label>
          Фамилия
          <input value={lastName} onChange={(e) => setLastName(e.target.value)} maxLength={60} />
        </label>
      </div>
      <label>
        О себе
        <textarea value={bio} onChange={(e) => setBio(e.target.value)} maxLength={300} rows={3} placeholder="Например: учусь в 9 классе, хочу делать сайты" />
      </label>
      {error && <div className="inline-error">{error}</div>}
      {done && <div className="inline-success">Профиль сохранён.</div>}
      <button className="primary-button full" disabled={loading}>
        {loading ? 'Сохраняем…' : 'Сохранить'}
      </button>
    </form>
  )
}

function PasswordForm() {
  const [oldPassword, setOldPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [newPassword2, setNewPassword2] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setDone(false)
    if (newPassword !== newPassword2) {
      setError('Новые пароли не совпадают')
      return
    }
    setLoading(true)
    try {
      await api.changePassword(oldPassword, newPassword)
      setOldPassword('')
      setNewPassword('')
      setNewPassword2('')
      setDone(true)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={submit}>
      <label>
        Текущий пароль
        <input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} autoComplete="current-password" required />
      </label>
      <label>
        Новый пароль
        <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} autoComplete="new-password" minLength={8} required />
      </label>
      <label>
        Повторите новый пароль
        <input type="password" value={newPassword2} onChange={(e) => setNewPassword2(e.target.value)} autoComplete="new-password" minLength={8} required />
      </label>
      {error && <div className="inline-error">{error}</div>}
      {done && <div className="inline-success">Пароль изменён.</div>}
      <button className="ghost-button full" disabled={loading}>
        {loading ? 'Сохраняем…' : 'Сменить пароль'}
      </button>
    </form>
  )
}

export default function AccountPage() {
  const { user } = useApp()
  if (!user.is_authenticated) return <Navigate to="/login" replace />

  return (
    <div className="page profile-page">
      <section className="section-head no-eyebrow">
        <div>
          <h1>Мой профиль</h1>
          <p>@{user.username} · так вас видят в рейтинге и у учителя.</p>
        </div>
        {user.id && <Link to={`/students/${user.id}`} className="ghost-button">Мой публичный профиль →</Link>}
      </section>
      <div className="profile-grid">
        <section className="panel profile-card">
          <PhotoSection />
          <ProfileForm />
        </section>
        <section className="panel profile-card">
          <h2>Пароль</h2>
          <p className="muted">Если учитель выдал вам временный пароль, замените его на свой.</p>
          <PasswordForm />
        </section>
      </div>
    </div>
  )
}
