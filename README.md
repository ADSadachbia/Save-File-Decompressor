# Save File Decompressor

Tools for unpacking, editing, and repacking **Deathloop** `.dloop` save files.

A `.dloop` save contains a small header and a Kraken/Oodle-compressed JSON payload (the actual save data). These tools decompress the payload into an editable JSON file, let you inspect/edit fields, and repack it into a valid save again.

> **Always work on copies.** Never edit your original save in place. Keep backups.

## Repository layout

- `LINUX/` — Linux version (builds a small Kraken decoder from the open-source [ooz](https://github.com/powzix/ooz) project)
- `WINDOWS/` — Windows version (uses the official Oodle DLL `oo2core_*.dll` via Python `ctypes`)

Both versions share the same commands and the same save format.

---
### Windows save location
Paste this path into File Explorer (works for any Windows user):

```text
%USERPROFILE%\Saved Games\Arkane Studios\Deathloop\base\savegame
```
Inside you will find `<account-id>/SLOT01/save.dloop` (the id may vary).

### Linux (Steam / Proton) save location
Paste this path into your file manager (works for any Linux user):

```text
~/.steam/steam/steamapps/compatdata/1252330/pfx/drive_c/users/steamuser/Saved Games/Arkane Studios/Deathloop/base/savegame
```

Inside you will find `<account-id>/SLOT01/save.dloop` (the id may vary).

## Linux

### Requirements
- `python3`
- `g++`
- `git`

On Debian/Ubuntu:
```bash
sudo apt install g++ git python3
```

### Setup (build the decoder once)
```bash
cd LINUX
./setup.sh
```

This clones `ooz` at a pinned commit and compiles a small `kdec` binary used by the tool.

### Usage
```bash
# 1) Work on a copy
cp $HOME/.steam/steam/steamapps/compatdata/1252330/pfx/drive_c/users/steamuser/Saved Games/Arkane Studios/Deathloop/base/savegame/YourAccountID/SLOT01/save.dloop"
 mio.dloop

# 2) Unpack to editable JSON
python3 LINUX/dloop_tool.py unpack mio.dloop mio.json

# 3) Inspect a field
python3 LINUX/dloop_tool.py get mio.json permaCodeColtTunnel

# 4) Edit a numeric field (must provide the same number of values the field contains)
python3 LINUX/dloop_tool.py set mio.json permaCodeColtTunnel 0 4 5 1

#    For other changes, edit mio.json in a text editor.
#    Keep tabs/formatting intact and do NOT use "Format Document" — the game is picky about the format.
#    Only change values.

# 5) Repack (uses the original save as the header/base)
python3 LINUX/dloop_tool.py pack mio.json mio.dloop new.dloop

# 6) Verify
python3 LINUX/dloop_tool.py verify new.dloop
```

Then copy `new.dloop` back to your save folder as `save.dloop` **with the game closed**.

---

## Windows

### Requirements
- [Python 3](https://www.python.org/downloads/) (check "Add Python to PATH" during install)
- The official Oodle DLL: `oo2core_*_win64.dll`

The Oodle DLL is proprietary and is **not** included in this repository. You can copy it from your Deathloop installation (or another game that ships it), for example:

- `C:\Program Files (x86)\Steam\steamapps\common\DEATHLOOP\oo2core_*_win64.dll`
- `C:\Program Files\Epic Games\Deathloop\oo2core_*_win64.dll`

Place `oo2core_*_win64.dll` next to `WINDOWS\dloop_tool.py`, or set the `OODLE_DLL` environment variable to its full path.

### Usage (Command Prompt / PowerShell)
```powershell
# 1) Work on a copy
copy "%USERPROFILE%\Saved Games\Arkane Studios\Deathloop\base\savegame\YourAccountID\Slot1\save.dloop" mio.dloop

# 2) Unpack to editable JSON
python WINDOWS\dloop_tool.py unpack mio.dloop mio.json

# 3) Inspect a field
python WINDOWS\dloop_tool.py get mio.json permaCodeColtTunnel

# 4) Edit a numeric field (must provide the same number of values the field contains)
python WINDOWS\dloop_tool.py set mio.json permaCodeColtTunnel 0 4 5 1

#    For other changes, edit mio.json in a text editor.
#    Keep tabs/formatting intact and do NOT use "Format Document" — the game is picky about the format.
#    Only change values.

# 5) Repack (uses the original save as the header/base)
python WINDOWS\dloop_tool.py pack mio.json mio.dloop new.dloop

# 6) Verify
python WINDOWS\dloop_tool.py verify new.dloop
```

Then copy `new.dloop` back to your save folder as `save.dloop` **with the game closed**.

---

## Commands

| Command | Description |
|---|---|
| `unpack <save.dloop> <out.json>` | Decompresses the save into an editable JSON file |
| `get <save.json> <field>` | Prints the value of a field |
| `set <save.json> <field> <v1> <v2> ...` | Replaces a numeric/boolean field value (same value count required) |
| `pack <save.json> <base.dloop> <new.dloop>` | Repacks JSON into a valid `.dloop` using the base save's header |
| `verify <save.dloop>` | Checks header checksum and confirms the payload decompresses |

## Notes

- The `pack` command writes uncompressed Kraken blocks, so the repacked file may be larger than the original. This is expected and the game accepts it (checksum and structure are valid).
- The `set` command only works for fields that appear once and contain numeric/boolean values. For anything else, edit the JSON manually.
- Manual JSON edits: change values only; preserve tabs and do not reformat the document.
## Save file locations

Close the game before replacing any save.



## Credits / legal

- Linux decompression is built on [powzix/ooz](https://github.com/powzix/ooz) (open-source Kraken/Oodle decompressor).
- The Windows version calls the official Oodle DLL (`oo2core`), which is property of RAD Game Tools / Epic Games. The DLL is not distributed by this project.
- This project is not affiliated with Arkane Studios or Bethesda.
