# Changelog

All notable changes to Auto Copy Transforms DEF (A.C.T.D.) are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

- Repository: <https://github.com/PieroFra/auto-copy-transforms-def>
- License: [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html)

## [1.7.1] - 2026-12-23

### Fixed

- Rest-axis SO(3) solver (`actd_registry.py`): replaced the fixed-damping Gauss-Newton step and 16-point roll grid in `_solve_rest_helper_rot` with an adaptive multi-start Levenberg-Marquardt solver (`_lm_so3`) and 64-point + 32-step ternary roll refinement directly on the destination error, eliminating `46.33°` error on `180°` antiparallel diagonal bones and reducing `50:1`/`100:1` non-uniform scale error from `1.68°–6.14°` down to `0.0000°–0.0396°`.
- Reflected/negative source scales (`actd_registry.py`): added exact handling for `det(T3) < 0` in `COPY_ROTATION` by optimizing against Blender's decomposed Euler evaluation (`114.80° -> 0.0000°`).
- `COPY_TRANSFORMS` extreme non-uniform scales (`actd_registry.py`): replaced the legacy `slerp(0.9)` loop with `_lm_so3`, bringing `25:1` (`3.86°`) and `50:1` (`51.10°`) rest errors down to `0.0000°` (and faster runtime).
- Multi-armature helper isolation & lifecycle (`actd_operators.py`): `KEEP + UPDATE` now verifies `helper_obj == target_obj.name` before reusing an existing `ACTD_REST_*` bone when switching `source_object`, preventing helper theft across armatures (`45.0° -> 0.0000°`); `actd.learn_pattern` resolves the logical source bone from the registry on rest-compensated constraints; `avoid_duplicates` skips clean up any newly created helper; added an explicit warning when `compensate_rest_offset` is enabled with `target_space` `LOCAL` or `LOCAL_WITH_PARENT`.
- Bake REMOVE restore fidelity & ecosystem profiles (`actd_bake.py`, `actd_tokens.py`, `actd_i18n.py`): `_bake_backup_rows` now saves `use_offset`, `remove_target_shear`, and `head_tail` for `actd.restore_backup`; cross-armature ecosystem/JSON mapping no longer drops bones when stray `MCH_`/`DEF_` bones exist; numbered Mixamo prefixes (`mixamorig1:`, `mixamorig2:`) are stripped; fixed the EN report translation regex for `"Nessun osso selezionato in Pose Mode."`.

### Tests & Benchmarks

- Added 45 permanent regression and real-world checks across `test_mod_rest_align.py` (137 -> 172, including a 12-bone Mixamo-to-Rigify skinned humanoid mesh + `.glb` round-trip verified `< 1e-4`), `test_mod_profiles.py` (53 -> 57), `test_mod_restore.py` (72 -> 76), and `test_i18n.py` (65 -> 67).
- Aligned `actd_build/run_all_tests.py` to all 22 suites (`EXPECTED_TOTAL_ALL = 1179`).
- Measured Before (`79e6980`) vs After (`v1.7.1`) in Blender 5.2 headless: 60-bone multi-chain `COPY_ROTATION` at `25:1` improved from `40.61°` max / `40.56°` mean error (`17.44 ms`) to `0.056°` max / `0.0176°` mean error (`26.05 ms`); full 60-bone animated `apply -> bake -> export_prep -> .glb` cycle completed in `~93 ms` total with `9.06e-6` glTF round-trip delta.
- Full local regression: 22 suites, **1,179/1,179 checks passed, 0 failures**.

## [1.7.0] - 2026-12-16

### Added

