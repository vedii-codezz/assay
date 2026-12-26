/**
 * The one place sample data is read. Everything in sampleData.json is made up.
 * Only Home uses it, until the API can list saved screens.
 */
import url from './sampleData.json?url&no-inline'
import type { SavedScreen } from './api.ts'

export async function listScreens() {
  try {
    const response = await fetch(url)
    if (response.ok) return ((await response.json()) as { screens: { items: SavedScreen[] } }).screens
  } catch {
    // reported below
  }
  throw new Error('The sample data could not be loaded.')
}
