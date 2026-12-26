/** The app's sidebar and which screen is shown: ?view=home|peers|valuation. ?screen= is a real saved screen. */
import { useEffect, useState } from 'react'
import { Logo } from '../ui.tsx'
import { Home } from './Home.tsx'
import { Link } from './parts.tsx'
import { PeerFinder } from './PeerFinder.tsx'
import { Valuation } from './Valuation.tsx'

const TITLES = { home: 'Home', peers: 'Peer Finder', valuation: 'Valuation' }

export function App() {
  const [search, setSearch] = useState(location.search)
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
  // sample screens have their own parameter, so one can never open a real screen with the same number
  const sample = Number(params.get('sample')) || 1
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
          {item('?view=peers', 'peers')}
          <span className="flex min-h-11 items-center text-[#8a8a8a]">Precedent Deals (not built yet)</span>
          {item('?view=valuation', 'valuation')}
        </nav>
      </header>
      <main className="min-w-0 px-4 py-6 lg:px-8">
        {view === 'home' ? <Home onGo={go} />
          : view === 'valuation' ? <Valuation key={sample} id={sample} onGo={go} />
          : <PeerFinder id={screen} onOpen={(id) => go(`?screen=${id}`)} />}
      </main>
    </div>
  )
}
