# -*- coding: utf-8 -*-
"""Example: single-transistor PA, HB swept over Pin (HB's own sweep) x RFfreq (outer ParamSweep),
Pout / DE / PAE / gain per point. Template for any large-signal testbench.
  python ../run_ads.py ex_hb_pa.py            (from this folder; adsk.py is one level up)
Naming convention the metric extraction relies on:
  load:   I_Probe "Iload" from net out1 to node "Vload", Term on "Vload"  -> Vload / Iload.i
  supply: I_Probe "ID_<t>" from node "VD_<t>" (the V_DC node) into the circuit -> VD_<t> / ID_<t>.i
          (same for gates: VG_<t> / IG_<t>.i). Node voltages are saved by name because they carry labels."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import adsk

# Transistor model: Wolfspeed (Cree) CGH40 large-signal design kit, installed into the workspace as
# library CGH40_r6 (free download from Wolfspeed). Any 4-pin FET symbol works: ADSK_PA_DEVICE=lib:cell
DEV = tuple(os.environ.get("ADSK_PA_DEVICE", "CGH40_r6:CGH40010F_r6_CGH40_r6").split(":", 1))   # pins: 1 gate, 2 drain, 3/4 source
CELL = "adsk_ex_hb_pa"
parts = [
    adsk.msub(),
    adsk.p1tone("PORT1", 1, "RFin"),
    adsk.dcblock("DCB_in", "RFin", "g"),
    adsk.dcfeed("DFg", "gb", "g"), adsk.iprobe("IG_a", "VG_a", "gb"), adsk.vdc("SRCG_a", "VG_a", "-2.7 V"),
    (("X_a"), DEV[0], DEV[1], {}, ["g", "d", "gnd", "gnd"]),
    adsk.dcfeed("DFd", "db", "d"), adsk.iprobe("ID_a", "VD_a", "db"), adsk.vdc("SRCD_a", "VD_a", "28 V"),
    adsk.dcblock("DCB_out", "d", "out1"), adsk.iprobe("Iload", "out1", "Vload"),
    adsk.term("Term2", 2, "Vload"),
    adsk.var("VAR1", RFfreq="2.0e9", Pin="20"),
    adsk.hb("HB1", sweep=("Pin", 10, 34, 4)),
    adsk.psweep("ParamSweep1", "RFfreq", "2.0 GHz", "2.4 GHz", "0.2 GHz", sim="HB1"),
    # two Cree models in one netlist redefine the same subckts -> add this (value WITH quotes):
    adsk.options("Options1", DuplicateSubckt='"warning"'),
]
adsk.build_and_verify(CELL, parts)
ds = adsk.run_sim(CELL)
print("blocks:", adsk.blocks(ds))
df = adsk.read_block(ds, contains="HB")
rows = adsk.pa_metrics(df, [("VD_a", "ID_a.i"), ("VG_a", "IG_a.i")])
print(" f(GHz)  Pin  Pout   DE    PAE   Gain")
for r in rows:
    print(" %5.2f  %4.0f  %5.2f  %5.1f  %5.1f  %5.2f" % (r["f"] / 1e9, r["pin"], r["pout"], r["de"], r["pae"], r["gain"]))
# in-place parameter edit + re-run (no rebuild): change the gate bias and the drive range
adsk.set_params(CELL, ['SRCG_a.Vdc=-3.0 V', "HB1.Stop=30"])
rows = adsk.pa_metrics(adsk.read_block(adsk.run_sim(CELL), contains="HB"), [("VD_a", "ID_a.i"), ("VG_a", "IG_a.i")])
print("after set_params: %d points, last Pout %.2f dBm" % (len(rows), rows[-1]["pout"]))
