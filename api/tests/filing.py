"""Builds a made-up inline XBRL filing: tables of (label, tag, {period: value})."""


def document(*tables):
    contexts, out = {}, []
    for table in tables:
        rows = []
        for label, tag, values in table:
            cells = ""
            for period, value in values.items():  # "2025-06-28" or ("start", "end")
                ref = contexts.setdefault(period, f"c{len(contexts)}")
                sign = ' sign="-"' if value < 0 else ""
                full = tag if ":" in tag else f"us-gaap:{tag}"
                cells += f'<td><ix:nonFraction name="{full}" contextRef="{ref}" unitRef="u" scale="0"{sign}>{abs(value):,}</ix:nonFraction></td>'
            rows.append(f"<tr><td>{label}</td>{cells or '<td></td>'}</tr>")
        out.append("<table>" + "".join(rows) + "</table>")
    head = '<xbrli:unit id="u"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>'
    for period, ref in contexts.items():
        dates = (f"<xbrli:instant>{period}</xbrli:instant>" if isinstance(period, str)
                 else f"<xbrli:startDate>{period[0]}</xbrli:startDate><xbrli:endDate>{period[1]}</xbrli:endDate>")
        head += f'<xbrli:context id="{ref}"><xbrli:period>{dates}</xbrli:period></xbrli:context>'
    return f"<html>{head}{''.join(out)}</html>"
