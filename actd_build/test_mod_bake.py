# -*- coding: utf-8 -*-
"""Test headless modulo bake ACTD (v1.5.0): bake dei constraint generati.

Copre: keyframe basis-equivalent su ossa con constraint generati, modalita'
KEEP/MUTE/REMOVE dopo il bake, solo selezionate, range frame personalizzato,
registro vuoto, catena padre-figlio e conversione visuale->basis.
"""

import glob
import json
import os
import sys

import bpy
from mathutils import Matrix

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
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    bpy.context.view_layer.update()


def make_armature(name, bone_defs):
    """bone_defs: [(nome, head, tail, parent)] -> oggetto armatura."""
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for nome, head, tail, parent in bone_defs:
        eb = arm.edit_bones.new(nome)
        eb.head = head
        eb.tail = tail
        if parent:
            eb.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return obj


def settings():
    return bpy.context.scene.actd_settings


def activate(obj, pose=False):
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if pose:
        bpy.ops.object.mode_set(mode='POSE')


def base_settings(src_obj=None):
    s = settings()
    s.source_token = "DEF-"
    s.dest_token = "MCH-"
    s.source_token_type = 'PREFIX'
    s.dest_token_type = 'PREFIX'
    s.source_object = src_obj
    s.existing_mode = 'KEEP'
    s.update_mode = 'MISSING_ONLY'
    s.avoid_duplicates = True
    s.bake_only_selected = False
    s.bake_use_custom_range = False
    s.bake_after = 'MUTE'
    return s


def apply():
    return bpy.ops.actd.apply_transforms()


def anima_sorgente(src, bone_name, frames):
    """Keyframe di rotazione sull'osso sorgente ai frame indicati."""
    activate(src)
    pb = src.pose.bones[bone_name]
    pb.rotation_mode = 'XYZ'
    import math
    for i, f in enumerate(frames):
        pb.rotation_euler = (math.radians(20 * i), math.radians(10 * i), 0.0)
        pb.keyframe_insert("rotation_euler", frame=f)


def matrice_eval(arm_obj, bone_name, frame):
    """Matrice visuale valutata dell'osso al frame (constraint atti o mutati)."""
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    return arm_obj.evaluated_get(deps).pose.bones[bone_name].matrix.copy()


