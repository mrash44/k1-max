# k1-power-loss-resume: specs

Adds a resume button for the Creality K1 / K1 Max built-in power-loss
recovery when the stock screen has been replaced by GuppyScreen.

Creality's Klipper (`klippy/extras/virtual_sdcard.py`) already saves the
running file and its byte position (to the `bl24c16f` EEPROM, about every
5 s) for every print, including ones started from Fluidd. Normally the stock
screen asks to resume at power-up. GuppyScreen doesn't, so this tool:

1. Checks at power-up for a saved job and shows a **Resume / Discard / Later**
   prompt in GuppyScreen and Fluidd (Klipper `action:prompt_*`).
2. Adds the macro `AA_RESUME_POWER_LOSS`, which sorts first in GuppyScreen's
   macro list (Guppy lists macros in plain ASCII order and hides names that
   start with `_`).
3. Adds `_PLR_DISCARD` to forget a saved job.
4. Adds `_PLR_SAVE_MESH`, which makes the resume use the print's own KAMP mesh
   (see "Mesh" below).

## Requirements (checked on the K1 Max, 2026-12-06)

- Rooted K1 / K1 Max with Creality's stock Klipper (`/usr/share/klipper`,
  Python 3.8 venv `/usr/share/klippy-env`).
- `[bl24c16f]` in `printer.cfg`, and `power_loss.switch: true` in
  `/usr/data/creality/userdata/config/user_print_refer.json`.
- Helper Script's Gcode Shell Command (`gcode_shell_command.py`).
- Moonraker on `127.0.0.1:7125`, with 127.0.0.0/8 as a trusted client.
- GuppyScreen with prompt support (`grep -c prompt_begin /usr/data/guppyscreen/guppyscreen` > 0).

## Files

| File | Goes to (on the printer) |
|---|---|
| `power_loss_resume.cfg` | `/usr/data/printer_data/config/Power-Loss-Resume/` |
| `plr_resume.py` | `/usr/data/printer_data/config/Power-Loss-Resume/` |

## Install

1. Back up `printer.cfg` and the file holding the **active** START_PRINT to
   `/usr/data/plr-install-backup/` (outside the Git-backed config folder).
2. Copy both files to `/usr/data/printer_data/config/Power-Loss-Resume/`.
3. In `printer.cfg`, add this line after the other `[include ...]` lines
   (above the `#*# SAVE_CONFIG` block):
   `[include Power-Loss-Resume/power_loss_resume.cfg]`
4. Find the START_PRINT Klipper actually uses. More than one file can define
   it, and the one included last wins. Check with
   `grep -rn "^\[gcode_macro START_PRINT\]" /usr/data/printer_data/config/`
   and the include order in printer.cfg. With the Helper Script's KAMP
   installed, the active one is `Helper-Script/KAMP/Start_Print.cfg` (it
   overrides one in `gcode_macro.cfg`).
5. In the active START_PRINT, add `_PLR_SAVE_MESH` on the line after the mesh
   is finished: after `BED_MESH_PROFILE LOAD=adaptive` in the Helper Script
   version, or after `BED_MESH_CALIBRATE` if there is no profile save/load.
   Same indentation, no other changes.
6. Run `FIRMWARE_RESTART` while idle (not an SSH reboot).
7. Check: `AA_RESUME_POWER_LOSS`, `_PLR_DISCARD` and `_PLR_SAVE_MESH` show in
   the console's command list (`HELP`).

## Test

1. Start a short print. After the mesh, the console shows
   `Power-loss helper: print mesh saved as 'default' for resume.`
2. Let it get past layer 3, pull the plug, wait 10 s, power on.
3. About 20-30 s after Klipper is ready, GuppyScreen and Fluidd show
   **Power loss detected** with Resume / Discard / Later.
4. Press Resume (or run `AA_RESUME_POWER_LOSS`). Watch the first resumed
   layer (it runs at 20% speed) and baby-step if needed.
5. If anything is off, read `/usr/data/printer_data/logs/plr_resume.log` and
   grep `power_loss` in `klippy.log`.

## Commands

