interface AvatarProps {
  name: string
  url?: string | null
  size?: 'small' | 'huge' | 'xl' | ''
  className?: string
}

export default function Avatar({ name, url, size = '', className = 'avatar' }: AvatarProps) {
  const classes = [className, size, url ? 'has-photo' : ''].filter(Boolean).join(' ')
  return (
    <span className={classes}>
      {url ? <img src={url} alt={name} loading="lazy" /> : name.charAt(0).toUpperCase()}
    </span>
  )
}