- Ecosystem alias mapping profiles (`actd_tokens.py`, `actd_properties.py`): the new `mapping_profile` setting names the bone convention of the rig and resolves each pair in three stages, an explicit table from JSON first, then the normalized key, then the canonical key. Values are `NONE` (default: the 1.6.x token/regex mapping is untouched), `AUTO` (detects the convention from the rig), `MIXAMO` (`mixamorig:*`), `UE5_MANNEQUIN`, `RIGIFY_DEF` (`DEF-*`), `VRM_BIP` (`J_Bip_*`) and `AUTO_RIG_PRO` (`DEF_*`).
- Mapping profile import/export (`actd.export_mapping_profile`, `actd.import_mapping_profile`): a profile travels as a schema-1 JSON pair table, written by `serialize_mapping_profile` and read back by `parse_mapping_profile_json`, which validates the payload before anything touches the settings and ignores unknown keys, so an older file still loads. Importing a table while the profile is `NONE` switches `mapping_profile` to the matching ecosystem instead of silently discarding the pairs.
- Rest-axis alignment compensation (`actd_properties.py`, `actd_operators.py`, `actd_registry.py`): with `compensate_rest_offset` on (off by default, it adds bones to the rig), pairs whose rest orientation differs get a hidden helper bone `ACTD_REST_<dst_bone>` on the source armature, so the constraint copies in the destination's rest axes instead of inheriting the source roll. Names are cut to 63 UTF-8 bytes without splitting a multi-byte character and carry an `_01`, `_02` suffix when occupied, so regenerating constraints never accumulates bones. Every helper of the run is created in a single Edit Mode transition, and the helpers live in the hidden `ACTD_HELPERS` bone collection.

### Changed

- Helper lifecycle: `ACTD_REST_` bones are dropped when the constraint is regenerated (`UPDATE`), replaced (`REPLACE`), removed by `actd.remove_generated`, dropped from the registry by `actd.clean_registry` through `_prune_registry`, or removed by `actd.bake_generated` in `'REMOVE'` mode. `_cleanup_unreferenced_rest_helpers` only touches bones with the `ACTD_REST_` prefix that no constraint and no registry entry references, restores the active object and its mode afterwards, and removes the `ACTD_HELPERS` collection once it is empty. `actd.convert_to_manual` keeps the helpers, because the constraint it converts still needs them, and `actd_bake.py` never compensates a second time: it bakes the evaluated matrices with the helper already in the constraint chain.
- Packaging (`packaging/build_extension.ps1`): the temporary `$stage` folder is now created, filled, built and validated inside `try`, with a `finally` that removes it, so a failed build or validation no longer leaves `actd_ext_build_*` folders in `%TEMP%`.
- Gate 2 (`tools/scripts/run_gates.ps1`) passes `-MaxDiffLines 2000` to `gate.ps1`, so a legitimate multi-module diff is not rejected by the 600-line threshold tuned for single-module work.

## [1.6.1] - 2026-12-14

### Fixed

- Separate-armature mapping and token inference (`actd_tokens.py`): when `source_object` is a different armature, empty or identical tokens (`"" -> ""` or `"DEF_" -> "DEF_"`) map homonymous bones across armatures without self-collision filtering; `_infer_token_rule` strips matching outer side markers (such as `.L` / `.R`) before LCS so suffix tokens like `_DEF` / `_MCH` isolate cleanly.
- Bake matrix inversion and intermediate-frame shear (`actd_bake.py`): added `_safe_inverted` fallback (`inverted_safe()`) for singular parent scales; `_bake_collect_matrices` collects the full ancestor chain; `_shear_padre_non_uniforme` checks every collected frame (`per_frame`) so transient non-uniform parent scale still names the parent bone; `actd.export_prep` rejects inverted frame ranges (`frame_end < frame_start`).
- Restore order, registry, and pattern learning (`actd_operators.py`, `actd_registry.py`): `actd.restore_backup` runs a second pass sorted by target stack position so out-of-order backup rows restore `[C0, C1, C2]` in order; `actd.learn_pattern` prioritizes `context.active_pose_bone`; `_is_generated` matches `entry.get("type")` before matching renamed constraints; `_apply_stack_position` compares `i == current_index`; `_collect_generated_rows` keeps `entry.get("type", "")` on orphan entries.
- Operator and UI guards (`actd_operators.py`, `actd_logic.py`, `actd_properties.py`, `actd_ui.py`, `actd_i18n.py`): `actd.mute_all` leaves `mute_state` unchanged when zero generated constraints were updated; `actd.dest_preset` rejects invalid `token_type` values; changing `constraint_type` updates the automatic `constraint_name` without marking the preview stale; `ACTD_Settings.source_object` poll and `ACTD_PT_advanced` guard against `None` objects or missing pose data; `actd.export_csv` and `actd.export_json` fall back to `bpy.app.tempdir` via `_write_export_safe` when `cwd` is not writable on unsaved `.blend` files.

