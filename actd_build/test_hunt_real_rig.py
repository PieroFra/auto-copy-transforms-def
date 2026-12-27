# -*- coding: utf-8 -*-
"""Test headless di regressione e scenari realistici ACTD (v1.6.0).

Copre tutti i 18 operatori, i 6 pannelli, scenari dual-armature con mesh
skinnata, modi di rotazione QUATERNION/XYZ/AXIS_ANGLE, scala non uniforme
con shear, bake KEEP/MUTE/REMOVE + export/reimport glTF, e le regressioni
trovate durante la caccia bug.
"""

import csv
import glob
import json
import math
import os
import sys
import tempfile
import traceback

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auto_copy_transforms_def as addon  # noqa: E402

OK = []
FAIL = []


def check(name, cond, extra=""):
    if cond:
        OK.append(name)
        print("  OK   " + name, flush=True)
    else:
        FAIL.append(name + ("  [" + str(extra) + "]" if extra else ""))
        print("  FAIL " + name + ("  [" + str(extra) + "]" if extra else ""), flush=True)


def reset_scene():
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    bpy.context.view_layer.update()


def make_armature(name, bone_defs):
    arm = bpy.data.armatures.new(name + "_data")
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for bname, head, tail, parent in bone_defs:
        eb = arm.edit_bones.new(bname)
        eb.head = head
        eb.tail = tail
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj


def activate(obj, pose=False):
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if pose:
        bpy.ops.object.mode_set(mode='POSE')


def reset_settings():
    s = bpy.context.scene.actd_settings
    s.source_object = None
    s.source_token = "MCH_"
    s.dest_token = "DEF_"
    s.source_token_type = 'PREFIX'
    s.dest_token_type = 'PREFIX'
    s.custom_pattern = ""
    s.use_regex = False
    s.apply_mode = 'ALL'
    s.use_collection_filter = False
    s.collection_source = ""
    s.collection_dest = ""
    s.deform_only = False
    s.constraint_type = 'COPY_TRANSFORMS'
    s.mix_mode = 'REPLACE'
    s.use_offset = False
    s.remove_target_shear = False
    s.stack_position = 'BOTTOM'
    s.influence = 1.0
    s.target_space = 'WORLD'
    s.owner_space = 'WORLD'
    s.existing_mode = 'KEEP'
    s.update_mode = 'MISSING_ONLY'
    s.avoid_duplicates = True
    s.resolve_ambiguous = False
    s.constraint_name = addon.DEFAULT_CONSTRAINT_NAME
    s.bake_only_selected = False
    s.bake_use_custom_range = False
    s.bake_frame_start = 1
    s.bake_frame_end = 10
    s.bake_after = 'MUTE'
    s.mute_state = False
    s.preview_is_stale = False
    s.preview_report = ""
    s.diagnostic_report = ""
    s.maintenance_report = ""
    s.last_report = ""
    return s


def abilita_gltf():
    if hasattr(bpy.ops.export_scene, 'gltf') and hasattr(bpy.ops.import_scene, 'gltf'):
        return True
    import addon_utils
    addon_utils.enable('io_scene_gltf2', default_set=False, persistent=False)
    return hasattr(bpy.ops.export_scene, 'gltf') and hasattr(bpy.ops.import_scene, 'gltf')


