# -*- coding: utf-8 -*-
"""adsk - headless ADS 2027 circuit simulation toolkit (runs ONLY under the ADS bundled Python;
launch scripts with run_ads.py). Distilled from PA / Doherty / LMBA optimisation testbenches.

Workflow:  parts list -> build_schematic() -> verify() -> [set_params()] -> run_sim() -> read_block()

A part is a 5-tuple (name, lib, cell, params, nets):
  params: {ParamName: "string value"} (lists for repeated params, e.g. HB Freq=["RFfreq"])
  nets  : net names in PIN ORDER (pin k of the symbol -> nets[k-1]); "gnd" = ground;
          [] = no pins (controllers: MSUB, VAR, HarmonicBalance, S_Param, ParamSweep, Options)
Connectivity is by NAME: each pin gets a short wire stub with a net label; equal labels = one net.
"""
import os, re, math, shutil
from keysight.ads import de
from keysight.ads.de import db_uu

import adsk_config as _C
WS = _C.get("ADS_WS")            # may be None here; functions fall back to it and fail clearly
LIB = _C.get("ADS_LIB")


# ----------------------------------------------------------------- workspace
def _ws(ws):
    return ws or WS or _C.get("ADS_WS", required=True)


def _lib(lib):
    return lib or LIB or _C.get("ADS_LIB", required=True)


def open_ws(ws=None):
    """NOTE: opening a workspace changes the process cwd -> resolve relative paths before calling."""
    if de.workspace_is_open():
        de.close_workspace()
    de.open_workspace(_ws(ws))


def close_ws():
    if de.workspace_is_open():
        de.close_workspace()


# ----------------------------------------------------------------- part helpers
def mm(v): return "%.6g mm" % v
SUB = '"MSub1"'


def msub(name="MSub1", h_mm=0.508, er=3.66, tand=0.0037, t_mm=0.035, cond="5.8E+7"):
    return (name, "ads_tlines", "MSUB", dict(H=mm(h_mm), Er="%g" % er, Mur="1", Cond=cond, T=mm(t_mm),
                                             TanD="%g" % tand, Rough="0 mm"), [])
def mlin(n, a, b, w, l, sub=SUB):  return (n, "ads_tlines", "MLIN", dict(Subst=sub, W=mm(w), L=l if isinstance(l, str) else mm(l)), [a, b])
def mloc(n, a, w, l, sub=SUB):     return (n, "ads_tlines", "MLOC", dict(Subst=sub, W=mm(w), L=mm(l)), [a])
def mtee(n, a, b, c, w1, w2, w3, sub=SUB):
    return (n, "ads_tlines", "MTEE_ADS", dict(Subst=sub, W1=mm(w1), W2=mm(w2), W3=mm(w3)), [a, b, c])
def res(n, a, b, v):   return (n, "ads_rflib", "R", dict(R=v), [a, b])
def cap(n, a, b, v):   return (n, "ads_rflib", "C", dict(C=v), [a, b])
def ind(n, a, b, v):   return (n, "ads_rflib", "L", dict(L=v), [a, b])
def iprobe(n, a, b):   return (n, "ads_rflib", "I_Probe", {}, [a, b])      # current a -> b, read "<n>.i"
def dcblock(n, a, b):  return (n, "ads_rflib", "DC_Block", {}, [a, b])
def dcfeed(n, a, b):   return (n, "ads_rflib", "DC_Feed", {}, [a, b])
def vdc(n, a, v):      return (n, "ads_sources", "V_DC", dict(Vdc=v), [a, "gnd"])
def term(n, num, a, z="50 Ohm"): return (n, "ads_simulation", "Term", dict(Num=str(num), Z=z), [a, "gnd"])
def p1tone(n, num, a, p="dbmtow(Pin)", f="RFfreq", z="50 Ohm"):
    return (n, "ads_sources", "P_1Tone", dict(Num=str(num), Z=z, P=p, Freq=f), [a, "gnd"])
def snp(n, path, nets):
    """Touchstone block; nets = the N signal nets, ground reference pin added. Cell S<N>P."""
    return (n, "ads_datacmps", "S%dP" % len(nets), dict(File='"%s"' % path.replace("\\", "/")), list(nets) + ["gnd"])
def var(n="VAR1", **kv):
    return (n, "ads_datacmps", "VAR", {"Variable Value": [[k, str(v)] for k, v in kv.items()]}, [])
