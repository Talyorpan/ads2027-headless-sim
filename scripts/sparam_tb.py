# -*- coding: utf-8 -*-
"""S-parameter testbench for one N-port DUT -> CSV + printed table.
  python run_ads.py sparam_tb.py --s4p C:/path/part.s4p --f 1.5 3.5 0.1
  python run_ads.py sparam_tb.py --cell ads_behavioral:Hybrid90 --n 4 --f 1 3 0.5
  python run_ads.py sparam_tb.py --cell MyLib:my_omn --n 2 --f 1 4 0.05    (needs symbol [+emModel])
Each DUT port k gets Term k (50 ohm). Output: <out>.csv with |S| dB and phase for every Sij."""
import argparse, csv, os
import adsk

a = argparse.ArgumentParser()
g = a.add_mutually_exclusive_group(required=True)
g.add_argument("--s4p", help="Touchstone file (.s1p..s9p)")
g.add_argument("--cell", help="lib:cell of the DUT symbol")
a.add_argument("--n", type=int, default=None, help="number of RF ports (--cell); a trailing ground pin is not a port")
a.add_argument("--gnd-pin", action="store_true", help="--cell DUT has an extra last ground/reference pin")
a.add_argument("--f", nargs=3, type=float, default=[1, 4, 0.1], metavar=("START", "STOP", "STEP"), help="GHz")
a.add_argument("--tb", default="adsk_sp_tb", help="testbench cell name (rebuilt)")
a.add_argument("--out", default=None)
o = a.parse_args()
OUT = os.path.abspath(o.out or o.tb + "_sparams.csv")   # resolve now: open_workspace() changes cwd

if o.s4p:
    n = int(os.path.splitext(o.s4p)[1][2:-1])
    nets = ["p%d" % k for k in range(1, n + 1)]
    parts = [adsk.snp("DUT", os.path.abspath(o.s4p), nets)]
else:
    lib, cell = o.cell.split(":", 1); n = o.n or 2
    nets = ["p%d" % k for k in range(1, n + 1)]
    parts = [("DUT", lib, cell, {}, nets + (["gnd"] if o.gnd_pin else []))]
parts += [adsk.term("Term%d" % k, k, nets[k - 1]) for k in range(1, n + 1)]
parts += [adsk.sparam("SP1", "%g GHz" % o.f[0], "%g GHz" % o.f[1], "%g GHz" % o.f[2])]
adsk.build_and_verify(o.tb, parts)
df = adsk.read_block(adsk.run_sim(o.tb), "SP1.SP")
out = OUT
cols = ["S[%d,%d]" % (i, j) for i in range(1, n + 1) for j in range(1, n + 1)]
with open(out, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["f_GHz"] + sum([[c + "_dB", c + "_deg"] for c in cols], []))
    for f, r in df.iterrows():
        w.writerow(["%.6g" % (f / 1e9)] + sum([["%.3f" % adsk.db(r[c]), "%.2f" % adsk.deg(r[c])] for c in cols], []))
print("f(GHz) " + " ".join("%-16s" % ("S[%d,1]" % i) for i in range(1, n + 1)))   # port-1 drive column
for f, r in df.iterrows():
    print("%5.2f  " % (f / 1e9) + " ".join("%6.2f dB %+6.1f" % (adsk.db(r[c]), adsk.deg(r[c])) for c in ["S[%d,1]" % i for i in range(1, n + 1)]))
print("CSV:", out)
