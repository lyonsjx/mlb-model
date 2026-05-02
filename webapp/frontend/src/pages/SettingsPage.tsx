import { useEffect, useState } from 'react'
import { Save, ShieldCheck } from 'lucide-react'
import { apiFetch } from '../lib/api'
import type { PreferencesPayload } from '../types/dashboard'

export default function SettingsPage({
  preferencesPayload,
  onRefresh,
}: {
  preferencesPayload: PreferencesPayload | null
  onRefresh: () => Promise<void>
}) {
  const [selectedBooks, setSelectedBooks] = useState<string[]>([])
  const [hideUnpreferred, setHideUnpreferred] = useState(false)
  const [minEdge, setMinEdge] = useState(3)
  const [minProbability, setMinProbability] = useState(55)
  const [message, setMessage] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  useEffect(() => {
    if (!preferencesPayload) return
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSelectedBooks(preferencesPayload.preferences.preferred_sportsbooks ?? [])
    setHideUnpreferred(preferencesPayload.preferences.hide_unpreferred_books ?? false)
    setMinEdge(preferencesPayload.preferences.min_edge_pct ?? 3)
    setMinProbability(preferencesPayload.preferences.min_probability_pct ?? 55)
  }, [preferencesPayload])

  function toggleBook(book: string) {
    setSelectedBooks((current) =>
      current.includes(book) ? current.filter((item) => item !== book) : [...current, book],
    )
  }

  async function savePreferences() {
    setIsSaving(true)
    setMessage(null)
    try {
      const response = await apiFetch('/api/preferences', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          preferred_sportsbooks: selectedBooks,
          hide_unpreferred_books: hideUnpreferred,
          min_edge_pct: minEdge,
          min_probability_pct: minProbability,
        }),
      })
      if (!response.ok) {
        throw new Error(`Save preferences failed with ${response.status}`)
      }
      setMessage('Preferences saved.')
      await onRefresh()
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Unknown preference save error')
    } finally {
      setIsSaving(false)
    }
  }

  const availableBooks = preferencesPayload?.available_sportsbooks ?? []

  return (
    <>
      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>User Preferences</h2>
            <p>Control preferred sportsbooks and default recommendation filters for this login.</p>
          </div>
          <button className="primary-button" onClick={savePreferences} disabled={isSaving}>
            <Save size={16} />
            {isSaving ? 'Saving...' : 'Save preferences'}
          </button>
        </div>

        {message ? <p className="action-message">{message}</p> : null}

        <div className="filter-grid">
          <label className="filter-control">
            <span>Default minimum edge %</span>
            <input type="number" step="0.5" value={minEdge} onChange={(event) => setMinEdge(Number(event.target.value))} />
          </label>
          <label className="filter-control">
            <span>Default minimum model probability %</span>
            <input type="number" step="1" value={minProbability} onChange={(event) => setMinProbability(Number(event.target.value))} />
          </label>
          <label className="filter-control checkbox-control">
            <span>Only show preferred books</span>
            <input type="checkbox" checked={hideUnpreferred} onChange={(event) => setHideUnpreferred(event.target.checked)} />
          </label>
        </div>

        <div className="book-chip-grid">
          {availableBooks.map((book) => (
            <button
              key={book}
              className={selectedBooks.includes(book) ? 'book-chip is-selected' : 'book-chip'}
              onClick={() => toggleBook(book)}
            >
              {book}
            </button>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>Password Management</h2>
            <p>{preferencesPayload?.password_management ?? 'Dashboard passwords are controlled by Railway environment variables.'}</p>
          </div>
          <span className="status-badge warn"><ShieldCheck size={14} /> Railway env</span>
        </div>
      </section>
    </>
  )
}