def sparam(n="SP1", start="1 GHz", stop="4 GHz", step="0.1 GHz"):
    return (n, "ads_simulation", "S_Param", dict(Start=start, Stop=stop, Step=step), [])
def hb(n="HB1", freq="RFfreq", order=5, maxorder=4, sweep=None):
    """sweep = (var, start, stop, step) of the HB's own sweep (e.g. ("Pin", 10, 40, 2))."""
    p = dict(Freq=[freq], Order=[str(order)], MaxOrder=str(maxorder))
    if sweep:
        p.update(SweepVar='"%s"' % sweep[0], Start=str(sweep[1]), Stop=str(sweep[2]), Step=str(sweep[3]))
    return (n, "ads_simulation", "HarmonicBalance", p, [])
def psweep(n, var_, start, stop, step, sim="HB1"):
    """Outer ParamSweep over another analysis (values with units, e.g. "1.8 GHz")."""
    return (n, "ads_simulation", "ParamSweep", dict(SweepVar='"%s"' % var_, SimInstanceName=['"%s"' % sim, '', '', '', '', ''],
                                                   Start=str(start), Stop=str(stop), Step=str(step)), [])
def options(n="Options1", **kv):
    return (n, "ads_simulation", "Options", {k: v for k, v in kv.items()}, [])


# ----------------------------------------------------------------- build / verify
def _tname(p):
    return re.search(r'"([^"]+)"', str(p.inst_term)).group(1)


def _pin_index(p):
    return int(re.search(r"(\d+)$", _tname(p)).group(1)) - 1     # "P3.2" / "P2" -> pin 2 -> index 1


def _set(inst, k, v):
    try:
        inst.parameters[k].value = v
    except Exception as e:
        raise RuntimeError("set %s.%s=%r failed: %s" % (inst.name, k, v, e))


def _pin_dir(inst):
    pts = [(p.snap_point.x, p.snap_point.y) for p in inst.inst_pins]
    cx = sum(x for x, _ in pts) / len(pts); cy = sum(y for _, y in pts) / len(pts)
    out = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        if abs(dx) < 1e-9 and abs(dy) < 1e-9: out.append((-1.0, 0.0))
        elif abs(dx) >= abs(dy): out.append((1.0 if dx > 0 else -1.0, 0.0))
        else: out.append((0.0, 1.0 if dy > 0 else -1.0))
    return out


