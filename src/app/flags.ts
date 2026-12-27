import type { Company, Figure } from './api.ts'

// The app's wording. api/wording.py says the same in Excel; api/tests/test_wording.py holds the two together.
export const words = (code: string) => code.replaceAll('_', ' ').replace(/\bebitda\b/gi, 'EBITDA').replace(/\bev\b/gi, 'EV')
export const capital = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
export const FLAGS: Record<string, string> = {
  old_price: 'price is over 30 days old',
  near_zero_denominator: 'near-zero denominator',
  stretches_range: 'stretches the range: thin EBITDA',
  average_outside_range: 'the chosen average is outside Q1 to Q3',
}
export const flagLine = (codes: string[]) => capital(codes.map((c) => FLAGS[c] ?? words(c)).join(', '))

/** One plain sentence from the backend's reason ("a: b: finance_lease: …"); the dialog shows it in full. */
export function reason(f: Figure) {
  const parts = (f.na_detail ?? '').split(': ')
  const detail = parts.pop() ?? ''
  const name = words(parts.pop() ?? '')
  if (f.na_reason === 'no_price') return 'No share price entered'
  if (f.na_reason === 'negative_denominator') return `${capital(name)} is negative`
  if (f.na_reason === 'zero_denominator') return `${capital(name)} is zero`
  if (f.na_reason === 'denominator_under_1pct') return `${capital(name)} is under 1% of revenue`
  const short = /^(\d+) usable, (\d+) needed$/.exec(detail)
  if (short) return short[1] === '0' ? 'No peer has a usable multiple' : `Needs ${short[2]} usable multiples, has ${short[1]}`
  if (detail === 'not entered') return name ? `No ${name}` : 'Not entered'
  return capital(words(detail))
}

/** One warning per company: a missing ticker says more than the age of the filing. */
export const warning = (c: Company) =>
  c.unlisted ? 'not in SEC’s current ticker list, may no longer be listed'
    : !c.old_filing ? null : c.successor ? 'old filing' : 'old filing, may no longer be listed'

/**
 * Flags that only record a rule the code applied, or describe the group of peers: shown grey.
 * Every other flag, including one added later, is amber. docs/DESIGN.md gives each reason.
 */
export const ROUTINE = new Set([
  'ev_item_not_reported', 'no_finance_leases_reported', 'no_debt_reported', 'includes_finance_leases', 'already_in_total_debt',
  'partly_in_total_debt', 'dilution_from_annual_report', 'restricted_stock_excluded', 'restricted_stock_counted',
  'cash_settled_excluded', 'mixed_ebitda_basis', 'average_outside_range',
])

/** [amber, grey] */
export const byColour = (codes: string[]) => [codes.filter((c) => !ROUTINE.has(c)), codes.filter((c) => ROUTINE.has(c))] as const

/** Why each warning is raised, as docs/DESIGN.md words it; Source Trail shows it under the figure. */
export const REASONS: Record<string, string> = {
  may_be_being_acquired: 'Its price likely follows the offer, not the market. You decide whether to leave it out.',
  finance_leases_earlier_date: 'Nothing is tagged at the balance sheet date, so an older amount is used.',
  finance_leases_not_found: 'No amount and no statement either way, so enterprise value may be too low.',
  share_classes_added: 'The filings give one count per class; they are added because their economic rights are equal.',
  dilution_missing: 'Options or RSUs are left out, so the share count may be too low.',
  basic_shares_only: 'No awards found at all: the same risk.',
  share_count_gap: 'Two share counts differ by more than 10%.',
  possible_split: 'A split not reflected would change the value many times over.',
  shares_from_balance_sheet: 'An older count with nothing to check it against.',
  restricted_stock_unclear: 'Shares that may belong in the count are left out.',
  cash_settled_unclear: 'Awards in the count may not be shares.',
  uncounted_borrowing_line: 'A borrowing may be missing from enterprise value.',
  financing_liability_to_review: 'A liability a person may decide is debt.',
  balance_sheet_debt_lines_differ: 'Two readings of total debt disagree.',
  debt_note_exceeds_balance_sheet: 'Debt may be understated.',
  may_be_in_total_debt: 'Leases may be counted twice.',
  cash_includes_restricted_cash: 'Cash, taken off enterprise value, may be too high.',
  da_line_missing_in_a_period: 'EBITDA may be too low.',
  da_line_sign_to_review: 'EBITDA may be off by twice the line.',
  da_lines_differ: 'A D&A line may be missed.',
  da_tags_exceed_cash_flow: 'A D&A line may be missed.',
  operating_income_calculated: 'EBITDA rests on the code’s reading of which lines are operating.',
  not_on_statement: 'The figure could not be seen on the statement.',
  statement_not_read: 'The figure was not checked against the statement.',
  larger_total_revenue_on_statement: 'Revenue may be understated.',
  includes_noncontrolling_interest: 'P/E uses earnings that are partly not the shareholders’.',
  short_term_investments_from_notes: 'Current investments from a note that breaks down an “other” asset line, not from the balance sheet itself.',
  short_term_investments_not_placed: 'Current securities are tagged in the filing but not placed in a balance sheet line, so they are not taken off net debt.',
  short_term_investments_not_entered: 'No short-term investments were entered, so none are taken off net debt.',
  preferred_dividends_not_found: 'There is preferred stock, or a dividend on it, but no twelve months of preferred dividends was found. P/E takes none off, so it may be too low.',
  near_zero_denominator: 'The multiple is extreme and can distort the averages.',
  stretches_range: 'EBITDA is thin, so the multiple widens the deals’ range. Picked by hand, not by a threshold.',
  near_zero_not_checked: 'The test for an extreme multiple could not run.',
  negative_equity: 'Debt exceeds the implied enterprise value.',
  old_price: 'The price may have moved since.',
  ev_item_not_reported: 'No line on a balance sheet that adds up: normal for most companies.',
  no_finance_leases_reported: 'The filings were read and show none.',
  no_debt_reported: 'The balance sheet adds up without debt.',
  includes_finance_leases: 'Counted once, inside debt.',
  already_in_total_debt: 'The filer says so, and they are not added again.',
  partly_in_total_debt: 'Only the part outside debt is added.',
  dilution_from_annual_report: 'Awards are one report older: a small effect.',
  restricted_stock_excluded: 'The filing settles it.',
  restricted_stock_counted: 'The filing settles it.',
  cash_settled_excluded: 'Cash awards are not shares.',
  mixed_ebitda_basis: 'About the set of peers, not one company.',
  average_outside_range: 'About the set of peers, not one company.',
}
