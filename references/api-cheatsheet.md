# keysight.ads cheat sheet (ADS 2027, de.version() = 650)

Docs: `<ADS_HOME>\doc\python\{de,dataset,emtools,...}`; examples in `doc/python/de/examples/automation/` (ex_lpf.py, ex_translate_gds.py, ex_make_substrate.py).

```python
from keysight.ads import de, ael, subst
from keysight.ads.de import db_uu
from keysight.ads.experimental_simulation import hpc
import keysight.ads.dataset as ds
```

## Workspace / designs
| Task | Code |
|---|---|
| Open / close workspace | `de.open_workspace(ws)`, `de.close_workspace()`, `de.workspace_is_open()` |
| New schematic | `d = db_uu.create_schematic("LIB:CELL:schematic")` |
| Open | `db_uu.open_design("LIB:CELL:schematic", db_uu.DesignMode.READ_ONLY / APPEND / WRITE)` |
| Transaction | `tr = de.db.Transaction(d, "msg")` … `tr.commit(); d.save_design()` |
| Place a part | `inst = d.add_instance(de.LCVName(lib, cell, "symbol"), (x, y), name="X1", angle=0.0)` |
| Parameters | `inst.parameters["W"].value = "1 mm"`; `list(inst.parameters.keys())` |
| VAR variables | `inst.parameters["Variable Value"].value = [["Pin","30"], ["RFfreq","2e9"]]` |
| Pins | `for p in inst.inst_pins: p.snap_point.x / .y, str(p.inst_term)` |
| Wire / label | `d.add_wire([(x0,y0),(x1,y1)])`, `d.add_net_connection_label((x,y), "net", name)` |
| Ground | `de.LCVName("ads_rflib", "GROUND", "symbol")` |
| Netlist | `d.generate_netlist()` (text, one line per instance: `lib:cell:Name n1 n2 ... params`) |
| Instances | `d.instances` (`.name`, `.master`, `.origin`, `.orient`, `.delete_object()`) |

## Simulation
```python
job = hpc.submit_design_with_settings(d, hpc.LocalResourceSettings(parallel_jobs=1, max_threads_per_job=1, queue_job_locally=False))
job.await_job(timeout_s); job.get_status().value   # "Completed"
job.get_output()                                   # text output
hpc.get_jobs()                                     # leftover jobs: .cancel() / .remove()
```
Results in `<ws>/data/<cell>.ds`: `t = ds.open_dataset_for_reading(path); t.varblock_names; df = t.get("SP1.SP").to_dataframe()`.

## Common parts (lib:cell, parameters)
| Part | lib:cell | Main parameters |
|---|---|---|
| Substrate | ads_tlines:MSUB | H Er Mur Cond T TanD Rough |
| Microstrip line / open stub | ads_tlines:MLIN / MLOC | Subst W L |
| Bend | ads_tlines:MCURVE | Subst W Angle Radius |
| Step / tee / gap | ads_tlines:MSTEP / MTEE_ADS / MGAP | W1 W2 / W1 W2 W3 / W S |
| Via | ads_tlines:VIA2 | D H T Rho W |
| Ideal line | ads_tlines:TLIN | Z E F (E = electrical length in deg at F) |
| R / C / L | ads_rflib:R / C / L | R / C / L |
| DC block / DC feed / current probe | ads_rflib:DC_Block / DC_Feed / I_Probe | — |
| DC source | ads_sources:V_DC | Vdc |
| Single-tone power source | ads_sources:P_1Tone | Num Z P Freq (P="dbmtow(Pin)") |
| Port | ads_simulation:Term | Num Z |
| Ideal 90-deg hybrid | ads_behavioral:Hybrid90 | Loss GainBal PhaseBal Rref; p1->p3 0°, p1->p4 −90°, p2 isolated |
| Touchstone | ads_datacmps:S1P … S4P | File (quoted) |
| Equation-based load (load pull) | ads_datacmps:S1P_Eqn | S[1,1] Z[1] |
| Variables | ads_datacmps:VAR | Variable Value |
| Controllers | ads_simulation:S_Param / HarmonicBalance / ParamSweep / Options | see adsk.sparam / hb / psweep / options |
| Wolfspeed GaN (design kit) | CGH40_r6:CGH40010F_r6_CGH40_r6 etc. | tcase crth; pins 1 gate 2 drain 3/4 source |

## Layout
```python
L = db_uu.create_layout("LIB:CELL:layout")
inst = L.add_instance("ads_tlines:MLIN:layout", (x_mil, y_mil), name="TL1", angle=90.0)
inst.parameters["W"].value = "1.1 mm"
with de.db.ExpressionContext(L) as ec: ec.update_pcell_params(inst)
lid = de.db.LayerId.from_name(L.library, "cond", "drawing")
L.add_rectangle(lid, (x0, y0), (x1, y1))
net = L.find_or_add_net("P1"); term = L.add_term(net, "P1"); L.add_pin(term, L.add_dot(lid, (x, y)), angle=180)
L.bbox  # .x1 .y1 .x2 .y2 (layout user units)
```

## AEL
Any AEL function via `ael.call.<fn>(...)`, constants via `ael.decl.<CONST>` (GUI-only commands such as GDS import are reachable this way).