def delta_mat(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def set_osso_selezionato(pb, valore):
    """Seleziona/deseleziona un PoseBone su qualsiasi versione di Blender.

    Le due API sono mutualmente esclusive: in Blender 4.2 la selezione
    vive su Bone (pb.bone.select) e PoseBone.select non esiste; in
    Blender 5.x vale il contrario (pb.select esiste, Bone.select no).
    """
    if hasattr(pb, "select"):
        pb.select = valore
    else:
        pb.bone.select = valore


print("===== TEST HUNT REAL RIG =====", flush=True)
addon.register()

# ---------------------------------------------------------------------------
print("\n[1] Armature separate con nomi omonimi e token vuoti/uguali", flush=True)
try:
    reset_scene()
    src = make_armature("SrcSame", [
        ("Spine", (0, 0, 0), (0, 0, 1), None),
        ("Hand.L", (0, 0, 1), (1, 0, 1), "Spine"),
    ])
    dst = make_armature("DstSame", [
        ("Spine", (0, 0, 0), (0, 0, 1), None),
        ("Hand.L", (0, 0, 1), (1, 0, 1), "Spine"),
    ])
    activate(dst, pose=True)
    s = reset_settings()
    s.source_object = src
    s.source_token = ""
    s.dest_token = ""
    res_prev = bpy.ops.actd.preview()
    res_app = bpy.ops.actd.apply_transforms()
    pairs = sorted((pb.name, pb.constraints[0].subtarget) for pb in dst.pose.bones if pb.constraints)
    check("1a armature separate token vuoti: apply FINISHED",
          res_prev == {'FINISHED'} and res_app == {'FINISHED'}, (res_prev, res_app))
    check("1b armature separate nomi omonimi mappati",
          pairs == [("Hand.L", "Hand.L"), ("Spine", "Spine")], pairs)

    # Stesso token su due armature separate
    reset_scene()
    src2 = make_armature("SrcTok", [("DEF_Spine", (0, 0, 0), (0, 0, 1), None)])
    dst2 = make_armature("DstTok", [("DEF_Spine", (0, 0, 0), (0, 0, 1), None)])
    activate(dst2, pose=True)
    s = reset_settings()
    s.source_object = src2
    s.source_token = "DEF_"
    s.dest_token = "DEF_"
    bpy.ops.actd.apply_transforms()
    check("1c armature separate stesso token DEF_ -> DEF_",
          len(dst2.pose.bones["DEF_Spine"].constraints) == 1
          and dst2.pose.bones["DEF_Spine"].constraints[0].subtarget == "DEF_Spine")
except Exception:
    traceback.print_exc()
    FAIL.append("[1] eccezione")

# ---------------------------------------------------------------------------
print("\n[2] Regressione cross-type rename in _is_generated", flush=True)
try:
    reset_scene()
    arm = make_armature("RigCross", [
        ("MCH_a", (0, 0, 0), (0, 0, 1), None),
        ("DEF_a", (0, 0, 0), (0, 0, 1), None),
    ])
    activate(arm, pose=True)
    pb = arm.pose.bones["DEF_a"]
    manual_rot = pb.constraints.new('COPY_ROTATION')
    manual_rot.name = "ManualRot"
    manual_rot.target = arm
    manual_rot.subtarget = "MCH_a"

    s = reset_settings()
    s.constraint_type = 'COPY_LOCATION'
    bpy.ops.actd.apply_transforms()
    gen_loc = pb.constraints[1]
    gen_loc.name = "RenamedLoc"

    s.constraint_type = 'COPY_ROTATION'
    res_rem = bpy.ops.actd.remove_generated()
    left = [(c.name, c.type) for c in pb.constraints]
    check("2a remove_generated FINISHED", res_rem == {'FINISHED'}, res_rem)
    check("2b constraint manuale COPY_ROTATION preservato dopo rinomina COPY_LOCATION",
          ("ManualRot", "COPY_ROTATION") in left and len(left) == 2, left)
except Exception:
    traceback.print_exc()
    FAIL.append("[2] eccezione")

# ---------------------------------------------------------------------------
print("\n[3] Bake con padre a scala zero e shear su frame intermedio", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 4
    src = make_armature("SrcZero", [
        ("DEF-root", (0, 0, 0), (0, 0, 1), None),
        ("DEF-child", (0, 0, 1), (1, 0, 1), "DEF-root"),
    ])
    dst = make_armature("DstZero", [
        ("MCH-root", (0, 0, 0), (0, 0, 1), None),
        ("MCH-child", (0, 0, 1), (1, 0, 1), "MCH-root"),
    ])
    pb_r = src.pose.bones["DEF-root"]
    pb_r.scale = (1.0, 1.0, 1.0)
    pb_r.keyframe_insert("scale", frame=1)
    pb_r.scale = (0.0, 0.0, 0.0)
    pb_r.keyframe_insert("scale", frame=2)
    pb_r.scale = (1.0, 1.0, 1.0)
    pb_r.keyframe_insert("scale", frame=4)
    s = reset_settings()
    s.source_object = src
    s.source_token = "DEF-"
    s.dest_token = "MCH-"
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    res_bake = bpy.ops.actd.bake_generated()
    check("3a bake con padre a scala zero non crasha", res_bake == {'FINISHED'}, res_bake)

    # Shear solo al frame 2 (uniforme a frame_end=5)
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 5
    src_s = make_armature("SrcMid", [("DEF-spine", (0, 0, 0), (0, 0, 1), None)])
    src_r = make_armature("SrcRot", [("DEF-arm", (0, 0, 1), (1, 0, 1), None)])
    dst_s = make_armature("DstMid", [
        ("MCH-spine", (0, 0, 0), (0, 0, 1), None),
        ("MCH-arm", (0, 0, 1), (1, 0, 1), "MCH-spine"),
    ])
    pbs = src_s.pose.bones["DEF-spine"]
    pbs.rotation_mode = 'XYZ'
    pbs.rotation_euler = (0.0, 0.0, math.radians(30.0))
    pbs.scale = (1.0, 1.0, 1.0)
    pbs.keyframe_insert("scale", frame=1)
    pbs.scale = (2.0, 0.5, 1.0)
    pbs.keyframe_insert("scale", frame=2)
    pbs.scale = (1.0, 1.0, 1.0)
    pbs.keyframe_insert("scale", frame=5)
    src_r.pose.bones["DEF-arm"].rotation_mode = 'XYZ'
    src_r.pose.bones["DEF-arm"].rotation_euler = (0.0, 0.0, math.radians(45.0))
    s = reset_settings()
    s.source_object = src_s
    s.source_token = "DEF-"
    s.dest_token = "MCH-"
    activate(dst_s, pose=True)
    bpy.ops.actd.apply_transforms()
    con_arm = dst_s.pose.bones["MCH-arm"].constraints.new('COPY_TRANSFORMS')
    con_arm.target = src_r
    con_arm.subtarget = "DEF-arm"
    addon._mark_generated(dst_s, dst_s.pose.bones["MCH-arm"], con_arm, src_r, "DEF-arm")
    s.bake_after = 'KEEP'
    bpy.ops.actd.bake_generated()
    check("3b shear su frame intermedio identifica il padre responsabile",
          "MCH-spine" in s.maintenance_report
          and "padre non determinato" not in s.maintenance_report,
          s.maintenance_report)
except Exception:
    traceback.print_exc()
    FAIL.append("[3] eccezione")

# ---------------------------------------------------------------------------
print("\n[4] Restore posizioni fuori ordine, learn_pattern, diagnose, mute, export, preset", flush=True)
try:
    reset_scene()
    src = make_armature("SrcOrd", [("DEF-a", (0, 0, 0), (0, 0, 1), None)])
    dst = make_armature("DstOrd", [("MCH-a", (0, 0, 0), (0, 0, 1), None)])
    activate(dst, pose=True)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "order.json")
        rows = [
            {"armatura": "DstOrd", "osso": "MCH-a", "constraint": "C2",
             "tipo": "COPY_SCALE", "sorgente": "DEF-a", "target_object": "SrcOrd",
             "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo", "posizione": 2},
            {"armatura": "DstOrd", "osso": "MCH-a", "constraint": "C1",
             "tipo": "COPY_ROTATION", "sorgente": "DEF-a", "target_object": "SrcOrd",
             "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo", "posizione": 1},
            {"armatura": "DstOrd", "osso": "MCH-a", "constraint": "C0",
             "tipo": "COPY_LOCATION", "sorgente": "DEF-a", "target_object": "SrcOrd",
             "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo", "posizione": 0},
        ]
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"versione": "1.6.0", "righe": rows}, fh)
        bpy.ops.actd.restore_backup(filepath=p)
    order = [c.name for c in dst.pose.bones["MCH-a"].constraints]
    check("4a restore [2, 1, 0] ricostruisce ordine [C0, C1, C2]",
          order == ["C0", "C1", "C2"], order)

    # learn_pattern: priorita' all'osso attivo
    reset_scene()
    arm_l = make_armature("RigLearn", [
        ("Hand_DEF.L", (0, 0, 0), (0, 0, 1), None),
        ("Hand_MCH.L", (0, 0, 0), (0, 0, 1), None),
        ("Arm_DEF.L", (0, 0, 0), (0, 0, 1), None),
        ("Arm_MCH.L", (0, 0, 0), (0, 0, 1), None),
    ])
    activate(arm_l, pose=True)
    c1 = arm_l.pose.bones["Hand_MCH.L"].constraints.new('COPY_LOCATION')
    c1.target = arm_l; c1.subtarget = "Hand_DEF.L"; c1.influence = 0.25
    c2 = arm_l.pose.bones["Arm_MCH.L"].constraints.new('COPY_ROTATION')
    c2.target = arm_l; c2.subtarget = "Arm_DEF.L"; c2.influence = 0.85
    for pb in arm_l.pose.bones:
        set_osso_selezionato(pb, pb.name in ("Hand_MCH.L", "Arm_MCH.L"))
    arm_l.data.bones.active = arm_l.data.bones["Arm_MCH.L"]
    bpy.context.view_layer.update()
    s = reset_settings()
    bpy.ops.actd.learn_pattern()
    check("4b learn_pattern usa l'osso attivo tra i selezionati",
          s.constraint_type == 'COPY_ROTATION' and abs(s.influence - 0.85) < 1e-5,
          (s.constraint_type, s.influence))
    check("4c learn_pattern isola il suffisso prima del lato (.L)",
          s.source_token == "_DEF" and s.dest_token == "_MCH"
          and s.source_token_type == 'SUFFIX',
          (s.source_token, s.dest_token, s.source_token_type))

    # diagnose: rileva scala padre guidata da constraint
    reset_scene()
    src_d = make_armature("SrcDiag", [
        ("DEF-spine", (0, 0, 0), (0, 0, 1), None),
        ("DEF-arm", (0, 0, 1), (1, 0, 1), "DEF-spine"),
    ])
    dst_d = make_armature("DstDiag", [
        ("MCH-spine", (0, 0, 0), (0, 0, 1), None),
        ("MCH-arm", (0, 0, 1), (1, 0, 1), "MCH-spine"),
    ])
    src_d.pose.bones["DEF-spine"].scale = (2.0, 0.5, 1.0)
    cs = dst_d.pose.bones["MCH-spine"].constraints.new('COPY_SCALE')
    cs.target = src_d; cs.subtarget = "DEF-spine"
    bpy.context.view_layer.update()
    s = reset_settings()
    s.source_object = src_d; s.source_token = "DEF-"; s.dest_token = "MCH-"
    activate(dst_d, pose=True)
    findings = addon.diagnose_rig(dst_d, s)
    check("4d diagnose_rig rileva scala valutata non uniforme del padre",
          any("scala posa non uniforme" in txt for _lvl, txt in findings), findings)

    # mute_all con 0 constraint generati non inverte mute_state
    s.mute_state = False
    bpy.ops.actd.mute_all()
    check("4e mute_all con 0 constraint non inverte mute_state",
          s.mute_state is False, s.mute_state)

    # dest_preset invalido
    res_dp = bpy.ops.actd.dest_preset(preset="ORG_", token_type="INVALID")
    check("4f dest_preset con token_type invalido CANCELLED",
          res_dp == {'CANCELLED'}, res_dp)

    # constraint_type aggiorna constraint_name automatico senza sporcare preview_is_stale
    s.preview_is_stale = False
    s.constraint_name = addon.DEFAULT_CONSTRAINT_NAME
    s.constraint_type = 'COPY_ROTATION'
    check("4g cambio constraint_type aggiorna il nome automatico",
          "ROTATION" in s.constraint_name and s.preview_is_stale is False,
          (s.constraint_name, s.preview_is_stale))

    # _collect_generated_rows preserva il tipo sulle voci orfane + fallback export_csv
    reg = addon._read_registry(dst_d)
    reg["Ghost"] = {"GhostCon": {"obj": "SrcDiag", "bone": "DEF-x", "type": "COPY_SCALE"}}
    addon._write_registry(dst_d, reg)
    rows = addon._collect_generated_rows()
    ghost = [r for r in rows if r["osso"] == "Ghost"]
    check("4h _collect_generated_rows conserva il tipo sulle voci orfane",
          len(ghost) == 1 and ghost[0]["tipo"] == "COPY_SCALE", ghost)

    # _write_export_safe fallback quando base_dir non e' scrivibile
    orig_dir_fn = addon.actd_operators._export_base_dir
    try:
        with tempfile.TemporaryDirectory() as ro_dir:
            bad_parent = os.path.join(ro_dir, "missing_sub", "nested")
            addon.actd_operators._export_base_dir = lambda: bad_parent
            res_csv = bpy.ops.actd.export_csv()
            saved_path = ""
            for p_line in s.maintenance_report.splitlines():
                if p_line.startswith("Report salvato in: "):
                    saved_path = p_line.split("Report salvato in: ", 1)[1].strip()
            in_temp = (
                bool(saved_path)
                and os.path.isfile(saved_path)
                and os.path.normcase(os.path.dirname(saved_path))
                == os.path.normcase(os.path.abspath(bpy.app.tempdir))
            )
            check("4i export_csv ripiega su tempdir se base_dir fallisce senza .blend",
                  res_csv == {'FINISHED'} and in_temp,
                  (res_csv, saved_path, bpy.app.tempdir))
            if saved_path and os.path.isfile(saved_path):
                os.remove(saved_path)
    finally:
        addon.actd_operators._export_base_dir = orig_dir_fn
