# Resume a print after a power cut (K1 / K1 Max)

Lets you carry on a print after the power goes out. When the printer starts up
again, GuppyScreen and Fluidd ask whether to resume it.

Commands marked **console** go in Fluidd's console. Commands marked **SSH** go
in a terminal logged in to the printer (`ssh root@k1-max`).

## Resume a print

1. Turn the printer on. Don't move the bed: its height isn't re-checked.
2. Check the bed and nozzle are clear, and the print is still stuck down.
3. Wait for **Power loss detected**, about 20-30 seconds after Klipper is ready.
4. Press **Resume**.
5. Watch the first layer. It runs at 20% speed on purpose. Baby-step Z if it's
   too high or too low.

Pressed **Later**, or no prompt? Run the `AA_RESUME_POWER_LOSS` macro (first in
GuppyScreen's macro list), or in the **console**:

```
AA_RESUME_POWER_LOSS
```

Don't start the file again from the file list. That prints from the beginning
and loses your place.

## Discard the saved print

Press **Discard** on the prompt, or in the **console**:

```
_PLR_DISCARD
```

## Check it after an update

Do this after a Creality firmware, Helper Script or GuppyScreen update.

1. Paste this in **SSH**:

   ```sh
   C=/usr/data/printer_data/config
   echo "1:"; ls $C/Power-Loss-Resume/
   echo "2:"; grep -n "Power-Loss-Resume" $C/printer.cfg
   echo "3:"; grep -n "_PLR_SAVE_MESH" $C/Helper-Script/KAMP/Start_Print.cfg
   echo "4:"; ls /usr/share/klipper/klippy/extras/gcode_shell_command.py
   echo "5:"; grep '"power_loss"' -A1 /usr/data/creality/userdata/config/user_print_refer.json
   echo "6:"; grep -n "^\[bl24c16f\]" $C/printer.cfg
   echo "7:"; grep -c prompt_begin /usr/data/guppyscreen/guppyscreen
   ```

2. Compare with this table and fix anything that's missing.

   | Check | Should show | If not |
   |---|---|---|
   | 1 | `plr_resume.py` and `power_loss_resume.cfg` | [Put the files back](#put-the-files-back) |
   | 2 | an `[include ...]` line | [Put the include line back](#put-the-include-line-back) |
   | 3 | a `_PLR_SAVE_MESH` line | [Put the mesh line back](#put-the-mesh-line-back) |
   | 4 | the file's path | Reinstall **Gcode Shell Command** from the Helper Script menu |
   | 5 | `"switch":true` | Don't rely on resume: Creality's power-loss saving is off |
   | 6 | `[bl24c16f]` | Don't rely on resume: `printer.cfg` has lost the memory chip it saves to |
   | 7 | more than 0 | The prompt won't show. The macro still works |

3. After a **Creality firmware** update, also check that Creality's own resume
   code hasn't changed. Paste this in **SSH**:

   ```sh
   md5sum -c <<'END'
   1bd4bc37303b3650ce4fac602324ff2d  /usr/share/klipper/klippy/extras/virtual_sdcard.py
   192fceb9deea7391dcc4519c6de9814d  /usr/share/klipper/klippy/extras/gcode_move.py
   32d6f97c1a5eccb92a06e78a3e19ef32  /usr/share/klipper/klippy/extras/bl24c16f.py
   38e5c8486bcb0683c71f0d5114ebb65b  /usr/share/klipper/klippy/toolhead.py
   412948acae481f93f33253d1dc1be5b3  /usr/data/printer_data/config/sensorless.cfg
   a5b3d15dc5760e459f5183b7632d89ea  /usr/data/printer_data/config/printer_params.cfg
   END
   ```

   Every line should end in `OK`. If one says `FAILED`, don't resume a print
   until the new code has been checked ([SPECS.md](SPECS.md), "After an update",
   step 6).

4. If you fixed anything, make sure nothing is printing, then in the **console**:

   ```
   FIRMWARE_RESTART
   ```

### Put the files back

In **SSH**, restore them from the printer's own Git Backup history:

```sh
cd /usr/data/printer_data/config
git checkout "$(git log -1 --diff-filter=AM --format=%h -- Power-Loss-Resume)" -- Power-Loss-Resume
```

If that fails, open Fluidd's **Configuration** page, make a folder called
`Power-Loss-Resume`, and upload `plr_resume.py` and `power_loss_resume.cfg` from
this folder into it.

### Put the include line back

In Fluidd, open `printer.cfg` and add this after the other `[include ...]`
lines near the top:

```
[include Power-Loss-Resume/power_loss_resume.cfg]
```

### Put the mesh line back

The printer's Git Backup doesn't cover this line, because `Start_Print.cfg` is
only a link to a Helper Script file. In **SSH**:

```sh
F=$(readlink -f /usr/data/printer_data/config/Helper-Script/KAMP/Start_Print.cfg)
cp "$F" /usr/data/Start_Print.cfg.bak
grep -q _PLR_SAVE_MESH "$F" || sed -i 's/^\( *\)BED_MESH_PROFILE LOAD=adaptive.*/&\n\1_PLR_SAVE_MESH/' "$F"
grep -n -A1 "LOAD=adaptive" "$F"
```

The last command should show `_PLR_SAVE_MESH` right under the `LOAD=adaptive`
line. If it shows nothing, see [SPECS.md](SPECS.md), "Install", steps 4 and 5.

## If it breaks

| Problem | What to do |
|---|---|
| No prompt at power-up | Run `AA_RESUME_POWER_LOSS` in the console. If it says there's no saved job, there's nothing to resume. |
| "No saved power-loss job found" | The print had finished or been cancelled, or its file was deleted. Start it again. |
| "No saved position" / "power was lost in the first layers" | It stopped too early to resume. Run `_PLR_DISCARD` and start again. |
| "A print is already running" | Finish or cancel that print first. |
| `Unknown command` | The include line or files are missing. [Check it after an update](#check-it-after-an-update). |
| "mesh not saved" at the start of a print | The print is fine, but a resume may use an older bed mesh. Watch the first layer closely if you resume. |
| First resumed layer is bad | Baby-step Z. If the bed moved or the print came loose, cancel it. |

Still stuck? Read the log in **SSH**:

```sh
tail -n 30 /usr/data/printer_data/logs/plr_resume.log
grep power_loss /usr/data/printer_data/logs/klippy.log | tail -n 20
```

---

Install, design and rebuild details: [SPECS.md](SPECS.md)
