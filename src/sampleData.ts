// All sample data. Every company, deal and filing here is fictional.
// Money is in USD millions; price is USD per share. Multiples are never stored: see valuation.ts.

export type Filing = { form: string; accession: string; page: number; period: string }

export type Company = {
  name: string
  price: number
  shares: number
  debt: number
  cash: number
  revenue: number
  operatingIncome: number
  da: number
  ebitda: number
  netIncome: number
  why: string
  filing: Filing
}

export type Deal = {
  target: string
  acquirer: string
  announced: string
  equityValue: number
  netDebt: number
  revenue: number
  operatingIncome: number
  da: number
  ebitda: number
  netIncome: number
  filing: Filing
}

/** EBITDA is operating income + D&A, never typed in by hand. */
const ebitda = (operatingIncome: number, da: number) => ({ operatingIncome, da, ebitda: operatingIncome + da })

export const subject = {
  name: 'Tamsin Gauge Co.',
  shares: 25,
  debt: 110,
  cash: 45,
  revenue: 340,
  ...ebitda(62, 16),
  netIncome: 41,
}

const fy = 'the twelve months ended 30 September 2026'
const filing = (form: string, n: number, page: number, period = fy): Filing => ({
  form,
  accession: `SAMPLE-26-${String(n).padStart(6, '0')}`,
  page,
  period,
})

export const peers: Company[] = [
  { name: 'Orrery Dynamics', price: 42, shares: 30, debt: 220, cash: 80, revenue: 500, ...ebitda(92, 23), netIncome: 66, filing: filing('10-K', 118, 47),
    why: 'Both sell calibrated pressure and flow instruments to process plants, mostly through distributors.' },
  { name: 'Vellum Controls', price: 28, shares: 45, debt: 300, cash: 120, revenue: 610, ...ebitda(103, 28), netIncome: 70, filing: filing('10-K', 204, 52),
    why: 'Shares the same water and energy customers, with recurring revenue from recalibration.' },
  { name: 'Quillon Metrology', price: 55, shares: 14, debt: 90, cash: 60, revenue: 260, ...ebitda(50, 12), netIncome: 36, filing: filing('10-K', 331, 39),
    why: 'A close match on product: precision gauges sold with service contracts.' },
  { name: 'Brackenford Instruments', price: 19, shares: 52, debt: 260, cash: 70, revenue: 540, ...ebitda(89, 23), netIncome: 58, filing: filing('10-K', 409, 61),
    why: 'Overlapping industrial end markets and a similar mix of hardware and service.' },
  { name: 'Sallowmere Sensing', price: 33, shares: 22, debt: 60, cash: 90, revenue: 230, ...ebitda(42, 9), netIncome: 31, filing: filing('10-K', 517, 44),
    why: 'Describes the same sensing problem in the same plants, at a smaller scale.' },
  { name: 'Pellucid Arc', price: 24, shares: 40, debt: 180, cash: 40, revenue: 310, ...ebitda(10, 12), netIncome: 6, filing: filing('10-K', 622, 58),
    why: 'Similar products, but earnings are close to zero after a plant rebuild. An outlier: check before relying on it.' },
  { name: 'Thrennock Instruments', price: 28, shares: 26, debt: 150, cash: 60, revenue: 431, ...ebitda(72, 16), netIncome: 49, filing: filing('10-K', 704, 49),
    why: 'Makes temperature and pressure instruments for the same process industries.' },
  { name: 'Calverdine Controls', price: 63, shares: 18, debt: 130, cash: 40, revenue: 371, ...ebitda(66, 19), netIncome: 43, filing: filing('10-K', 731, 55),
    why: 'Sells valve and flow controls with a comparable service and recalibration base.' },
  { name: 'Ostrey Flowmetrics', price: 18, shares: 34, debt: 170, cash: 55, revenue: 364, ...ebitda(59, 15), netIncome: 39, filing: filing('10-K', 788, 42),
    why: 'Flow measurement for water utilities, one of the subject company’s main markets.' },
  { name: 'Wexcombe Sensors', price: 41, shares: 28, debt: 200, cash: 75, revenue: 374, ...ebitda(68, 18), netIncome: 46, filing: filing('10-K', 819, 46),
    why: 'Industrial sensors with overlapping customers and similar margins.' },
]

export const deals: Deal[] = [
  { target: 'Cindervane Ltd', acquirer: 'Marrowgate Holdings', announced: '14 Aug 2026', equityValue: 612, netDebt: 88, revenue: 244, ...ebitda(45, 11), netIncome: 29,
    filing: filing('DEFM14A', 731, 72, 'the twelve months ended 30 June 2026') },
  { target: 'Ashgrove Calibration', acquirer: 'Orrery Dynamics', announced: '2 Apr 2026', equityValue: 288, netDebt: 34, revenue: 131, ...ebitda(22, 5), netIncome: 14,
    filing: filing('8-K', 845, 4, 'the twelve months ended 31 December 2025') },
  { target: 'Hollin Valve Works', acquirer: 'Vellum Controls', announced: '19 Nov 2025', equityValue: 940, netDebt: 210, revenue: 468, ...ebitda(72, 20), netIncome: 47,
    filing: filing('S-4', 902, 113, 'the twelve months ended 30 September 2025') },
  { target: 'Wrenfield Automation', acquirer: 'Brackenford Instruments', announced: '6 Jun 2025', equityValue: 455, netDebt: -25, revenue: 172, ...ebitda(-14, 6), netIncome: -19,
    filing: filing('DEFM14A', 977, 66, 'the twelve months ended 31 March 2025') },
]

/** The landing page's copy of Peer Finder's "Why this peer": shared terms and one passage from each 10-K. */
export const why = {
  peer: peers[0],
  terms: ['pressure instruments', 'flow meters', 'calibration'],
  subject: {
    name: subject.name,
    filing: filing('10-K', 96, 4),
    passage: 'We design and build pressure instruments and flow meters for process plants, and we provide calibration services for the equipment after it is installed.',
  },
  match: {
    name: peers[0].name,
    filing: peers[0].filing,
    passage: 'Our products include pressure instruments and flow meters used in chemical, water and energy plants. Calibration contracts bring our technicians back each year.',
  },
}
