# -*- coding: utf-8 -*-
"""Example: one turtle route -> BOTH the schematic parts and the layout placements (single source of
truth), then layout pin-coincidence check. Template for layout-faithful microstrip circuits.
  python ../run_ads.py ex_layout_route.py
Layout frames (measured, layout units = mil, 1 mm = 39.37 mil):
  MLIN / MGAP / MLOC : pin1 at origin, body along +x
  MSTEP              : both pins at origin (zero length)
  MCURVE Angle=+90   : left turn, pin2 at (R, R); Angle=-90 right turn, pin2 at (R, -R)
  MTEE_ADS           : pin1 (0,0), pin2 (W3,0), stem pin3 (W3/2, -Wmax/2) = stem on the RIGHT
  VIA2               : both pins at the centre"""
import os, sys, math, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adsk
from keysight.ads import de
from keysight.ads.de import db_uu

CELL, MIL, W = "adsk_ex_route", 1 / 0.0254, 1.1
elems = []                       # (part tuple, place=(x_mm, y_mm, angle) or None)


class Turtle:
    def __init__(s, x, y, h, net): s.x, s.y, s.h, s.net, s.k = x, y, h, net, 0
    def _n(s): s.k += 1; return "n%d" % s.k
    def ml(s, name, w, l, net=None):
        n2 = net or s._n()
        elems.append((adsk.mlin(name, s.net, n2, w, l), (s.x, s.y, s.h)))
        s.x += l * math.cos(math.radians(s.h)); s.y += l * math.sin(math.radians(s.h)); s.net = n2; return s
    def curve(s, name, w, turn, r):
        n2 = s._n()
        elems.append(((name, "ads_tlines", "MCURVE", dict(Subst=adsk.SUB, W=adsk.mm(w), Angle="%d" % (90 * turn),
                                                          Radius=adsk.mm(r)), [s.net, n2]), (s.x, s.y, s.h)))
        ux, uy = math.cos(math.radians(s.h)), math.sin(math.radians(s.h))
        s.x += r * ux - turn * r * uy; s.y += r * uy + turn * r * ux; s.h += 90 * turn; s.net = n2; return s


t = Turtle(0.0, 0.0, 0.0, "in")
t.ml("TL1", W, 10).curve("B1", W, +1, 2.0).ml("TL2", W, 8).curve("B2", W, -1, 2.0).ml("TL3", W, 10, net="out")
parts = [adsk.msub(), adsk.term("Term1", 1, "in"), adsk.term("Term2", 2, "out"), adsk.sparam("SP1", "0.5 GHz", "4 GHz", "0.5 GHz")]
parts += [p for p, _ in elems]
adsk.build_and_verify(CELL, parts)          # (deletes the cell folder: layout is regenerated below)

adsk.open_ws()
L = db_uu.create_layout("%s:%s:layout" % (adsk.LIB, CELL))
tr = de.db.Transaction(L, "layout")
for (name, lib, cell, prm, nets), (x, y, a) in elems:
    inst = L.add_instance("%s:%s:layout" % (lib, cell), (x * MIL, y * MIL), name=name, angle=a % 360.0)
    for k, v in prm.items():
        inst.parameters[k].value = v
    with de.db.ExpressionContext(L) as ec:   # REQUIRED: otherwise the artwork keeps default sizes
        ec.update_pcell_params(inst)
tr.commit(); L.save_design(); adsk.close_ws()

# re-read and check: every net's pins must coincide
adsk.open_ws()
L = db_uu.open_design("%s:%s:layout" % (adsk.LIB, CELL), db_uu.DesignMode.READ_ONLY)
nets_of = {p[0]: p[4] for p, _ in elems}
pins = {}
for inst in L.instances:
    for ip in inst.inst_pins:
        k = int(re.search(r"(\d+)$", re.search(r'"([^"]+)"', str(ip.inst_term)).group(1)).group(1)) - 1
        pins.setdefault(nets_of[inst.name][k], []).append((ip.snap_point.x / MIL, ip.snap_point.y / MIL))
adsk.close_ws()
bad = [n for n, pp in pins.items() if len(pp) > 1 and max(math.hypot(p[0] - pp[0][0], p[1] - pp[0][1]) for p in pp) > 0.01]
print("LAYOUT %s: %d nets checked, misaligned: %s" % (CELL, sum(len(v) > 1 for v in pins.values()), bad or 0))
df = adsk.read_block(adsk.run_sim(CELL), "SP1.SP")
for f, r in df.iterrows():
    print("  %.1f GHz  S21 %.3f dB" % (f / 1e9, adsk.db(r["S[2,1]"])))
