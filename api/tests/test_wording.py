"""The export says what the screen says: api/wording.py against src/app/flags.ts, run by Node."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from api import wording

NODE = shutil.which("node")
FLAGS_TS = Path(__file__).resolve().parents[2] / "src" / "app" / "flags.ts"
SCRIPT = f"""
import * as app from {json.dumps(FLAGS_TS.as_uri())}
let text = ''
for await (const chunk of process.stdin) text += chunk
const {{ figures, companies }} = JSON.parse(text)
const codes = Object.keys(app.REASONS)
console.log(JSON.stringify({{
  routine: [...app.ROUTINE].sort(), labels: app.FLAGS, lines: codes.map((c) => app.flagLine([c])),
  both: app.byColour(codes).map(app.flagLine), reasons: figures.map(app.reason), warnings: companies.map(app.warning),
}}))
"""


def why(na_reason, na_detail):
    return {"na_reason": na_reason, "na_detail": na_detail}


class Wording(unittest.TestCase):
    @unittest.skipUnless(NODE, "Node is not installed: wording not compared")
    def test_as_the_screen(self):
        figures = [why("no_price", "price: no share price entered"), why("negative_denominator", "ebitda: ebitda is -1"),
                   why("zero_denominator", "revenue: revenue is 0"), why("denominator_under_1pct", "net_income: thin"),
                   why("too_few_values", "multiple: 0 usable, 3 needed"), why("too_few_values", "multiple: 2 usable, 3 needed"),
                   why("missing_input", "revenue: not entered"), why("missing_input", "not entered"),
                   why("missing_input", "ev_bridge: net_debt: no ebitda or EV tag")]
        companies = [{"unlisted": u, "old_filing": o, "successor": s}
                     for u in (False, True) for o in (False, True) for s in (None, {"name": "x"})]
        run = subprocess.run([NODE, "--input-type=module", "-e", SCRIPT], capture_output=True, text=True, timeout=60,
                             input=json.dumps({"figures": figures, "companies": companies}))
        self.assertEqual(run.returncode, 0, run.stderr)
        app = json.loads(run.stdout)
        codes = self.codes()
        self.assertEqual(app["routine"], sorted(wording.ROUTINE))
        self.assertEqual(app["labels"], wording.FLAGS)
        self.assertEqual(app["lines"], [wording.flag_line([c]) for c in codes])
        self.assertEqual(app["both"], [wording.flag_line(g) for g in wording.by_colour(codes)])
        self.assertEqual(app["reasons"], [wording.reason(f) for f in figures])
        self.assertEqual(app["warnings"], [wording.company_warning(c) for c in companies])

    def codes(self):
        source = FLAGS_TS.read_text(encoding="utf-8").split("export const REASONS", 1)[1]
        return [line.strip().split(":")[0] for line in source.splitlines()[1:] if line.startswith("  ") and ":" in line]


if __name__ == "__main__":
    unittest.main()