| Command | What it does |
|---|---|
| `AA_RESUME_POWER_LOSS` | Runs `SDCARD_PRINT_FILE FILENAME="<saved file>" ISCONTINUEPRINT=1` |
| `_PLR_DISCARD` | Deletes `print_file_name.json` and marks the EEPROM empty (`EEPROM_WRITE_BYTE ADDR=1 VAL=255`) |
| `_PLR_SAVE_MESH` | Writes the mesh just probed into printer.cfg's SAVE_CONFIG block as `[bed_mesh default]` |
| `_PLR_CLOSE_PROMPT` | Closes the prompt (the "Later" button) |

`plr_resume.py check|resume|discard|savemesh` detaches at once (so
`RUN_SHELL_COMMAND` never blocks Klipper) and then sends G-code through
Moonraker's `/printer/gcode/script`. Log: `/usr/data/printer_data/logs/plr_resume.log`.

## What the resume does (Creality's code, not this tool)

Reheats bed and nozzle, restores fans and M204, lifts Z by `z_safe_g28`
(FORCE_MOVE, via the stock `_IF_HOME_Z` in `sensorless.cfg`), homes X/Y only,
loads bed mesh profile `default`, moves back and continues from the saved
byte. The first resumed layer runs at `M220 S20`.

## Gotchas

- **Two START_PRINT macros.** See Install step 4. Editing one that isn't
  active does nothing, and `_PLR_SAVE_MESH` must be in the active one.

- **Wrong file = fresh print.** If the file name doesn't match the saved one,
  Creality's code clears the saved state and prints from line 1. The macro
  always takes the name from `print_file_name.json`.
- **Power lost in the first layers.** The EEPROM is first written only after
  layer 2 (or Z > 0.6 mm), but the job file is written earlier. In that window
  the tool refuses to resume, because `ISCONTINUEPRINT` would reprint from line 1.
- **Z is not re-homed.** It relies on the bed not moving while the power is off.
## Mesh

Creality's resume hard-codes `BED_MESH_PROFILE LOAD="default"` (in
`gcode_move.py`). KAMP's `BED_MESH_CALIBRATE` also stores its mesh as
`default`, but only in memory, so after a power cut `default` is whatever was
last saved with SAVE_CONFIG. `_PLR_SAVE_MESH` closes that gap: it copies the
in-memory `default` into printer.cfg's `#*# [bed_mesh default]` block
(atomic write, temp file + rename), so a resume after a power cut gets the
same mesh the print was using.

What gets written: `version` plus all ten profile options Klipper requires
when it loads a stored profile (`x_count`, `y_count`, `mesh_x_pps`,
`mesh_y_pps`, `algo`, `tension`, `min_x`, `max_x`, `min_y`, `max_y`) and the
`points` grid, with points at `%.6f` like Klipper's own SAVE_CONFIG. Klipper
reads those options with no defaults, so a missing one would stop Klipper
starting. The script refuses to write unless every option is present and
numeric, `algo` is lagrange/bicubic/direct, the grid is exactly
`y_count` x `x_count`, and min < max. On refusal it leaves printer.cfg alone
and prints an error in the console.

Outside the KAMP area (min/max bounds), Klipper doesn't drop compensation: it
clamps to the nearest edge of the mesh, the same as during the original print.

Why not a separate profile or an include file: this Klipper build refuses
`BED_MESH_PROFILE SAVE=default`, and a `[bed_mesh default]` section in an
include file would make every later SAVE_CONFIG fail with "conflicts with
included value".

Side effects:
- The full-bed `default` mesh is replaced by the last print's mesh, and Klipper
  loads it at every start. START_PRINT clears and re-probes, so prints are
  unaffected. Manual moves outside a print use the last print's mesh.
