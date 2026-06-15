import { useState, useRef } from 'react'
import { ingestFile } from '../api'

const STATUS_STYLES = {
  uploading: 'text-blue-400',
  queued:    'text-green-400',
  error:     'text-red-400',
}

export default function UploadZone() {
  const [files, setFiles] = useState([])
  const [dragging, setDragging] = useState(false)
  const inputRef = useRef()

  async function handleFiles(fileList) {
    const incoming = Array.from(fileList).map(f => ({
      id: Math.random().toString(36).slice(2),
      name: f.name,
      status: 'uploading',
      message: '',
      file: f,
    }))
    setFiles(prev => [...incoming, ...prev])

    for (const entry of incoming) {
      try {
        const res = await ingestFile(entry.file)
        setFiles(prev => prev.map(f =>
          f.id === entry.id
            ? { ...f, status: 'queued', message: `${res.modality} · ${res.file_id.slice(0, 8)}` }
            : f
        ))
      } catch (e) {
        setFiles(prev => prev.map(f =>
          f.id === entry.id ? { ...f, status: 'error', message: e.message } : f
        ))
      }
    }
  }

  function onDrop(e) {
    e.preventDefault()
    setDragging(false)
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files)
  }

  return (
    <div className="space-y-4">
      <div
        onDragOver={e => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current.click()}
        className={`border-2 border-dashed rounded-xl p-12 text-center cursor-pointer transition-colors ${
          dragging
            ? 'border-indigo-500 bg-indigo-950'
            : 'border-gray-700 hover:border-gray-500 bg-gray-900'
        }`}
      >
        <p className="text-3xl mb-3">📁</p>
        <p className="text-gray-300 font-medium">Drop files here or click to browse</p>
        <p className="text-gray-500 text-sm mt-1">Supports .txt, .mp3, .wav, .mp4, .mov and more</p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".txt,.md,.mp3,.wav,.ogg,.flac,.m4a,.mp4,.mov,.avi,.mkv,.webm"
          className="hidden"
          onChange={e => handleFiles(e.target.files)}
        />
      </div>

      {files.length > 0 && (
        <ul className="space-y-2">
          {files.map(f => (
            <li key={f.id} className="flex items-center gap-3 bg-gray-900 rounded-lg px-4 py-3 text-sm">
              <span className="flex-1 truncate text-gray-200">{f.name}</span>
              <span className={STATUS_STYLES[f.status] || 'text-gray-400'}>
                {f.status === 'uploading' ? 'Uploading…' : f.status === 'queued' ? `Queued · ${f.message}` : `Error: ${f.message}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
