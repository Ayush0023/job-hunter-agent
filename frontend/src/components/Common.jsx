export function EmptyState({ icon: Icon, title, text, action }) {
  return (
    <div className="card empty">
      {Icon && <div className="icon"><Icon size={24} /></div>}
      <h3>{title}</h3>
      {text && <div className="muted" style={{ maxWidth: 420 }}>{text}</div>}
      {action}
    </div>
  )
}

export function Skeleton({ height = 20, width = '100%', style }) {
  return <div className="skeleton" style={{ height, width, ...style }} aria-hidden="true" />
}

export function SkeletonCards({ count = 3, height = 104 }) {
  return <div className="stack" aria-busy="true">{Array.from({ length: count }, (_, i) => <Skeleton key={i} height={height} style={{ borderRadius: 18 }} />)}</div>
}

export function Field({ label, hint, children, id }) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && <div className="muted small">{hint}</div>}
    </div>
  )
}

export function MatchBreakdown({ match }) {
  const rows = [
    ['Skills', match.skill_score],
    ['Meaning (AI embeddings)', match.semantic_score],
    ['Experience fit', match.experience_score],
  ]
  return (
    <div className="stack" style={{ gap: 10 }}>
      {rows.map(([label, v]) => (
        <div key={label}>
          <div className="row" style={{ justifyContent: 'space-between', fontSize: 13 }}>
            <span className="muted">{label}</span><span>{v == null ? 'n/a' : `${Math.round(v * 100)}%`}</span>
          </div>
          <div className="bar"><div style={{ width: `${(v ?? 0) * 100}%` }} /></div>
        </div>
      ))}
      <div className="muted small">{match.explanation}</div>
    </div>
  )
}

export function SkillChips({ have = [], missing = [], preferred = [], max = 8 }) {
  const shown = have.slice(0, max)
  return (
    <div className="chips">
      {shown.map((s) => <span key={s} className="chip">{s}</span>)}
      {have.length > max && <span className="chip">+{have.length - max}</span>}
      {missing.map((s) => <span key={s} className="chip miss">Missing: {s}</span>)}
      {preferred.map((s) => <span key={s} className="chip pref">Nice to have: {s}</span>)}
    </div>
  )
}
