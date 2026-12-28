# Design

Look: black, charcoal, one amber accent, thin borders, square corners.

## Colors (from the landing page code)

| Token / use | Value |
| --- | --- |
| Page background | `#000000` |
| Text | `#ffffff` |
| `ivory` (headlines on the tool pages) | `#f4ecdc` |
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
- Scrolling pins the hero for 4 screens and the camera tells a story on the scale itself (timeline in `src/scale/story.ts`, framing in `camera.js`). Everything follows the scroll position, so scrolling back reverses it exactly; motion is slow and eased, with no bounce, spin, flash or particles.
  1. The headline fades, the scale eases back to its front view if it was turned, and the flat hall picture gives way to a plain dark slab.
  2. The camera glides down to the paper pan until the top sheet nearly fills the frame: a sample filing page (heading, text, small table, one line lit amber), with a full-resolution copy laid over it for sharp text. "see where every number comes from."
  3. The camera pulls back only as far as the paper pan, with the pan high and the amber low. Antique dark brass weights, engraved with the first three companies of the comps table, come straight down in front of the paper: two seen close up as the pan sinks, then the camera pulls back and the third lands as the whole scale comes into view. The beam swings and rises a step with each and is exactly level after the third. It is seen head-on, so level looks level. Each weight has a lit edge and a soft shadow; the paper stack stays as it is. "weigh it against companies like it."
  4. The camera moves along the beam to the amber, which glows warmer, with the sample company's implied value per share beside it: low (Q1), middle (harmonic mean) and high (Q3) on EV/EBITDA. "know what it's really worth."
  5. The camera eases back to the opening view, the scene dims and the next section follows straight on.
- Behind steps 3 and 4 the hall stays as a trace: dim, soft pillars.
- Each line is fully lit for as long as its shot holds, and large on desktop (the first breaks over three lines). Text stands on dark ground beside the scale (above or below it on phones) and never covers it. One small "Sample data" label shows whenever sample names or figures do; where the next section's own label comes on screen, the story's steps aside. In the story the scale takes no clicks or drags, so touch always scrolls.
- The names are also listed under the line as each weight lands: on phones the engraving reads only close up.
- Reduced motion or no 3D: no pinning; three still pictures of steps 2 to 4 (`public/story-*.jpg`) with their lines, the value range as text and "Sample data".
- Order: hero and its scroll story, product screens, precedent deals, valuation demo, Excel preview, FAQ, closing.
- The precedent deals scene shows a still image on small or short screens, reduced motion or no WebGL.

## Tool pages

One public page per tool, at its own address (`/valuation`, `/peer-finder`, `/precedent-deals` and `/source-trail`). Black, amber and ivory; lowercase serif headlines; lots of space; no card grids, glows or icons.

- Opening: a headline, one sentence and the page's own view of the landing page's scale, which turns when dragged (`src/pages/ScaleView.tsx`). Valuation looks at the amber pan and turns about it; Peer Finder at three blank brass weights on the other pan; Precedent Deals at the whole scale, beam level, from further back; Source Trail close up at the stack of paper. The words stand above the scale, or beside it on screens at least 3:2 wide, and never on the metal; both fit the first screen, down to 320×568 and 844×390. Each still is framed like the live view, so nothing jumps when the 3D arrives. Reduced motion, data saver or no WebGL keep the still and fetch no 3D files.
- Then the problem, three steps beside real app screenshots that drift with the scroll (not with reduced motion), one real example, what it can't do yet, and links onward.
- Every figure on a page must match the app or the README. No share price is shown.
- App pictures are crops at whole rows, narrow enough that their text shows at 12px or more at 1440 wide.

## App screens (proposed)

