#!/usr/bin/env python3
"""Helper for Creality's built-in power-loss resume on a rooted K1 / K1 Max
running GuppyScreen (which has no resume prompt of its own).

Modes:
  check    At power-up: if a saved power-loss job exists, show a Resume /
           Discard / Later prompt in GuppyScreen and Fluidd.
  resume   Restart the saved job with SDCARD_PRINT_FILE ... ISCONTINUEPRINT=1.
  discard  Forget the saved job (same as Creality's cancel does).
  savemesh Copy the mesh just probed (KAMP) into printer.cfg's SAVE_CONFIG
           block as profile "default", the profile Creality's resume loads.

Runs under Klipper's gcode_shell_command, which waits for the script's
output, so the script detaches at once and talks back to Klipper through
Moonraker's local HTTP API (127.0.0.1:7125, a trusted client).
Python 3.8 standard library only (Klipper's own venv).
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

MOONRAKER = "http://127.0.0.1:7125"
STATE_FILE = "/usr/data/creality/userdata/config/print_file_name.json"
GCODE_DIR = "/usr/data/printer_data/gcodes"
LOG_FILE = "/usr/data/printer_data/logs/plr_resume.log"
PROMPT_DELAY = 20  # seconds after Klipper is ready, so GuppyScreen is listening
RESUME_MACRO = "AA_RESUME_POWER_LOSS"
PRINTER_CFG = "/usr/data/printer_data/config/printer.cfg"
AUTOSAVE_MARK = "#*# <---------------------- SAVE_CONFIG ---------------------->"
MESH_KEYS = ["x_count", "y_count", "mesh_x_pps", "mesh_y_pps", "algo",
             "tension", "min_x", "max_x", "min_y", "max_y"]


def log(msg):
    try:
        with open(LOG_FILE, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def http(path, data=None, timeout=600):
    url = MOONRAKER + path
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def gcode(script):
    log("gcode: %s" % script.replace("\n", " | "))
    return http("/printer/gcode/script", {"script": script})


def say(msg, kind="echo"):
    msg = msg.replace('"', "'")
    gcode('RESPOND TYPE=%s MSG="%s"' % (kind, msg))


def wait_ready(limit=180):
    end = time.time() + limit
    while time.time() < end:
        try:
            st = http("/printer/info", timeout=5)["result"]["state"]
            if st == "ready":
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def print_state():
    q = http("/printer/objects/query?print_stats", timeout=10)
    return q["result"]["status"]["print_stats"]["state"]


def saved_job():
    """Return the saved file path relative to the gcodes folder, or None."""
    if not os.path.exists(STATE_FILE):
        return None
    try:
        with open(STATE_FILE) as f:
            path = json.load(f).get("file_path", "")
    except (OSError, ValueError) as e:
        log("bad state file: %s" % e)
        return None
    prefix = GCODE_DIR.rstrip("/") + "/"
    if not path.startswith(prefix) or not os.path.isfile(path):
        log("saved file missing or outside gcodes: %r" % path)
        return None
    return path[len(prefix):]


def eeprom_has_position():
    """True if the EEPROM holds a saved file position (byte 1 != 255).
    EEPROM_IS_FIRST_USED prints 'EEPROM_IS_USED val:N state:BOOL', where
    state True means the EEPROM is marked empty."""
    since = time.time() - 1
    gcode("EEPROM_IS_FIRST_USED")
    store = http("/server/gcode_store?count=50", timeout=10)["result"]["gcode_store"]
    for item in reversed(store):
        if item.get("time", 0) < since:
            continue
        m = re.search(r"EEPROM_IS_USED val:(\d+) state:(True|False)", item.get("message", ""))
        if m:
            return m.group(2) == "False"
    raise RuntimeError("no EEPROM_IS_FIRST_USED reply found")


def clean(text):
    return re.sub(r'["|\n]', "_", text)


def do_check():
    if not wait_ready():
        log("klipper not ready, giving up")
        return
    rel = saved_job()
    if rel is None:
        return
    if not eeprom_has_position():
        log("state file present but EEPROM empty (lost during first layers)")
        say("Power-loss job %s has no saved position (power was lost in the "
            "first layers). It cannot be resumed; run _PLR_DISCARD to clear it." % clean(rel), "error")
        return
    time.sleep(PROMPT_DELAY)
    name = clean(os.path.basename(rel))
    gcode("\n".join([
        'RESPOND TYPE=command MSG="action:prompt_begin Power loss detected"',
        'RESPOND TYPE=command MSG="action:prompt_text Resume %s from where it stopped?"' % name,
        'RESPOND TYPE=command MSG="action:prompt_text Check the bed and nozzle are clear first."',
        'RESPOND TYPE=command MSG="action:prompt_footer_button Resume|%s|primary"' % RESUME_MACRO,
        'RESPOND TYPE=command MSG="action:prompt_footer_button Discard|_PLR_DISCARD|error"',
        'RESPOND TYPE=command MSG="action:prompt_footer_button Later|_PLR_CLOSE_PROMPT|secondary"',
        'RESPOND TYPE=command MSG="action:prompt_show"',
    ]))


def do_resume():
    time.sleep(1)  # let the calling macro finish and release the G-code queue
    gcode('RESPOND TYPE=command MSG="action:prompt_end"')
    state = print_state()
    if state in ("printing", "paused"):
        say("Not resuming: a print is already %s." % state, "error")
        return
    rel = saved_job()
    if rel is None:
        say("No saved power-loss job found.", "error")
        return
    if not eeprom_has_position():
        say("Not resuming %s: no saved position in EEPROM (power was lost in "
            "the first layers). Starting it would reprint from line 1." % clean(rel), "error")
        return
    say("Resuming %s after power loss..." % clean(rel))
    gcode('SDCARD_PRINT_FILE FILENAME="%s" ISCONTINUEPRINT=1' % rel.replace('"', ""))


def do_discard():
    time.sleep(1)
    gcode('RESPOND TYPE=command MSG="action:prompt_end"')
    if print_state() in ("printing", "paused"):
        say("Not discarding: a print is running.", "error")
        return
    try:
        os.remove(STATE_FILE)
    except FileNotFoundError:
        pass
    gcode("EEPROM_WRITE_BYTE ADDR=1 VAL=255")
    say("Saved power-loss job discarded.")


def mesh_block(profile, version):
    """Build the '#*# [bed_mesh default]' block the way Klipper writes it."""
    out = ["#*# [bed_mesh default]", "#*# version = %s" % version, "#*# points ="]
    for row in profile["points"]:
        out.append("#*# \t  " + ", ".join("%.6f" % v for v in row))
    params = profile["mesh_params"]
    for key in MESH_KEYS:
        out.append("#*# %s = %s" % (key, params[key]))
    out.append("#*# ")
    return out


def mesh_problem(prof):
    """Klipper reads every PROFILE_OPTIONS key of a stored profile with no
    default, so a missing key would stop Klipper starting. Refuse to write
    anything incomplete or inconsistent."""
    import math
    if not prof or not prof.get("points"):
        return "no 'default' mesh in memory"
    params = prof.get("mesh_params") or {}
    missing = [k for k in MESH_KEYS if k not in params]
    if missing:
        return "missing " + ",".join(missing)
    try:
        xc, yc = int(params["x_count"]), int(params["y_count"])
        for k in ("mesh_x_pps", "mesh_y_pps"):
            int(params[k])
        for k in ("tension", "min_x", "max_x", "min_y", "max_y"):
            if not math.isfinite(float(params[k])):
                return "bad " + k
    except (TypeError, ValueError):
        return "non-numeric mesh parameter"
    if params["algo"] not in ("lagrange", "bicubic", "direct"):
        return "unknown algo %r" % params["algo"]
    pts = prof["points"]
    if len(pts) != yc or any(len(r) != xc for r in pts):
        return "points are not %dx%d" % (xc, yc)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for r in pts for v in r):
        return "bad point value"
    if not (float(params["min_x"]) < float(params["max_x"]) and
            float(params["min_y"]) < float(params["max_y"])):
        return "bad mesh bounds"
    return None


def do_savemesh():
    time.sleep(1)
    q = http("/printer/objects/query?bed_mesh", timeout=10)
    prof = q["result"]["status"]["bed_mesh"]["profiles"].get("default")
    problem = mesh_problem(prof)
    if problem:
        log("mesh not saved: %s" % problem)
        say("Power-loss helper: mesh not saved (%s)." % problem, "error")
        return
    with open(PRINTER_CFG) as f:
        lines = f.read().split("\n")
    try:
        mark = lines.index(AUTOSAVE_MARK)
    except ValueError:
        say("Power-loss helper: printer.cfg has no SAVE_CONFIG block, mesh not saved.", "error")
        return
    start = None
    for i in range(mark + 1, len(lines)):
        if lines[i].strip() == "#*# [bed_mesh default]":
            start = i
            break
    version = 1
    if start is None:
        while lines and lines[-1] == "":
            lines.pop()
        start = end = len(lines)
    else:
        end = start + 1
        while end < len(lines) and not lines[end].startswith("#*# ["):
            m = re.match(r"#\*# version = (\d+)", lines[end])
            if m:
                version = m.group(1)
            end += 1
    new = lines[:start] + mesh_block(prof, version) + lines[end:]
    if new[-1] != "":
        new.append("")
    tmp = PRINTER_CFG + ".plr_tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(new))
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, PRINTER_CFG)
    log("saved %dx%d mesh to printer.cfg as default" % (
        len(prof["points"][0]), len(prof["points"])))
    say("Power-loss helper: print mesh saved as 'default' for resume.")


def detach():
    """Double-fork so gcode_shell_command returns at once."""
    if os.fork() > 0:
        sys.exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    actions = {"check": do_check, "resume": do_resume, "discard": do_discard,
               "savemesh": do_savemesh}
    if mode not in actions:
        print("usage: plr_resume.py check|resume|discard|savemesh")
        sys.exit(2)
    print("plr_resume: %s started (log: %s)" % (mode, LOG_FILE))
    sys.stdout.flush()
    detach()
    try:
        actions[mode]()
    except Exception as e:  # report, never crash silently
        log("error in %s: %r" % (mode, e))
        try:
            say("Power-loss helper error: %s" % clean(str(e)), "error")
        except Exception:
            pass


if __name__ == "__main__":
    main()
