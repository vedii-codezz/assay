/** The app's sidebar and which screen is shown: ?view=home|peers|valuation, with ?screen= for a saved screen. */
import { useEffect, useState } from 'react'
import { Logo } from '../ui.tsx'
import { Home } from './Home.tsx'
import { Link } from './parts.tsx'
import { PeerFinder } from './PeerFinder.tsx'
import { Valuation } from './Valuation.tsx'

const TITLES = { home: 'Home', peers: 'Peer Finder', valuation: 'Valuation' }

export function App() {
  const [search, setSearch] = useState(location.search)
  const [unsaved, setUnsaved] = useState(false)
  useEffect(() => {
    const back = () => setSearch(location.search)
    addEventListener('popstate', back)
    return () => removeEventListener('popstate', back)
  }, [])

  const go = (to: string) => {
    history.pushState(null, '', to)
    setSearch(location.search)
    scrollTo(0, 0)
  }

  const params = new URLSearchParams(search)
  const screen = Number(params.get('screen')) || null
  const asked = params.get('view')
  const view = asked === 'peers' || asked === 'valuation' ? asked : screen ? 'peers' : 'home'
  useEffect(() => { document.title = `${TITLES[view]} | ASSAY` }, [view])

  const item = (to: string, name: keyof typeof TITLES) => (
    <Link to={to} onGo={go} aria-current={view === name ? 'page' : undefined}
      className={`flex min-h-11 items-center ${view === name ? 'text-amber' : 'hover:text-amber'}`}>
      {TITLES[name]}
    </Link>
  )

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[13rem_minmax(0,1fr)]">
      <header className="border-line px-4 py-3 md:border-r md:py-6">
        <a href="/" className="flex min-h-11 items-center" aria-label="ASSAY home page"><Logo /></a>
        <nav aria-label="Screens" className="mt-2 flex flex-wrap gap-x-5 text-sm md:mt-8 md:flex-col">
          {item(location.pathname, 'home')}
          {item(view === 'valuation' && screen ? `?screen=${screen}` : '?view=peers', 'peers')}
          <span className="flex min-h-11 items-center text-[#8a8a8a]">Precedent Deals (not built yet)</span>
          {unsaved ? <span className="flex min-h-11 items-center text-[#8a8a8a]">Valuation (peers not saved yet)</span>
            : item(screen ? `?screen=${screen}&view=valuation` : '?view=valuation', 'valuation')}
        </nav>
      </header>
      <main className="min-w-0 px-4 py-6 lg:px-8">
        {view === 'home' ? <Home onGo={go} />
          : view === 'peers' ? (
            <PeerFinder id={screen} onOpen={(id) => go(`?screen=${id}`)}
              onValue={() => go(`?screen=${screen}&view=valuation`)} onUnsaved={setUnsaved} />
          )
          : screen ? <Valuation key={screen} id={screen} onGo={go} />
          : (
            <div className="max-w-3xl space-y-6">
              <h1 className="font-serif text-5xl">Valuation</h1>
              <div className="border border-line p-4 text-sm">
                <p>Valuation works from a saved screen. Make one in Peer Finder, or open one by its address.</p>
                <Link to="?view=peers" onGo={go} className="box-btn mt-3 !min-h-11">go to Peer Finder</Link>
              </div>
            </div>
          )}
      </main>
    </div>
  )
}
