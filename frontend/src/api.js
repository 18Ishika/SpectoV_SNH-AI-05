const BASE = import.meta.env.VITE_API_URL || '/api'

async function req(path, opts = {}) {
  const res = await fetch(BASE + path, opts)
  let body = null
  try {
    body = await res.json()
  } catch {
    /* empty body */
  }
  if (!res.ok) throw new Error((body && body.error) || `Request failed (${res.status})`)
  return body
}

export const listClaims = () => req('/claims/')
export const getClaim = (id) => req(`/claims/${encodeURIComponent(id)}/`)
export const analyze = (id) => req(`/claims/${encodeURIComponent(id)}/analyze/`, { method: 'POST' })
export const verifyChain = () => req('/audit/verify/')

export const createClaim = ({ claimId, title, files }) => {
  const fd = new FormData()
  if (claimId) fd.append('claim_id', claimId)
  if (title) fd.append('title', title)
  files.forEach((f) => fd.append('files', f))
  return req('/claims/', { method: 'POST', body: fd })
}

export const recordOutcome = (id, actual, note) =>
  req(`/claims/${encodeURIComponent(id)}/outcome/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ actual, note }),
  })

export const getFeedback = () => req('/feedback/')