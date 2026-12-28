/** The header with its menu, and the footer, shared by the landing page and the tool pages. */
import { useEffect, useState } from 'react'
import { Logo, Modal } from './ui.tsx'

// the landing page's sections, then the tool pages
const SECTIONS = [
  ['#story', 'why it matters'],
  ['#product', 'the comps page'],
  ['#deals', 'sample deals'],
  ['#faq', 'questions'],
]
export const PAGES = [['/valuation', 'valuation'], ['/peer-finder', 'peer finder'], ['/precedent-deals', 'precedent deals'], ['/source-trail', 'source trail']]

/** home is '' on the landing page and '/' elsewhere, so its sections still open. */
export function Header({ home = '' }) {
  const [open, setOpen] = useState(false)
  // the shade is for content passing underneath; at the very top it would cut off the hero's beam
  const [atTop, setAtTop] = useState(true)
  useEffect(() => {
    // nor while the hero is pinned
    const check = () => setAtTop(scrollY < 40 || (document.querySelector('.hero-track[data-pin]')?.getBoundingClientRect().bottom ?? 0) > innerHeight)
    check()
    addEventListener('scroll', check, { passive: true })
    return () => removeEventListener('scroll', check)
  }, [])
  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-30 flex items-center justify-between gap-3 px-3 pt-4 pb-8 sm:px-10 sm:pt-7">
      <span
        aria-hidden="true"
        className={`absolute inset-0 -z-10 bg-gradient-to-b from-black from-60% via-black/90 via-75% to-transparent transition-opacity duration-500 motion-reduce:transition-none ${atTop ? 'opacity-0' : ''}`}
      />
      <a href={home || '#top'} className="pointer-events-auto flex min-h-11 items-center" aria-label={home ? 'ASSAY home' : 'ASSAY, back to top'}>
        <Logo />
      </a>
      <div className="pointer-events-auto flex border border-[#444] bg-black/60 backdrop-blur-sm">
        <a href={`${home}#demo`} className="hidden min-h-14 items-center border-r border-[#444] px-3 text-sm whitespace-nowrap hover:text-amber min-[360px]:flex sm:px-7">
          try the demo
        </a>
        <button className="grid h-14 w-14 place-content-center gap-1.5" aria-label="Open menu" aria-haspopup="dialog" aria-expanded={open} onClick={() => setOpen(true)}>
          <span className="block h-px w-5 bg-white" />
          <span className="block h-px w-5 bg-white" />
        </button>
      </div>
      <div className="pointer-events-auto contents">
        <Modal open={open} onClose={() => setOpen(false)} label="Menu">
          <nav className="p-6 sm:p-8">
            <div className="flex items-center justify-between">
              <Logo />
              <button className="box-btn !min-h-11 !px-4" onClick={() => setOpen(false)}>
                close
              </button>
            </div>
            <ul className="mt-6">
              {[...SECTIONS.map(([href, label]) => [home + href, label]), ...PAGES, [`${home}#demo`, 'try the demo']].map(([href, label]) => (
                <li key={href} className="border-t border-line">
                  <a href={href} className="flex min-h-14 items-center font-serif text-3xl hover:text-amber" onClick={() => setOpen(false)}>
                    {label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </Modal>
      </div>
    </header>
  )
}

export function Footer({ note }: { note?: string }) {
  return (
    <footer className="flex flex-col items-center justify-between gap-5 border-t border-line px-5 py-10 text-center text-sm text-soft sm:flex-row sm:px-10 sm:text-left">
      <Logo />
      <p>know what it’s really worth.</p>
      <nav aria-label="Tools" className="flex flex-wrap justify-center">
        {PAGES.map(([href, label]) => (
          <a key={href} href={href} className="inline-flex min-h-11 items-center px-2 underline decoration-[#555] underline-offset-4 hover:text-amber">
            {label}
          </a>
        ))}
      </nav>
      {note && <p>{note}</p>}
    </footer>
  )
}
