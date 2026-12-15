import { scoreBand } from '../lib/format'

export default function ScoreRing({ score, size = 64, stroke = 6 }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const value = Math.max(0, Math.min(100, score ?? 0))
  const band = scoreBand(value)
  return (
    <div className="ring" style={{ width: size, height: size }} role="img" aria-label={`Match score ${Math.round(value)} out of 100, ${band.label}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--track)" strokeWidth={stroke} />
        <circle className="val" cx={size / 2} cy={size / 2} r={r} fill="none" stroke={band.color} strokeWidth={stroke}
          strokeLinecap="round" strokeDasharray={`${(c * value) / 100} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />
      </svg>
      <div className="num" style={{ fontSize: size * 0.27 }}>{Math.round(value)}</div>
    </div>
  )
}
