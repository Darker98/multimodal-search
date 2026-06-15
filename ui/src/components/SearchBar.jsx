import { useState } from 'react'

const MODALITIES = [
  { value: '', label: 'All' },
  { value: 'text', label: 'Text' },
  { value: 'audio', label: 'Audio' },
  { value: 'video', label: 'Video' },
]

export default function SearchBar({ onSearch, loading }) {
  const [query, setQuery] = useState('')
  const [modality, setModality] = useState('')
  const [topK, setTopK] = useState(5)

  function handleSubmit(e) {
    e.preventDefault()
    if (query.trim()) onSearch(query.trim(), topK, modality || null)
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3">
      <div className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="Search your content…"
          className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-4 py-2.5 text-gray-100 placeholder-gray-500 focus:outline-none focus:border-indigo-500 text-sm"
        />
        <button
          type="submit"
          disabled={loading || !query.trim()}
          className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed px-5 py-2.5 rounded-lg text-sm font-medium transition-colors"
        >
          {loading ? 'Searching…' : 'Search'}
        </button>
      </div>

      <div className="flex items-center gap-4 text-sm">
        <div className="flex gap-1">
          {MODALITIES.map(m => (
            <button
              key={m.value}
              type="button"
              onClick={() => setModality(m.value)}
              className={`px-3 py-1 rounded-md transition-colors ${
                modality === m.value
                  ? 'bg-gray-700 text-white'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 ml-auto text-gray-400">
          <label htmlFor="topk">Results</label>
          <select
            id="topk"
            value={topK}
            onChange={e => setTopK(Number(e.target.value))}
            className="bg-gray-900 border border-gray-700 rounded px-2 py-1 text-gray-200 text-sm focus:outline-none"
          >
            {[3, 5, 10, 20].map(n => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
      </div>
    </form>
  )
}
