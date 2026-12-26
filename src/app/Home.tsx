import { Link, Failed, Loading, SampleNote, useLoad } from './parts.tsx'
import { listScreens } from './sample.ts'

export function Home({ onGo }: { onGo: (to: string) => void }) {
  const { data, error, retry } = useLoad(listScreens)
  return (
    <div className="max-w-5xl space-y-6">
      <SampleNote>These examples can’t be opened. The API can’t list your saved screens yet; “New screen” opens the real Peer Finder.</SampleNote>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="font-serif text-5xl">Home</h1>
        <Link to="?view=peers" onGo={onGo} className="box-btn">New screen</Link>
      </div>
      <section aria-labelledby="saved">
        <h2 id="saved" className="mb-3 font-serif text-3xl">Saved screens</h2>
        {error ? <Failed message={error} onRetry={retry} />
          : !data ? <Loading />
          : !data.items.length ? <p className="border border-line p-4 text-sm text-soft">No saved screens yet. Start one with “New screen”.</p>
          : (
            <ul className="grid gap-3 lg:grid-cols-2">
              {data.items.map((s) => (
                <li key={s.id} className="border border-[#333] bg-panel p-4">
                  <span className="block text-lg break-words">{s.name}</span>
                  <span className="block text-sm text-soft">Valuing {s.subject_name}</span>
                  <span className="mt-3 flex flex-wrap gap-x-5 text-sm text-soft">
                    <span>{s.peer_count ? `${s.peer_count} peers` : 'No peers yet'}</span>
                    <span>as of {s.as_of_date}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
      </section>
    </div>
  )
}
