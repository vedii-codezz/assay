/** Small pieces every app screen shares. */
import { useCallback, useEffect, useState, type MouseEvent, type ReactNode } from 'react'

/** Moves between app screens without reloading, so a save still in flight is not cut off. */
export function Link({ to, onGo, children, ...rest }: { to: string; onGo: (to: string) => void; children: ReactNode; className?: string; 'aria-current'?: 'page' }) {
  const click = (e: MouseEvent) => {
    if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    onGo(to)
  }
  return <a href={to} onClick={click} {...rest}>{children}</a>
}

export function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T>()
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let stale = false
    setError('')
    load().then((d) => !stale && setData(d), (e: Error) => !stale && setError(e.message))
    return () => { stale = true }
  }, [load, attempt])
  return { data, error, retry: useCallback(() => setAttempt((n) => n + 1), []) }
}

export const SampleNote = ({ children }: { children?: ReactNode }) => (
  <p className="border border-amber px-3 py-2 text-sm">
    <strong className="font-medium text-amber">Sample data.</strong> Every company and figure on this screen is made up. {children}
  </p>
)

export const Loading = () => <p role="status" className="py-8 text-sm text-soft">Loading…</p>

export const Failed = ({ message, onRetry }: { message: string; onRetry: () => void }) => (
  <div role="alert" className="max-w-xl border border-amber p-4 text-sm">
    <p className="text-amber">{message}</p>
    <button className="box-btn mt-3 !min-h-11" onClick={onRetry}>try again</button>
  </div>
)
