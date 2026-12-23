AUTO COPY TRANSFORMS DEF v1.7.1
===============================

Creator: Pierfrancesco Diodato
License: GPL-3.0-or-later


WHAT IT DOES
------------
Creates copy constraints on destination bones (DEF_, ORG_, ...) by
automatically mapping the names of source bones (MCH_).
Defaults: COPY_TRANSFORMS, tokens MCH_ / DEF_.


MAIN FEATURES
-------------
- Mapping preview before applying constraints.
- Copy Transforms, Copy Rotation, Copy Location, Copy Scale.
- Mix, spaces, influence, offset and stack position.
- Bone-collection and deform-only filters.
- Pre-flight rig diagnostics.
- Auto-prefix and pattern learning from an existing constraint.
- Maintenance: convert to manual, clean registry, mute, CSV/JSON export.
- Bake for export (1.5.0): turns the generated constraints into visual
  keyframes (glTF/FBX-safe), then keeps, mutes or removes them.
- Export prep (1.5.0): one click bakes and mutes every generated
  constraint in the scene, warning about manual copy constraints that
  will not export.
- Restore from backup (1.5.0): recreates the constraints recorded in an
  actd_replace_backup_*.json file, with name, type, target, influence,
  spaces, mute state and stack position, back in the generated registry.
- Faithful restore (1.6.0): the backup also stores use_offset,
  remove_target_shear and head_tail; influence 0.0 stays 0.0 and manual
  constraints stay manual.
- Export proven for real (1.6.0): the glTF round-trip (export and re-import)
  is verified bone by bone by a regression suite, worst-case delta 5.36e-07.
- Shear note (1.6.0): shear is not representable in T/R/S or in glTF/FBX;
  the report names the parent bone at fault and its scale. A glTF export
  does not carry shear or bones without weights.
- Ecosystem profiles & JSON mapping (1.7.0): built-in Mixamo, UE5 Mannequin,
  Rigify DEF, VRM-Bip, and Auto-Rig Pro profiles plus Auto-Detect and JSON
  mapping pair import/export (supports numbered mixamorigN: prefixes).
- Rest-axis compensation (1.7.0 / 1.7.1): optional hidden ACTD_REST_* helper
  bones align differing rest orientations using an adaptive Levenberg-Marquardt
  SO(3) solver verified under 25:1/50:1/100:1 non-uniform, antiparallel, and
  reflected scales, with full lifecycle cleanup and restore.
- "Info / README" button in the sidebar with author and license.


INSTALL AS AN EXTENSION (Blender 4.2+ / 5.x)
--------------------------------------------
1. Open Blender.
2. Edit > Preferences > Get Extensions.
3. Top-right arrow > "Install from Disk...".
4. Select auto_copy_transforms_def-1.7.1.zip.
5. Enable "Auto Copy Transforms DEF".
6. In the 3D View press N and open the "Auto Copy Transforms" tab.


INSTALL AS A LEGACY ADD-ON (Blender 4.2+ / 5.x)
-----------------------------------------------
The standalone legacy .py is included only in the companion RAR, not in the
extension ZIP.
1. Edit > Preferences > Add-ons.
2. Top-right arrow > "Install from Disk...".
3. Extract legacy/auto_copy_transforms_def.py from the RAR and select it.
4. Enable "Rigging: Auto Copy Transforms DEF".


COMPATIBILITY
-------------
Tested on Blender 5.2 LTS only. Both installation paths (legacy add-on and
extension manifest) declare Blender 4.2+. Blender 4.2 to 5.1 are declared
compatible but have not been tested with the documented suites.

The interface follows Blender's interface language: Italian or English.


AI DISCLOSURE
-------------
Developed with AI assistance under the author's direction, review, and responsibility.


LICENSE
-------
GPL-3.0-or-later. Full text in LICENSE.txt.