### Tests

- Added `actd_build/test_hunt_real_rig.py` (31 checks): covers all 18 operators, all 6 panels in IT/EN, dual-armature skinned mesh with `QUATERNION`/`XYZ`/`AXIS_ANGLE` rotation modes, intermediate-frame parent shear, `KEEP` mixed types, `REPLACE` with manual constraints, corrupt restore JSON, and glTF export/reimport.
- Local regression total: 20 suites, 944 checks passed, 0 failed (`ExpectedTotal = 944` in `tools/verify.config.psd1`).

## [1.6.0] - 2026-12-04

### Added

- Actionable shear report: every row of the bake and export-prep report names the bone with shear, the parent responsible, and its scale, with an "and N more" summary instead of a silent cut; `diagnose_rig` adds a warning for parents with non-uniform scale in "Verify rig" before applying or baking.
- Backup schema version: `actd.restore_backup` reads and reports the `version` field of the backup payload, warning when the backup comes from a different add-on version.
- Keyframe warning on restore: the restore report counts destination bones that already carry bake keyframes (pose-doubling risk with `owner_space` `LOCAL`) without deleting them automatically.
- The restore file browser opens in the backup folder.
- Faithful restore: the backup schema now stores `use_offset`, `remove_target_shear`, and `head_tail` (tolerant reader keeps 1.5.0 backups working).
- Real glTF export suite `test_export_gltf.py`: exports a rig with generated constraints after `actd.export_prep` via `bpy.ops.export_scene.gltf`, re-imports it in an empty scene, and compares world matrices bone by bone across post-bake `MUTE` and `REMOVE` (worst-case delta `5.36e-07`).
- Documented shear and export limits in README/SPEC: intrinsic T/R/S and glTF/FBX constraints, practical workarounds (uniform-scale parent or manual corrective bone), and what glTF export drops (shear and weightless bones).

### Fixed

- Restore fidelity: influence `0.0` no longer restores as `1.0`, manual constraints saved by `REPLACE` stay manual instead of entering the generated registry, position `-1` (or missing) no longer moves the constraint, and `use_offset`, `remove_target_shear`, and `head_tail` round-trip.

### Tests

- Rewrote `test_mod_bake.py` without mocks against a real shear scene (non-uniform parent scale and rotated `COPY_TRANSFORMS` child), asserting bone name, count, and measured delta after `MUTE`.
- Full regression: 19 suites, 913/913 checks passed, 0 failures.
- Aligned `SPEC.md`, `docs/DEVELOPMENT.md`, `docs/RELEASE_CHECKLIST.md`, and `AGENTS.md` to version 1.6.0 and 19 suites / 913 checks.

## [1.5.0] - 2026-11-30

### Added

