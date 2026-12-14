---
name: ads2027-headless-sim
description: Drive Keysight ADS 2027 circuit simulation headlessly through the official Python API (keysight.ads), with no GUI. Build schematics from a Python parts list and verify the netlist, edit parameters in place, run S-parameter / harmonic balance (HB) / parameter sweeps, read datasets and compute Pout / DE / PAE / gain, use Touchstone (S2P/S4P) blocks, generate a layout that matches the schematic and check its pins, call ADS from an optimiser, and repair the license daemon. Includes a tested pitfall list and runnable scripts. Triggers - ADS simulation, ADS Python, keysight.ads, headless ADS, harmonic balance, HB sweep, S-parameter testbench, PA evaluation, load pull, ADS layout generation, "ADS license not available", ADS 仿真, 谐波平衡, 无头 ADS.
license: MIT
compatibility: Windows + Keysight ADS 2027 (bundled Python 3.14) with a valid license; a system Python 3 for the launcher and post-processing.
metadata:
  author: Zhenhang Zhang (School of Aeronautics and Astronautics, Zhejiang University)
  repository: https://github.com/Talyorpan/ads2027-headless-sim
  version: "1.0"
---

# Headless ADS 2027 circuit simulation

Every `keysight.ads` call runs in the **ADS bundled Python**, launched with `scripts/run_ads.py`. The launcher sets HPEESOF_DIR and PATH, skips the license "Product Selection" dialog, and forces single-threaded solvers. Optimisers, plotting and analysis run in your system Python and call ADS scripts as subprocesses.
Read `references/pitfalls.md` before starting. API cheat sheet: `references/api-cheatsheet.md`. EM and GDS import: `references/em-and-gds.md`.

## 0. Setup

1. Configure: copy `scripts/adsk_config.example.json` to `scripts/adsk_config.json` and set `ADS_WS` (workspace folder) and `ADS_LIB` (a library in it). Environment variables of the same name take precedence. `ADS_HOME` is auto-detected (`<drive>:\Program Files\Keysight\ADS2027`); set it if ADS is elsewhere.
2. License: `python scripts/check_license.py`. If any ADS script fails with "ADS license not available" or "Failed to load the _pde extension module", run this first. It restarts the vendor daemon when it is down.
3. **One ADS process per workspace at a time** (OpenAccess single-writer lock). Check for leftover ADS python processes before starting. A GUI session on the same workspace conflicts as well.
4. Test in fresh scratch cell names (e.g. `adsk_xxx`). `build_schematic` **deletes the whole cell folder** of that name.

## 1. Core flow (`scripts/adsk.py`)

```python
import adsk
parts = [adsk.msub(h_mm=0.508, er=3.66, tand=0.0037),
         adsk.term("Term1", 1, "in"), adsk.mlin("TL1", "in", "out", 1.1, 10.0), adsk.term("Term2", 2, "out"),
         adsk.sparam("SP1", "1 GHz", "4 GHz", "0.1 GHz")]
adsk.build_and_verify("adsk_demo", parts)                      # build + per-pin netlist check, raises on mismatch
df = adsk.read_block(adsk.run_sim("adsk_demo"), "SP1.SP")      # pandas; index = freq, complex column "S[2,1]"
adsk.set_params("adsk_demo", ["TL1.L=12 mm", "VAR1.Pin=30"])   # edit in place, no rebuild
```

- A part is `(name, lib, cell, params, nets)`. `nets` follows **pin numbers** (terminal "P3.2" is pin 2). `"gnd"` is ground. Controllers (MSUB / VAR / HB / S_Param / ParamSweep / Options) have `nets=[]`.
- Connections are by net name: every pin gets a short wire stub with a net label, and equal labels form one net. `verify()` checks the generated netlist. **After every build you must see `N/N instances connected as intended`.**
- Parameter values are strings with units (`"10 mm"`, `"28 V"`). String-typed parameters need embedded quotes: `Subst='"MSub1"'`, `SweepVar='"Pin"'`, `File='"C:/x.s4p"'`. HB `Freq` / `Order` are lists.
- For a part you have not used before, run `python scripts/run_ads.py scripts/probe_cell.py lib:cell ...` to get its pin order and parameter names (case-sensitive).
- Results go to `<ws>/data/<cell>.ds`. `adsk.blocks(ds)` lists the varblocks: S-parameters `SP1.SP`; HB with its own sweep `HB1.HB`; HB inside an outer ParamSweep `ParamSweep1.HB1.HB1.HB` (use `read_block(ds, contains="HB")`).

## 2. Tools

