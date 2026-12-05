export const DECISION = {
  APPROVE: { label: 'Approve', color: '#8a9b7e' },
  DENY: { label: 'Deny', color: '#b5604f' },
  ESCALATE: { label: 'Manual review', color: '#c8a96a' },
}

export const pct = (v) => (v == null || Number.isNaN(Number(v)) ? '—' : `${Math.round(Number(v) * 100)}%`)

export const pretty = (s) => String(s ?? '').replace(/_/g, ' ')