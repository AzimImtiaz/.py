# TidyTrail

TidyTrail tidies messy folders such as Downloads. It moves files into subfolders
by rules you can edit, finds duplicate files, and leaves a trail, so every run
can be undone.

It is built around one promise: **it never overwrites or deletes a file.**

New to the code? Start with the [learning guide](LEARNING_GUIDE.md).

## Features

- **Preview:** see exactly what would move, and where, before anything happens
- **Tidy:** sort files by type, name, size or age, with dates in the folder names
- **Undo:** put back any run, even one that was interrupted half way
- **Duplicates:** find files with identical content, whatever they are called, and set the extra copies aside
- **Your own rules:** one readable text file, with clear messages when it contains a mistake
- **Guided menu:** no commands to remember
- **Practice folder:** one command creates a messy folder to try everything on

## Getting started

You need Python 3.11 or newer.

```bash
cd projects/02-tidytrail
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Try it on a practice folder first:

```bash
python -m tidytrail demo messy
python -m tidytrail preview messy
python -m tidytrail tidy messy
python -m tidytrail undo messy
```

Then start the guided menu and type the path of a real folder:

```bash
python -m tidytrail
```

## Testing it safely on Windows

These steps are for PowerShell, which you can open from the Start menu. Steps 1 to 4
only touch practice folders inside the project.

**1. Check the tools.** You need [Python](https://www.python.org/downloads/windows/)
3.11 or newer and [Git](https://git-scm.com/download/win).

```powershell
py --version
git --version
```

**2. Download and install.** This makes a new folder called `tidytrail-test`. Leave out
`-b claude/project-thread-wxkw3t` once the pull request has been merged.

```powershell
cd $HOME
git clone -b claude/project-thread-wxkw3t https://github.com/AzimImtiaz/.py tidytrail-test
cd tidytrail-test\projects\02-tidytrail
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

**3. Run the automatic checks.**

```powershell
.venv\Scripts\python -m pytest
powershell -ExecutionPolicy Bypass -File scripts\windows_check.ps1
```

The first command runs the tests. Tests that need symbolic links are skipped unless
Windows is in developer mode, which is fine. The second command tidies a practice
folder, undoes it, and compares the fingerprint of every file. It should end with
`All checks passed`.

**4. Try it by hand** on another practice folder:

```powershell
.venv\Scripts\python -m tidytrail demo messy
explorer messy
.venv\Scripts\python -m tidytrail preview messy
.venv\Scripts\python -m tidytrail tidy messy
.venv\Scripts\python -m tidytrail history messy
.venv\Scripts\python -m tidytrail undo messy
```

Watch the folder in Explorer: the files should move after `tidy` and return after `undo`.

**5. Try it on a copy of real files.** The originals stay where they are. If your
Downloads folder is very large, copy a few files by hand instead.

```powershell
Copy-Item "$HOME\Downloads" "$HOME\Downloads-copy" -Recurse
.venv\Scripts\python -m tidytrail preview "$HOME\Downloads-copy" --all
.venv\Scripts\python -m tidytrail tidy "$HOME\Downloads-copy"
.venv\Scripts\python -m tidytrail undo "$HOME\Downloads-copy"
```

Only use it on a real folder when you are happy with these results, and run `preview`
first. When you are done, you can delete `tidytrail-test` and `Downloads-copy`.

## Example preview

```text
12 files to move
├── Archives/  1 file, 11 bytes
│   └── holiday-photos.zip
├── Documents/  2 files, 23 bytes
│   ├── notes.txt, saved as notes (2).txt
│   └── Rental contract.pdf
├── Documents/Invoices/2026/  1 file, 22 bytes
│   └── invoice-0042.pdf
...
Left alone
├── film.mkv.part: is on the ignore list
└── mystery.xyz: fits no rule
This was only a preview. Nothing was moved.
```

## Commands

