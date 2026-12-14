# -*- coding: utf-8 -*-
"""Pin names (pin order) and parameter keys of library parts, via a scratch schematic.
  python run_ads.py probe_cell.py ads_tlines:MLIN ads_datacmps:S4P CGH40_r6:CGH40010F_r6_CGH40_r6
Use it BEFORE wiring a part you have not used: the nets list of a part follows the pin numbers
(terminal "P3.2" = pin 2), and parameter names are case-sensitive."""
import sys
import adsk

cands = [tuple(a.split(":", 1)) for a in sys.argv[1:]]
if not cands:
    raise SystemExit(__doc__)
for (lib, cell), r in adsk.probe_parts(cands).items():
    if "error" in r:
        print("MISS %s:%s  (%s)" % (lib, cell, r["error"]))
    else:
        print("HIT  %s:%s  pins=%s\n     params=%s" % (lib, cell, r["pins"], r["params"]))
