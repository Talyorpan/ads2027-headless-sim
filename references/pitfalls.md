# Pitfalls (all hit in practice)

## Environment / license
- **"ADS license not available" / "Failed to load the _pde extension module"**: almost always the vendor daemon `agileesofd` has died while `lmgrd` is still running. `agileesofd.log` (in `EEsof_License_Tools\bin\`) typically shows "Lost connection to lmgrd, heartbeat timeout expired" or "Unknown Hostname ... not available in the local network database" (after sleep / a network change). lmgrd does not restart it. Fix: `scripts/check_license.py` (runs `lmutil lmreread -c 27009@localhost -vendor agileesofd`); no admin rights or service restart needed.
- `import keysight.ads` needs `HPEESOF_DIR`. `ADS_PRODSEL_AUTOSTART=true` + `ADS_PRODSEL_PREVIOUS=<your product, e.g. b_ads_inclusive>` skip the "Product Selection" modal dialog; without them a headless process can hang silently. Both are set in `run_ads.py`; override `ADS_PRODSEL_PREVIOUS` if your license bundle differs.
- `de.open_workspace()` changes the process working directory. Make relative paths (output files) absolute before opening the workspace.
- ADS writes `de_sim.cfg` / `hpeesofsim.cfg` into the working directory at start-up (`run_ads.py` uses the script's folder). Harmless; ignored by `.gitignore`.
- The workspace is single-writer: the GUI or another script holding the same workspace makes writes fail with lock errors.

## Building schematics
- Pin order comes from the trailing number of the terminal name (`P3.2` = pin 2), not from the iteration order of `inst_pins`. Wolfspeed CGH40xxx models: 1 gate, 2 drain, 3/4 source. S4P: pins 1-4 ports, 5 reference ground.
- Parameter names are case-sensitive and an unknown key raises (`_set` reports inst.param). String parameters need embedded double quotes (`'"MSub1"'`).
- **Two Wolfspeed large-signal models in one netlist** (e.g. CGH40010F + CGH40006P) redefine the subcircuit `hemt_g28v3_r6_CGH40_r6` and HB stops with an error. Add an Options controller with `DuplicateSubckt='"warning"'`; the value must keep its quotes or you get "Undefined parameter". (Check that both definitions are equivalent, e.g. swap the order and compare results.)
- A floating node with no DC path (between two series capacitors) makes HB fail to converge everywhere, while the residual stays tiny and looks converged. Tie such a node to ground through 1 MOhm (numerical only).
- `build_schematic` removes the whole cell folder, **including its layout view**. Regenerate the layout after a rebuild.
- When counting HB non-convergence, count **all** affected rows (simulator log `<ws>/data/<cell>.log`, or NaN in the dataset). Reading only the first lines of the log gives wrong counts.

## Simulation / results
- A job killed mid-submit stays in the hpc queue and later submits fail with "Design Cloud job ... is already running". `run_sim()` cancels and removes leftover jobs first.
- HB inside an outer ParamSweep is the varblock `ParamSweep1.HB1.HB1.HB`, not `HB1.HB`.
- HB harmonic level: usually `harmindex`; in the `HB1Tone_LoadPull` style templates it is `Mix[1]`.
- Voltage columns are named after net labels (`Vload`, `VD_x`); current columns are `<I_Probe name>.i`. Internal nodes without a label are not saved.
- Multi-threaded solvers reorder floating-point reductions, so results of the same point change between runs. `run_ads.py` sets all thread variables to 1.
- "<model>.library is in binary/encrypted format ..." is a warning and can be ignored when the run completes.

## Optimisers
- Stopping an optimiser mid-run can leave an orphan ADS python process that keeps `sch.oa.cdslck` locked; every later evaluation then fails with "Unable to lock database file". bash kill / taskkill / Stop-Process may not stop it; PowerShell `(Get-Process -Id <pid>).Kill()` does.
- Scoring only two or three operating points (e.g. saturated and 6 dB back-off efficiency) can reward a plain Class-B curve as if it were load modulation. Look at the whole DE–Pout curve and the load-impedance trajectory.
- Taking saturation at max Pout lets a Class-C device win on efficiency by over-driving at ~0 dB gain. Use a gain floor.

## Layout
- Local frames (layout units mil): MLIN / MGAP / MLOC pin 1 at the origin, body along +x; MSTEP both pins at the origin; MCURVE Angle=+90 turns left with pin 2 at (R, R); MTEE_ADS pin 1 (0,0), pin 2 (W3,0), stem pin 3 (W3/2, −Wmax/2), i.e. the stem is on the right of the direction of travel (for a left stem place it reversed, pin 1 at the exit); VIA2 both pins at the centre.
- Without `update_pcell_params` after setting parameters, the artwork keeps its default size.
- When a variable length (a meander) is solved from geometry that comes after it, route **twice**: first with a placeholder length to solve the depth, then again with the real depth. Otherwise every later element is placed from the placeholder.
- MCURVE2 requires R > W; use a bend radius of max(1 mm, 1.1·W).
- C_Pad1 / R_Pad1: L1 is the total length and must exceed S, which fails easily. Use MGAP + an ideal lumped part instead.
- A library created with `de.create_new_library` has `user_units=None`; creating a layout in the GUI then fails with "units and resolution are not defined". Set `lib.tech.user_units`. Check `dbu_per_uu` (mil libraries: 10000).
