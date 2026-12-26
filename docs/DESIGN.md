# Design

Look: black, charcoal, one amber accent, thin borders, square corners.

## Colors (from the landing page code)

| Token / use | Value |
| --- | --- |
| Page background | `#000000` |
| Text | `#ffffff` |
| `amber` (only accent) | `#f0a23c` |
| `soft` (body text) | `#a6a6a6` |
| `line` (table rules) | `#2a2a2a` |
| `panel` | `#0a0a0a` |
| Panel gradient | `#121212` → `#060606` |
| Panel border | `#333333` |
| Header and segmented-control border | `#444444` |
| Button border, link underline | `#555555` |
| Dialog background / border | `#070707` / `#3a3a3a` |
| Dialog backdrop | `rgb(0 0 0 / 0.85)` |
| Small caps label | `#8a8a8a` |
| Table header text | `#8f8f8f` |
| Gold dust | bronze `#804a17`, paper `#d1ad70`, amber `#ff911a`, bright `#ffe6a3` |
| Bright body text | Tailwind `neutral-200`, `neutral-300` |
| Muted bars | Tailwind `neutral-600` |

Landing 3D only (not for the app): amber light `#ff8a14`, molten gradient `#ffe2a8` / `#ff9a1f` / `#a84a00`, scene background `#030303`, fog `#0b0b0b`.

No new colors are proposed. Errors and warnings use amber plus words.

## Typography

| Use | Style |
| --- | --- |
| Headlines | Instrument Serif 400, tracking −0.022em, line height 0.92 |
| Landing display size | `clamp(3.4rem, 11vw, 11rem)` |
| Body and tables | Inter Variable, tabular figures |
| Label | 11px, uppercase, tracking 0.2em |
| Filing passage | Instrument Serif, 20px |

## Components

| Component | Style | In code |
| --- | --- | --- |
| Box button | 1px border, min height 52px, amber on hover | `.box-btn` |
| Source figure | Underlined button, min 44px, amber on hover | `.src-btn` |
| Table | 1px cell borders, numbers right, first column left | `.sheet` |
| Segmented control | Radio group; selected has amber border and text | `Choice` in `Demo.tsx` |
| Dialog | Native `<dialog>`, Escape closes, focus returns | `Modal` |
| Focus | 2px amber outline, offset 3px | global |

## Landing layout

- One idea per screen, centered headlines, lots of empty space.
- First screen: a live 3D brass balance (`src/scale/`, `public/scale*`), headline all white above it. Words and a still picture come first (tall crop on phones); the 3D fades in after the page has loaded. Drag to turn it all the way round, with a slight tip up and down; it glides to a stop. Press and hold a pan to tip it. A click or tap on the amber or the paper opens a short panel (beside the scale, or a bottom sheet on narrow screens), also over the still. Keyboard and touch work, vertical swipes scroll. Ray-traced reflections drop away on slow devices. Reduced motion, data saver, no WebGL or a very slow device keep the still.
- The hall glides very slowly past: simple 3D pillars over a picture of the empty hall (`scale-*-hall.webp`); the scale, stone and words stay still.
- Scrolling pins the hero for 4.5 screens: the scale flashes amber and breaks into points of its own colours, which gather into three pictures, each held briefly: peers ("find the companies like it."), a filing page ("see where every number comes from.") and a valuation chart ("know what it’s really worth."), then thin out and settle. The hall darkens. Words sit beside the pictures, above them on narrow screens. No names or figures in the pictures. Scrolling back rebuilds the scale. Reduced motion or no 3D: no pinning, three still pictures with the same lines.
- Order: hero and its scroll story, product screens, precedent deals, valuation demo, Excel preview, FAQ, closing.
- The precedent deals scene shows a still image on small or short screens, reduced motion or no WebGL.

## App screens (proposed)

- Calmer and denser than the landing page: no 3D, no scroll motion.
- Instrument Serif for the screen title only; Inter everywhere else.
- 13px tables, 32px rows, full width, 16px gutters. Source figures keep a 44px touch target on touch devices.
- Left nav: Setup, Peer Finder, Precedent Deals, Valuation.
- Source Trail is a right side panel, so the table stays visible.
- Every NA and NM shows its reason on focus and hover. Flags show the same way, in amber.
- Price cells are editable, with an optional source note.
- Desktop first; tables scroll sideways on small screens.

