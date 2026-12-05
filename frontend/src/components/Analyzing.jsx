import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'

const STEPS = [
  'Reading documents',
  'Extracting evidence with AI',
  'Verifying every quote against its source',
  'Detecting conflicts between documents',
  'Checking policy clauses',
  'Scoring confidence and sealing the audit trail',
]

// The backend does everything in one call, so the steps advance on a timer while we wait.
export default function Analyzing({ title = 'Auditing claim' }) {
  const [i, setI] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setI((x) => Math.min(x + 1, STEPS.length - 1)), 2600)
    return () => clearInterval(id)
  }, [])

  return (
    <motion.div className="overlay" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <div className="az">
        <div className="scanner">
          <i />
          <i />
          <i />
          <b />
        </div>
        <h3>{title}</h3>
        <ul>
          {STEPS.map((s, k) => (
            <li key={s} className={k < i ? 'done' : k === i ? 'now' : ''}>
              <span className="tick">{k < i ? '✓' : ''}</span>
              {s}
            </li>
          ))}
        </ul>
      </div>
    </motion.div>
  )
}
