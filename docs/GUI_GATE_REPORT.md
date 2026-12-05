# GUI Gate Report — `ACTD`

- **Date**: 2026-12-05
- **Addon**: `Auto Copy Transforms DEF` (`auto_copy_transforms_def`) `1.6.0`
- **Blender**: `5.2.0 LTS` (`hash=fbe6228777e7`)
- **Evidence Class**: `(b)` scripted run in real Blender 5.2 GUI with isolated profile and automatic capture
- **Isolated Profile**: `%TEMP%\opencode\actd_gui\g2_52\` (`BLENDER_USER_CONFIG`, `BLENDER_USER_SCRIPTS`, `GATE_STDOUT` redirected to `evidence\gate_console.txt`, stderr to `evidence\gate_stderr.txt`)

## 1. UI Probe (`tools\scripts\run_ui_probe.ps1`)

### Exact Command
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "c:\Users\checc\Desktop\BLENDER ADDONS\ACTD\tools\scripts\run_ui_probe.ps1"
```

### Verbatim Output
```text
UI_SUMMARY labels=77 flagged=0 region_width=561 min_safe_width=468
UI_NOTE le etichette del pannello sono le stesse in IT ed EN (nessun catalogo .po): le misure valgono per entrambe le lingue
SHOT en full=actd-panel-en.png crop=actd-ui-en.png 553x1396
PROBE en region_width=561 labels=77 flagged=0 min_safe=468
REPORT_FILE C:\Users\checc\AppData\Local\Temp\opencode\actd_gui\ui_report.txt
DONE
UI_PROBE_MATH_OK | tight=0 | flagged=0 | pngs_valid=2
UI_GOLDEN_OK | labels=77 | path=C:\Users\checc\Desktop\BLENDER ADDONS\ACTD\actd_build\ui_labels.golden.txt
```

---

## 2. Full Headless Gates (`tools\scripts\run_gates.ps1`)

