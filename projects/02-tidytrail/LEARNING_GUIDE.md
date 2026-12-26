# Learning guide: TidyTrail

This guide builds on the [SliceDesk guide](../01-slicedesk/LEARNING_GUIDE.md), which
explains functions, classes, exceptions and tests. Here you learn how programs work
with files, and how to write one that people can trust with theirs.

Create a practice folder first, so you can try things while you read:

```bash
python -m tidytrail demo messy
```

## 1. What is new compared with SliceDesk

| SliceDesk | TidyTrail |
| --- | --- |
| Works with data it created itself | Works with your real files, so mistakes matter more |
| Saves to a database | Saves to plain text files (JSON and TOML) |
| Settings are changed in the app | Settings are a file you edit |
| A mistake is voided | A mistake is undone |

## 2. Paths: the address of a file

Python's `pathlib` module understands file addresses:

```python
>>> from pathlib import Path
>>> photo = Path("messy") / "beach.jpg"
>>> photo.name
'beach.jpg'
>>> photo.suffix
'.jpg'
>>> photo.exists()
True
```

The `/` joins two parts, and it works on Windows too. `"messy" + "beach.jpg"`
would give `messybeach.jpg`, which is a different file.

## 3. Look first, move later

The most important idea here is to separate **deciding** from **doing**:

1. `planner.py` looks at the folder and makes a list of moves. It changes nothing.
2. You see that list and say yes or no.
3. `mover.py` carries out the list.

That is why the preview is reliable: `preview` and `tidy` use the same planner. It
also makes testing easy, because a plan is just data you can compare.

## 4. Rules as data

You could write a long `if` / `elif` chain, one branch per file type. Then only a
programmer could change it. TidyTrail reads the rules from a TOML file:

```toml
[[rules]]
name = "Music"
extensions = ["mp3", "wav", "flac", "m4a", "ogg"]
move_to = "Music"
```

One line in `models.py` then picks the rule:

```python
return next((rule for rule in self.rules if rule.accepts(file, now)), None)
```

Read it from the inside: go through the rules, keep those that accept the file, and
take the first one. If there is none, the answer is `None`. This is the same
"first match wins" idea as `if` / `elif`.

## 5. Fingerprints: finding equal files

Two copies of a photo can have different names, so names do not help. Comparing
every file with every other file would be slow. A **hash** solves this. It turns any
content into a short fingerprint:

```python
def fingerprint(path: Path) -> str:
    """Return the SHA-256 of a file. Equal content always gives an equal result."""
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
```

- Equal content gives an equal fingerprint. Different content gives a different one,
  for every practical purpose.
- `"rb"` means "read bytes", because a photo is not text.
- `with` closes the file afterwards, even if an error happens.

Reading files is slow, so sizes are compared first. A 2 MB file can never equal a
3 MB file.

## 6. Grouping with a dictionary

```python
by_size: dict[int, list[FoundFile]] = defaultdict(list)
for file in files:
    if file.size > 0:
        by_size[file.size].append(file)
```

This makes one list per size. `defaultdict(list)` creates an empty list the first
time a size appears, so you do not have to check. You will use this pattern often.

## 7. Undo: write it down before you do it

Open `messy/.tidytrail/0001.jsonl` after tidying. Each line is one event in
**JSON**, a text format that nearly every language can read:

```text
{"event": "move", "source": "beach.jpg", "target": "Pictures/2025/beach.jpg"}
```

The order matters. Suppose the power goes out between two steps:

- **Move first, write later:** the file has moved, and nobody knows where it was.
- **Write first, move later:** at worst there is a note about a move that never
  happened, and undo can see that the file is still in its old place.

Databases use the same idea and call it a **write-ahead log**.

## 8. The trap in `rename`

On Linux and macOS, `os.rename("a.txt", "b.txt")` silently destroys an existing
`b.txt`. Checking first is not quite enough, because another program could create
`b.txt` just after your check. That is called a **race condition**.

`_move` in `mover.py` avoids it in two steps. `os.link` gives the file a second name
and fails if that name is taken. `os.unlink` then removes the old name. Windows
behaves differently: there, a rename fails if the name is taken. `platforms.py` collects
such differences in one place, and GitHub runs the tests on all three systems. Good
programmers ask of every line: "what if this goes wrong right here?"

## 9. Never trust input, even from a file

Someone could write `move_to = "../../somewhere"` in a rules file, and `..` means
"one folder up". TidyTrail refuses it, because files must stay inside the folder you
chose. Attacks that use this trick are called **path traversal**.

## 10. Follow one file through the code

1. `scanner.py`: `files_in` finds `notes.txt` and reads its size and date.
2. `models.py`: `RuleBook.rule_for` picks the "Documents" rule.
3. `rules.py`: `destination` works out the folder.
4. `planner.py`: `_free_name` sees that `Documents/notes.txt` exists and chooses `notes (2).txt`.
5. `history.py`: `RunLog.moving` writes the move down.
6. `mover.py`: `_move` moves the file.

## 11. Testing with files

Tests must never touch your real folders. pytest's `tmp_path` gives each test a new,
empty folder. The most valuable test here makes a mess, tidies it, undoes it, and
checks that everything is exactly as before:

```python
assert undo_latest(folder, history).moved == 12
assert snapshot(folder) == before
```

Other tests cause trouble on purpose, such as a crash in the middle or a file that
is in use. See `tests/test_moves.py`.

## Exercises

Try these in order. Work on a copy or a new branch so you can always go back.

1. **Easy:** run `init` on the practice folder and add a rule that moves `.xyz` files to `Mystery`.
2. **Easy:** add a new file to the list in `demo.py` and create a new practice folder.
3. **Medium:** add a `{month_name}` placeholder in `rules.py`. Hint: `%B` gives "January".
4. **Medium:** add a `smaller_than_mb` condition and a test for it.
5. **Hard:** add a `summary` command that shows the ten largest files in a folder.

## Words to remember

| Word | Meaning |
| --- | --- |
| Path | The address of a file or folder |
| Extension | The end of a file name, such as `.jpg` |
| Hash | A short fingerprint of some content |
| JSON, TOML | Text formats for data. TOML is made for settings |
| Symbolic link | A shortcut that points to another file or folder |
| Race condition | A bug that depends on what happens first |
| Write-ahead log | Writing down what you will do before doing it |
