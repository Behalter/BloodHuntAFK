# BloodHuntAFK v1.3 release notes (DRAFT for owner approval)

Based on frozen RC3, source `51965f6`. Not published, not tagged. Wording is for the owner and PM to edit before any publication.

## What v1.3 adds

- **Wave-aware mode (opt-in, off by default).** Instead of fixed timers, the bot reads the screen to follow the match phases and presses the Awakening Rune at the right moments, confirming each press on screen and stopping when the situation is not what it expects. Turn it on in the window's Advanced settings; it also needs the "Authorized environment" confirmation, which is a saved acknowledgement that you accept the risks of running unattended automation on your own account. Supervised use is recommended.
- **Diagnostics for problem reports.** Optional trace files record detector readings and storage-routine steps; they send no input.
- **Settings upgrade.** Existing settings are kept; new options are added switched off.

## Optional and experimental (all off by default)

- **Chrono Rush reward collection.** Collects the event reward when a reward card is shown. It is not fully accepted: card positions, empty claims and continuation have not all been verified live. With it off, reward cards are not collected. Behavior while it is off during a live Chrono Rush event has not been tested.
- **Boss-phase recognition.** Helps recognise boss fights the standard detector misses. Experimental; needs supervision.

## Known limitations

- **Boss fights.** With the boss option off (the default), boss fights, notably Kingpin, can go unrecognised. The bot may not reactivate the Rune there and may stop. Recovery from a stun in a boss fight has not been demonstrated.
- **Pause and resume.** If you pause while a Rune action is still being confirmed, and the match phase changes during the pause, the bot stops instead of resuming. This is a deliberate safety stop.
- **Match end.** If the end-of-match screen cannot be confirmed within 90 seconds, the bot stops. This is a deliberate safety stop. It was seen once in a 22-match overnight session; the cause is unknown.
- **Automatic smelting is unverified.** The storage-full routine sends its steps but does not confirm that gear was smelted, and an earlier failure is unexplained. If the storage warning returns, the bot stops. Clear storage yourself before unattended sessions.
- **Settings wording.** The wave-aware switch is labelled for authorized test environments; that is the confirmation described above.

## Not in this release

Arcana Store purchases and screen-aware startup (the "startup adoption" options) are not part of v1.3.

## Safety reminder

Marvel Rivals' rules list automation software as prohibited. You use this tool at your own risk, on your own account. The tool does nothing to hide from or get around anti-cheat.

## Identity

Source `51965f6210669ac6542154217924364586991533`; built by GitHub Actions run 46493125131; elevated artifact `BloodHuntAFK-v1.3-rc3-admin` (id 15413531109, sha256 `7ad0eaad50a69ffef757d63d7061e27b685f19bb9c2f6e290bc002becfc1a737`).
