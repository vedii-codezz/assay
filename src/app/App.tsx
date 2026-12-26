/** The app's sidebar and which screen is shown: ?view=home|new|peers|deals|valuation, with ?screen= for a saved screen. */
import { useEffect, useState } from 'react'
import { Logo } from '../ui.tsx'
import { Home } from './Home.tsx'
import { Link } from './parts.tsx'
import { PeerFinder } from './PeerFinder.tsx'
import { PrecedentDeals } from './PrecedentDeals.tsx'
import { Valuation } from './Valuation.tsx'

const TITLES = { home: 'Home', peers: 'Peer Finder', deals: 'Precedent Deals', valuation: 'Valuation' }
const PAGE_TITLES = { ...TITLES, new: 'New screen' }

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
  const view = asked === 'new' || asked === 'peers' || asked === 'deals' || asked === 'valuation' ? asked : screen ? 'peers' : 'home'
  useEffect(() => { document.title = `${PAGE_TITLES[view]} | ASSAY` }, [view])
  // the sidebar goes back to the last saved screen, from Home too; only “New screen” starts another
  const [last, setLast] = useState(screen)
  if (screen && screen !== last) setLast(screen)
  const current = screen ?? last

  const item = (to: string, name: keyof typeof TITLES) => (
    <Link to={to} onGo={go} aria-current={(view === 'new' ? 'peers' : view) === name ? 'page' : undefined}
      className={`flex min-h-11 items-center ${(view === 'new' ? 'peers' : view) === name ? 'text-amber' : 'hover:text-amber'}`}>
      {TITLES[name]}
    </Link>
  )

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[13rem_minmax(0,1fr)]">
      <header className="border-line px-4 py-3 md:border-r md:py-6">
        <a href="/" className="flex min-h-11 items-center" aria-label="ASSAY home page"><Logo /></a>
        <nav aria-label="Screens" className="mt-2 flex flex-wrap gap-x-5 text-sm md:mt-8 md:flex-col">
          {item(location.pathname, 'home')}
          {item(current ? `?screen=${current}` : '?view=peers', 'peers')}
          {item(current ? `?screen=${current}&view=deals` : '?view=deals', 'deals')}
          {unsaved ? <span className="flex min-h-11 items-center text-[#8a8a8a]">Valuation (peers not saved yet)</span>
            : item(current ? `?screen=${current}&view=valuation` : '?view=valuation', 'valuation')}
        </nav>
      </header>
      <main className="min-w-0 px-4 py-6 lg:px-8">
        {view === 'home' ? <Home onGo={go} />
          : view === 'new' || (view === 'peers' && screen) ? (
            <PeerFinder id={view === 'new' ? null : screen} onOpen={(id) => go(`?screen=${id}`)}
              onValue={() => go(`?screen=${screen}&view=valuation`)} onUnsaved={setUnsaved} />
          )
          : view === 'deals' ? <PrecedentDeals />
          : view === 'valuation' && screen ? <Valuation key={screen} id={screen} onGo={go} />
          : (
            <div className="max-w-3xl space-y-6">
              <h1 className="font-serif text-5xl">{TITLES[view]}</h1>
              <div className="border border-line p-4 text-sm">
                <p>{TITLES[view]} works from a saved screen. Open one from Home, or start a new one.</p>
                <span className="mt-3 flex flex-wrap gap-3">
                  <Link to={location.pathname} onGo={go} className="box-btn !min-h-11">go to Home</Link>
                  <Link to="?view=new" onGo={go} className="box-btn !min-h-11">New screen</Link>
                </span>
              </div>
            </div>
          )}
      </main>
    </div>
  )
}
