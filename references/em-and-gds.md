# EM (Momentum) and GDS import: notes

Both are much more involved than circuit simulation and are not part of `adsk.py`. These notes record what worked headlessly.

## GDS -> ADS layout
- Use Keysight's `strm2oa.exe` (OpenAccess translator shipped with ADS; headless, seconds). Do **not** call `de_import_design` from an `ads.exe -m` AEL batch: it opens the GDSII import-options dialog every time and hangs forever.
- Arguments: `-lib <LIB> -libDefFile <ws>/lib.defs -gds <file> -cell <structure> -view layout -append -logFile <log>`. The cell name equals the GDS top structure name. `-append` and `-overwrite` are mutually exclusive; to replace a cell, delete `<LIB>/<cell>/layout` first and use `-append`.
- Close ADS first. strm2oa returns exit code 0 even on errors: parse "Messages: N error" in the log.
- Layer map file lines: `<oaLayer> <oaPurpose> <gdsLayer> <gdsDatatype>`, e.g. `cond drawing 1 0`. A datatype of −1 is **not** a wildcard; give the exact datatype or the shapes are dropped (OASTRM-80011, "Polygons: 0").
- From the ADS Python: `ael.call.gds_create_importer()` + `gds_import_set_overwrite` / `gds_import_set_layermap_path` + `gds_import_design(importer, gds, lib)`. A library created by script needs `lib.tech.user_units` set.

## Momentum EM headless
- In 2027 the Python `emtools` package covers RFPro / EMPro views only; the classic Momentum `emSetup` has no simple Python interface. `emSetup` / `rfpro` views cannot be opened with `open_design` ("view does not contain a design") and cannot be submitted to hpc.
- Route that worked end to end: place layout ports (at the midpoints of real conductor edges) -> clone an existing `em%Setup` view as files (three files; replace the old cell name everywhere; Momentum microwave mode, simCalculationType=5) -> AEL `dex_em_writeSimulationFiles(lib, cell, "emSetup", simDir)` writes the solver input without starting the engine -> run `adsMomWrapper` on it -> it produces `em%Model` -> instantiate the cell's symbol in a schematic and co-simulate (hpc picks the emModel view by default).
- Co-simulation does **not** create the emModel by itself; without it the S-parameters are wrong.
- Set the solver to one thread (`HPEESOF_MOM_NUM_THREADS=1`) for reproducible results.
- Cell names with upper case / %-encoded characters can hang the headless EM flow; run EM on a lower-case proxy cell and copy its `em%Model/data.000.*` across.
- For microstrip networks the analytical models (MLIN etc.) often agree closely with full-wave EM. Run the optimisation loop on analytical models and verify the final design with EM.
