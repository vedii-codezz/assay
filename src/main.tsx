import { createRoot } from 'react-dom/client'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import App from './App.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(<App />)
document.fonts.ready.then(() => ScrollTrigger.refresh())
