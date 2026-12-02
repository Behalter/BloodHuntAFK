# BUG-004: existing reference asset recovery

Written 2026-12-02 on the development machine, starting HEAD `6fc2d36180b6144f79a319e6aaaca7eaac089168`. Read-only recovery and offline inspection. No runtime, smelting routine, input or game launch; nothing private is committed. The previous log analysis is not repeated.

## 1. Result in one paragraph

**The smelting step screenshots were never in Git, were never shipped in any build, and cannot be recovered from this machine.** `06_selected.png`, `06b_smelt_confirm.png`, `08_forge_smelted.png` and the others are real file names that `routine record` wrote on the machine where the routine was recorded (the original author's, 2026-11-21 to 22). They are excluded from Git by `.gitignore` since the first commit, and the build script copies only the profile and its templates. **`07_acquired.png` is different: the recorder cannot create it, so it probably never existed.** `storage_full.json` is not a file name the project uses. The only recovered asset is the storage-full **warning-message crop**, which is a template and says nothing about the smelt screens.

## 2. Locations searched

| Location                                                                                               | Method                                                                             | Result                                                                                                                                                        |
|--------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Git, all refs (`main`, the feature branch, `candidate/s1`, `candidate/s1b`, the local proposal branch) | Every path ever committed; every PNG object by name                                | 9 PNG files in history, all profile templates. No routine screenshot, no `routines/` path, no `shots/`.                                                       |
| Git, deleted files                                                                                     | `--diff-filter=D` over all history                                                 | Only the old `profiles/1080p/profile.json` (its routine lists the same shot names, no images).                                                                |
| Git, unreachable objects and reflog                                                                    | `fsck --unreachable`, reflog                                                       | 8 unreachable blobs, none a PNG; no stash.                                                                                                                    |
| GitHub (`Behalter/BloodHuntAFK`)                                                                       | API: tree of `main`, branches, tags, releases                                      | Same 9 template PNGs. No tag, no release, so no release assets.                                                                                               |
| Development machine, the user profile (OneDrive, Downloads, Documents, Desktop)                        | Recursive, hidden files included, for the 11 step names and `storage_full.json`    | 0 files.                                                                                                                                                      |
| `C:\!Games`, `C:\Temp`, `C:\Windows\Temp` (where present)                                              | Same                                                                               | 0 files.                                                                                                                                                      |
| The owner's network share (mapped as `T:\`)                                                            | Recursive for the names and for `blood`, `afk`, `rivals`, `storage_full`           | 0 files. It holds the owner's session evidence, two videos and two unrelated `R3_results` archives (checked by entry names: no smelt, forge or storage file). |
| Directories named `storage_full`, `routines` or `shots`                                                | Recursive over the user profile and `T:\`                                          | Only third-party package folders and this project's own source folders.                                                                                       |
| Retained downloads and archives                                                                        | Name search for BloodHunt, AFK, RC, S1, candidate, wave; contents of the `T:` zips | The only BloodHunt archives are the two session-evidence zips already analysed. The `BL45-*` zips are an unrelated InDesign project.                          |
| A packaged build (a local rehearsal build made with the same `build.ps1` as CI)                        | Listing of `dist\BloodHuntAFK\profiles`                                            | `profiles\16x9\templates` only: no `routines` folder.                                                                                                         |

The owner's two searches on the gaming PC (no `storage_full` directory under `C:\!Games`; none of the five file names, hidden files included) are consistent with all of this: an install made from a CI build never contained the folder.

## 3. Are the file names real assets or only references?

| File                                                                                                                     | Evidence from the code and the history                                                                                                                                                                                                                              | Verdict                                                                                 |
|--------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| `01_results.png` to `06_selected.png`, `06b_smelt_confirm.png`, `08_forge_smelted.png`, `09_overview.png`, `10_play.png` | `routine record` (`bloodhunt/guide.py`) saves, for each step that **clicks**, the screen as it was when that step clicked, under the step's `shot` name, once per name, in `profiles\<name>\routines\<routine>\`. Every one of these names belongs to a click step. | **Real historical files** created on the recording machine; never committed or shipped. |
| `07_acquired.png`                                                                                                        | Its step, "Dismiss rewards", is a **key press (SPACE)**. The recorder captures nothing for key steps ("Key presses aren't recorded"), and no click step uses this name.                                                                                             | **A reference only. No code path creates it.** It almost certainly never existed.       |
| `storage_full.json`                                                                                                      | The routine is named `storage_full` inside `profile.json`; there is no file of that name. The real files are `routine_storage_full.json` and `.png`, the warning template, in `profiles\<name>\templates`.                                                          | **Not an asset name.** The search was for a file that is not part of the project.       |

Why the folder exists nowhere else: `profiles/*/routines/` is in `.gitignore` from the first commit (2026-11-21), and `build.ps1` copies each profile's `profile.json` and templates only. The project notes record that the author's own routine screenshots "come from a different capture path" and were not used for templates, which places them on the author's machine in November 2026 and nowhere else.

## 4. What was recovered

One asset, committed and public: the **storage-full warning crop** (`profiles/16x9/templates/routine_storage_full.png` with its `.json`; the `1080p` copy in history is the same blob, `ca248a1…`).

| Property             | Finding                                                                                                                                                                                                              |
|----------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Content              | A 960 x 50 crop, at x 480, y 112 of a 1920 x 1080 frame, of a two-line banner: "A player in your team has exceeded the Gear limit and will not be able to acquire new Gear. Please Smelt some before starting."      |
| Provenance           | Cropped by the original author from the real game on 2026-11-21 (first commit `38e48d1`, author `decea1st`); the project notes say it scores 1.00 on the message and at most 0.19 elsewhere.                         |
| Completeness         | Text only, the first character clipped at the left edge. It is a template crop, not a screenshot: no surrounding screen.                                                                                             |
| Relevance to BUG-004 | **Limited.** It shows what the warning says and that it is a banner near the top of the screen. It shows nothing of the forge, the popup, the rewards or the post-smelt list, so it cannot confirm that a smelt ran. |

Two facts from the project notes (the author's own design record, not evidence about the RC2 run) matter here:
- The routine was built and run on the real game by the author on 2026-11-21 and "works", with the Legendary popup showing. The author **never saw it without the popup**.
- By design, "if the message appears again before a match has started (smelting freed nothing), stop instead of looping". The stop in the RC2 session is exactly that rule firing; the notes treat the warning's return as the sign that nothing was freed.

## 5. What is still missing

Everything that would show a smelt screen: the forge with the items selected, what appears after SMELT, the "Acquired" rewards screen, and the forge after the smelt. None has ever been in the repository and none can be recovered.

## 6. Reduced owner checklist

The earlier guide asked for eleven screens. Only what the smelt outcome needs is kept; the rest (results, hero, forge, filter, play) is dropped because the routine's click spots were already validated by the RC2 run completing 13 steps and by the author, and `routine check` is dropped because it draws on the missing screenshots and would produce blank images. The ordered checklist is `docs/BUG004_SMELT_SCREENSHOT_GUIDE.md`.

| #  | Screen                                                        | Replaces                          | Priority |
|----|---------------------------------------------------------------|-----------------------------------|----------|
| R1 | After SMELT: the confirmation popup, or no popup              | `06b_smelt_confirm.png`           | 1        |
| R2 | The "Acquired" rewards screen, before SPACE                   | `07_acquired.png` (never existed) | 2        |
| R3 | The forge after the rewards are closed, before OVERVIEW       | `08_forge_smelted.png`            | 3        |
| R4 | The forge with items selected and SMELT visible               | `06_selected.png`                 | 4        |
| R5 | The forge with a filter that matches nothing (optional)       | none                              | 5        |
| R6 | The warning banner if it appears again after START (optional) | none                              | 6        |

## 7. Correction to earlier statements

`docs/research/bug004_postcondition_design.md` (section 2) said the rewards screenshot "exists privately", and `docs/BUG004_SMELT_SCREENSHOT_GUIDE.md` (before this change) said the routine's step screenshots may already be on the gaming PC. Both rested on the profile's file names and were wrong for `07_acquired.png` and unrecoverable for the rest. They are corrected where they appear, with the original text kept.
