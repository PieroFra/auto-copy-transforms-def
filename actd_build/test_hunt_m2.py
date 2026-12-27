# -*- coding: utf-8 -*-
"""Caccia bug adversariale M2 (restore + export_prep) — casi pensati per
rompere i due operatori nuovi della 1.5.0."""

import glob
import json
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
        if o is not None:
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
        if o is not None:
            o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if pose:
        bpy.ops.object.mode_set(mode='POSE')


def anima(src, bone_name, frames):
    activate(src)
    pb = src.pose.bones[bone_name]
    pb.rotation_mode = 'XYZ'
    for i, f in enumerate(frames):
        pb.rotation_euler = (math.radians(25 * i), 0.05, 0.0)
        pb.keyframe_insert("rotation_euler", frame=f)


def ref_e(arm_obj, bone_names, frames):
    out = {}
    for b in bone_names:
        for f in frames:
            bpy.context.scene.frame_set(f)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            out[(b, f)] = arm_obj.evaluated_get(deps).pose.bones[b].matrix.copy()
    return out


def delta_mat(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def tmp_json(name, payload):
    path = os.path.join(bpy.app.tempdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    return path


def fcurves_azione(azione):
    """Fcurve di un'azione su qualsiasi versione di Blender.

    In 4.2 le fcurve sono direttamente su action.fcurves; da 4.4 in poi
    (azioni slotted) stanno nei channelbag dentro layers/strips e in 5.x
    action.fcurves non esiste piu'. Stesso fallback di _fcurves_armatura
    nell'addon (actd_operators.py).
    """
    fcurves = []
    try:
        for layer in azione.layers:
            for strip in layer.strips:
                bags = getattr(strip, "channelbags", None)
                if bags is None:
                    continue
                for bag in bags:
                    fcurves.extend(bag.fcurves)
    except AttributeError:
        fcurves = []
    if not fcurves:
        try:
            fcurves.extend(azione.fcurves)
        except AttributeError:
            pass
    return fcurves


print("===== HUNT M2: restore + export_prep =====", flush=True)
addon.register()
bpy.context.scene.frame_start = 1
bpy.context.scene.frame_end = 10

# ---------------------------------------------------------------------------
print("\n[M1] Backup come LISTA semplice (non dict) e influence/spazi spazzatura", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    activate(dst, pose=True)
    rows = [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "H_M1",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "spazzatura",
        "spazi": "WEIRD", "stato": "attivo",
    }]
    path = tmp_json("actd_h_m1.json", rows)  # lista, non {"righe": [...]}
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("M1 lista semplice accettata", res == {'FINISHED'}, res)
    check("M1 constraint creato con influence di default",
          len(cons) == 1 and abs(cons[0].influence - 1.0) < 1e-6,
          [(c.name, c.influence) for c in cons])
    check("M1 spazi spazzatura ignorati senza crash",
          len(cons) == 1 and cons[0].target_space in ('WORLD', 'POSE', 'LOCAL'),
          cons[0].target_space if cons else None)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M1 eccezione")

# ---------------------------------------------------------------------------
print("\n[M2] Target inesistente e righe duplicate nello stesso file", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    activate(dst, pose=True)
    row = {
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "H_M2",
        "tipo": "COPY_ROTATION", "sorgente": "defunto",
        "target_object": "OggettoFantasma", "influenza": "0.5",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }
    path = tmp_json("actd_h_m2.json", {"versione": "1.5.0", "righe": [row, row]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("M2 target inesistente non blocca", res == {'FINISHED'}, res)
    check("M2 riga duplicata non duplica il constraint", len(cons) == 1, len(cons))
    check("M2 target None accettato",
          len(cons) == 1 and cons[0].target is None, len(cons))
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M2 eccezione")

# ---------------------------------------------------------------------------
print("\n[M3] Tipo constraint non gestito (IK) e riga senza nome", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    activate(dst, pose=True)
    rows = [
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "ik",
         "tipo": "IK", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "",
         "tipo": "COPY_SCALE", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "", "stato": "attivo"},
    ]
    path = tmp_json("actd_h_m3.json", {"versione": "1.5.0", "righe": rows})
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("M3 IK saltato, COPY_SCALE creato",
          res == {'FINISHED'} and len(cons) == 1
          and cons[0].type == 'COPY_SCALE',
          [(c.name, c.type) for c in cons])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M3 eccezione")

# ---------------------------------------------------------------------------
print("\n[M4] Ciclo restore -> bake MUTE: la posa regge ancora", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    s.bake_after = 'REMOVE'
    bpy.ops.actd.bake_generated()
    backups = sorted(glob.glob(os.path.join(
        bpy.app.tempdir, "actd_replace_backup_Dst_*.json")))
    bpy.ops.actd.restore_backup(filepath=backups[-1])
    ref = ref_e(dst, ["MCH-arm.L"], [1, 5, 10])
    s.bake_after = 'MUTE'
    res = bpy.ops.actd.bake_generated()
    dmax = max(delta_mat(
        # lettura post-bake con constraint mutato
        (lambda: (bpy.context.scene.frame_set(f),
                  bpy.context.view_layer.update(),
                  dst.evaluated_get(bpy.context.evaluated_depsgraph_get())
                  .pose.bones["MCH-arm.L"].matrix.copy())[-1])(),
        ref[("MCH-arm.L", f)]) for f in (1, 5, 10))
    check("M4 restore poi bake MUTE FINISHED", res == {'FINISHED'}, res)
    check("M4 posa invariata dopo restore+bake", dmax < 1e-4, dmax)
    for p in backups:
        try:
            os.remove(p)
        except OSError:
            pass
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M4 eccezione")

# ---------------------------------------------------------------------------
print("\n[M5] export_prep su armatura in OBJECT mode (non attiva)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst1 = make_armature("Dst1", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst2 = make_armature("Dst2", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst1, pose=True)
    bpy.ops.actd.apply_transforms()
    activate(dst2, pose=True)
    bpy.ops.actd.apply_transforms()
    # Dst2 torna in OBJECT mode, Dst1 resta attiva in POSE
    activate(dst1, pose=True)
    res = bpy.ops.actd.export_prep()
    check("M5 export_prep FINISHED", res == {'FINISHED'}, res)
    check("M5 Dst2 (OBJECT mode) baked",
          dst2.animation_data is not None
          and dst2.animation_data.action is not None)
    check("M5 entrambi mutati",
          dst1.pose.bones["MCH-arm.L"].constraints[0].mute
          and dst2.pose.bones["MCH-arm.L"].constraints[0].mute)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M5 eccezione")

# ---------------------------------------------------------------------------
print("\n[M6] export_prep con range custom attivo: usa il range di SCENA", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    bpy.context.scene.frame_start = 2
    bpy.context.scene.frame_end = 6
    s = settings(src)
    s.bake_use_custom_range = True
    s.bake_frame_start = 8
    s.bake_frame_end = 9
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    res = bpy.ops.actd.export_prep()
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("M6 export_prep ignora il range custom", res == {'FINISHED'}, res)
    check("M6 report menziona frame 2-6", "frame 2-6" in rep, rep)
    # keyframe sui frame 2..6
    ad = dst.animation_data
    frames = set()
    if ad and ad.action:
        for fc in fcurves_azione(ad.action):
            if fc.data_path.endswith("rotation_quaternion"):
                frames |= {int(kp.co[0]) for kp in fc.keyframe_points}
    check("M6 keyframe solo 2..6", frames == {2, 3, 4, 5, 6}, frames)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M6 eccezione")

# ---------------------------------------------------------------------------
print("\n[M7] export_prep con voce orfana nel registro", flush=True)
try:
    reset_scene()
    src = make_armature("Src", [("DEF-arm.L", (0, 0, 0), (1, 0, 0), None)])
    dst = make_armature("Dst", [("MCH-arm.L", (0, 0, 0), (1, 0, 0), None)])
    anima(src, "DEF-arm.L", [1, 5, 10])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    pb = dst.pose.bones["MCH-arm.L"]
    pb.constraints.remove(pb.constraints[0])  # voce orfana
    res = bpy.ops.actd.export_prep()
    check("M7 export_prep con orfano non crasha",
          res in ({'FINISHED'}, {'CANCELLED'}), res)
    print("    esito:", res)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("M7 eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO HUNT M2 =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