- printer.cfg changes once per print, so Git Backup makes one commit per print.
- With the KAMP START_PRINT, if `ADAPTIVE_BED_MESH` is switched off while
  `FULL_BED_MESH` is 0, its full-bed branch sees a mesh already loaded
  (`default`, now the last print's area mesh), skips probing and loads it.
  Not an issue while `ADAPTIVE_BED_MESH` is 1.
- Cancelling or finishing a print deletes the saved job, so the prompt only
  shows after a real interruption.
- A prompt sent before GuppyScreen connects is missed. The macro is still in
  the list.

## Installed on the K1 Max (2026-12-06)

What was changed. Everything else was left as it was.

| File | Change |
|---|---|
| `config/Power-Loss-Resume/plr_resume.py` | new |
| `config/Power-Loss-Resume/power_loss_resume.cfg` | new |
| `config/printer.cfg` | `[include Power-Loss-Resume/power_loss_resume.cfg]` after `[include Helper-Script/KAMP/KAMP_Settings.cfg]`; the `#*# [bed_mesh default]` block is rewritten by `_PLR_SAVE_MESH` each print |
| `config/Helper-Script/KAMP/Start_Print.cfg` | one line `_PLR_SAVE_MESH` after `BED_MESH_PROFILE LOAD=adaptive` (the active START_PRINT) |
| `config/gcode_macro.cfg` | unchanged (a line added by mistake was reverted from backup) |

Backups of the originals: `/usr/data/plr-install-backup/` (`printer.cfg`, `gcode_macro.cfg`, `Start_Print.cfg`). The `Start_Print.cfg` change was applied 2026-12-26 and confirmed in Klipper's live START_PRINT.

Creality files the resume depends on (md5 when installed; they matched
CrealityOfficial/K1_Series_Klipper):

```
1bd4bc37303b3650ce4fac602324ff2d  /usr/share/klipper/klippy/extras/virtual_sdcard.py
192fceb9deea7391dcc4519c6de9814d  /usr/share/klipper/klippy/extras/gcode_move.py
32d6f97c1a5eccb92a06e78a3e19ef32  /usr/share/klipper/klippy/extras/bl24c16f.py
38e5c8486bcb0683c71f0d5114ebb65b  /usr/share/klipper/klippy/toolhead.py
412948acae481f93f33253d1dc1be5b3  /usr/data/printer_data/config/sensorless.cfg
a5b3d15dc5760e459f5183b7632d89ea  /usr/data/printer_data/config/printer_params.cfg
```

## After an update: check and restore

What each update can overwrite:

| Update | Can affect |
|---|---|
| Creality firmware | `/usr/share/klipper` (the resume code itself, and the `gcode_shell_command.py` symlink), possibly `printer.cfg`, `sensorless.cfg`, `printer_params.cfg`, `user_print_refer.json` |
| Helper Script update, or KAMP reinstall | `Helper-Script/KAMP/Start_Print.cfg` (loses the `_PLR_SAVE_MESH` line) |
| Helper Script "Gcode Shell Command" removal | the shell commands this tool runs |
| GuppyScreen update | prompt support (needed for the power-up button only) |

Restore steps (as root over SSH, then in the console):

1. `ls /usr/data/printer_data/config/Power-Loss-Resume/` shows both files.
   If not, copy them back from this repo.
2. `grep -n "Power-Loss-Resume" /usr/data/printer_data/config/printer.cfg`
   shows the include. If not, add it again (Install step 3).
3. `grep -rn "_PLR_SAVE_MESH" /usr/data/printer_data/config/` shows it in the
   active START_PRINT (Install step 4). If not, add it again (Install step 5).
4. `ls -l /usr/share/klipper/klippy/extras/gcode_shell_command.py` exists.
   If not, reinstall Gcode Shell Command from the Helper Script menu.
5. `grep '"power_loss"' -A1 /usr/data/creality/userdata/config/user_print_refer.json`
   shows `"switch":true`, and `grep -n "^\[bl24c16f\]" /usr/data/printer_data/config/printer.cfg` finds it.
6. `md5sum` the Creality files listed above. If any changed, the resume code
   may have changed: re-check `SDCARD_PRINT_FILE ... ISCONTINUEPRINT`,
   `cmd_CX_RESTORE_GCODE_STATE` (G28 X Y, `BED_MESH_PROFILE LOAD="default"`)
   and `EEPROM_IS_FIRST_USED` in the new source before trusting a resume.
7. `grep -c prompt_begin /usr/data/guppyscreen/guppyscreen` is more than 0.
   If 0, the power-up button won't show; the macro still works.
8. `FIRMWARE_RESTART` while idle, then run the Test above.
