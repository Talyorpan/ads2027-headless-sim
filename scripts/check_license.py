# -*- coding: utf-8 -*-
"""Check the Keysight EEsof license server (system Python). If lmgrd is up but the vendor daemon
agileesofd is down -> `lmreread -vendor agileesofd` (restarts it) and check again.
  python check_license.py            # check + repair
  python check_license.py --check    # check only
Symptom it fixes: every ADS python script dies at `from keysight.ads import de` with
"ImportError: ADS license not available" / "Failed to load the _pde extension module".
Typical cause (agileesofd.log): after a network change / sleep the daemon logs
"Unknown Hostname <your-pc> ... not available in the local network database" or "Lost connection
to lmgrd, heartbeat timeout" and exits; lmgrd keeps running, so nothing restarts it."""
import os, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adsk_config as C
TOOLS = C.get("EESOF_LIC_TOOLS", required=True)
LMUTIL = os.path.join(TOOLS, "bin", "win32_64", "lmutil.exe")
SERVER = C.get("ADS_LICENSE_SERVER")
LOG = os.path.join(TOOLS, "bin", "agileesofd.log")


def status():
    r = subprocess.run([LMUTIL, "lmstat", "-c", SERVER], capture_output=True, text=True, timeout=60)
    txt = r.stdout + r.stderr
    server_up = "license server UP" in txt
    daemon_up = "agileesofd: UP" in txt
    return server_up, daemon_up, txt


if __name__ == "__main__":
    if not os.path.exists(LMUTIL):
        raise SystemExit("lmutil not found: %s (set EESOF_LIC_TOOLS)" % LMUTIL)
    s, d, txt = status()
    print("lmgrd %s | agileesofd %s" % ("UP" if s else "DOWN", "UP" if d else "DOWN"))
    if d or "--check" in sys.argv:
        sys.exit(0 if d else 1)
    if not s:
        print(txt[-800:])
        raise SystemExit("lmgrd itself is down: start the Windows service 'EEsof EDA License Server' "
                         "(admin: sc start \"EEsof EDA License Server\")")
    if os.path.exists(LOG):
        tail = open(LOG, errors="replace").read().splitlines()[-200:]
        why = [l for l in tail if any(k in l for k in ("Unknown Hostname", "heartbeat", "EXITING", "exited with status"))]
        print("last daemon exit reasons in agileesofd.log:\n  " + "\n  ".join(why[-4:]))
    r = subprocess.run([LMUTIL, "lmreread", "-c", SERVER, "-vendor", "agileesofd"], capture_output=True, text=True, timeout=60)
    print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr)
    time.sleep(8)
    s, d, _ = status()
    print("after lmreread: agileesofd %s" % ("UP" if d else "STILL DOWN (check agileesofd.log)"))
    sys.exit(0 if d else 1)
