import { useEffect, useState } from 'react'
import { animate, motion } from 'framer-motion'

const R = 84
const C = 2 * Math.PI * R

export default function ConfidenceRing({ value, color }) {
  const [n, setN] = useState(0)
  useEffect(() => {
    const c = animate(0, value * 100, { duration: 1.2, ease: 'easeOut', onUpdate: setN })
    return () => c.stop()
  }, [value])

  return (
    <div className="ring" style={{ '--c': color }}>
      <svg viewBox="0 0 200 200" width="200" height="200">
        {Array.from({ length: 60 }).map((_, i) => (
          <line key={i} x1="100" y1="2" x2="100" y2={i % 5 === 0 ? 8 : 5} stroke="#2a2a2d" strokeWidth="1" transform={`rotate(${i * 6} 100 100)`} />
        ))}
        <circle cx="100" cy="100" r={R} fill="none" stroke="#232326" strokeWidth="3" />
        <motion.circle
          cx="100"
          cy="100"
          r={R}
          fill="none"
          stroke={color}
          strokeWidth="3"
          strokeLinecap="butt"
          strokeDasharray={C}
          initial={{ strokeDashoffset: C }}
          animate={{ strokeDashoffset: C * (1 - value) }}
          transition={{ duration: 1.2, ease: [0.2, 0.8, 0.2, 1] }}
          transform="rotate(-90 100 100)"
        />
      </svg>
      <div className="ring-c">
        <b>
          {Math.round(n)}
          <small>%</small>
        </b>
        <span>confidence</span>
      </div>
    </div>
  )
}