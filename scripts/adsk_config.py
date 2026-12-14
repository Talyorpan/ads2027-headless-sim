# -*- coding: utf-8 -*-
"""Configuration lookup shared by every script (pure Python, works in the system and the ADS Python).
Order for each key: environment variable -> adsk_config.json next to this file -> auto-detect / default.

  ADS_HOME          ADS 2027 install dir          auto: C:/D:/E: \\Program Files\\Keysight\\ADS2027
  ADS_WS            ADS workspace dir             REQUIRED (no default)
  ADS_LIB           library inside the workspace  REQUIRED (no default)
  EESOF_LIC_TOOLS   EEsof License Tools dir       auto: <ADS_HOME>/../EEsof_License_Tools
  ADS_LICENSE_SERVER  port@host                   default 27009@localhost

adsk_config.json example (keep it out of version control):
  {"ADS_WS": "C:/work/my_wrk", "ADS_LIB": "my_lib"}"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
_FILE = os.path.join(HERE, "adsk_config.json")
_cache = None


def _file():
    global _cache
    if _cache is None:
        _cache = json.load(open(_FILE)) if os.path.exists(_FILE) else {}
    return _cache


def _detect_ads():
    for drive in "CDE":
        for ver in ("ADS2027", "ADS2026", "ADS2025"):
            p = r"%s:\Program Files\Keysight\%s" % (drive, ver)
            if os.path.isdir(os.path.join(p, "tools", "python")):
                return p
    return None


def get(key, required=False):
    v = os.environ.get(key) or _file().get(key)
    if not v:
        if key == "ADS_HOME":
            v = _detect_ads()
        elif key == "EESOF_LIC_TOOLS":
            home = get("ADS_HOME")
            if home:
                c = os.path.join(os.path.dirname(home), "EEsof_License_Tools")
                v = c if os.path.isdir(c) else None
        elif key == "ADS_LICENSE_SERVER":
            v = "27009@localhost"
    if required and not v:
        raise SystemExit("adsk: %s is not set. Set the environment variable or put it in %s "
                         "(see adsk_config.example.json)." % (key, _FILE))
    return v
