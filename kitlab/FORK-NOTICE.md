# PES KitLab, Kit Generator edition

This folder is a copy of **PES KitLab** by bacoinz (https://github.com/bacoinz/PES-KitLab), taken from commit
`b6bca87c0a25434a5f372eb31c30e39ac0b3d79a` of the upstream repository, used under the
[PolyForm Noncommercial License 1.0.0](LICENSE.md) (kept here unchanged).

Required Notice: Copyright 2026 bacoinz (https://github.com/bacoinz/PES-KitLab)

The licence allows non-commercial use only: this program must not be sold or used commercially.

## What this edition changes

Only these things differ from upstream:

- English is the default interface language (`src/i18n.ts`, `src-tauri/src/lib.rs`, `src/ui/Settings.tsx`).
  The language selector is untouched: Portuguese, English, Spanish, French, German and Italian.
- The automatic "check for a new version" is off by default, because it looks at the upstream repository.
- The window title says "Kit Generator edition".
- Clubs added by Misc. Editor / MEGA EDITOR (kit folders `FLOTPE\\<id>_<name>`, `PES21EditorAIo\\...`) were listed under a league called "FLOTPE";
  they are now filed under the country of their `Team.bin` row (`src-tauri/src/game/teams.rs`).
- Exporting a kit for a team whose `map.txt` row belongs to another tool (a FL26 Mod Studio pack such as GigaPack) switches that row off with a
  reversible `#KC-off ` prefix, like the Competitions tab already does for stadiums, so the kit-server cannot keep using the pack's kit
  (`write_our_section_exclusive` in `src-tauri/src/game/kitserver.rs`). "Restore original" switches the row back on.
- Not copied: the scoreboard UI-verification scripts (`scripts/ui-verify`), the docs and screenshots.

The app is built by `.github/workflows/release.yml` (Windows, Tauri 2) and bundled in FL / PES 2021 Kit Generator.
Questions about PES KitLab itself belong to upstream; do not bother its author with problems of this edition.