def delta_mat(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def reference(arm_obj, bone_names, frames):
    return {
        (b, f): matrice_eval(arm_obj, b, f)
        for b in bone_names for f in frames
    }


def _iter_fcurves(action):
    """Fcurve dell'azione su Blender 5.x (layers/strips/channelbags)."""
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    yield fc


def fcurve_frames(arm_obj, bone_name, data_path):
    """Frame con keyframe sul canale dell'osso, vuoto se non c'e' fcurve."""
    ad = arm_obj.animation_data
    if ad is None or ad.action is None:
        return set()
    path = 'pose.bones["%s"].%s' % (bone_name, data_path)
    frames = set()
    for fc in _iter_fcurves(ad.action):
        if fc.data_path == path:
            frames |= {int(kp.co[0]) for kp in fc.keyframe_points}
    return frames


def ha_fcurve(arm_obj, bone_name, data_path):
    ad = arm_obj.animation_data
    if ad is None or ad.action is None:
        return False
    path = 'pose.bones["%s"].%s' % (bone_name, data_path)
    return any(fc.data_path == path for fc in _iter_fcurves(ad.action))


print("===== TEST MODULO BAKE (constraint generati -> keyframe) =====", flush=True)

# ---------------------------------------------------------------------------
print("\n[0] Funzione pura: conversione visuale->basis", flush=True)
try:
    addon.register()
    ident = Matrix.Identity(4)
    base = addon._bake_basis_matrix(ident, None, None, ident)
    check("basis identita' (osso radice)",
          all(abs(base[i][j] - ident[i][j]) < 1e-9 for i in range(4) for j in range(4)))
    # Padre ruotato e traslato: la basis ricostruita deve dare l'identita'
    # quando eval == rest e parent_eval == parent_rest (posa di rest).
    import math
    bone_rest = Matrix.Translation((0.0, 0.0, 1.0))
    parent_rest = Matrix.Translation((0.0, 0.0, 0.0)) @ (
        Matrix.Rotation(math.radians(30.0), 4, 'Z')
    )
    parent_eval = parent_rest.copy()
    eval_mat = bone_rest.copy()
    basis = addon._bake_basis_matrix(bone_rest, parent_rest, parent_eval, eval_mat)
    check("basis identita' (osso figlio in posa di rest)",
          all(abs(basis[i][j] - ident[i][j]) < 1e-9 for i in range(4) for j in range(4)),
          basis)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[0] eccezione")

# ---------------------------------------------------------------------------
print("\n[1] Bake MUTE (default): keyframe basis + constraint mutati", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    res_apply = apply()
    check("apply FINISHED", res_apply == {'FINISHED'}, res_apply)
    ref = reference(dst, ["MCH-arm.L"], [1, 3, 5, 8, 10])
    s = settings()
    s.bake_after = 'MUTE'
    res = bpy.ops.actd.bake_generated()
    check("bake MUTE FINISHED", res == {'FINISHED'}, res)
    check("fcurve location su MCH-arm.L",
          ha_fcurve(dst, "MCH-arm.L", "location"))
    check("fcurve rotation su MCH-arm.L",
          ha_fcurve(dst, "MCH-arm.L", "rotation_quaternion"))
    check("fcurve scale su MCH-arm.L",
          ha_fcurve(dst, "MCH-arm.L", "scale"))
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    check("constraint mutato dopo bake MUTE", bool(con.mute))
    max_delta = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
                    for f in (1, 3, 5, 8, 10))
    check("posa visuale invariata dopo bake+mute (delta<1e-4)",
          max_delta < 1e-4, max_delta)
    reg = addon._read_registry(dst)
    check("registro intatto dopo bake MUTE",
          "MCH-arm.L" in reg and len(reg["MCH-arm.L"]) == 1, reg)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[1] eccezione")

# ---------------------------------------------------------------------------
print("\n[2] Bake REMOVE: constraint rimossi con backup JSON", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    ref = reference(dst, ["MCH-arm.L"], [1, 5, 10])
    pattern = os.path.join(bpy.app.tempdir, "actd_replace_backup_Dst_*.json")
    prima = set(glob.glob(pattern))
    s = settings()
    s.bake_after = 'REMOVE'
    res = bpy.ops.actd.bake_generated()
    check("bake REMOVE FINISHED", res == {'FINISHED'}, res)
    check("constraint rimosso",
          len(dst.pose.bones["MCH-arm.L"].constraints) == 0)
    reg = addon._read_registry(dst)
    check("registro svuotato dopo REMOVE", not reg, reg)
    max_delta = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
                    for f in (1, 5, 10))
    check("posa visuale invariata dopo bake+remove (delta<1e-4)",
          max_delta < 1e-4, max_delta)
    nuovi = set(glob.glob(pattern)) - prima
    backup_ok = False
    schema_ok = False
    if nuovi:
        with open(sorted(nuovi)[-1], "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        backup_ok = isinstance(payload.get("righe"), list) and len(payload["righe"]) == 1
        riga = payload["righe"][0] if backup_ok else {}
        schema_ok = (
            riga.get("osso") == "MCH-arm.L"
            and riga.get("tipo") == "COPY_TRANSFORMS"
            and riga.get("generato") is True
        )
        for p in nuovi:
            try:
                os.remove(p)
            except OSError:
                pass
    check("backup JSON creato con una riga", backup_ok, sorted(nuovi))
    check("schema backup: osso/tipo/generato", schema_ok)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[2] eccezione")

# ---------------------------------------------------------------------------
print("\n[3] Bake KEEP: constraint lasciati attivi", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    s = settings()
    s.bake_after = 'KEEP'
    res = bpy.ops.actd.bake_generated()
    check("bake KEEP FINISHED", res == {'FINISHED'}, res)
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    check("constraint attivo dopo bake KEEP", not con.mute)
    check("keyframe presenti dopo bake KEEP",
          ha_fcurve(dst, "MCH-arm.L", "rotation_quaternion"))
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[3] eccezione")

# ---------------------------------------------------------------------------
print("\n[4] Solo ossa selezionate", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None), ("DEF-leg.L", (0,0,0), (0,1,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None), ("MCH-leg.L", (0,0,0), (0,1,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    anima_sorgente(src, "DEF-leg.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    check("due constraint generati",
          sum(len(pb.constraints) for pb in dst.pose.bones) == 2)
    # Seleziona solo MCH-arm.L in Pose Mode (confronto per nome: i proxy
    # PoseBone non sono confrontabili con 'is').
    pb_leg = dst.pose.bones["MCH-leg.L"]
    for pb in dst.pose.bones:
        pb.select = (pb.name == "MCH-arm.L")
    s = settings()
    s.bake_only_selected = True
    res = bpy.ops.actd.bake_generated()
    check("bake solo selezionate FINISHED", res == {'FINISHED'}, res)
    check("ossa selezionata baked",
          ha_fcurve(dst, "MCH-arm.L", "rotation_quaternion"))
    check("ossa NON selezionata senza keyframe",
          not ha_fcurve(dst, "MCH-leg.L", "rotation_quaternion"))
    check("constraint non selezionato non mutato", not pb_leg.constraints[0].mute)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[4] eccezione")

# ---------------------------------------------------------------------------
print("\n[5] Range frame personalizzato", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 4, 7, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    s = settings()
    s.bake_use_custom_range = True
    s.bake_frame_start = 3
    s.bake_frame_end = 5
    res = bpy.ops.actd.bake_generated()
    check("bake range custom FINISHED", res == {'FINISHED'}, res)
    frames = fcurve_frames(dst, "MCH-arm.L", "rotation_quaternion")
    check("keyframe solo nei frame 3-5", frames == {3, 4, 5}, frames)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[5] eccezione")

# ---------------------------------------------------------------------------
print("\n[6] Registro vuoto: nessun bake, CANCELLED", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    base_settings(None)
    activate(dst, pose=True)
    res = bpy.ops.actd.bake_generated()
    check("bake su registro vuoto CANCELLED", res == {'CANCELLED'}, res)
    check("nessuna azione creata su registro vuoto",
          dst.animation_data is None or dst.animation_data.action is None)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[6] eccezione")

# ---------------------------------------------------------------------------
print("\n[7] Catena padre-figlio: conversione basis del figlio", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-spine", (0, 0, 0), (0, 0, 1), None), ("DEF-arm.L", (0, 0, 1), (1, 0, 1), "DEF-spine")])
    dst = make_armature("Dst", [("MCH-spine", (0, 0, 0), (0, 0, 1), None), ("MCH-arm.L", (0, 0, 1), (1, 0, 1), "MCH-spine")])
    anima_sorgente(src, "DEF-spine", [1, 5, 10])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    check("due constraint generati (catena)",
          sum(len(pb.constraints) for pb in dst.pose.bones) == 2)
    ref = reference(dst, ["MCH-spine", "MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    check("bake catena FINISHED", res == {'FINISHED'}, res)
    max_spine = max(delta_mat(matrice_eval(dst, "MCH-spine", f), ref[("MCH-spine", f)])
                    for f in (1, 5, 10))
    max_arm = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
                  for f in (1, 5, 10))
    check("posa visuale radice invariata (delta<1e-4)", max_spine < 1e-4, max_spine)
    check("posa visuale figlio invariata (delta<1e-4)", max_arm < 1e-4, max_arm)
    check("entrambi i constraint mutati",
          all(pb.constraints[0].mute for pb in dst.pose.bones))
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[7] eccezione")

# ---------------------------------------------------------------------------
print("\n[8] Bake ripetuto: secondo giro senza errori", flush=True)
try:
    s = settings()
    s.bake_use_custom_range = False
    res = bpy.ops.actd.bake_generated()
    check("secondo bake FINISHED", res == {'FINISHED'}, res)
    check("keyframe ancora presenti dopo secondo bake",
          ha_fcurve(dst, "MCH-spine", "rotation_quaternion"))
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[8] eccezione")

# ---------------------------------------------------------------------------
print("\n[9] Regression H3: rotation mode AXIS_ANGLE sulla destinazione", flush=True)
# Quirk Blender 5.2: rotation_axis_angle = (ANGOLO, x, y, z) - l'angolo e' il
# PRIMO elemento (roundtrip Blender: Rz(90) => (1.5708, 0, 0, 1)). Scrivendolo
# come (x, y, z, angolo) la posa dopo bake+mute diverge (~0.7, caccia H3).
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    dst.pose.bones["MCH-arm.L"].rotation_mode = 'AXIS_ANGLE'
    ref = reference(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("bake con dst AXIS_ANGLE FINISHED", res == {'FINISHED'}, res)
    check("posa visuale invariata con AXIS_ANGLE (delta<1e-4)",
          dmax < 1e-4, dmax)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[9] eccezione")

# ---------------------------------------------------------------------------
print("\n[10] Export prep: bake+mute su TUTTE le armature con registro", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None), ("DEF-leg.L", (0,0,0), (0,1,0), None)])
    dst1 = make_armature("Dst1", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    dst2 = make_armature("Dst2", [("MCH-leg.L", (0,0,0), (0,1,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    anima_sorgente(src, "DEF-leg.L", [1, 5, 10])
    base_settings(src)
    activate(dst1, pose=True)
    apply()
    activate(dst2, pose=True)
    apply()
    # riferimento visuale pre-prep
    ref1 = reference(dst1, ["MCH-arm.L"], [1, 5, 10])
    ref2 = reference(dst2, ["MCH-leg.L"], [1, 5, 10])
    activate(dst1, pose=True)
    res = bpy.ops.actd.export_prep()
    check("export_prep FINISHED", res == {'FINISHED'}, res)
    check("export_prep: dst1 baked",
          ha_fcurve(dst1, "MCH-arm.L", "rotation_quaternion"))
    check("export_prep: dst2 baked (anche se non attiva)",
          ha_fcurve(dst2, "MCH-leg.L", "rotation_quaternion"))
    check("export_prep: entrambi i generati mutati",
          dst1.pose.bones["MCH-arm.L"].constraints[0].mute
          and dst2.pose.bones["MCH-leg.L"].constraints[0].mute)
    d1 = max(delta_mat(matrice_eval(dst1, "MCH-arm.L", f), ref1[("MCH-arm.L", f)])
             for f in (1, 5, 10))
    d2 = max(delta_mat(matrice_eval(dst2, "MCH-leg.L", f), ref2[("MCH-leg.L", f)])
             for f in (1, 5, 10))
    check("export_prep: pose visuali invariate (delta<1e-4)",
          d1 < 1e-4 and d2 < 1e-4, (d1, d2))
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("export_prep: report con conteggio armature",
          "2 armature" in rep, rep)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[10] eccezione")

# ---------------------------------------------------------------------------
print("\n[11] Export prep: avvisa dei constraint di copia manuali attivi", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0,0,0), (1,0,0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    # constraint di copia MANUALE (non entra nel registro)
    con_m = dst.pose.bones["MCH-arm.L"].constraints.new('COPY_LOCATION')
    con_m.name = "MANUALE_LOC"
    con_m.target = src
    con_m.subtarget = "DEF-arm.L"
    res = bpy.ops.actd.export_prep()
    check("export_prep con manuale FINISHED", res == {'FINISHED'}, res)
    check("manuale non mutato", not con_m.mute)
    check("manuale NON baked nel registro ma'avviso nel report'",
          "manuali" in bpy.context.scene.actd_settings.maintenance_report
          or "manuali attivi" in bpy.context.scene.actd_settings.maintenance_report,
          bpy.context.scene.actd_settings.maintenance_report)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[11] eccezione")

# ---------------------------------------------------------------------------
print("\n[12] Export prep su scena senza registro: CANCELLED", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", [("MCH-arm.L", (0,0,0), (1,0,0), None)])
    base_settings(None)
    activate(dst, pose=True)
    res = bpy.ops.actd.export_prep()
    check("export_prep senza registro CANCELLED", res == {'CANCELLED'}, res)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[12] eccezione")

# ---------------------------------------------------------------------------
print("\n[13] Rilevatore shear: unit test deterministico (D4)", flush=True)
try:
    from mathutils import Matrix
    normale = Matrix.LocRotScale(
        (0.3, 0.1, 0.0), Matrix.Rotation(0.7, 4, 'Z').to_quaternion(),
        (2.0, 1.0, 1.0),
    )
    loc, quat, sc = normale.decompose()
    check("13 matrice T/R/S senza shear: nessun avviso",
          addon._bake_ha_shear(normale, loc, quat, sc) is False)
    # shear sintetico: colonna 1 inclinata -> non rappresentabile come R*S
    shear = Matrix.LocRotScale(
        (0.0, 0.0, 0.0), Matrix.Rotation(0.7, 4, 'Z').to_quaternion(),
        (1.0, 1.0, 1.0),
    )
    shear[0][1] = 0.4
    loc2, quat2, sc2 = shear.decompose()
    check("13 matrice con shear: avviso rilevato",
          addon._bake_ha_shear(shear, loc2, quat2, sc2) is True)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[13] eccezione")

# ---------------------------------------------------------------------------
print("\n[14] Voce orfana nel registro: nessun keyframe inutile (D9)", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None), ("DEF-leg.L", (0, 0, 0), (0, 1, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None), ("MCH-leg.L", (0, 0, 0), (0, 1, 0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    anima_sorgente(src, "DEF-leg.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    # cancella a mano uno dei due constraint: la voce resta nel registro
    pb_leg = dst.pose.bones["MCH-leg.L"]
    pb_leg.constraints.remove(pb_leg.constraints[0])
    check("14 setup: voce orfana nel registro", "MCH-leg.L" in addon._read_registry(dst))
    res = bpy.ops.actd.bake_generated()
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("14 bake FINISHED con orfano", res == {'FINISHED'}, res)
    check("14 osso orfano senza keyframe",
          not ha_fcurve(dst, "MCH-leg.L", "rotation_quaternion"))
    check("14 report conta una sola osso", "1 ossa" in rep, rep)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[14] eccezione")

# ---------------------------------------------------------------------------
print("\n[15] Solo selezionate senza selezione: messaggio corretto (D10)", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    s = base_settings(src)
    activate(dst, pose=True)
    apply()
    for pb in dst.pose.bones:
        pb.select = False
    s.bake_only_selected = True
    res = bpy.ops.actd.bake_generated()
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("15 nessuna selezione: CANCELLED", res == {'CANCELLED'}, res)
    check("15 messaggio parla di selezione, non di registro vuoto",
          "Nessun osso selezionato" in rep, rep)
    s.bake_only_selected = False
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[15] eccezione")

# ---------------------------------------------------------------------------
print("\n[16] export_prep ignora armature in collection esclusa (D3)", flush=True)
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None), ("DEF-leg.L", (0, 0, 0), (0, 1, 0), None)])
    dst1 = make_armature("Dst1", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst2 = make_armature("Dst2", [("MCH-leg.L", (0, 0, 0), (0, 1, 0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    anima_sorgente(src, "DEF-leg.L", [1, 5, 10])
    base_settings(src)
    activate(dst1, pose=True)
    apply()
    activate(dst2, pose=True)
    apply()
    # Dst2 in una collection esclusa dal view layer
    coll = bpy.data.collections.new("ACTD_TEST_EXCLUSA")
    bpy.context.scene.collection.children.link(coll)
    for c in list(dst2.users_collection):
        c.objects.unlink(dst2)
    coll.objects.link(dst2)
    coll.hide_viewport = True
    bpy.context.view_layer.layer_collection.children["ACTD_TEST_EXCLUSA"].exclude = True
    bpy.context.view_layer.update()
    activate(dst1, pose=True)
    res = bpy.ops.actd.export_prep()
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("16 export_prep FINISHED", res == {'FINISHED'}, res)
    check("16 report conta 1 armatura", "1 armature" in rep, rep)
    check("16 armatura esclusa senza keyframe",
          dst2.animation_data is None or dst2.animation_data.action is None,
          dst2.animation_data)
    check("16 constraint armatura esclusa NON mutato",
          not dst2.pose.bones["MCH-leg.L"].constraints[0].mute)
    # pulizia collection
    bpy.context.view_layer.layer_collection.children["ACTD_TEST_EXCLUSA"].exclude = False
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[16] eccezione")

# ---------------------------------------------------------------------------
print("\n[17] export_prep propaga l'avviso di shear (R1)", flush=True)
# Il core ritorna la lista shear: il test inietta un esito con shear per
# verificare che export_prep lo riporti (la geometria che genera shear reale
# non si riproduce in modo affidabile in headless).
try:
    reset_scene()
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima_sorgente(src, "DEF-arm.L", [1, 5, 10])
    base_settings(src)
    activate(dst, pose=True)
    apply()
    # Il nome _bake_esegui si risolve nel namespace del MODULO actd_bake:
    # patchare il pacchetto non basta (i moduli hanno dict separati).
    import importlib
    modulo = importlib.import_module("auto_copy_transforms_def.actd_bake")
    esegui_orig = modulo._bake_esegui

    def esegui_finto(context, arm_obj, pose_bones, fs, fe, dopo):
        return {
            "ossa": len(pose_bones), "keyframe": 3, "mutati": 0,
            "rimossi": 0, "backup": None, "errore": None,
            "shear": [pose_bones[0].name],
        }

    modulo._bake_esegui = esegui_finto
    try:
        res = bpy.ops.actd.export_prep()
    finally:
        modulo._bake_esegui = esegui_orig
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("17 export_prep FINISHED con esito iniettato", res == {'FINISHED'}, res)
    check("17 avviso shear riportato anche da export_prep",
          "shear" in rep, rep)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("[17] eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST MODULO BAKE =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
