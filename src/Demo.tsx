import { useState } from 'react'
import { peers, subject } from './sampleData.ts'
import { AVERAGES, METRICS, average, companyMultiple, outsideRange, usd, usdm, valuation, x, type Average, type Metric } from './valuation.ts'
import { companySource, subjectLine, useSource } from './ui.tsx'

function Choice<T extends string>({ legend, name, options, value, onChange }: { legend: string; name: string; options: { id: T; label: string }[]; value: T; onChange: (v: T) => void }) {
  return (
    <fieldset>
      <legend className="sample mx-auto mb-3">{legend}</legend>
      <div className="flex flex-wrap justify-center">
        {options.map((o) => (
          <label key={o.id} className="-ml-px cursor-pointer">
            <input type="radio" name={name} value={o.id} checked={value === o.id} onChange={() => onChange(o.id)} className="peer sr-only" />
            <span className="flex min-h-12 items-center border border-[#444] px-4 text-sm text-soft peer-checked:relative peer-checked:border-amber peer-checked:text-amber peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-amber sm:px-6">
              {o.label}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

export function Demo() {
  const [metric, setMetric] = useState<Metric>('evEbitda')
  const [kind, setKind] = useState<Average>('harmonic')
  const open = useSource()
  const v = valuation(peers, subject, metric, kind)
  const label = METRICS.find((m) => m.id === metric)!.label

  // one shared scale for all three averages, so the marker and band visibly move
  const all = AVERAGES.map((a) => valuation(peers, subject, metric, a.id))
  const points = all.flatMap((a) => [a.low, a.high, a.sensitivityLow, a.sensitivityHigh, a.perShare])
  const min = Math.min(...points) * 0.92
  const max = Math.max(...points) * 1.05
  const at = (n: number) => `${((n - min) / (max - min)) * 100}%`
  const multiples = peers.map((p) => companyMultiple(p, metric))
  const top = Math.max(...multiples)
  const cutoff = 2 * average(multiples, 'median')
  const outside = outsideRange(multiples, kind)
  const kindLabel = AVERAGES.find((a) => a.id === kind)!.label

  return (
    <section className="px-4 py-32 text-center sm:px-10">
      <h2 className="display mx-auto max-w-[8em]">every multiple has a source.</h2>
      <p className="lede">
        {top > cutoff ? 'Change the average and watch one outlier matter more, or less.' : 'No peer stands far apart on this multiple, so the averages sit close.'}
      </p>
      <a href="/demo" className="box-btn mt-8">Try the demo with real data: Toast</a>
      <p className="sample mt-8">Sample data</p>
      <p className="mt-3 text-sm text-soft">{subjectLine}</p>

      <div id="demo" className="mx-auto mt-10 max-w-4xl scroll-mt-28 border border-[#333]">
        <div className="flex flex-col items-center gap-4 border-b border-[#333] px-3 py-5">
          <Choice legend="Multiple" name="metric" options={METRICS} value={metric} onChange={setMetric} />
          <Choice legend="Average of peers" name="average" options={AVERAGES} value={kind} onChange={setKind} />
        </div>
        <div className="px-5 py-6" aria-live="polite" aria-atomic="true">
          <p className="sample" data-testid="subject">Sample data · {subject.name}</p>
          <p className="sample mt-3">Implied value per share</p>
          <p className="mt-3 font-serif text-[clamp(4.5rem,11vw,7.5rem)] leading-none" data-testid="value">{usd(v.perShare)}</p>
          {outside && (
            <p className="mt-3 text-sm text-amber" data-testid="outside">
              {outside.index === null
                ? `the ${kindLabel} sits ${outside.side} the range; no single peer explains it.`
                : `one outlier, ${peers[outside.index].name}, pulls the ${kindLabel} ${outside.side} the range.`}
            </p>
          )}
          <p className="mt-4 text-sm text-soft">
            {x(v.multiple, 2)} {label} · equity {usdm(v.equity, 1)} · enterprise value {usdm(v.ev, 1)}
          </p>
          <p className="mt-2 text-sm text-soft" data-testid="range">
            range {usd(v.low)} to {usd(v.high)}, at the Q1 and Q3 multiples
          </p>
          <p className="mt-1 text-sm text-soft" data-testid="sensitivity">
            sensitivity {usd(v.sensitivityLow)} to {usd(v.sensitivityHigh)}, leaving out one peer at a time
          </p>
          <div className="relative mx-auto mt-5 h-6 max-w-xl" aria-hidden="true">
            <div className="absolute inset-x-0 top-1/2 h-px bg-line" />
            <div className="absolute top-2 h-2 bg-amber/35" style={{ left: at(v.low), width: `calc(${at(v.high)} - ${at(v.low)})` }} />
            <div className="absolute bottom-0 h-px bg-soft" style={{ left: at(v.sensitivityLow), width: `calc(${at(v.sensitivityHigh)} - ${at(v.sensitivityLow)})` }} />
            <div className="absolute top-0 h-6 w-0.5 bg-amber" style={{ left: at(v.perShare) }} />
          </div>
          <p className="sample mt-4">Shown rounded, calculated at full precision</p>
        </div>

        <ul className="border-t border-[#333] text-left">
          {peers.map((p) => {
            const m = companyMultiple(p, metric)
            const outlier = m > cutoff
            return (
              <li key={p.name} className="grid grid-cols-[1fr_auto] items-center gap-x-4 border-b border-line px-4 last:border-b-0 sm:grid-cols-[15rem_1fr_6rem]">
                <span className="py-2 text-sm">
                  {p.name}
                  {outlier && <span className="ml-2 border border-amber px-1.5 text-[0.6875rem] text-amber">outlier</span>}
                </span>
                <span className="hidden h-2 sm:block" aria-hidden="true">
                  <span className={`block h-full ${outlier ? 'bg-amber' : 'bg-neutral-600'}`} style={{ width: `${(m / top) * 100}%` }} />
                </span>
                <button className="src-btn justify-self-end text-sm" aria-label={`${p.name} ${label} ${x(m)}, open source`} onClick={() => open(companySource(p, metric))}>
                  {x(m)}
                </button>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}
