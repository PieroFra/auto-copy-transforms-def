# Changelog

All notable changes to **Auto Copy Transforms DEF** (A.C.T.D.) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

- **Repository:** <https://github.com/PieroFra/auto-copy-transforms-def>
- **License:** [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)

## [1.6.0] - 2026-12-04

### Added

- **Actionable shear report**: every row of the bake/export-prep report now
  carries the bone with shear, the parent responsible and its scale, with an
  "and N more" tail instead of a silent cut; `diagnose_rig` adds a warning
  finding for parents with non-uniform scale, visible in "Verify rig" before
  applying or baking.
- **Backup schema version**: the `version` field of the backup payload is now
  read and reported, with an explicit warning when the backup comes from a
  different version of the add-on.
- **Keyframe warning on restore**: the restore report counts the bones to
  restore that already carry bake keyframes (pose-doubling risk with
  `owner_space` LOCAL); nothing is deleted automatically.
- The restore file browser opens in the backup folder.
- **Faithful restore**: the backup schema now also stores `use_offset`,
  `remove_target_shear` and `head_tail` (tolerant read: 1.5.0 backups keep
  working).
- **Real glTF export suite** `test_export_gltf.py`: rig with generated
  constraints, `actd.export_prep`, `bpy.ops.export_scene.gltf`, re-import in
  an empty scene and world-matrix comparison bone by bone; round-trip with
  post-bake MUTE and REMOVE, worst-case delta 5.36e-07.
- README/SPEC shear-and-export note: the T/R/S and glTF/FBX intrinsic limit,
  the two practical ways out (uniform-scale parent or manual corrective bone)
  and what a glTF export does not carry (shear, bones without weights).

### Fixed

- Restore fidelity: influence 0.0 no longer comes back as 1.0, manual
  constraints saved by REPLACE stay manual instead of entering the generated
  registry, position -1 (or missing) no longer moves the constraint, and
  `use_offset`/`remove_target_shear`/`head_tail` round-trip.

### Tests

- `test_mod_bake.py` rewritten without mocks: real shear scene (non-uniform
  parent scale, COPY_TRANSFORMS child from a rotated source), assertions on
  bone name, count and measured delta after MUTE.
- Full regression: 19 suites, 913/913 checks passed, 0 failures.
- Documentation realignment: `SPEC.md` aligned to the active add-on (generated
  package), version 1.6.0 and the 19-suite table; `docs/DEVELOPMENT.md`,
  `docs/RELEASE_CHECKLIST.md` and `AGENTS.md` moved to 19 suites / 913 checks.

## [1.5.0] - 2026-11-30

### Added

- **Bake for export**: new `actd.bake_generated` operator and "Bake per
  esportazione" section turn the constraints the add-on generated (registry)
  into visual keyframes, so the rig survives glTF/FBX export (Copy Transforms
  constraints do not export). Two-phase bake: evaluated matrices are
  collected with constraints active, then basis-equivalent keyframes are
  written (location/rotation/scale) — the visual pose is unchanged within
  1e-4 after the constraints are muted or removed, for poses representable
  by Blender's T/R/S channels. Shear (non-uniform scaling combined with
  rotation) cannot be stored in pose channels: the bake detects it and
  reports it as a warning instead of silently approximating.
- Options: bake only the selected pose bones or every registry bone, custom
  frame range instead of the scene range, and post-bake action — keep the
  generated constraints, mute them (default) or remove them.
- Removal reuses the 1.4.0 protection: an automatic JSON backup is written
  first (same schema as the JSON export); if the backup cannot be written,
  the constraints are left in place (keyframes are still created).

- **Export prep**: one-click `actd.export_prep` bakes and mutes every
  generated constraint in every armature of the scene over the scene frame
  range, and reports the manual copy constraints that are still active — the
  ones glTF/FBX will not evaluate.
- **Restore from backup**: `actd.restore_backup` recreates the constraints
  recorded in an `actd_replace_backup_*.json` file (Replace mode and bake
  with removal) with the same name, type, target/subtarget, influence, spaces
  and mute state, and puts them back in the generated registry. Rows with an
  invalid armature/bone/type are skipped and counted; duplicate restores never
  duplicate constraints.
- UI: the bake tools live in the new "Bake ed esportazione" sub-panel, with
  the report shown right there; Restore sits in the Maintenance panel.

### Fixed

- **AXIS_ANGLE bake**: with the destination bone in Axis Angle rotation mode,
  the baked pose diverged after mute/remove (up to ~0.7 matrix delta). Root
  cause: on Blender 5.2 `rotation_axis_angle` is `(angle, x, y, z)` — the
  angle is the FIRST element (Blender's own round-trip writes Rz(90°) as
  `(1.5708, 0, 0, 1)`), while the bake wrote `(x, y, z, angle)`. Found by
  adversarial bug hunt (case H3), fixed with a permanent regression test.

### Tests

