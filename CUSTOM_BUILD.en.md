# Custom launcher for a program

[Versione italiana](CUSTOM_BUILD.md)

`build_custom.bat` builds the launcher of a single program, as the winPenPack
launchers did (for example `X-VideoLAN.exe`): the same py-Launcher, compiled
with **the program's icon**, its **splash** and its **INI**, and with the exe
properties taken from the INI (`ProductVersion` = `Ini Rev N`).

The result is a portable package with this layout:

```
py-VideoLAN.exe        launcher with the program's icon
py-VideoLAN.ini        the program's INI
Bin\VideoLAN\          the program (only with --with-bin, see below)
User\VideoLAN\         user settings (empty)
ReadMe\                release.txt, launcher licence, project notes
```

Requirements: the same as `build.bat` (64-bit Windows 10/11, 64-bit Python
3.14). Run it from `Documents\GitHub\py-Launcher`; relative paths are relative
to the folder you run it from.

## 1. Put the program in `Bin\<Name>\`

The launcher looks for the program in `Bin\<AppName>\` next to itself. First,
the program files must be in a `…\Bin\<Name>\` folder, for example
`C:\py-PenPack-test\Bin\Zen\`. `<Name>` becomes the `AppName` and the launcher
name (`py-Zen.exe`).

### Case A: the vendor ships a zip (example: Zen Browser)

1. Download the zip (or "portable") version from the vendor's site.
2. Extract it into `…\Bin\Zen\`. Check that `zen.exe` is **directly** in
   `Bin\Zen\` and not in a subfolder created by the zip (`Bin\Zen\zen\zen.exe`):
   if so, move the content one level up.
3. Go to step 2.

### Case B: there is only an installer (example: Google Chrome)

You need the files without installing. In order of convenience:

1. **Open the installer with [7-Zip](https://www.7-zip.org/)** (right click →
   7-Zip → Open archive). Many installers are self-extracting archives (7z,
   NSIS, CAB). Sometimes there is another archive inside to open in turn.
   - **Chrome**: use the *offline* installer (Chrome "standalone" or "for all
     users" from Google's enterprise page), not the small one that downloads
     from the internet. Opened with 7-Zip it usually contains a `chrome.7z`
     archive with a `Chrome-bin` folder: the content of `Chrome-bin`
     (`chrome.exe` and the version-numbered folder) goes into
     `Bin\Chrome\Application\`, like the `Application` folder of an installed
     Chrome (the `py-Chrome` project in py-Software expects
     `Bin\Chrome\Application\chrome.exe`).
2. **Inno Setup installers**: [innoextract](https://constexpr.org/innoextract/)
   or innounp.
3. **MSI packages**: administrative install, which only extracts the files:
   `msiexec /a program.msi /qb TARGETDIR=C:\temp\program`
   (or [lessmsi](https://lessmsi.activescott.com/)).
4. **Last resort** (as winPenPack suggested): install the program, copy its
   folder (usually in `C:\Program Files`) into `Bin\<Name>\` and uninstall it.

Then go to step 2.

### Case C: Mozilla `.mar` update package (example: Zen Browser)

Firefox-based browsers (Zen, Firefox, LibreWolf, …) also publish the complete
update package, for example `windows.mar` among the files of a Zen release on
GitHub. It holds all the program files, without the install and update leftovers
usually found in an installed folder. 7-Zip cannot open it: use
`tools\extract_mar.py`, which extracts and decompresses the files:

```bat
python tools\extract_mar.py windows.mar C:\py-PenPack-test\Bin\Zen
```

`--list` lists the files without extracting them. The script does not verify the
package signature: download it from the official page only. Then go to step 2.

Note: an installed program may write settings to the registry or to
`%AppData%`. To make it truly portable the INI must move them (`[Environment]`,
`[Functions]`, `[WriteToReg]`, `[RunAfter]` sections): starting from the
program's winPenPack INI, if there is one, helps.

## 2. Create the project and the launcher

```bat
build_custom.bat C:\py-PenPack-test\Bin\Zen\zen.exe
```

The BAT:

1. creates the project folder `..\py-Software\py-Zen\` (if `py-Software` is
   next to `py-Launcher`, otherwise `launchers\py-Zen\`):
   ```
   py-Zen.ini              draft: AppName, PathToExe, [Version] from the exe data
   graphics\x-icon.ico     main icon of the exe (extracted with py-IconExtract)
   ```
   The draft starts from the X-Launcher default INI, with the options of the
   winPenPack program INIs: `Java=false`, `Debug=false`,
   `HideShellWindow=false`, `MultipleIstances=false`, `ShowSplash=false`.
2. compiles `dist\custom\py-Zen.exe` and copies `py-Zen.ini` next to it;
3. creates the zip `dist\custom\py-Zen_<version>_win64_rev1_launcher.zip`.

If the project already exists it is not touched: the BAT only recompiles.

## 3. Complete the project and rebuild

The draft INI already works, but to make the program portable it must be
completed like a winPenPack INI: profile and cache in `$Home$`, environment
variables, files to fix, etc. Then:

- fill in `[Version]` and `[Group]` (`Soft.Author`, `Web`, **`License`**);
- increase `Ini Revision` at every published change;
- optional, in the project folder:
  - `graphics\x-splash.jpg`: the program's splash (otherwise the standard one);
  - `files\x-default`: file copied to the temporary folder at startup;
  - `ReadMe\…`: notes added to the zip (for example `software_info_en.txt`).

To rebuild, pass the project folder:

```bat
build_custom.bat ..\py-Software\py-Zen\
```

## 4. Include the program or not (`Bin`)

By default the zip contains **the launcher only** (name ending in
`_launcher.zip`, empty `Bin\<Name>\` folder and instructions in
`ReadMe\release.txt`). Users copy the program into `Bin\<Name>\`.

With `--with-bin` the zip also contains the program, like the winPenPack
packages:

```bat
build_custom.bat C:\py-PenPack-test\Bin\VideoLAN\vlc.exe --with-bin
build_custom.bat ..\py-Software\py-VideoLAN\ --with-bin --bin C:\py-PenPack-test\Bin\VideoLAN
```

Starting from the exe the program folder is known; starting from the project
it must be given with `--bin`.

**Use `--with-bin` only if the licence allows redistributing the program.**

| Program | Licence | `--with-bin` |
|---|---|---|
| VLC (VideoLAN) | GPL | yes (state where the source is: `Web` in the INI) |
| Zen Browser | MPL 2.0 | yes |
| Google Chrome | Google terms of service | **no**: launcher only |
| commercial software | vendor licence | **no**, unless permitted in writing |

If `[Group] License` is empty, the BAT warns before including the program.
Open source licences have obligations too (licence text, source availability).

## Options

| Option | Effect |
|---|---|
| `--name NAME` | `AppName` other than the folder under `Bin` |
| `--icon N` | use icon N of the exe instead of 1 (see `py-IconExtract.exe`) |
| `--projects DIR` | where to create projects |
| `--bin DIR` | program folder to include with `--with-bin` |
| `--with-bin` | include the program in the zip |
| `--no-zip` | create exe and INI only |
| `--out DIR` | output folder (default `dist\custom`) |

## Where to keep projects

Projects belong in the [py-Software](https://github.com/UncleDan/py-Software)
repository, cloned next to py-Launcher (`Documents\GitHub\py-Software`). Only
the project files are versioned (INI, `graphics\`, `files\`, `ReadMe\`),
**never** the program: `Bin\` stays out of the repository.
