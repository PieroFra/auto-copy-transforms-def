# -*- coding: utf-8 -*-
"""Test headless standardizzazione ACTD: multi-armature, rinomina osso,
cancellazione osso, backup/restore con registry JSON corrotto."""

import json
import os
import sys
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
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()


def make_armature(name, bone_names):
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for bn in bone_names:
        eb = arm.edit_bones.new(bn)
        eb.head = (0.0, 0.0, 0.0)
        eb.tail = (1.0, 0.0, 0.0)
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


def base_settings(src_token="DEF-", dst_token="MCH-"):
    s = settings()
    s.source_token = src_token
    s.dest_token = dst_token
    s.source_object = None
    s.existing_mode = 'KEEP'
    s.update_mode = 'MISSING_ONLY'
    s.avoid_duplicates = True
    return s


def apply():
    return bpy.ops.actd.apply_transforms()


print("===== TEST MODULO STD (multi-armature, rename, delete, registry corrotto) =====", flush=True)

# ---------------------------------------------------------------------------
print("\n[1] Multi-armature: apply su due destinazioni separate", flush=True)
try:
    addon.register()
    reset_scene()
    src = make_armature("Src_Multi", ["DEF-arm.L", "DEF-leg.L"])
    dst_a = make_armature("Dst_A", ["MCH-arm.L"])
    dst_b = make_armature("Dst_B", ["MCH-leg.L"])
    s = base_settings()
    s.source_object = src
    activate(dst_a, pose=True)
    res_a = apply()
    check("apply su Dst_A FINISHED", res_a == {'FINISHED'}, res_a)
    check("Dst_A ha 1 constraint", len(dst_a.pose.bones["MCH-arm.L"].constraints) == 1,
          [(pb.name, len(pb.constraints)) for pb in dst_a.pose.bones])
    activate(dst_b, pose=True)
    res_b = apply()
    check("apply su Dst_B FINISHED", res_b == {'FINISHED'}, res_b)
    check("Dst_B ha 1 constraint", len(dst_b.pose.bones["MCH-leg.L"].constraints) == 1,
          [(pb.name, len(pb.constraints)) for pb in dst_b.pose.bones])
    check("registro Dst_A non contamina Dst_B",
          "MCH-arm.L" not in addon._read_registry(dst_b), addon._read_registry(dst_b))
    check("registro Dst_B non contamina Dst_A",
          "MCH-leg.L" not in addon._read_registry(dst_a), addon._read_registry(dst_a))
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[2] Rinomina constraint generato: is_generated con fallback", flush=True)
try:
    reset_scene()
    src2 = make_armature("Src_Rename", ["DEF-hand.L"])
    dst2 = make_armature("Dst_Rename", ["MCH-hand.L"])
    s2 = base_settings()
    s2.source_object = src2
    activate(dst2, pose=True)
    res2 = apply()
    check("apply FINISHED", res2 == {'FINISHED'}, res2)
    reg_before = addon._read_registry(dst2)
    check("registro contiene MCH-hand.L", "MCH-hand.L" in reg_before, reg_before)
    # Rinomina manuale del constraint generato: il registro deve riconoscerlo
    # via fallback (nome vecchio non piu' presente, target/subtarget uguali)
    con2 = dst2.pose.bones["MCH-hand.L"].constraints[0]
    con2.name = "MY MANUAL NAME"
    check("rinomina applicata", con2.name == "MY MANUAL NAME", con2.name)
    check("is_generated con fallback dopo rinomina",
          addon._is_generated(dst2, dst2.pose.bones["MCH-hand.L"], con2), reg_before)
    check("registry_constraint_names senza eccezioni dopo rinomina",
          isinstance(addon._registry_constraint_names(dst2, dst2.pose.bones["MCH-hand.L"]), frozenset))
    # Prune rimuove la voce dal registro (per nome) ma il constraint resta
    # riconosciuto via fallback finche' target/subtarget coincidono
    removed = addon._prune_registry(dst2)
    check("prune rimuove voce rinominata dal registro", removed >= 1, removed)
    reg_after = addon._read_registry(dst2)
    check("voce MCH-hand.L rimossa dopo prune", "MCH-hand.L" not in reg_after, reg_after)
    # Il constraint rinominato senza voce in registro non e' piu' generato
    check("is_generated dopo prune senza voce e' False",
          addon._is_generated(dst2, dst2.pose.bones["MCH-hand.L"], con2) is False)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[3] Cancellazione osso destinazione: prune pulisce il registro", flush=True)
try:
    reset_scene()
    src3 = make_armature("Src_Delete", ["DEF-foot.L"])
    dst3 = make_armature("Dst_Delete", ["MCH-foot.L"])
    s3 = base_settings()
    s3.source_object = src3
    activate(dst3, pose=True)
    res3 = apply()
    check("apply FINISHED", res3 == {'FINISHED'}, res3)
    check("registro contiene MCH-foot.L", "MCH-foot.L" in addon._read_registry(dst3),
          addon._read_registry(dst3))
    # Cancella l'osso di destinazione in Edit Mode (seleziona e cancella)
    activate(dst3)
    bpy.ops.object.mode_set(mode='EDIT')
    for eb in dst3.data.edit_bones:
        eb.select = (eb.name == "MCH-foot.L")
        eb.select_head = eb.select
        eb.select_tail = eb.select
    bpy.ops.armature.delete()
    bpy.ops.object.mode_set(mode='OBJECT')
    removed3 = addon._prune_registry(dst3)
    check("prune rimuove voce del bone cancellato", removed3 >= 1, removed3)
    reg3_after = addon._read_registry(dst3)
    check("registro senza MCH-foot.L dopo prune", "MCH-foot.L" not in reg3_after, reg3_after)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[4] Registry JSON corrotto: lettura degrada a {} senza eccezioni", flush=True)
try:
    reset_scene()
    dst4 = make_armature("Dst_Corrupt", ["MCH-x"])
    activate(dst4)
    dst4['actd_generated'] = "{ non e' json valido !!!"
    reg4 = addon._read_registry(dst4)
    check("registry corrotto degrada a {}", reg4 == {}, reg4)
    check("registry corrotto: is_generated senza eccezioni",
          addon._registry_constraint_names(dst4, dst4.pose.bones["MCH-x"]) == frozenset())
    # Backup/restore: riscrive un JSON valido e lo rilegge identico
    backup = {"MCH-x": {"C1": {"obj": "Src", "bone": "DEF-x", "type": "COPY_TRANSFORMS"}}}
    addon._write_registry(dst4, backup)
    reg4b = addon._read_registry(dst4)
    check("backup/restore round-trip identico", reg4b == backup, reg4b)
    # Parzialmente obsoleto: voce con tipo diverso e bone assente viene prunata
    src4 = make_armature("Src_Corrupt", ["DEF-x"])
    activate(dst4, pose=True)
    con = dst4.pose.bones["MCH-x"].constraints.new('COPY_TRANSFORMS')
    con.name = "C1"
    con.target = src4
    con.subtarget = "DEF-x"
    addon._write_registry(dst4, {"MCH-x": {"C1": {"obj": "Src_Corrupt", "bone": "DEF-x", "type": "COPY_ROTATION"}}})
    removed4 = addon._prune_registry(dst4)
    check("prune rimuove voce con tipo incoerente", removed4 >= 1, removed4)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST MODULO STD =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
for f in FAIL:
    print("  - " + f, flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