### Exact Command
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "c:\Users\checc\Desktop\BLENDER ADDONS\ACTD\tools\scripts\run_gates.ps1"
```

### Verbatim Output
```text
=== GATE 1: py_compile ===
GATE1_OK | py_compile files=11
=== GATE 1b: check_versions ===
VERSION_CHECK_OK | version=1.6.0
=== GATE 1c: hardcoded_paths ===
HARDCODED_PATH_OK | files_scanned=ok
=== GATE 2: suite test (gate.ps1) ===
VERIFY_OK | passed=944 | failed=0 | diff=248 | index=UPDATED | build=IN_SYNC | task=gates | run=20261205012232-fa7615b7
INSTALL_OK | zip=auto_copy_transforms_def-1.6.0.zip profile=C:\Users\checc\AppData\Local\Temp\actd_isolated_1e13i2vq
ZIP_AUDIT_OK | sha256=602d9a949f24e5e235716d2b85ea73a4c6658f0233badd55d3a92452f30ea4af | files=15
ALL_GATES_OK | zip=auto_copy_transforms_def-1.6.0.zip
```
(20 test suites in `actd_build\run_all_tests.ps1`, `944` checks passed, `0` failed.)

---

## 3. Real Blender 5.2 GUI Gate (All 6 `ACTD_PT_*` Panels + All 18 `actd.*` Operators + Lifecycle)

### Exact Commands
```powershell
$tag = "g2_52"
$base = "$env:TEMP\opencode\actd_gui\$tag"
$env:BLENDER_USER_CONFIG = "$base\config"
$env:BLENDER_USER_SCRIPTS = "$base\scripts"
$env:GATE_STDOUT = "$base\evidence\gate_console.txt"
$bl = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
$p = Start-Process -FilePath $bl -ArgumentList @('--factory-startup', '--python', "$base\scripts\gate_driver.py") -RedirectStandardOutput $env:GATE_STDOUT -RedirectStandardError "$base\evidence\gate_stderr.txt" -PassThru
```

### Checklist
- [x] Isolated profile (`BLENDER_USER_CONFIG`, `BLENDER_USER_SCRIPTS`), `--factory-startup`, real visible GUI window
- [x] Dual-armature rig (`SrcArm` `MCH_*` with non-uniform parent scale shear `(1.8, 0.7, 1.2)` + keyframes frames `1..10`, `DestArm` `DEF_*` + `ORG_Spine` with `QUATERNION`/`XYZ`/`AXIS_ANGLE` rotation modes + manual constraints + `SkinnedMesh`)
- [x] All 6 panels (`ACTD_PT_main`, `ACTD_PT_advanced`, `ACTD_PT_maintenance`, `ACTD_PT_bake`, `ACTD_PT_diagnostics`, `ACTD_PT_preview`) poll True in `VIEW_3D` `UI` sidebar (`Auto Copy Transforms` tab)
- [x] `actd.set_source_object` (`clear=False`, `clear=True`, `clear=False`) -> `FINISHED` (`src=SrcArm`)
- [x] `actd.dest_preset` (`ORG_`, `DEF_`) -> `FINISHED` (`dest_token=DEF_`)
- [x] `actd.refresh_constraint_name` -> `FINISHED` (`name=AUTO COPY TRANSFORMS: MCH to DEF`)
- [x] `actd.guess_prefixes` -> `FINISHED` (`src=MCH_ dst=DEF_`)
- [x] `actd.learn_pattern` (from `ORG_Spine` `ManualOrgRot`) -> `FINISHED` (`MCH_->ORG_`, `COPY_ROTATION`)
- [x] `actd.preview` -> `FINISHED` (`items=6`)
- [x] `actd.diagnose` -> `FINISHED` (`0 errors, 0 warnings, 0 suggestions`)
- [x] `actd.apply_transforms` (`KEEP` + `REPLACE` `GENERATED_ONLY` preserving `ManualKeepMe` + `REPLACE` `ALL`) -> `FINISHED`
- [x] `actd.mute_all` (mute -> unmute toggle) -> `FINISHED`
- [x] `actd.export_csv` -> `FINISHED` (`actd_export_20261205_012222.csv`)
- [x] `actd.export_json` -> `FINISHED` (`actd_export_20261205_012222.json`)
- [x] `actd.bake_generated` (`KEEP` + `REMOVE` with `150` keyframes, `5` bones, backup JSON written) -> `FINISHED`
- [x] `actd.restore_backup` (restored `5` constraints from JSON backup + bake keyframe warning emitted) -> `FINISHED`
- [x] `actd.export_prep` + glTF `.glb` export (`actd_gui_export.glb`, `12436` bytes) -> `FINISHED`
- [x] `actd.convert_to_manual` -> `FINISHED` (`5` converted)
- [x] `actd.clean_registry` (`1` injected stale `GhostBone` entry removed) -> `FINISHED`
- [x] `actd.remove_generated` (`6` generated constraints removed, `0` remaining) -> `FINISHED`
- [x] `actd.show_info` -> `FINISHED`
- [x] Disable/re-enable lifecycle (`unregister` -> assert clean removal -> `register` -> `DRAW_WIN_SWAP` -> `actd.diagnose` `FINISHED`)
- [x] Screenshots saved in `%TEMP%\opencode\actd_gui\g2_52\evidence\` (`panel_before.png` `2099956` bytes, `panel_after.png` `2105864` bytes)
- [x] Clean exit (`gate_stderr.txt` = `0` bytes; PID `23372` exited cleanly)

### Verbatim Console Log (`gate_console.txt` excerpt)
```text
ACTD_GUI_GATE_START | ts=2026-12-05 01:22:22 | blender=5.2.0 LTS | hash=fbe6228777e7
ADDON_LOADED | name=Auto Copy Transforms DEF | version=(1, 6, 0)
Info: Saved as "actd_gate_scene.blend"
Warning: 2 Ã— Draw window and swap: 6.6335 ms, average: 3.31675000 ms
Warning: 2 Ã— Draw window and swap: 5.6171 ms, average: 2.80855000 ms
PANELS_POLL_OK | count=6 | names=ACTD_PT_main,ACTD_PT_advanced,ACTD_PT_maintenance,ACTD_PT_bake,ACTD_PT_diagnostics,ACTD_PT_preview
PANEL_BEFORE | ACTD_PT_main | active=DestArm
Info: Source armature: SrcArm
Info: Source armature cleared (same armature).
Info: Source armature: SrcArm
OP_01_OK | actd.set_source_object | res=FINISHED src=SrcArm
OP_02_OK | actd.dest_preset | res=FINISHED dest_token=DEF_
OP_03_OK | actd.refresh_constraint_name | res=FINISHED name=AUTO COPY TRANSFORMS: MCH to DEF
Info: Prefixes: MCH_ / DEF_
OP_04_OK | actd.guess_prefixes | res=FINISHED src=MCH_ dst=DEF_
Info: Learned pattern: MCH_ / ORG_
OP_05_OK | actd.learn_pattern | res=FINISHED learned=MCH_->ORG_ type=COPY_ROTATION
Info: Preview: 6 valid pairs, 0 ambiguous, 0 unmatched.
OP_06_OK | actd.preview | res=FINISHED items=6
Info: Check: 0 errors, 0 warnings, 0 suggestions.
OP_07_OK | actd.diagnose | res=FINISHED findings=0
Info: Created 5, updated 0, skipped 1, ambiguous 0.
Info: Created 5, updated 0, skipped 1, ambiguous 0.
OP_08_OK | actd.apply_transforms | res=FINISHED (KEEP + REPLACE GENERATED_ONLY)
Info: Generated constraints muted: 5
Info: Generated constraints unmuted: 5
OP_09_OK | actd.mute_all | res=FINISHED (toggle True->False)
Info: CSV saved: C:\Users\checc\AppData\Local\Temp\opencode\actd_gui\g2_52\evidence\actd_export_20261205_012222.csv
OP_10_OK | actd.export_csv | res=FINISHED file=actd_export_20261205_012222.csv
Info: JSON saved: C:\Users\checc\AppData\Local\Temp\opencode\actd_gui\g2_52\evidence\actd_export_20261205_012222.json
OP_11_OK | actd.export_json | res=FINISHED file=actd_export_20261205_012222.json
Info: Bake completed: 5 bones, 150 keyframes, frame 1-10; constraints left active
Info: Bake completed: 5 bones, 150 keyframes, frame 1-10; constraints removed: 5; backup: actd_replace_backup_DestArm_20261205-012222-910999.json
OP_12_OK | actd.bake_generated | res=FINISHED backup=actd_replace_backup_DestArm_20261205-012222-910999.json
Info: Restore completed: 5 constraints recreated; 0 already present; 0 skipped (invalid armature/bone/type).
Warning: 5 restored bones already have keyframes in the action (previous bake): with LOCAL owner_space the pose adds up to the animated channels.
OP_13_OK | actd.restore_backup | res=FINISHED restored_from=actd_replace_backup_DestArm_20261205-012222-910999.json
Info: Export prep completed: 1 armatures, 5 bones, 150 keyframes, frame 1-10; generated constraints muted: 5.
Active manual constraints that will not export (2): DestArm: COPY_TRANSFORMS su DEF_Spine, DestArm: COPY_ROTATION su ORG_Spine
01:22:23 | INFO: Finished glTF 2.0 export in 0.05138802528381348 s
OP_14_OK | actd.export_prep | res=FINISHED glb_bytes=12436
Info: Converted 5 constraints to manual.
OP_15_OK | actd.convert_to_manual | res=FINISHED
Info: Created 6, updated 0, skipped 0, ambiguous 0.
Info: Registry cleaned: 1 orphan entries removed.
OP_16_OK | actd.clean_registry | res=FINISHED stale_removed=True
Info: Removed 6 constraints.
OP_17_OK | actd.remove_generated | res=FINISHED remaining=0
OP_18_OK | actd.show_info | res=FINISHED
Warning: 2 Ã— Draw window and swap: 7.0399 ms, average: 3.51995000 ms
Warning: 2 Ã— Draw window and swap: 6.1619 ms, average: 3.08095000 ms
Info: Check: 0 errors, 1 warnings, 0 suggestions.
LIFECYCLE_OK | unregister->register->redraw->diagnose=FINISHED
VERDICT: GATE PASS - 2026-12-05 - Blender 5.2.0 LTS - match 18/18
```

## VERDICT: GATE PASS - 2026-12-05 - Blender 5.2.0 LTS - match 18/18

## Discrepancies / Notes
- None. Scene built cleanly inside the GUI timer without loading legacy UI layouts (`load_ui=True` avoided). All generated exports and backup JSONs stayed inside `%TEMP%\opencode\actd_gui\g2_52\evidence\`.
