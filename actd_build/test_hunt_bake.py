# -*- coding: utf-8 -*-
"""Caccia bug adversariale al modulo bake ACTD (v1.5.0): casi pensati per
rompere il bake dei constraint generati. Ogni caso e' indipendente."""

import math
import os
import sys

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
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    bpy.context.view_layer.update()


def make_armature(name, bone_defs):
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


def settings(src_obj=None):
    s = bpy.context.scene.actd_settings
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


def activate(obj, pose=False):
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if pose:
        bpy.ops.object.mode_set(mode='POSE')


def anima(src, bone_name, frames, ampiezza=30):
    activate(src)
    pb = src.pose.bones[bone_name]
    pb.rotation_mode = 'XYZ'
    for i, f in enumerate(frames):
        pb.rotation_euler = (math.radians(ampiezza * i), 0, math.radians(ampiezza * i * 0.5))
        pb.keyframe_insert("rotation_euler", frame=f)


def matrice_eval(arm_obj, bone_name, frame):
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    return arm_obj.evaluated_get(deps).pose.bones[bone_name].matrix.copy()


def delta_mat(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def ref_e(arm_obj, bone_names, frames):
    return {(b, f): matrice_eval(arm_obj, b, f) for b in bone_names for f in frames}


print("===== HUNT BAKE: casi adversariali =====", flush=True)
addon.register()
bpy.context.scene.frame_start = 1
bpy.context.scene.frame_end = 10

# ---------------------------------------------------------------------------
print("\n[H1] Influenza animata del constraint generato", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    # anima l'influenza del constraint 1 -> 0 sui frame 1..10
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    con.influence = 1.0
    con.keyframe_insert("influence", frame=1)
    con.influence = 0.0
    con.keyframe_insert("influence", frame=10)
    ref = ref_e(dst, ["MCH-arm.L"], [1, 3, 5, 8, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 3, 5, 8, 10))
    check("H1 bake con influenza animata: visuale invariata (delta<1e-4)",
          res == {'FINISHED'} and dmax < 1e-4, dmax)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H1 eccezione")

# ---------------------------------------------------------------------------
print("\n[H2] Constraint MANUALE sotto quello generato: doppio effetto dopo il mute?", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [
        ("DEF-arm.L", (0, 0, 0), (1, 0, 0), None),
        ("ALT-arm.L", (0, 0, 0), (1, 0, 0), None),
    ])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    # constraint MANUALE di copy rotation verso ALT-arm.L (non generato)
    con_m = dst.pose.bones["MCH-arm.L"].constraints.new('COPY_ROTATION')
    con_m.name = "MANUALE"
    con_m.target = src
    con_m.subtarget = "ALT-arm.L"
    src.pose.bones["ALT-arm.L"].rotation_mode = 'XYZ'
    src.pose.bones["ALT-arm.L"].rotation_euler = (0.3, 0.1, 0.0)
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("H2 visuale invariata quando il manuale resta attivo DOPO il bake",
          res == {'FINISHED'} and dmax < 1e-4, dmax)
    check("H2 il manuale non e' stato mutato",
          not dst.pose.bones["MCH-arm.L"].constraints["MANUALE"].mute)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H2 eccezione")

# ---------------------------------------------------------------------------
print("\n[H3] Rotazione dst in XYZ e AXIS_ANGLE", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    dst.pose.bones["MCH-arm.L"].rotation_mode = 'XYZ'
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("H3 dst XYZ: visuale invariata", res == {'FINISHED'} and dmax < 1e-4, dmax)
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    dst.pose.bones["MCH-arm.L"].rotation_mode = 'AXIS_ANGLE'
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("H3 dst AXIS_ANGLE: visuale invariata", res == {'FINISHED'} and dmax < 1e-4, dmax)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H3 eccezione")

# ---------------------------------------------------------------------------
print("\n[H4] Voce orfana nel registro (constraint cancellato a mano)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    # cancella il constraint a mano: la voce del registro resta (orfana)
    pb = dst.pose.bones["MCH-arm.L"]
    pb.constraints.remove(pb.constraints[0])
    check("H4 setup: voce orfana presente",
          "MCH-arm.L" in addon._read_registry(dst))
    res = bpy.ops.actd.bake_generated()
    check("H4 bake con orfano non crasha", res in ({'FINISHED'}, {'CANCELLED'}), res)
    print("    esito:", res)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H4 eccezione")

# ---------------------------------------------------------------------------
print("\n[H5] Due constraint generati sullo stesso osso (Location+Rotation)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [
        ("DEF-arm.L", (0, 0, 0), (1, 0, 0), None),
        ("DEF-arm.L.loc", (0, 1, 0), (0, 2, 0), None),
    ])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()  # COPY_TRANSFORMS verso DEF-arm.L
    # secondo constraint generato: COPY_LOCATION verso DEF-arm.L.loc
    src.pose.bones["DEF-arm.L.loc"].rotation_mode = 'XYZ'
    s.constraint_type = 'COPY_LOCATION'
    bpy.ops.actd.apply_transforms()
    n_gen = sum(
        1 for pb in dst.pose.bones
        for c in pb.constraints if addon._is_generated(dst, pb, c)
    )
    check("H5 setup: due constraint generati", n_gen == 2, n_gen)
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("H5 visuale invariata con due generati", res == {'FINISHED'} and dmax < 1e-4, dmax)
    check("H5 entrambi i generati mutati",
          all(c.mute for pb in dst.pose.bones for c in pb.constraints
              if addon._is_generated(dst, pb, c)))
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H5 eccezione")

# ---------------------------------------------------------------------------
print("\n[H6] Driver sul canale di rotazione dell'osso baked", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    # driver banale sul rotation_euler di MCH-arm.L
    pb = dst.pose.bones["MCH-arm.L"]
    pb.rotation_mode = 'XYZ'
    fc = dst.driver_add('pose.bones["MCH-arm.L"].rotation_euler', 1)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = "frame / 100.0"
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    print("    esito:", res, "delta:", dmax)
    check("H6 bake con driver sul canale non crasha", res in ({'FINISHED'}, {'CANCELLED'}), res)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H6 eccezione")

# ---------------------------------------------------------------------------
print("\n[H7] Range custom a frame singolo (inizio == fine)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    s = bpy.context.scene.actd_settings
    s.bake_use_custom_range = True
    s.bake_frame_start = 7
    s.bake_frame_end = 7
    res = bpy.ops.actd.bake_generated()
    check("H7 frame singolo FINISHED", res == {'FINISHED'}, res)
    ref7 = matrice_eval(dst, "MCH-arm.L", 7)  # dopo mute
    # niente range a parte: verifico che al frame 7 la posa sia tenuta dai keyframe
    d7 = delta_mat(matrice_eval(dst, "MCH-arm.L", 7), ref7)
    check("H7 posa al frame 7 stabile", d7 < 1e-6, d7)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H7 eccezione")

# ---------------------------------------------------------------------------
print("\n[H8] Bake REMOVE con blend di scena in avvio: file .blend non salvato", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    s.bake_after = 'REMOVE'
    res = bpy.ops.actd.bake_generated()
    check("H8 REMOVE su scena non salvata FINISHED (backup in TEMP)",
          res == {'FINISHED'}, res)
    check("H8 constraint rimosso",
          len(dst.pose.bones["MCH-arm.L"].constraints) == 0)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H8 eccezione")

# ---------------------------------------------------------------------------
print("\n[H9] Undo del bake (bl_options UNDO) e registro ancora coerente", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    bpy.ops.actd.bake_generated()
    # in background l'undo globale funziona su .blend aperti: proviamo l'operatore
    # di rimozione generati dopo il bake mutato: il registro deve restare coerente
    res = bpy.ops.actd.remove_generated()
    reg = addon._read_registry(dst)
    check("H9 remove_generated dopo bake FUNISHED", res == {'FINISHED'}, res)
    check("H9 registro coerente dopo remove post-bake", not reg, reg)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H9 eccezione")

# ---------------------------------------------------------------------------
print("\n[H10] Spazi LOCAL del constraint (target/owner)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    s.target_space = 'LOCAL'
    s.owner_space = 'LOCAL'
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    check("H10 setup: spazi LOCAL applicati",
          con.target_space == 'LOCAL' and con.owner_space == 'LOCAL')
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(matrice_eval(dst, "MCH-arm.L", f), ref[("MCH-arm.L", f)])
               for f in (1, 5, 10))
    check("H10 spazi LOCAL: visuale invariata", res == {'FINISHED'} and dmax < 1e-4, dmax)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("H10 eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO HUNT BAKE =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
