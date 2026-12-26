/**
 * The one place sample data is read. Everything in sampleData.json is made up.
 * To connect the backend, replace these two with api() calls of the same shape.
 */
import url from './sampleData.json?url&no-inline'
import type { Method, Metric, SavedScreen, Valued } from './api.ts'

type Sample = { screens: { items: SavedScreen[] }; valuations: Record<string, Valued> }

async function sample(): Promise<Sample> {
  try {
    const response = await fetch(url)
    if (response.ok) return (await response.json()) as Sample
  } catch {
    // reported below
  }
  throw new Error('The sample data could not be loaded.')
}

export const listScreens = async () => (await sample()).screens

/** null: the screen has no peers selected (the API's no_peers_selected). */
export async function getValuation(id: number, metric: Metric, method: Method) {
  const { screens, valuations } = await sample()
  const screen = screens.items.find((s) => s.id === id)
  if (!screen) throw new Error(`There is no sample screen ${id}.`)
  // metric and method travel with the figures, so a label never runs ahead of its numbers
  return { screen, metric, method, valuation: valuations[`${id}.${metric}.${method}`] ?? null }
}
