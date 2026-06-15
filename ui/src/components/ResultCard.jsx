const MODALITY_BADGE = {
  text:  'bg-blue-900 text-blue-300',
  audio: 'bg-green-900 text-green-300',
  video: 'bg-purple-900 text-purple-300',
}

function formatTime(sec) {
  if (sec == null) return null
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60).toString().padStart(2, '0')
  return `${m}:${s}`
}

function Timestamp({ start, end }) {
  const s = formatTime(start)
  const e = formatTime(end)
  if (!s) return null
  return (
    <span className="text-xs text-gray-500">
      {s}{e && e !== s ? ` – ${e}` : ''}
    </span>
  )
}

function Snippet({ text, label }) {
  if (!text) return null
  return (
    <div className="mt-2">
      {label && <span className="text-xs text-gray-500 uppercase tracking-wide mr-2">{label}</span>}
      <span className="text-sm text-gray-300 line-clamp-3">{text}</span>
    </div>
  )
}

export default function ResultCard({ result }) {
  const { modality, similarity, content, transcript, caption, start_sec, end_sec, file_url, file_path } = result
  const filename = file_path.split('/').pop()
  const mediaUrl = file_url
    ? (start_sec != null ? `${file_url}#t=${Math.floor(start_sec)}` : file_url)
    : null

  return (
    <div className="bg-gray-900 border border-gray-800 rounded-xl p-4 space-y-3">
      {/* Header */}
      <div className="flex items-center gap-2 flex-wrap">
        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${MODALITY_BADGE[modality] || 'bg-gray-700 text-gray-300'}`}>
          {modality}
        </span>
        <span className="text-xs text-gray-500 font-mono truncate flex-1">{filename}</span>
        <Timestamp start={start_sec} end={end_sec} />
        <span className="text-xs text-gray-500 ml-auto">
          {(similarity * 100).toFixed(1)}% match
        </span>
      </div>

      {/* Content */}
      {modality === 'text' && <Snippet text={content} />}
      {modality === 'audio' && <Snippet text={transcript} label="transcript" />}
      {modality === 'video' && (
        <>
          {caption && <Snippet text={caption} label="caption" />}
          {transcript && <Snippet text={transcript} label="transcript" />}
        </>
      )}

      {/* Media players */}
      {modality === 'audio' && mediaUrl && (
        <audio
          controls
          src={mediaUrl}
          className="w-full h-8 mt-2"
          style={{ colorScheme: 'dark' }}
        />
      )}
      {modality === 'video' && mediaUrl && (
        <video
          controls
          src={mediaUrl}
          className="w-full rounded-lg mt-2 max-h-48 bg-black"
        />
      )}
      {modality === 'text' && file_url && (
        <a
          href={file_url}
          target="_blank"
          rel="noreferrer"
          className="inline-block text-xs text-indigo-400 hover:text-indigo-300 mt-1"
        >
          Download file ↗
        </a>
      )}
    </div>
  )
}
