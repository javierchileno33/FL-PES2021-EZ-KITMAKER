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
- Not copied: the scoreboard UI-verification scripts (`scripts/ui-verify`), the docs and screenshots.

The app is built by `.github/workflows/release.yml` (Windows, Tauri 2) and bundled in FL / PES 2021 Kit Generator.
Questions about PES KitLab itself belong to upstream; do not bother its author with problems of this edition.