except Exception:
    traceback.print_exc()
    FAIL.append("[4] eccezione")

# ---------------------------------------------------------------------------
print("\n[5] Scenari realistici: mesh skinnata + QUATERNION/XYZ/AXIS_ANGLE + glTF", flush=True)
try:
    reset_scene()
    gltf_ok = abilita_gltf()
    check("5a modulo glTF abilitato", gltf_ok)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 6
    src = make_armature("SrcSkin", [
        ("MCH_root", (0, 0, 0), (0, 0, 1), None),
        ("MCH_mid", (0, 0, 1), (0, 0, 2), "MCH_root"),
        ("MCH_tip", (0, 0, 2), (0, 0, 3), "MCH_mid"),
    ])
    dst = make_armature("DstSkin", [
        ("DEF_root", (0, 0, 0), (0, 0, 1), None),
        ("DEF_mid", (0, 0, 1), (0, 0, 2), "DEF_root"),
        ("DEF_tip", (0, 0, 2), (0, 0, 3), "DEF_mid"),
    ])
    dst.pose.bones["DEF_root"].rotation_mode = 'QUATERNION'
    dst.pose.bones["DEF_mid"].rotation_mode = 'XYZ'
    dst.pose.bones["DEF_tip"].rotation_mode = 'AXIS_ANGLE'
    for i, f in enumerate((1, 3, 6)):
        for bn in ("MCH_root", "MCH_mid", "MCH_tip"):
            pb = src.pose.bones[bn]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (math.radians(12 * i), math.radians(8 * i), math.radians(5 * i))
            pb.keyframe_insert("rotation_euler", frame=f)

    mesh_data = bpy.data.meshes.new("SkinMesh")
    mesh_data.from_pydata(
        [(0, 0, 0), (0.2, 0, 0), (0.2, 0.2, 1), (0, 0.2, 1),
         (0, 0, 2), (0.2, 0, 2), (0.2, 0.2, 3), (0, 0.2, 3)],
        [], [(0, 1, 2, 3), (2, 3, 4, 5), (4, 5, 6, 7)],
    )
    mesh_obj = bpy.data.objects.new("SkinMesh", mesh_data)
    bpy.context.scene.collection.objects.link(mesh_obj)
    for bn, vids in [("DEF_root", [0, 1, 2, 3]), ("DEF_mid", [2, 3, 4, 5]), ("DEF_tip", [4, 5, 6, 7])]:
        vg = mesh_obj.vertex_groups.new(name=bn)
        vg.add(vids, 1.0, 'REPLACE')
    mod = mesh_obj.modifiers.new("Armature", 'ARMATURE')
    mod.object = dst
    mesh_obj.parent = dst

    s = reset_settings()
    s.source_object = src
    activate(dst, pose=True)
    res_app = bpy.ops.actd.apply_transforms()
    bpy.context.scene.frame_set(4)
    bpy.context.view_layer.update()
    ref_mats = {
        bn: dst.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones[bn].matrix.copy()
        for bn in ("DEF_root", "DEF_mid", "DEF_tip")
    }
    res_prep = bpy.ops.actd.export_prep()
    bpy.context.scene.frame_set(4)
    bpy.context.view_layer.update()
    got_mats = {
        bn: dst.evaluated_get(bpy.context.evaluated_depsgraph_get()).pose.bones[bn].matrix.copy()
        for bn in ("DEF_root", "DEF_mid", "DEF_tip")
    }
    max_d = max(delta_mat(ref_mats[bn], got_mats[bn]) for bn in ref_mats)
    with tempfile.TemporaryDirectory() as td:
        glb = os.path.join(td, "skin.glb")
        activate(dst)
        mesh_obj.select_set(True)
        res_exp = bpy.ops.export_scene.gltf(
            filepath=glb, export_format='GLB', use_selection=True, export_animations=True
        )
        reset_scene()
        res_imp = bpy.ops.import_scene.gltf(filepath=glb)
    check("5b mesh skinnata + 3 modi rotazione: export_prep e glTF OK",
          res_app == {'FINISHED'} and res_prep == {'FINISHED'} and max_d < 1e-4
          and res_exp == {'FINISHED'} and res_imp == {'FINISHED'},
          (res_app, res_prep, max_d, res_exp, res_imp))
