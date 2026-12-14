# -*- coding: utf-8 -*-
"""Launcher (run with ANY system Python): run <script> [args...] under the ADS 2027 bundled Python
with the environment ADS needs, stream stdout, print the stderr tail on failure.

  python run_ads.py my_build.py --cell foo
  ADS_HOME is auto-detected; ADS_WS / ADS_LIB come from env or adsk_config.json (see adsk_config.py).

The script's own directory is the working directory and is on sys.path, so `import adsk` works when
the script sits next to adsk.py (or put adsk.py's folder on PYTHONPATH)."""
import os, sys, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adsk_config as C
ADS = C.get("ADS_HOME", required=True)
ADS_PY = os.path.join(ADS, "tools", "python", "python.exe")


def ads_env():
    e = dict(os.environ)
    e["HPEESOF_DIR"] = ADS                                  # import keysight.ads fails without it
    e["PATH"] = os.path.join(ADS, "bin") + os.pathsep + e.get("PATH", "")
    e["ADS_PRODSEL_AUTOSTART"] = "true"                     # skip the license "Product Selection" dialog
    e["ADS_PRODSEL_PREVIOUS"] = e.get("ADS_PRODSEL_PREVIOUS", "b_ads_inclusive")
    e["PYTHONUNBUFFERED"] = "1"
    for v in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
              "ADS_NUM_THREADS", "HPEESOF_MOM_NUM_THREADS"):
        e[v] = "1"                                          # single thread = bit-reproducible results
    pp = [HERE] + ([e["PYTHONPATH"]] if e.get("PYTHONPATH") else [])
    e["PYTHONPATH"] = os.pathsep.join(pp)
    return e


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    script = os.path.abspath(sys.argv[1])
    r = subprocess.run([ADS_PY, script] + sys.argv[2:], env=ads_env(), cwd=os.path.dirname(script),
                       stderr=subprocess.PIPE, text=True)
    if r.returncode:
        sys.stdout.write("=== STDERR (tail) ===\n" + r.stderr[-3000:] + "\n")
    print("rc=%d" % r.returncode)
    sys.exit(r.returncode)
