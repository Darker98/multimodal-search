import { useState } from 'react'
import UploadZone from './components/UploadZone'
import SearchBar from './components/SearchBar'
import ResultCard from './components/ResultCard'
import { search } from './api'

const TABS = ['Upload', 'Search']

export default function App() {
  const [tab, setTab] = useState('Upload')
  const [results, setResults] = useState([])
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState(null)

  async function handleSearch(query, topK, modality) {
    setSearching(true)
    setSearchError(null)
    try {
      const data = await search(query, topK, modality)
      setResults(data.results)
    } catch (e) {
      setSearchError(e.message)
      setResults([])
    } finally {
      setSearching(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 text-gray-100">
      <header className="border-b border-gray-800 px-6 py-4 flex items-center gap-3">
        <span className="text-xl font-semibold tracking-tight">Multimodal Search</span>
      </header>

      <div className="max-w-4xl mx-auto px-4 py-6">
        {/* Tabs */}
        <div className="flex gap-1 mb-8 bg-gray-900 rounded-lg p-1 w-fit">
          {TABS.map(t => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`px-5 py-2 rounded-md text-sm font-medium transition-colors ${
                tab === t
                  ? 'bg-indigo-600 text-white'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              {t}
            </button>
          ))}
        </div>

        {tab === 'Upload' && <UploadZone />}

        {tab === 'Search' && (
          <div className="space-y-6">
            <SearchBar onSearch={handleSearch} loading={searching} />

            {searchError && (
              <div className="text-red-400 text-sm bg-red-950 border border-red-800 rounded-lg px-4 py-3">
                {searchError}
              </div>
            )}

            {results.length > 0 && (
              <div className="space-y-4">
                <p className="text-sm text-gray-500">{results.length} results</p>
                {results.map(r => <ResultCard key={r.id} result={r} />)}
              </div>
            )}

            {!searching && results.length === 0 && !searchError && (
              <p className="text-gray-600 text-sm text-center py-12">
                Enter a query above to search across all ingested content.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
