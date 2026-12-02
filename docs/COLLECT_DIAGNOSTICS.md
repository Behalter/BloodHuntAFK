# Collecting a session's logs (owner instructions)

`scripts/collect_diagnostics.py` packs the logs of one BloodHuntAFK session into a ZIP with a checksum, so you can send
it without picking files by hand. It only **reads**: it does not start the game or the bot, press anything, change the
session folder or the installed candidate, or need administrator rights. Standard Python only.

## Run it

In PowerShell, from the repository folder (`C:\Users\succe\Documents\repo_projects\BloodHuntAFK`):

```
py -3 scripts\collect_diagnostics.py --latest-in "C:\!Games\BloodHuntAFK-S1b\debug" --install "C:\!Games\BloodHuntAFK-S1b" --out "C:\!Transfer"
```

- `--latest-in <debug folder>` takes the newest `wave_session_*` folder. Or name one with `--session "<folder>"`. Leave both
  out and a window opens to choose the session folder (a typed path is asked for if no window can open).
- `--install <install folder>` is optional and recommended: it records which candidate made the session (the manifest's
  source commit and workflow run when the install has one, the SHA-256 of its programs and `settings.py`, and its
  `WAVE_*` settings). The install is only read. An RC3 install has no manifest, and the archive says so.
- `--out <folder>` is where the ZIP goes (default: a `collected` folder next to where you run it). It must be outside the
  session and install folders; an existing archive is never overwritten.

It prints the archive path, its SHA-256, how many files it took and left out, and any expected file that is missing.

## What you get

`diag_<session name>_<date_time>.zip` and `diag_<...>.zip.sha256`. Inside: the session's `.csv`, `.txt`, `.log` and `.json`
files under `session/`, `COLLECTION_MANIFEST.json` and `COLLECTED_README.txt`. The manifest lists every file with its size and
SHA-256, everything left out with the reason, and the candidate identifiers.

- **Missing files are only listed.** `samples.csv` and `actions.csv` are expected in every session; `detector_trace.csv` and
  `storage_trace.csv` appear only when their trigger happens, so they are reported as "not present", not as a fault.
- **Left out by default:** screenshots and other images, video, archives, programs, links, any file whose name looks like a
  credential (password, token, secret, key, cookie, `.env` ...), files over 100 MB, and anything outside the session folder.
- It filters by file **name and type**; it does not read inside files for secrets. Keep the ZIP private like the session.

## Check the copy

```
(Get-FileHash "C:\!Transfer\diag_....zip" -Algorithm SHA256).Hash
```

The value should equal the one in the `.sha256` file. Put the ZIP and the `.sha256` file in `C:\!Transfer` as usual.

## If it stops

Exit code 2: the folder does not exist, a bad option, or the output folder was inside the session or install. Exit code 3: the
session folder has no collectable file. If a log changed while it was being packed (the bot still running), it discards the
archive and says so: run it again once the bot has stopped.