- Bake for export (`actd.bake_generated` and the "Bake per esportazione" panel): turns generated constraints in the registry into visual keyframes so rigs survive glTF/FBX export. Two-phase bake collects evaluated matrices with constraints active, then writes basis-equivalent location/rotation/scale keyframes so the visual pose stays unchanged within `1e-4` after constraints are muted or removed (for poses representable by Blender's T/R/S channels); detects non-uniform-scale shear and warns instead of approximating silently.
- Bake options: filter to selected pose bones or all registry bones, custom frame range instead of the scene range, and post-bake action (keep, mute by default, or remove generated constraints).
- Removal safety: reuses the 1.4.0 automatic JSON backup before removing constraints; if writing the backup fails, constraints stay in place (keyframes are still created).
- Export prep (`actd.export_prep`): one-click bake and mute for every generated constraint across all scene armatures over the scene frame range, plus a warning list of active manual copy constraints that glTF/FBX will not evaluate.
- Restore from backup (`actd.restore_backup`): recreates constraints from `actd_replace_backup_*.json` (created by Replace mode or bake with removal) with their name, type, target/subtarget, influence, spaces, and mute state, returning generated ones to the registry while skipping invalid rows and avoiding duplicates.
- UI: bake tools sit in the "Bake ed esportazione" sub-panel with an inline report; Restore sits in the Maintenance panel.

### Fixed

- `AXIS_ANGLE` bake: with a destination bone in `AXIS_ANGLE` rotation mode, the baked pose previously diverged up to ~0.7 matrix delta after mute/remove because Blender 5.2 stores `rotation_axis_angle` as `(angle, x, y, z)` rather than `(x, y, z, angle)`. Fixed and covered by regression case H3.

### Tests

- Added `test_mod_bake.py` (61 checks), `test_mod_restore.py` (36 checks), `test_hunt_bake.py` (19 checks), and `test_hunt_m2.py` (16 checks). Full regression reached 831 checks across 18 suites.

## [1.4.0] - 2026-11-30

### Breaking changes

- `REPLACE` mode ("Sostituisci") removes every Copy Transforms constraint on the destination bone, including manual constraints. Removing manual constraints now requires explicit confirmation in the "Confirm constraint replacement" popup ("Confirm manual removal" is off by default), and an automatic JSON backup (`actd_replace_backup_<armature>_<timestamp>.json`, next to the `.blend` or in Blender's temp folder) is always written first; if the backup fails, replacement cancels.

### Compatibility

- Declared compatibility: Blender 4.2+ (4.2 LTS, 4.3, 4.4, 5.0, 5.1) for both legacy add-on and extension manifest installs.
- Officially tested: Blender 5.2 LTS only (full regression suite).

### Known issues

- Blender 4.2-5.1 are declared compatible but have not been verified with the full regression suite; the UI has been verified manually on Blender 5.2 only.
- The generated-constraint registry is an ID property on the armature object: deleting or renaming constraints manually outside the Maintenance panel can leave orphan entries (removable via "Clean registry").

## [1.3.2] - 2026-11-16

### Fixed

- `KEEP` mode now counts by constraint type, allowing `Copy Location`, `Copy Rotation`, and `Copy Scale` to coexist on the same bone without false "already exists" skips.
- `REPLACE` mode only touches constraints generated by the add-on, leaving manual constraints intact without triggering the confirmation dialog.
- Generated constraints receive per-type names instead of one shared name so they stay distinguishable in the stack.

## [1.3.1] - 2026-11-04

### Changed

- Version bump to 1.3.1; `bl_info`, extension manifest, and package texts aligned.

## [1.3.0] - 2026-10-27

### Changed

- Default constraint flipped to `DEF_`; documentation and package texts aligned.

## [1.1.5] - 2026-10-22

### Changed

- Documentation only: English and Italian READMEs and package texts (ZIP/RAR) aligned to the Blender 4.2+ compatibility matrix.
- In-addon "Info" popup text aligned: tested on Blender 5.2 LTS, declared compatible with Blender 4.2+.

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

- Simplified panel: add-on presets moved into a dropdown menu and secondary controls moved to the Advanced section.
- Shortened UI labels so they do not truncate in the sidebar.

### Notes

- `REPLACE` removes all Copy Transforms constraints on the armature, including manual constraints.
- Quality: 538/538 checks passed on Blender 5.2 (11 suites, zero failures).

## [1.1.2] - 2026-10-22

### Changed

- Simplified UI: core settings (bone presets, tokens, mapping rules, replacement) grouped into a preset dropdown menu.
- Secondary options (filters, exclusions, cleanup options, technical details) moved to the Advanced panel.
- Shortened field labels in Italian and English.

### Notes

- `REPLACE` removes every Copy Transforms constraint on the armature, including manual constraints.
- Quality: 538/538 checks passed on Blender 5.2.

## [1.1.1] - 2026-10-21

### Changed

- Default tokens: `DEF_` for sources and `MCH_` for destinations.
- Bilingual IT/EN interface following Blender's interface language.
- UI labels reorganized to avoid sidebar truncation.

### Added

- Per-panel diagnostic report with a separate Advanced panel.

### Notes

- Quality: 539/539 checks passed on Blender 5.2 LTS.

## [1.1.0] - 2026-10-21

### Changed

- Default tokens set to `DEF_` / `MCH_`; tokens with `-` remain supported.
- Cleaned up main panel layout, README, screenshots, and release checklist.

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
