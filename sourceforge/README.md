# py-PenPack

**Programmi portatili per Windows 10/11 a 64 bit, avviati da py-Launcher.**
*Portable programs for 64-bit Windows 10/11, started by py-Launcher.*

[Italiano](#italiano) · [English](#english)

---

## Italiano

py-PenPack raccoglie launcher portatili nello stile di winPenPack: ogni
pacchetto avvia un programma tenendo impostazioni, profilo e dati nella propria
cartella (`User\`, `Documents\`, `Downloads\`), senza installazione. I launcher
sono compilati con [py-Launcher](https://github.com/UncleDan/py-Launcher),
clone Python di X-Launcher 1.5.4.

### File

Una cartella per programma (per esempio `py-VideoLAN/`), con due zip per
revisione:

| File | Contenuto |
|---|---|
| `py-<Nome>_<versione>_win64_rev<N>.zip` | launcher **con** il programma: estrai e avvia `py-<Nome>.exe` |
| `py-<Nome>_<versione>_win64_rev<N>_launcher.zip` | **solo** il launcher: il programma non è ridistribuibile, scaricalo dal produttore e copialo in `Bin\<Nome>\` (istruzioni in `ReadMe\release.txt`). Fanno eccezione Firefox e Thunderbird (scaricati da Mozilla) e Lazarus (scaricato dal progetto Lazarus su SourceForge): il programma viene scaricato al primo avvio, basta estrarre e avviare `py-<Nome>.exe` |
| `py-<Nome>_launcher_<versione py-Launcher>_rev<N>.source.zip` | sorgenti del launcher, per ricompilarlo con Python |

### Lingua

Quando il programma ha bisogno di un file di traduzione separato, il pacchetto
include l'italiano: per esempio `py-WinSCP` contiene
`Bin\WinSCP\Translations\WinSCP.it`.

### Sorgenti e licenze

- Sorgenti: [py-Launcher](https://github.com/UncleDan/py-Launcher) (launcher e
  strumenti di build) e [py-Software](https://github.com/UncleDan/py-Software)
  (un progetto per programma) su GitHub.
- py-Launcher è distribuito con licenza GNU GPL v2. Ogni programma incluso
  mantiene la propria licenza, indicata in `ReadMe\release.txt`.
- Basato sul lavoro del progetto [winPenPack](http://www.winpenpack.com/)
  (Danilo Leggieri, Gabriele Tittonel e winPenPack Development Team). Non è un
  prodotto ufficiale di winPenPack.

---

## English

py-PenPack collects winPenPack-style portable launchers: each package starts a
program keeping settings, profile and data in its own folder (`User\`,
`Documents\`, `Downloads\`), without installing anything. The launchers are
built with [py-Launcher](https://github.com/UncleDan/py-Launcher), a Python
clone of X-Launcher 1.5.4.

### Files

One folder per program (for example `py-VideoLAN/`), with two zips per
revision:

| File | Content |
|---|---|
| `py-<Name>_<version>_win64_rev<N>.zip` | launcher **with** the program: extract and run `py-<Name>.exe` |
| `py-<Name>_<version>_win64_rev<N>_launcher.zip` | launcher **only**: the program cannot be redistributed, download it from the vendor and copy it into `Bin\<Name>\` (instructions in `ReadMe\release.txt`). Except Firefox and Thunderbird (downloaded from Mozilla) and Lazarus (downloaded from the Lazarus project on SourceForge): the program is downloaded on first start, just extract and run `py-<Name>.exe` |
| `py-<Name>_launcher_<py-Launcher version>_rev<N>.source.zip` | launcher source, to rebuild it with Python |

### Language

When the program needs a separate translation file, the package includes
Italian: for example `py-WinSCP` ships `Bin\WinSCP\Translations\WinSCP.it`.

### Source and licences

- Source: [py-Launcher](https://github.com/UncleDan/py-Launcher) (launcher and
  build tools) and [py-Software](https://github.com/UncleDan/py-Software) (one
  project per program) on GitHub.
- py-Launcher is released under the GNU GPL v2. Each included program keeps its
  own licence, stated in `ReadMe\release.txt`.
- Based on the work of the [winPenPack](http://www.winpenpack.com/) project
  (Danilo Leggieri, Gabriele Tittonel and winPenPack Development Team). Not an
  official winPenPack product.
