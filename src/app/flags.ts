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