except Exception:
    traceback.print_exc()
    FAIL.append("[5] eccezione")

# ---------------------------------------------------------------------------
print("\n[6] Copertura end-to-end dei 18 operatori e dei 6 pannelli", flush=True)
try:
    reset_scene()
    src = make_armature("SrcE2E", [
        ("MCH_spine", (0, 0, 0), (0, 0, 1), None),
        ("MCH_head", (0, 0, 1), (0, 0, 2), "MCH_spine"),
    ])
    dst = make_armature("DstE2E", [
        ("DEF_spine", (0, 0, 0), (0, 0, 1), None),
        ("DEF_head", (0, 0, 1), (0, 0, 2), "DEF_spine"),
    ])
    s = reset_settings()
    activate(src, pose=False)
    res_set = bpy.ops.actd.set_source_object(clear=False)
    check("6a set_source_object imposta SrcE2E",
          res_set == {'FINISHED'} and s.source_object is src, s.source_object)

    activate(dst, pose=True)
    res_gp = bpy.ops.actd.guess_prefixes()
    check("6b guess_prefixes FINISHED",
          res_gp == {'FINISHED'} and s.source_token == "MCH_" and s.dest_token == "DEF_",
          (res_gp, s.source_token, s.dest_token))

    s.constraint_name = "CustomName"
    res_rc = bpy.ops.actd.refresh_constraint_name()
    check("6c refresh_constraint_name ricalcola nome",
          res_rc == {'FINISHED'} and "MCH to DEF" in s.constraint_name, s.constraint_name)

    res_diag = bpy.ops.actd.diagnose()
    check("6d diagnose FINISHED", res_diag == {'FINISHED'}, res_diag)

    # KEEP tipi misti: COPY_TRANSFORMS + COPY_ROTATION
    s.existing_mode = 'KEEP'
    s.constraint_type = 'COPY_TRANSFORMS'
    bpy.ops.actd.apply_transforms()
    s.constraint_type = 'COPY_ROTATION'
    bpy.ops.actd.apply_transforms()
    check("6e KEEP tipi misti crea 2 constraint per osso",
          len(dst.pose.bones["DEF_spine"].constraints) == 2)

    # REPLACE con constraint manuale + backup/restore + JSON corrotto
    man = dst.pose.bones["DEF_spine"].constraints.new('COPY_ROTATION')
    man.name = "ManualKeep"
    man.target = src; man.subtarget = "MCH_spine"
    s.existing_mode = 'REPLACE'
    res_rep = bpy.ops.actd.apply_transforms(replace_scelta='GENERATED_ONLY')
    check("6f REPLACE GENERATED_ONLY preserva manuale",
          res_rep == {'FINISHED'}
          and dst.pose.bones["DEF_spine"].constraints.get("ManualKeep") is not None)

    # Pulizia backup generato da REPLACE
    for p_line in s.preview_report.splitlines():
        if p_line.startswith("Backup creato: "):
            bp = p_line.split("Backup creato: ", 1)[1].strip()
            if os.path.isfile(bp):
                os.remove(bp)

    # JSON corrotto in restore_backup
    with tempfile.TemporaryDirectory() as td:
        bad_json = os.path.join(td, "corrupt.json")
        with open(bad_json, "w", encoding="utf-8") as fh:
            fh.write("{corrotto")
        try:
            res_bad = bpy.ops.actd.restore_backup(filepath=bad_json)
            check("6g restore_backup JSON corrotto CANCELLED", res_bad == {'CANCELLED'}, res_bad)
        except RuntimeError:
            check("6g restore_backup JSON corrotto rifiutato", True)

    # export_json + clean_registry + convert_to_manual + mute_all
    reg = addon._read_registry(dst)
    reg["StaleBone"] = {"StaleCon": {"obj": "SrcE2E", "bone": "MCH_stale"}}
    addon._write_registry(dst, reg)
    res_cl = bpy.ops.actd.clean_registry()
    check("6h clean_registry rimuove voce stantia",
          res_cl == {'FINISHED'} and "StaleBone" not in addon._read_registry(dst))

    with tempfile.TemporaryDirectory() as td:
        orig_fn = addon.actd_operators._export_base_dir
        addon.actd_operators._export_base_dir = lambda: td
        try:
            res_js = bpy.ops.actd.export_json()
            js_files = [f for f in os.listdir(td) if f.endswith(".json")]
            check("6i export_json scrive file valido",
                  res_js == {'FINISHED'} and len(js_files) == 1, js_files)
        finally:
            addon.actd_operators._export_base_dir = orig_fn

    res_m1 = bpy.ops.actd.mute_all()
    res_m2 = bpy.ops.actd.mute_all()
    check("6j mute_all attiva e disattiva",
          res_m1 == {'FINISHED'} and res_m2 == {'FINISHED'} and s.mute_state is False)

    res_ctm = bpy.ops.actd.convert_to_manual()
    check("6k convert_to_manual svuota registro preservando constraint",
          res_ctm == {'FINISHED'} and not addon._read_registry(dst)
          and len(dst.pose.bones["DEF_head"].constraints) >= 1)

    # Tutti i 6 pannelli + show_info in IT e EN
    class _MockLayout:
        def label(self, **kw): return self
        def prop(self, *a, **kw): return self
        def prop_search(self, *a, **kw): return self
        def operator(self, *a, **kw):
            return type("_Op", (), {"clear": False, "url": "", "replace_scelta": "ASK"})()
        def box(self): return self
        def row(self, **kw): return self
        def column(self, **kw): return self
        def template_list(self, *a, **kw): return self
        def __setattr__(self, k, v): object.__setattr__(self, k, v)

    class _MockPanel:
        def __init__(self):
            self.layout = _MockLayout()

    panels = (
        addon.ACTD_PT_main, addon.ACTD_PT_advanced, addon.ACTD_PT_maintenance,
        addon.ACTD_PT_bake, addon.ACTD_PT_diagnostics, addon.ACTD_PT_preview,
    )
    orig_lang = bpy.context.preferences.view.language
    try:
        for lang in ('it_IT', 'en_US'):
            bpy.context.preferences.view.language = lang
            for p_cls in panels:
                assert p_cls.poll(bpy.context) is True
                p_cls.draw(_MockPanel(), bpy.context)
            addon.ACTD_OT_show_info.draw(_MockPanel(), bpy.context)
        check("6l tutti i 6 pannelli e show_info disegnano in IT/EN", True)
    finally:
        bpy.context.preferences.view.language = orig_lang

    res_clr = bpy.ops.actd.set_source_object(clear=True)
    check("6m set_source_object clear=True azzera source_object",
          res_clr == {'FINISHED'} and s.source_object is None)
except Exception:
    traceback.print_exc()
    FAIL.append("[6] eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST HUNT REAL RIG =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
for f in FAIL:
    print("  - " + f, flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