| Command | What it does |
| --- | --- |
| `python -m tidytrail` | Opens the guided menu |
| `python -m tidytrail preview FOLDER` | Shows what tidying would do |
| `python -m tidytrail tidy FOLDER` | Shows the plan, asks, and moves the files |
| `python -m tidytrail duplicates FOLDER` | Lists files with equal content, including subfolders |
| `python -m tidytrail duplicates FOLDER --set-aside` | Moves the extra copies to `Duplicates` |
| `python -m tidytrail undo FOLDER` | Puts back the latest run |
| `python -m tidytrail undo FOLDER --run 3` | Puts back run 3 |
| `python -m tidytrail history FOLDER` | Lists past runs |
| `python -m tidytrail rules FOLDER` | Shows the rules for a folder |
| `python -m tidytrail init FOLDER` | Creates a rules file you can edit |
| `python -m tidytrail demo FOLDER` | Creates a practice folder |

Useful options: `--yes` skips the question, `--all` shows long lists in full, and
`--rules FILE` uses a rules file from somewhere else. The exit code is 0 when all
went well and 1 when there was a problem.

## Writing your own rules

`init` puts a file called `tidytrail.toml` in the folder. Rules are tried from top
to bottom, and the first one that fits a file is used:

```toml
[[rules]]
name = "Old large videos"
extensions = ["mp4", "mov"]
larger_than_mb = 500
older_than_days = 365
move_to = "Videos/Archive/{year}"
```

| Setting | Meaning |
| --- | --- |
| `extensions` | The file type, for example `["jpg", "png"]` |
| `match` | A name pattern, for example `["Invoice*"]` |
| `larger_than_mb`, `older_than_days` | Size and age limits |
| `move_to` | The destination. It may use `{year}`, `{month}`, `{day}` and `{extension}` |

A file must meet every condition in a rule. Dates come from when the file was last
changed. Files that fit no rule stay where they are.

## What it leaves alone

- Subfolders and what is in them. `tidy` only moves files at the top level.
- Hidden files, unfinished downloads, and links to other places (symbolic links and Windows junctions)
- Folders of programs, such as those with a `.git` folder or a `package.json`
- Your home folder as a whole, the folders above it, and whole drives such as `D:\`
- The Windows, Program Files and AppData folders, and everything in them
- Files that another program has open on Windows. They are reported and stay in place.
- OneDrive files that are only online are not compared for duplicates, so nothing is downloaded

## Architecture

Deciding and doing are kept apart. The planner only looks, and one small module
does all the moving.

```text
cli.py               reads command line arguments
  ui/                menu, questions, trees and tables
    actions.py       connects the screen to the steps below
      scanner.py     lists files and refuses unsafe folders
      rules.py       reads and checks the rules file
      duplicates.py  finds files with equal content
      planner.py     decides what goes where, and changes nothing
      mover.py       moves files, and undoes it
      history.py     writes down every move
```

`models.py` (data classes), `errors.py` and `platforms.py` (differences between Windows,
macOS and Linux) are used everywhere. `demo.py` creates
the practice folder, and `default_rules.toml` holds the built-in rules.

Design decisions worth knowing:

- **The history is written before each move.** If the program is stopped half way, undo still knows every file that moved.
- **Moves cannot overwrite.** Windows refuses to rename a file onto another one. On Linux and macOS a plain rename silently replaces an existing file, so `mover.py` uses a method that fails instead.
- **Duplicates are compared by content.** Sizes are compared first, so most files never have to be read.
- **Nothing leaves the folder.** Paths in the rules and history files are checked, and shortcuts are never followed.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=tidytrail --cov-branch   # with coverage
ruff check .                                    # code style
```

There are 110 tests covering about 95% of the code. They work in temporary folders
and never touch your own files. GitHub Actions runs them on Windows, macOS and Linux
with Python 3.11, 3.12 and 3.13. Each system skips the few tests that only make sense
on another one.

## Limitations

- On Windows, very long paths (over 260 characters) may be refused. The file then stays where it was.
- On disks without support for hard links, such as many USB sticks, another program could in theory create a file with the same name in the instant between the check and the move.
- Undo needs the `.tidytrail` folder inside the tidied folder. Deleting it deletes the history.
- After several runs, undo the newest first. Files that a later run moved again cannot be found by an earlier one.