| Script | Purpose |
|---|---|
| `scripts/run_ads.py <script> [args]` | Run a script under the ADS Python (start it from system Python) |
| `scripts/check_license.py [--check]` | Check / repair the license vendor daemon |
| `scripts/probe_cell.py lib:cell ...` | Pin order and parameter names of library parts |
| `scripts/sparam_tb.py --s4p f.s4p` or `--cell lib:cell --n N`, `--f start stop step` | N-port S-parameter testbench -> CSV |
| `scripts/examples/ex_hb_pa.py` | Single-transistor PA: HB swept over Pin x outer frequency sweep, Pout / DE / PAE / gain, then `set_params` and re-run |
| `scripts/examples/ex_layout_route.py` | One turtle route emits both schematic and layout, checks layout pin coincidence per net, runs S-parameters |

`ex_hb_pa.py` needs a transistor model library in the workspace (default: the free Wolfspeed CGH40 kit as library `CGH40_r6`; override with `ADSK_PA_DEVICE=lib:cell`). The other scripts use only built-in ADS parts.

## 3. Large-signal PA testbench convention (`adsk.pa_metrics`)

- Load: `iprobe("Iload", "out1", "Vload")` + `term("Term2", 2, "Vload")`. Output power = `0.5·Re(Vload[1]·conj(Iload.i[1]))`.
- Each supply: `vdc("SRCD_x", "VD_x", "28 V")` + `iprobe("ID_x", "VD_x", <circuit node>)`; gates likewise `VG_x` / `IG_x`. DC power = Σ V[0]·I[0]. Pass **every** supply: `pa_metrics(df, [("VD_x","ID_x.i"), ("VG_x","IG_x.i"), ...])`.
- Sweeps: `hb(sweep=("Pin", 10, 40, 2))` for drive, wrapped by `psweep("ParamSweep1", "RFfreq", "1.8 GHz", "3.4 GHz", "0.2 GHz")` for frequency. Declare `RFfreq` and `Pin` in `VAR1`.
- The HB harmonic level is named `harmindex` or `Mix[1]` (load-pull templates). Use `adsk.harm_level(df)` / `adsk.hb_at()` instead of hard-coding it.
- Define saturation explicitly. Max Pout can be gamed by over-driving a Class-C device at ~0 dB gain; prefer "max Pout among drive levels with gain >= a floor (e.g. 6 dB)", and interpolate back-off efficiency at Psat − 6 dB on the rising part.

## 4. Touchstone parts

`adsk.snp("U1", "C:/path/part.s4p", ["a","b","c","d"])` picks `ads_datacmps:S4P` and adds the ground reference pin. Before wiring it into a circuit, check port order and phase with `sparam_tb.py --s4p` against the convention you assume. In HB, harmonics fall outside the file's band: the file should cover the highest harmonic, or at least check how it is extrapolated, otherwise the harmonic terminations are wrong.

## 5. Layout that matches the schematic (details in `references/pitfalls.md`, Layout)

Do not use ADS "generate layout from schematic". Write a pure-Python turtle router as the single source of truth, emitting both the schematic parts and each part's layout pin-1 position / angle:
- `L = db_uu.create_layout("lib:cell:layout")`, `L.add_instance("ads_tlines:MLIN:layout", (x_mil, y_mil), name=, angle=)`. After setting parameters you **must** call `with de.db.ExpressionContext(L) as ec: ec.update_pcell_params(inst)`.
- Re-open the layout, collect `inst_pin.snap_point` per net, and flag any net whose pins differ by > 0.01 mm. Require 0 misaligned nets.
- Put an MGAP (S = pad gap) in parallel with each SMD part: it reserves the pad gap in the layout and adds the gap model to the schematic.
- Layout units are mil (1 mm = 39.37 mil). Local frames of each element are in the header of `ex_layout_route.py`.

## 6. Calling ADS from an optimiser

- Outer loop (system Python, e.g. optuna) -> one subprocess per evaluation running an ADS script: `set_params()` (no rebuild, ~1 s) -> `run_sim()` -> score -> print one line `RESULT_JSON: {...}` for the outer loop to parse. Rebuild the schematic only when the topology changes.
- Single-threaded solvers (set by `run_ads.py`) are required for bit-reproducible results; multi-threaded runs of the same point scatter.
- Give failed evaluations (HB non-convergence, missing points) a finite penalty that is worse than any genuinely poor design, or the optimiser learns to exploit simulator failures.
- **Before stopping an optimiser, make sure no ADS python child is still running.** An orphan keeps `<cell>/schematic/sch.oa.cdslck` locked and every later evaluation fails with "Unable to lock database file". bash kill / taskkill may not stop it; PowerShell `(Get-Process -Id <pid>).Kill()` does, and the lock then clears itself.
