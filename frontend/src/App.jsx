import { useCallback, useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { getClaim, listClaims, verifyChain } from './api'
import DecisionView from './components/DecisionView.jsx'
import Sidebar from './components/Sidebar.jsx'
import UploadPanel from './components/UploadPanel.jsx'

const page = { initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -6 }, transition: { duration: 0.25 } }

export default function App() {
  const [claims, setClaims] = useState([])
  const [selected, setSelected] = useState(null) // null = "new claim" screen
  const [claim, setClaim] = useState(null)
  const [chain, setChain] = useState(null)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    try {
      const [c, v] = await Promise.all([listClaims(), verifyChain()])
      setClaims(c)
      setChain(v)
      setError('')
    } catch {
      setError('Cannot reach the backend. Is "python manage.py runserver" running on port 8000?')
    }
  }, [])

  useEffect(() => {
    refresh()
  }, [refresh])

  useEffect(() => {
    if (!selected) {
      setClaim(null)
      return
    }
    getClaim(selected).then(setClaim).catch((e) => setError(e.message))
  }, [selected])

  const done = async (id) => {
    await refresh()
    setSelected(id)
  }

  const updated = (c) => {
    setClaim(c)
    refresh()
  }

  return (
    <div className="app">
      <Sidebar claims={claims} selected={selected} onSelect={setSelected} onNew={() => setSelected(null)} chain={chain} onVerify={refresh} />
      <main className="main">
        {error && <div className="banner err">{error}</div>}
        <AnimatePresence mode="wait">
          {!selected ? (
            <motion.div key="new" {...page}>
              <UploadPanel onDone={done} />
            </motion.div>
          ) : claim ? (
            <motion.div key={`${claim.claim_id}-${claim.latest?.id ?? 0}`} {...page}>
              <DecisionView claim={claim} onUpdated={updated} onChain={refresh} />
            </motion.div>
          ) : null}
        </AnimatePresence>
      </main>
    </div>
  )
}