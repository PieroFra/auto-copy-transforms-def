# Auto Copy Transforms DEF

[![XERJ Corpus Hub contributor](https://hub.xerj.org/contributors/PieroFra/badge.svg)](https://hub.xerj.org/contributors/PieroFra)
[![CI](https://github.com/PieroFra/auto-copy-transforms-def/actions/workflows/tests.yml/badge.svg)](https://github.com/PieroFra/auto-copy-transforms-def/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/PieroFra/auto-copy-transforms-def)](https://github.com/PieroFra/auto-copy-transforms-def/releases/latest)
[![License](https://img.shields.io/badge/License-GPL--3.0--or--later-blue.svg)](LICENSE)
[![Blender](https://img.shields.io/badge/Blender-4.2%2B-blue)](https://www.blender.org/)
[![Version](https://img.shields.io/badge/version-1.7.1-green.svg)](https://github.com/PieroFra/auto-copy-transforms-def/releases)
[![Blender Extensions](https://img.shields.io/badge/Blender_Extensions-auto--copy--transforms--def-orange?logo=blender)](https://extensions.blender.org/add-ons/auto-copy-transforms-def/)
[![Downloads](https://img.shields.io/github/downloads/PieroFra/auto-copy-transforms-def/total?label=downloads)](https://github.com/PieroFra/auto-copy-transforms-def/releases)

**Automatic Copy Transforms constraints for Blender rigs.**  
Automate the creation of Copy Transforms constraints between armatures in a
few clicks and save hours of repetitive rigging work.

Map source bones (`MCH_`) to destination bones (`DEF_`, `ORG_`, ...) and build
the constraint stack in a few clicks.

[Download Latest Release (v1.7.0)](https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.7.0) · [Issues](https://github.com/PieroFra/auto-copy-transforms-def/issues)

## Quick Install

- **Recommended Blender Version:** **Blender 5.2 LTS** (officially tested locally) · **Minimum:** **Blender 4.2 LTS** (`blender_manifest.toml`).

1. **Blender Extensions (Recommended):** open **Edit > Preferences > Get Extensions**, search **"Auto Copy Transforms DEF"** ([extensions.blender.org/add-ons/auto-copy-transforms-def](https://extensions.blender.org/add-ons/auto-copy-transforms-def/)), and click **Install**.
2. **GitHub Release ZIP (Alternative):** download the latest published ZIP (`auto_copy_transforms_def-1.7.0.zip` on [Releases](https://github.com/PieroFra/auto-copy-transforms-def/releases)) or build `auto_copy_transforms_def-1.7.1.zip` locally and install via **Edit > Preferences > Get Extensions > Install from Disk...**.
3. Open **3D View > Sidebar (`N`) > Auto Copy Transforms** in **Pose Mode**, set source/destination tokens (`MCH_` / `DEF_`), click **Preview**, then **Apply constraints**.

## Short Demo

https://github.com/user-attachments/assets/5c1aaaa4-1f92-4324-9f85-f9e061e073b8

![Main panel](docs/demo-panel.png)
![Mapping preview](docs/demo-preview.png)

## Concrete Example of the Result

Verified in Blender `5.2.0 LTS` on `gate_scene.blend` (`2` pairs) and `audit_rig.blend` (`67` `DEF_` bones paired with `67` `MCH_` source bones):

- **Mapping & Constraints:** `SrcArm` (`MCH_*`) -> `DestArm` (`DEF_*`, `ORG_*`) builds `67` `COPY_TRANSFORMS` constraints alongside existing rig constraints without touching manual constraints.
- **Tracked & Reversible:** every generated constraint is stored in `actd_generated` on the armature inside the `.blend`, so **Mute/Unmute**, **Bake & Export prep** (`603` keyframes baked and `.glb` reimported cleanly), and **Remove generated constraints** work deterministically.

## Release & Publication Status

| Channel | Status |
|---|---|
| **Blender Extensions** | `v1.7.0` — **Approved & Live** on [extensions.blender.org/add-ons/auto-copy-transforms-def](https://extensions.blender.org/add-ons/auto-copy-transforms-def/) (Min Blender `4.2.0`) |
| **GitHub Release** | [`v1.7.0`](https://github.com/PieroFra/auto-copy-transforms-def/releases/tag/v1.7.0) published (`v1.7.1` packaged locally as `auto_copy_transforms_def-1.7.1.zip` + SHA256, pre-publish) |
| **Local Validated** | `v1.7.1` — `1,179/1,179` checks across `22` suites on Blender `5.2.0 LTS` (`ALL_GATES_OK`, UI probe `81` labels `flagged=0`) |

---

**New in 1.7.0 / 1.7.1 — ecosystem profiles & SO(3) rest-axis compensation.** Built-in ecosystem mapping profiles (`MIXAMO` including numbered `mixamorigN:`, `UE5_MANNEQUIN`, `RIGIFY_DEF`, `VRM_BIP`, `AUTO_RIG_PRO`, plus `AUTO` and JSON pair import/export) pair rigs across conventions in three stages. Optional `compensate_rest_offset` aligns differing rest orientations via hidden `ACTD_REST_*` helpers solved with an adaptive multi-start Levenberg-Marquardt `SO(3)` solver (`0.0000°–0.056°` error even under `25:1`/`50:1`/`100:1` non-uniform, `180°` antiparallel, and reflected scales), verified end-to-end on a 12-bone Mixamo-to-Rigify skinned mesh + `.glb` round-trip (`< 1e-4`).

![Info popup](docs/info-popup-en.png)

---

## Why this add-on

Rigging often means repeating the same operation dozens of times: create a
Copy Transforms constraint on every destination bone, point it at the matching
source bone, then fix spaces, influence and stack order.

**Auto Copy Transforms DEF** does the repetitive part for you, while keeping
the result inspectable and reversible.

- deterministic name mapping
- preview before applying
- generated constraints tracked in a JSON registry
- cleanup that never touches manual constraints

---

## Which file should I download?

Everything is published on the [release page](https://github.com/PieroFra/auto-copy-transforms-def/releases/latest):

| File | What it is | Use it when |
|---|---|---|
| `auto_copy_transforms_def-1.7.1.zip` | Blender Extension package | **Recommended**: install it as an extension (**Edit → Preferences → Get Extensions → Install from Disk...**) |
| `Auto_Copy_Transforms_DEF_1.7.1.rar` | Complete package | You want everything in one archive: the extension ZIP, the legacy classic add-on package (`legacy/auto_copy_transforms_def/`), the documentation (`README.txt`, `README.it.txt`, `LEGGIMI.txt`) and the license (`LICENSE.txt`) |
| `SHA256.txt` | Integrity check | Verify the download before installing: compare the SHA256 of the ZIP/RAR with the hashes listed in the file |
| `legacy/auto_copy_transforms_def/` (inside the RAR) | Classic add-on package | Manual use only, only if you do not use the ZIP: copy the folder into Blender's `scripts/addons` directory and restart Blender |

- **Recommended Blender version: 5.2 LTS** — the only version officially tested (see the compatibility matrix below).
- **Updating from a previous version:** uninstall the previous version before installing the new one. The constraint registry is saved on every armature, so your data is preserved across updates.
- **Registry location:** the JSON registry of the generated constraints is saved as a custom property (ID property `actd_generated`) on the armature object, inside your `.blend` file — not as an external file. It travels with the `.blend` and needs no separate management (see the add-on documentation in the **Info** popup).

---

## Features

| Area | What you get |
|---|---|
| Mapping | Prefix/suffix tokens, custom templates, regex, automatic side detection (`L`/`R`) |
| Source rig | Use the same armature or a separate source armature |
| Constraint types | `COPY_TRANSFORMS`, `COPY_ROTATION`, `COPY_LOCATION`, `COPY_SCALE` |
| Fine control | Mix mode, target/owner space, influence, offset, stack position, remove shear |
| Filters | Bone collections and deform-only bones |
| Diagnostics | Pre-flight checks for missing targets, rest orientation, drivers, collections |
| Auto-prefix | Guesses likely prefixes such as `DEF_` / `MCH_` / `ORG_` from bone names, never silently changing defaults |
| Learn pattern | Reads an existing copy constraint and reuses its rule on the rest of the rig |
| Maintenance | Convert generated constraints to manual, clean the registry, mute/unmute generated constraints |
| Bake for export | Turn the generated constraints into visual keyframes (glTF/FBX-safe), then keep, mute or remove them |
| Export prep | One click: bake + mute every generated constraint in the scene, with a warning list of manual copy constraints that will not export |
| Restore | Recreate the constraints recorded in a  file and put them back in the generated registry |
| Export | Mapping/registry export to CSV or JSON |

The installable add-on is a Python package generated from modular sources; it has no external dependencies.

### Shear and export: what glTF/FBX can carry

Shear (the skew that a parent bone with non-uniform scale introduces) cannot
be represented in Blender's Location/Rotation/Scale channels nor in a glTF/FBX
node: there is no channel to write it into. Baking turns into keyframes what
the channels can carry and reports the bones left behind, naming the parent
at fault and its scale.

Two practical ways out of the limit:

- **Parent with uniform scale**: remove the cause of the shear by making the
  parent bone's scale uniform (for example, move the non-uniform scale to a
  separate level of the rig).
- **Manual corrective bone**: add an intermediate bone with a fixed inverse
  transform, outside the generated constraints.

A glTF export also does not carry: shear (per the limit above) and bones with
no assigned weights, which some exporters drop or weld. The pose verified by
the 1.6.0 glTF round-trip holds for deform bones with weights.

---

## Installation

### Blender 4.2+ / 5.x — Extension (recommended)

1. Download `auto_copy_transforms_def-1.7.1.zip` (or the latest release ZIP).
2. Open **Edit → Preferences → Get Extensions**.
3. Click the arrow in the top-right corner and choose **Install from Disk...**
4. Select the ZIP and enable **Auto Copy Transforms DEF**.

### Blender 4.2+ / 5.x — Legacy add-on

1. Extract the `legacy/auto_copy_transforms_def/` folder from the companion RAR.
2. Copy it into Blender's `scripts/addons` directory.
3. Restart Blender and enable **Rigging: Auto Copy Transforms DEF** in
   **Edit → Preferences → Add-ons**.

The classic add-on package ships in the companion RAR under `legacy/`; it is
not included in the extension ZIP.

### Where to find it

Open the 3D View, press `N`, and select the **Auto Copy Transforms** tab.

### Updating from a previous version

1. Download the new ZIP from the latest release.
2. Install it as an extension (**Edit → Preferences → Get Extensions → Install from Disk...**): Blender replaces the previous version and keeps your settings.
3. Legacy add-on users: replace the old `legacy/auto_copy_transforms_def` folder with the one extracted from the new RAR and restart Blender if prompted.
4. Nothing to redo on existing rigs: the registry stays on the armature object (`actd_generated` ID property) inside each `.blend`, so generated constraints remain tracked after the update.

### Uninstalling

1. Disable the add-on first (extension: menu of the entry in **Get Extensions** → disable; legacy add-on: entry in **Add-ons** → uncheck).
2. Remove it from the same panel (extension: entry menu → **Uninstall**; legacy add-on: entry menu → **Remove**).
3. Your rigs are untouched: constraints stay on the bones and the registry remains as the `actd_generated` ID property on the armature object inside the `.blend` (harmless leftover; removable with **Maintenance → Clean registry** if you reinstall). Replace backups (`actd_replace_backup_*.json`) stay in the folder of the `.blend`.

---

## Quick start

1. Select the destination armature and enter **Pose Mode**.
2. Open the sidebar: `N → Auto Copy Transforms`.
3. Set the source token (`MCH_`) and destination token (`DEF_`).
4. Click **Preview** to inspect the mapping.
5. Click **Apply constraints**.
6. Use **Remove generated constraints** to undo the operation.

> Defaults: `COPY_TRANSFORMS`, tokens `MCH_` / `DEF_`.

---

## How it works

### 1. Choose the tokens

![Main panel](docs/demo-panel.png)

The main panel is organized in three steps: tokens, constraint options and
actions. The quick-start box always shows the flow: **choose tokens → preview →
apply**.

https://github.com/user-attachments/assets/5c1aaaa4-1f92-4324-9f85-f9e061e073b8

### 2. Check the mapping

![Mapping preview](docs/demo-preview.png)

The preview lists every `MCH_` → `DEF_` pair with its status. Nothing is
applied until you click **Apply constraints**.

### 3. Apply and verify

The preview report confirms the number of valid pairs and the generated
constraints are tracked in the JSON registry. The regression suite verifies
the same behavior on Blender 5.2 (see below).

---

## Constraint types

| Type | Copies | Notes |
|---|---|---|
| `COPY_TRANSFORMS` | Location, rotation, scale | Default; supports mix and remove shear |
| `COPY_ROTATION` | Rotation only | Common for deform bones; supports mix/offset |
| `COPY_LOCATION` | Location only | Supports `use_offset` |
| `COPY_SCALE` | Scale only | Supports `use_offset` |

`use_offset` is exposed only where it is independent from the mix setting
(Copy Location and Copy Scale). Copy Rotation uses its native `OFFSET` mix
mode; Copy Transforms ignores the option with a clear warning.

---

## Maintenance panel

The **Maintenance** sub-panel keeps the generated constraints under control:

- **Convert to manual** — remove constraints from the registry without touching them.
- **Clean registry** — drop orphan entries, type mismatches and missing subtargets.
- **Mute/Unmute generated** — global toggle, manual constraints are never touched.
- **Export CSV / JSON** — one row per registry entry, saved next to the `.blend`
  (or in the current working directory if the file is not saved yet).

Generated constraints are tracked through a JSON registry stored on the
armature object, because Blender constraints do not support ID properties.

---

## Compatibility

| Blender version | Status |
|---|---|
| 4.2 LTS | Declared, not verified |
| 4.3 | Declared, not verified |
| 4.4 | Declared, not verified |
| 5.0 | Declared, not verified |
| 5.1 | Declared, not verified |
| 5.2 LTS | **Officially tested** |

- **Tested officially: Blender 5.2 LTS only.**
- **Declared compatibility: Blender 4.2+** for both installation paths (legacy
  add-on and extension manifest). Blender 4.2–5.1 are declared compatible but
  have not been tested with the full regression suite.
- **UI language:** Italian and English, following Blender's interface language.
- **Documentation:** English and Italian.

The test suite covers operators, mapping, constraint types, diagnostics,
auto-prefix, pattern learning, maintenance and exports. GUI drawing is tested
manually because headless tests cannot click the interface.

---

## Known limitations

- **Blender 4.2–5.1 are declared compatible but have not been tested
  officially.** The official regression environment is Blender 5.2 LTS.
- **Headless tests do not replace a full interactive GUI check:** the
  regression suites verify behavior and logic, but the interface has been
  verified manually on Blender 5.2 only.
- **Generated constraints use an internal JSON registry:** Blender constraints
  do not support ID properties, so generated constraints are tracked via a
  registry stored on the armature object. Removing or renaming them manually
  outside the Maintenance panel can leave orphan entries (removable via
  **Clean registry**).

---

## Development

The installable add-on is a Python package generated from modular sources.
The source of truth is the set of modules in `actd_build/actd_mods/`; the
build step assembles the installable package. The full development
architecture (modified files, generated files, rebuild, tests, versioning)
is documented in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

### Branching

Development happens on `dev`; `main` only receives tested, release-ready changes via fast-forward or pull request.

Regression suites live in `actd_build/`:

```text
test_mod1.py            source armature
test_mod2.py            mix mode and stack position
test_mod3.py            bone-collection filter
test_mod4.py            diagnostics
test_actd.py            historical end-to-end suite
test_mod_types.py       constraint types and use_offset
test_mod_autoprefix.py  automatic token detection
test_mod_learn.py       learn pattern from a constraint
test_mod6.py            maintenance and exports
test_i18n.py            Italian/English UI translations
test_func1.py           functional copy check
test_mod7.py            replace backups and registry classification
test_mod_std.py         multi-armature, rename, corrupt registry
test_keep_mixed_types.py  KEEP with mixed constraint types
test_mod_bake.py        bake for export (80 checks)
test_export_gltf.py     real glTF export round-trip (23 checks)
test_mod_restore.py     restore from backup JSON (76 checks)
test_hunt_bake.py       adversarial hunt: bake edge cases (19 checks)
test_hunt_m2.py         adversarial hunt: restore and export prep (16 checks)
test_hunt_real_rig.py   real rig export/round-trip checks (31 checks)
test_mod_profiles.py    ecosystem mapping profiles and JSON (57 checks)
test_mod_rest_align.py  rest-axis SO(3) alignment, lifecycle and glTF (172 checks)
```

Run the canonical audit (all 22 suites, with each `test_out.txt`
checked and the expected per-suite counts enforced):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File actd_build\run_all_tests.ps1
```

The same audit runs on Linux, macOS and Windows with the portable runner
(Python standard library only, no PowerShell):

```bash
python actd_build/run_all_tests.py
```

It accepts `-Blender <path>` (default: `BLENDER_EXE` env var, else `blender`
in `PATH`) and `-Suites <comma-separated list>` (default: all suites); it
writes the same `test_out.txt`, enforces the same expected per-suite counts
and exits 0/1 like the Windows wrapper. The PowerShell wrapper uses
`C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`
by default; pass `-Blender <path>` to use another executable. For one suite,
invoke Blender directly, for example:

```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' `
  --background --factory-startup --python actd_build\test_actd.py
```

Audit status: **1,179/1,179 checks passed, 0 failures** (22 suites) on Blender 5.2. The runner
expects: `test_mod1.py` 47, `test_mod2.py` 18, `test_mod3.py` 24,
`test_mod4.py` 47, `test_func1.py` 5, `test_actd.py` 106,
`test_mod_types.py` 49, `test_keep_mixed_types.py` 25,
`test_mod_autoprefix.py` 35, `test_mod_learn.py` 40, `test_mod6.py` 170,
`test_i18n.py` 67, `test_mod7.py` 50, `test_mod_std.py` 22,
`test_mod_bake.py` 80, `test_export_gltf.py` 23, `test_mod_restore.py` 76,
`test_hunt_bake.py` 19, `test_hunt_m2.py` 16,
`test_hunt_real_rig.py` 31, `test_mod_profiles.py` 57 and
`test_mod_rest_align.py` 172. The suites report `SUPERATO` (the historical
`test_actd.py` reports `TUTTI I TEST SUPERATI`). The first four suites total
136/136.

![Test results](docs/test-results.png)

Full results table: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md). The image
above is a graphical summary, not raw test output.  
Release checklist: [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).

### Build the extension

The `packaging` folder contains the manifest, package READMEs and the ZIP
builder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File packaging\build_extension.ps1
```

It creates `dist/auto_copy_transforms_def-1.7.1.zip` and runs Blender's
extension validator. Pass `-Blender <path>` to use a different Blender
executable. To assemble the ZIP, RAR and SHA256 sidecars locally, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass `
  -File packaging\build_release.ps1
```

The release script invokes the ZIP builder and requires a RAR command-line
tool (`rar.exe` or `WinRAR.exe`; use `-Rar <path>` if it is elsewhere). It only
creates local files in `dist/`: it does not publish, create tags, or use Git.

---

## AI disclosure

Developed with AI assistance under the author's direction, review, and responsibility.

---

## License

This project is free software, licensed under the
**GNU General Public License v3.0 or later**.

See [LICENSE](LICENSE) for the full text.

Copyright (C) 2026 **Pierfrancesco Diodato**.

---

## Author

**Pierfrancesco Diodato**

- Discord: [1176582483165327382](https://discord.com/users/1176582483165327382)

If you use the add-on in a production rig, feedback and bug reports are
welcome.

---

## Part of the Rigging Suite

A.C.T.D. is fully standalone (zero dependencies) and lives in its own
**Auto Copy Transforms** sidebar tab (3D View > Sidebar `N`, Pose Mode). It
works well alongside:

- **[BBone to Bones](https://github.com/PieroFra/bbone-to-bones)** - converts Bendy Bones into standard bone chains exportable to Unity, Unreal and Godot, with non-destructive Revert.
- **[DEF Controller Auto (`CTRL_DEF`)](https://extensions.blender.org/add-ons/ctrl-def/)** - generates FK controllers with shared custom shapes directly from your `DEF_` chains.

What rigging workflow is still slowing you down? Open an issue with the step you want automated next.

## Feedback & Reviews

If A.C.T.D. speeds up your rigging work, please consider leaving a review on
[Blender Extensions](https://extensions.blender.org/add-ons/auto-copy-transforms-def/)
(it takes a minute and helps other riggers find the add-on). Bug reports and
feature requests are welcome on the
[GitHub issue tracker](https://github.com/PieroFra/auto-copy-transforms-def/issues).
