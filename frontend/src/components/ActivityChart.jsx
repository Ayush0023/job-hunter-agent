export default function ActivityChart({ days }) {
  const max = Math.max(1, ...days.map((d) => d.applied))
  return (
    <div className="chart" role="img" aria-label={`Applications sent per day for the last ${days.length} days`}>
      {days.map((d) => {
        const date = new Date(d.date + 'T00:00:00')
        return (
          <div key={d.date} className="col" title={`${date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}: ${d.applied}`}>
            <div className={`barv ${d.applied ? '' : 'zero'}`} style={{ height: `${(d.applied / max) * 85}%` }} />
            <span className="muted" style={{ fontSize: 10 }}>{date.getDate()}</span>
          </div>
        )
      })}
    </div>
  )
}
