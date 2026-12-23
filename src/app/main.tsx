import { createRoot } from 'react-dom/client'
import { PeerFinder } from './PeerFinder.tsx'
import '../index.css'

createRoot(document.getElementById('root')!).render(<PeerFinder />)