- Calmer and denser than the landing page: no 3D, no scroll motion.
- Instrument Serif for the screen title only; Inter everywhere else.
- 13px tables, 32px rows, full width, 16px gutters. Source figures keep a 44px touch target on touch devices.
- Left nav: Home (saved screens), Peer Finder (setup, then peers), Precedent Deals, Valuation.
- Source Trail is a right side panel, so the table stays visible.
- In the app, multiples are shown to one decimal place, except EV/Revenue, shown to two (rows, averages, ranges and inputs).
- Every NA and NM shows its reason on focus and hover. Flags show the same way, in amber or grey ([Flag colours](#flag-colours)); “needs review” is grey, since it appears on every peer.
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

Built so far: median, Q1 to Q3, harmonic mean and count for EV/Revenue and EV/EBITDA, then target, buyer, announced, enterprise value, both multiples and review, newest first, with a date filter. Cards on narrow screens. The drawing below is the full plan.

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

Built: on the right, a bottom sheet on phones; Escape closes it and focus returns to the figure. A detail that is not stored reads “source detail not available”. Each warning shows its reason from the flag table below.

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

## Flag colours

Amber is only for a flag that could noticeably change that company’s value. Grey records a rule the code applied, or describes the group of peers. A new flag is amber until listed here (`src/app/flags.ts`). "No share price entered" is grey too: it is the starting state.

| Flag | Colour | Why |
| --- | --- | --- |
| `dilution_missing` | amber | Options or RSUs are left out, so the share count may be too low. |
| `basic_shares_only` | amber | No awards found at all: the same risk. |
| `share_count_gap` | amber | Two share counts differ by more than 10%. |
| `possible_split` | amber | A split not reflected would change the value many times over. |
| `shares_from_balance_sheet` | amber | An older count with nothing to check it against. |
| `restricted_stock_unclear` | amber | Shares that may belong in the count are left out. |
| `cash_settled_unclear` | amber | Awards in the count may not be shares. |
| `uncounted_borrowing_line` | amber | A borrowing may be missing from enterprise value. |
| `financing_liability_to_review` | amber | A liability a person may decide is debt. |
| `balance_sheet_debt_lines_differ` | amber | Two readings of total debt disagree. |
| `debt_note_exceeds_balance_sheet` | amber | Debt may be understated. |
| `may_be_in_total_debt` | amber | Leases may be counted twice. |
| `cash_includes_restricted_cash` | amber | Cash, taken off enterprise value, may be too high. |
| `da_line_missing_in_a_period` | amber | EBITDA may be too low. |
| `da_line_sign_to_review` | amber | EBITDA may be off by twice the line. |
| `da_lines_differ` | amber | A D&A line may be missed. |
| `da_tags_exceed_cash_flow` | amber | A D&A line may be missed. |
| `operating_income_calculated` | amber | EBITDA rests on the code’s reading of which lines are operating. |
| `not_on_statement` | amber | The figure could not be seen on the statement. |
| `statement_not_read` | amber | The figure was not checked against the statement. |
| `larger_total_revenue_on_statement` | amber | Revenue may be understated. |
| `includes_noncontrolling_interest` | amber | P/E uses earnings that are partly not the shareholders’. |
| `short_term_investments_from_notes` | amber | Current investments from a note that breaks down an “other” asset line, not from the balance sheet itself. |
| `short_term_investments_not_placed` | amber | Current securities are tagged in the filing but not placed in a balance sheet line, so they are not taken off net debt. |
| `short_term_investments_not_entered` | amber | No short-term investments were entered, so none are taken off net debt. |
| `preferred_dividends_not_found` | amber | There is preferred stock, or a dividend on it, but no twelve months of preferred dividends was found. P/E takes none off, so it may be too low. |
| `near_zero_denominator` | amber | The multiple is extreme and can distort the averages. |
| `stretches_range` | amber | EBITDA is thin, so the multiple widens the deals’ range. Picked by hand, not by a threshold. |
| `near_zero_not_checked` | amber | The test for an extreme multiple could not run. |
| `negative_equity` | amber | Debt exceeds the implied enterprise value. |
| `old_price` | amber | The price may have moved since. |
| `finance_leases_earlier_date` | amber | Nothing is tagged at the balance sheet date, so an older amount is used. |
| `finance_leases_not_found` | amber | No amount and no statement either way, so enterprise value may be too low. |
| `share_classes_added` | amber | The filings give one count per class; they are added because their economic rights are equal. |
| `may_be_being_acquired` | amber | Its price likely follows the offer, not the market. You decide whether to leave it out. |
| `ev_item_not_reported` | grey | No line on a balance sheet that adds up: normal for most companies. |
| `no_finance_leases_reported` | grey | The filings were read and show none. |
| `no_debt_reported` | grey | The balance sheet adds up without debt. |
| `includes_finance_leases` | grey | Counted once, inside debt. |
| `already_in_total_debt` | grey | The filer says so, and they are not added again. |
| `partly_in_total_debt` | grey | Only the part outside debt is added. |
| `dilution_from_annual_report` | grey | Awards are one report older: a small effect. |
| `restricted_stock_excluded` | grey | The filing settles it. |
| `restricted_stock_counted` | grey | The filing settles it. |
| `cash_settled_excluded` | grey | Cash awards are not shares. |
| `mixed_ebitda_basis` | grey | About the set of peers, not one company. |
| `average_outside_range` | grey | About the set of peers, not one company. |