- New suite `test_mod_bake.py` (61 checks): keyframes on the right bones and
  channels, visual equivalence after mute and after remove, backup JSON
  schema, KEEP/MUTE/REMOVE behaviors, selected-bones-only filter, custom
  frame range, empty registry, parent-child chain basis conversion, AXIS_ANGLE
  rotation mode, bake re-run, export prep on every armature, manual-constraint
  warning, empty scene. New suite `test_mod_restore.py` (36 checks): full
  REMOVE -> restore cycle, duplicate restore, invalid files, invalid rows,
  muted state, spaces/influence round-trip. Adversarial hunt suites `test_hunt_bake.py` (19 checks) and
  `test_hunt_m2.py` (16 checks) are now part of the runner. Full
  regression now 831 checks over 18 suites.

## [1.4.0] - 2026-11-30

### Breaking changes

- **REPLACE mode ("Sostituisci")** removes every Copy Transforms constraint on
  the destination bone, including constraints created manually and not by the
  add-on. This destructive behavior is now protected two ways: removing manual
  constraints requires an explicit confirmation in the "Confirm constraint
  replacement" popup (the "Confirm manual removal" option is disabled by
  default — without it, manual constraints are never removed), and an automatic
  JSON backup is always written before any removal
  (`actd_replace_backup_<armature>_<timestamp>.json`, saved next to the `.blend`
  or in Blender's temp folder if the file is unsaved, using the same schema as
  the JSON export). If the backup cannot be written, the replacement is
  cancelled.

### Compatibility

- Declared compatibility: Blender 4.2+ (4.2 LTS, 4.3, 4.4, 5.0, 5.1) on both
  installation paths (legacy add-on and extension manifest).
- Officially tested: Blender 5.2 LTS only (full regression suite).

### Known issues

- Blender 4.2–5.1 are declared compatible but have not been verified with the
  full regression suite; the UI has been verified manually on Blender 5.2 only.
- The generated-constraint registry is an ID property on the armature object:
  deleting or renaming constraints manually outside the Maintenance panel can
  leave orphan entries (removable via "Clean registry").

## [1.3.2] - 2026-11-16

### Fixed

- KEEP mode now counts by constraint type. On the same bone, a Copy Location,
  a Copy Rotation and a Copy Scale coexist side by side, each checked against
  its own type: no more "already exists" when the types actually differ.
- REPLACE mode only touches constraints the add-on generated. Constraints you
  made by hand stay put, even without going through the confirmation dialog.
- Generated constraints get a per-type name (one per type instead of one
  shared name), so you can tell them apart at a glance in the modifier stack.

## [1.3.1] - 2026-11-04

### Changed

- Version bump to 1.3.1; `bl_info`, extension manifest and package texts aligned.

## [1.3.0] - 2026-10-27

### Changed

- Default constraint flipped to `DEF_`; documentation and package texts aligned.

## [1.1.5] - 2026-10-22

### Changed

- Documentation only: English and Italian READMEs and package texts (ZIP/RAR)
  aligned to the Blender 4.2+ compatibility matrix.
- In-addon "Info" popup text aligned: tested on Blender 5.2 LTS, declared
  compatible with Blender 4.2+.

### Fixed

- Removed a broken link to `SPEC.md` from the documentation.

### Notes

- No functional changes to the add-on code.

## [1.1.4] - 2026-10-22

### Changed

- `bl_info` minimum version aligned to Blender 4.2+, matching the extension manifest.

### Added

- Animated demo GIF in the README.

## [1.1.3] - 2026-10-22

### Changed

- Simplified panel: the add-on presets are now a dropdown menu and rarely used
  controls moved to the **Advanced** section.
- Clearer UI labels, no longer truncated in the sidebar.

### Notes

- **REPLACE** removes all Copy Transforms constraints on the armature, including
  constraints created manually and not by the add-on.
- Quality: 538/538 checks passed on Blender 5.2 (11 suites, zero failures).

## [1.1.2] - 2026-10-22

### Changed

- Simplified UI: the most used settings (bone presets, tokens, mapping rules,
  replacement) are grouped into a preset dropdown menu.
- Rarely used options (filters, exclusions, cleanup options, technical details)
  moved to the **Avanzate / Advanced** panel, shrinking the main panel.
- Clearer field labels in both Italian and English.

### Notes

- **REPLACE** removes every Copy Transforms constraint on the armature,
  including the ones not generated by the add-on.
- Quality: 538/538 checks passed on Blender 5.2.

## [1.1.1] - 2026-10-21

### Changed

- Default tokens: `DEF_` for sources and `MCH_` for destinations.
- Fully bilingual IT/EN interface, following Blender's interface language.
- UI labels reorganized and no longer truncated in the sidebar.

### Added

- Per-panel diagnostic report: each panel shows its own report, with a separate
  **Advanced** panel.

### Notes

- Quality: 539/539 checks passed on Blender 5.2 LTS.

## [1.1.0] - 2026-10-21

### Changed

- Default tokens are now `DEF_` / `MCH_`; tokens with `-` remain supported.
- Cleaner main panel: quick start, numbered sections and readable fields.
- Clearer README, screenshots and release checklist.

### Added

- Bilingual UI: Italian and English, following Blender's interface language.

### Notes

- Tested on Blender 5.2 LTS: 389/389 checks passed.
- AI disclosure: developed with AI assistance, under the author's direction and review.

[1.1.5]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.5
[1.1.4]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.4
[1.1.3]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.3
[1.1.2]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.2
[1.1.1]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.1
[1.1.0]: https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.1.0