### New screen setup

```
┌ ASSAY ─────────────────────────────────────────────────────────┐
│ new screen                                                     │
│ Name [______________]   Subject [______________] (or search)   │
│ Business description                                           │
│ [______________________________________________________________]│
│ Industry [SIC ▾]  State [▾]  Revenue [min] – [max]             │
│ Subject figures          Value        Where it came from       │
│   Revenue                [_______]    [__________________]     │
│   EBITDA                 [_______]    [__________________]     │
│   Net income             [_______]    [__________________]     │
│   Total debt / Cash      [___]/[___]  [__________________]     │
│   Shares / Dilutive      [___]/[___]  [__________________]     │
│   Preferred / Minority   [___]/[___]  [__________________]     │
│   Finance leases         [_______]    [__________________]     │
│                                              [ find peers ]    │
└────────────────────────────────────────────────────────────────┘
```

### Peer Finder

```
┌ Setup │ PEER FINDER │ Precedent Deals │ Valuation ─────────────┐
│ Filters: [SIC ▾] [State ▾] [Revenue ▾]           8 selected    │
├───┬──────────────┬───────┬─────────┬───────────────────────────┤
│ ✓ │ Company      │ Price  │ EV $m  │ why this peer             │
├───┼──────────────┼───────┼─────────┼───────────────────────────┤
│ ☑ │ Orrery Dyn.  │ [42.00]│ 1,400 ↗│ Same instruments, same… ↗ │
│ ☐ │ …            │ [add]  │   NA   │                           │
└───┴──────────────┴───────┴─────────┴───────────────────────────┘
```

### Precedent Deals

```
┌ … │ PRECEDENT DEALS │ … ───────────────────────────────────────────┐
│ Date [from]–[to]   Size [min]–[max]   Type [▾]                     │
├───┬────────────┬──────────┬──────┬───────┬────────┬───────┬────────┤
│ ✓ │ Target     │ Announced│ EV $m│ EV/Rev│EV/EBIT.│  P/E  │ Review │
├───┼────────────┼──────────┼──────┼───────┼────────┼───────┼────────┤
│ ☑ │ Cindervane │ Aug 2026 │ 700 ↗│  2.9x↗│  12.5x↗│  NA ⓘ │ needs  │
│ ☑ │ Wrenfield  │ Jun 2025 │ 430 ↗│  2.5x↗│  NM ⓘ  │  NM ⓘ │verified│
└───┴────────────┴──────────┴──────┴───────┴────────┴───────┴────────┘
```

### Valuation

```
┌ … │ VALUATION ─────────────────────────────── [ Excel Export ] ┐
│ Multiple [EV/EBITDA][EV/Revenue][P/E]   Basis [Peers][Deals]   │
│ Average  [harmonic][median][mean]                              │
│                                                                │
│ Implied value per share     $37.13 ↗                           │
│ Range (Q1 to Q3)            $30.59 ─────●──── $41.74           │
│ Sensitivity (leave one out) $34.09 to $38.83                   │
│ harmonic 12.73x · median 12.54x · mean 15.86x                  │
│ Q1 10.64x · Q3 14.21x · 10 of 10 used                            │
├──────────────────────┬──────────┬──────────────────────────────┤
│ Company              │ Multiple │ Included                     │
│ Orrery Dynamics      │  12.2x ↗ │ ☑                            │
└──────────────────────┴──────────┴──────────────────────────────┘
```

### Source Trail panel

```
┌ table stays visible ───────────┬───────────────────── [close] ─┐
│                                │ Orrery Dynamics: EV/EBITDA   │
│      … 12.2x ◄ selected …      │ 12.2x = EV ÷ EBITDA          │
│                                │ Inputs                       │
│                                │  Total debt      $220m  ↗    │
│                                │ 10-K · accession …           │
│                                │ Item 8, balance sheet        │
│                                │ │ “…source passage…”         │
│                                │ [ open on EDGAR ]            │
└────────────────────────────────┴──────────────────────────────┘
```

`↗` opens Source Trail.
