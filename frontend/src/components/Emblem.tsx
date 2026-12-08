import { useId } from 'react'
import type { Rank } from '../types'

/* Game-style emblems drawn in SVG: rank shields and tiered achievement medals. */

const RANK_COLORS: Record<string, [string, string]> = {
  bronze: ['#8a5228', '#e09a5b'],
  silver: ['#6f7b8c', '#e3e9f2'],
  gold: ['#a8761a', '#ffd970'],
  platinum: ['#1f8f86', '#7ff0e2'],
  diamond: ['#2f5fd0', '#9cc6ff'],
  master: ['#6a33c9', '#d3b0ff'],
  grandmaster: ['#b0213f', '#ff9a7a'],
}

const TIER_COLORS: [string, string][] = [
  ['#2a3145', '#4a536b'], // locked
  ['#8a5228', '#e09a5b'], // bronze
  ['#6f7b8c', '#e3e9f2'], // silver
  ['#a8761a', '#ffd970'], // gold
]

const GLYPHS: Record<string, string> = {
  stages: 'M8 20V4M8 4h9l-2.2 3.5L17 11H8',
  perfect: 'M12 5a7 7 0 1 0 0 14a7 7 0 1 0 0-14M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6M12 2v4M12 18v4M2 12h4M18 12h4',
  first_try: 'M12 3l7 3v5c0 4.4-3 7.8-7 9.8C8 18.8 5 15.4 5 11V6zM9 11.5l2.2 2.2L15.5 9',
  speed: 'M13.5 2.5L5 13.5h6.5l-1 8 8.5-11h-6.5z',
  streak: 'M12 3c.8 3.5 5 5.2 5 10a5 5 0 0 1-10 0c0-2.6 1.5-3.9 2.2-6.2.9 1.2 1.8 1.8 2.8 2C12.4 7 12.3 5 12 3z',
  daily: 'M9.5 18h5M10.5 21h3M12 3a6 6 0 0 0-3.6 10.8c.7.6 1.1 1.3 1.1 2.2h5c0-.9.4-1.6 1.1-2.2A6 6 0 0 0 12 3z',
  duels: 'M5 4l10 10M5 4h3.5M5 4v3.5M19 4L9 14M19 4h-3.5M19 4v3.5M7 15l-3 3M17 15l3 3M6 13l5 5M18 13l-5 5',
  wins: 'M4 8.5l4 3.5 4-6.5 4 6.5 4-3.5-1.6 9.5H5.6zM5.6 20.5h12.8',
  grind: 'M3 20l6.5-11 3.5 6 2.5-3.5L21 20zM9.5 9l1.5 2.5',
}

const ROMAN = ['', 'I', 'II', 'III']

export function AchievementEmblem({ code, tier, size = 44 }: { code: string; tier: number; size?: number }) {
  const id = useId().replace(/:/g, '')
  const [dark, light] = TIER_COLORS[tier] ?? TIER_COLORS[0]
  const locked = tier === 0
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" className={`emblem${locked ? ' locked' : ''}`} aria-hidden="true">
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor={light} />
          <stop offset="1" stopColor={dark} />
        </linearGradient>
      </defs>
      <path d="M24 2l19 11v22L24 46 5 35V13z" fill={`url(#g${id})`} />
      <path d="M24 6.5l15 8.7v17.6L24 41.5 9 32.8V15.2z" fill="#0d1222" opacity={locked ? 0.75 : 0.82} />
      <g transform="translate(12 10.5)" fill="none" stroke={locked ? '#59627a' : light} strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
        <path d={GLYPHS[code] ?? GLYPHS.stages} />
      </g>
      {tier > 0 && (
        <text x="24" y="40" textAnchor="middle" fontSize="6.5" fontWeight="800" fill={light} letterSpacing="0.5">
          {ROMAN[tier]}
        </text>
      )}
    </svg>
  )
}

export function RankEmblem({ rank, size = 40 }: { rank: Rank; size?: number }) {
  const id = useId().replace(/:/g, '')
  const [dark, light] = RANK_COLORS[rank.code] ?? RANK_COLORS.bronze
  const high = rank.code === 'master' || rank.code === 'grandmaster'
  const pips = rank.division === 'I' ? 3 : rank.division === 'II' ? 2 : rank.division === 'III' ? 1 : 0
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" className="emblem rank-emblem" aria-label={rank.title}>
      <defs>
        <linearGradient id={`r${id}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={light} />
          <stop offset="1" stopColor={dark} />
        </linearGradient>
      </defs>
      {high && (
        <path d="M6 14L1 9l2 12 6 6zM42 14l5-5-2 12-6 6z" fill={`url(#r${id})`} opacity="0.85" />
      )}
      <path d="M24 3l16 6v13c0 10-7 18-16 23C15 40 8 32 8 22V9z" fill={`url(#r${id})`} />
      <path d="M24 7.5l12 4.5v10c0 7.8-5.2 14.2-12 18.3-6.8-4.1-12-10.5-12-18.3V12z" fill="#0d1222" opacity="0.8" />
      {rank.code === 'grandmaster' ? (
        <path d="M15 27l3-9 6 5 6-5 3 9z" fill={light} />
      ) : (
        Array.from({ length: pips }).map((_, index) => (
          <path
            key={index}
            d={`M16 ${32 - index * 6}l8-5 8 5`}
            fill="none"
            stroke={light}
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        ))
      )}
    </svg>
  )
}