def build_schematic(cell, parts, ws=None, lib=None, stub_len=0.5):
    """(Re)create <lib>:<cell>:schematic from `parts`. DELETES the whole cell folder first (its
    layout / other views too). Returns the design; the workspace stays OPEN (call verify(), then
    close_ws())."""
    ws, lib = _ws(ws), _lib(lib)
    close_ws()
    path = os.path.join(ws, lib, cell)
    if os.path.isdir(path):
        shutil.rmtree(path)
    de.open_workspace(ws)
    d = db_uu.create_schematic("%s:%s:schematic" % (lib, cell))
    tr = de.db.Transaction(d, "build")
    ng, nctl = 0, 0
    for k, (name, plib, pcell, prm, nets) in enumerate(parts):
        if nets:
            xy = ((k % 8) * 4.0, -(k // 8) * 4.0)
        else:
            xy = (nctl * 4.0, 6.0); nctl += 1
        inst = d.add_instance(de.LCVName(plib, pcell, "symbol"), xy, name=name, angle=0.0)
        for key, val in prm.items():
            _set(inst, key, val)
        if not nets:
            continue
        for p, (dx, dy) in zip(inst.inst_pins, _pin_dir(inst)):
            idx = _pin_index(p)
            if idx >= len(nets):
                raise RuntimeError("%s (%s:%s) pin %d has no net in %s" % (name, plib, pcell, idx + 1, nets))
            net = nets[idx]
            sx, sy = p.snap_point.x, p.snap_point.y
            ex, ey = sx + dx * stub_len, sy + dy * stub_len
            d.add_wire([(sx, sy), (ex, ey)])
            if net == "gnd":
                ng += 1
                d.add_instance(de.LCVName("ads_rflib", "GROUND", "symbol"), (ex, ey), name="G%d" % ng, angle=0.0)
            else:
                d.add_net_connection_label((ex, ey), "net", net)
    tr.commit(); d.save_design()
    return d


def verify(d, parts, quiet=False):
    """Netlist the design and check every part's pins landed on the intended nets.
    Returns (ok, netlist_text)."""
    nl = d.generate_netlist()
    lines = {}
    for ln in nl.splitlines():
        m = re.match(r'^\s*"?([^\s":]+(?::[^\s":]+)*)"?:(\S+)\s+(.*)$', ln)
        if m:
            lines[m.group(2)] = m.group(3).split()
    bad = 0
    for name, _, _, _, nets in parts:
        if not nets:
            continue
        got = lines.get(name)
        exp = ["0" if n == "gnd" else n for n in nets]
        if got is None or got[:len(exp)] != exp:
            bad += 1
            print("[verify] MISMATCH %s: expected %s got %s" % (name, exp, got[:len(exp)] if got else None))
    n = len([p for p in parts if p[4]])
    if not quiet:
        print("[verify] %d/%d instances connected as intended" % (n - bad, n), flush=True)
    return bad == 0, nl


def build_and_verify(cell, parts, ws=None, lib=None):
    d = build_schematic(cell, parts, ws, lib)
    ok, nl = verify(d, parts)
    close_ws()
    if not ok:
        raise RuntimeError("netlist mismatch in %s (see [verify] lines)" % cell)
    return nl


# ----------------------------------------------------------------- edit in place
def set_params(cell, assigns, ws=None, lib=None, quiet=True):
    """Edit an existing schematic without rebuilding. assigns: ["INST.PARAM=VALUE", ...]
    VAR instances: "VAR1.Pin=30" edits/appends the 'Variable Value' row."""
    ws, lib = _ws(ws), _lib(lib)
    open_ws(ws)
    d = db_uu.open_design("%s:%s:schematic" % (lib, cell), db_uu.DesignMode.APPEND)
    by = {i.name: i for i in d.instances}
    tr = de.db.Transaction(d, "set params")
    for s in assigns:
        lhs, val = s.split("=", 1); iname, key = lhs.split(".", 1)
        inst = by[iname]
        if "Variable Value" in inst.parameters.keys() and key not in inst.parameters.keys():
            p = inst.parameters["Variable Value"]
            rows = [list(r) for r in p.value]
            for r in rows:
                if r[0] == key:
                    r[1] = val; break
            else:
                rows.append([key, val])
            p.value = rows
        else:
            inst.parameters[key].value = val
        if not quiet:
            print("[set] %s.%s = %s" % (iname, key, val))
    tr.commit(); d.save_design(); close_ws()


# ----------------------------------------------------------------- simulate
def run_sim(cell, ws=None, lib=None, timeout=60 * 60, threads=1):
    """Submit the schematic (all its analyses) to the local hpc queue, wait, return the dataset path
    <ws>/data/<cell>.ds. Cancels/removes stale jobs first (a job killed mid-submit blocks all later
    submits with 'Design Cloud job ... is already running')."""
    from keysight.ads.experimental_simulation import hpc
    ws, lib = _ws(ws), _lib(lib)
    open_ws(ws)
    try:
        for j in list(hpc.get_jobs()):
            try:
                if j.get_status().value != "Completed":
                    j.cancel()
            except Exception:
                pass
            try:
                j.remove()
            except Exception:
                pass
    except Exception:
        pass
    d = db_uu.open_design("%s:%s:schematic" % (lib, cell), db_uu.DesignMode.READ_ONLY)
    job = hpc.submit_design_with_settings(d, hpc.LocalResourceSettings(
        parallel_jobs=1, max_threads_per_job=threads, queue_job_locally=False))
    job.await_job(timeout)
    st = job.get_status().value
    out = ""
    try:
        out = job.get_output() or ""
    except Exception:
        pass
    close_ws()
    if st != "Completed":
        raise RuntimeError("simulation %s not completed (status=%s)\n%s" % (cell, st, out[-2000:]))
    return os.path.join(ws, "data", cell + ".ds")


def sim_log(cell, ws=None):
    """Simulator text log of the last run (non-convergence messages etc.), '' if none."""
    for p in (os.path.join(_ws(ws), "data", cell + ".log"),):
        if os.path.exists(p):
            return open(p, errors="replace").read()
    return ""


# ----------------------------------------------------------------- read results
def blocks(dspath):
    import keysight.ads.dataset as ds
    return list(ds.open_dataset_for_reading(dspath).varblock_names)


def read_block(dspath, name=None, contains="HB"):
    """pandas DataFrame of one varblock ("SP1.SP", "HB1.HB", or 'ParamSweep1.HB1.HB' ...).
    name=None -> first block whose name contains `contains`. Index = sweep vars (+ harmonic level)."""
    import keysight.ads.dataset as ds
    t = ds.open_dataset_for_reading(dspath)
    vb = name or next(v for v in t.varblock_names if contains in v)
    return t.get(vb).to_dataframe()


def harm_level(df):
    """Name of the harmonic-index level of an HB frame: 'harmindex' or 'Mix[1]' (load-pull style)."""
    for k in ("harmindex", "Mix[1]"):
        if k in df.index.names:
            return k
    return None


def hb_at(df, harm, **sweep):
    """Row (Series) of an HB frame at harmonic `harm` and the given sweep values, e.g.
    hb_at(df, 1, RFfreq=2.4e9, Pin=30)["Vload"]."""
    lv = list(df.index.names); h = harm_level(df)
    keys = dict(sweep); keys[h] = harm
    levels = [lv.index(k) for k in keys]
    return df.xs(tuple(keys.values()), level=levels).iloc[0]


def pa_metrics(df, supplies, vload="Vload", iload="Iload.i", f="RFfreq", pin="Pin"):
    """Pout / DE / PAE / gain for every (f, pin) of an HB frame.
    supplies: [("VD_b1", "ID_b1.i"), ("VG_b1", "IG_b1.i"), ...] node voltage + I_Probe current pairs
    (DC power = sum V[0]*I[0]). Returns list of dicts sorted by f, pin."""
    lv = list(df.index.names); h = harm_level(df)
    fi, pi, hi = lv.index(f), lv.index(pin), lv.index(h)
    val = lambda a, b, k, col: df.xs((a, b, k), level=(fi, pi, hi))[col].iloc[0]
    out = []
    for a, b in sorted(set((k[fi], k[pi]) for k in df.index)):
        try:
            pl = (0.5 * val(a, b, 1, vload) * val(a, b, 1, iload).conjugate()).real
            pdc = sum((val(a, b, 0, v) * val(a, b, 0, i)).real for v, i in supplies if v in df.columns and i in df.columns)
        except Exception as e:
            print("  skip %s=%g %s=%g: %s" % (f, a, pin, b, e)); continue
        pavs = 10 ** ((b - 30) / 10.0)
        po = 10 * math.log10(pl) + 30 if pl > 0 else float("nan")
        out.append(dict(f=a, pin=b, pout=po, de=100 * pl / pdc if pdc else float("nan"),
                        pae=100 * (pl - pavs) / pdc if pdc else float("nan"), gain=po - b))
    return out


def db(z): return max(-300.0, 20 * math.log10(abs(z) + 1e-300))
def deg(z): return math.degrees(math.atan2(z.imag, z.real))


# ----------------------------------------------------------------- discovery
def probe_parts(cands, ws=None, lib=None, scratch="adsk_probe_scratch"):
    """For each (lib, cell): pin terminal names (in pin order as listed) and parameter keys.
    Builds a scratch cell and deletes it. Returns {(lib,cell): dict(pins=[...], params=[...])} or error."""
    ws, lib = _ws(ws), _lib(lib)
    open_ws(ws)
    path = os.path.join(ws, lib, scratch)
    if os.path.isdir(path):
        shutil.rmtree(path)
    d = db_uu.create_schematic("%s:%s:schematic" % (lib, scratch))
    tr = de.db.Transaction(d, "probe")
    res = {}
    for k, (pl, pc) in enumerate(cands):
        try:
            inst = d.add_instance(de.LCVName(pl, pc, "symbol"), (k * 8.0, 0.0), name="P%d" % k, angle=0.0)
            pins = [_tname(p) for p in inst.inst_pins]
            try:
                keys = list(inst.parameters.keys())
            except Exception:
                keys = []
            res[(pl, pc)] = dict(pins=pins, params=keys)
        except Exception as e:
            res[(pl, pc)] = dict(error=(str(e).splitlines() or [type(e).__name__])[0][:120])
    try:
        tr.commit()
    except Exception:
        pass
    close_ws()
    shutil.rmtree(path, ignore_errors=True)
    return res
