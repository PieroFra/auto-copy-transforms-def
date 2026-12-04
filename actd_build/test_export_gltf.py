# -*- coding: utf-8 -*-
"""Test headless export reale ACTD (M8): bake, glTF, rientro in Blender.

Copre: round-trip completo export_prep (bake MUTE) -> export .glb -> scena
vuota -> reimport -> confronto delle matrici mondiali valutate osso per osso
sui frame campionati contro il riferimento preso PRIMA del bake; stesso giro
con azione post-bake REMOVE (nessun constraint sul rig esportato e sulla posa
invariata). Se con --factory-startup l'operatore glTF non e' disponibile, il
modulo io_scene_gltf2 viene abilitato esplicitamente invece di saltare.

Nota su cio' che l'export glTF NON porta (documentato anche in README/SPEC):
shear non rappresentabile come T/R/S e ossa senza vertici pesati (glTF esporta
solo la gerarchia animata, non i constraint sorgente).
"""

import math
import os
import sys
import tempfile

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auto_copy_transforms_def as addon  # noqa: E402

OK = []
FAIL = []

# Frame campionati per il confronto (keyframe della sorgente su 1, 5, 10).
FRAMES = (1, 5, 10)
# Soglia del round-trip glTF: il file .glb memorizza le trasformazioni in
# float32 e l'interpolazione tra keyframe e' riscritta dall'exporter, quindi
# il rumore atteso e' quello della precisione float32 (~1e-6 su unita' e
# angoli moderati). Soglia 1e-4: dieci volte il rumore atteso, cento volte
# piu' stretta di qualunque divergenza semantica (asse, scala, frame shift).
SOGLIA_GLTF = 1e-4


def check(name, cond, extra=""):
    if cond:
        OK.append(name)
        print("  OK   " + name, flush=True)
    else:
        FAIL.append(name + ("  [" + str(extra) + "]" if extra else ""))
        print("  FAIL " + name + ("  [" + str(extra) + "]" if extra else ""), flush=True)


def reset_scene():
    """Scena vuota senza deregistrare l'addon (gli oggetti e le azioni via)."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)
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


def anima_sorgente(src, bone_name, frames):
    """Keyframe di rotazione e traslazione sull'osso sorgente ai frame dati."""
    activate(src)
    pb = src.pose.bones[bone_name]
    pb.rotation_mode = 'XYZ'
    for i, f in enumerate(frames):
        pb.rotation_euler = (math.radians(15 * i), math.radians(25 * i), math.radians(10 * i))
        pb.location = (0.02 * i, -0.03 * i, 0.05 * i)
        pb.keyframe_insert("rotation_euler", frame=f)
        pb.keyframe_insert("location", frame=f)


def oggetto_eval(arm_obj, frame):
    """Oggetto armatura valutato al frame dato (constraint atti o mutati)."""
    bpy.context.scene.frame_set(frame)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    return arm_obj.evaluated_get(deps)


def matrice_mondo_eval(arm_obj, bone_name, frame):
    """Matrice MONDIALE valutata dell'osso al frame (riferimento pre-bake)."""
    ev = oggetto_eval(arm_obj, frame)
    return (ev.matrix_world @ ev.pose.bones[bone_name].matrix).copy()


def riferimento(arm_obj, bone_names, frames):
    return {
        (b, f): matrice_mondo_eval(arm_obj, b, f)
        for b in bone_names for f in frames
    }


def delta_mat(a, b):
    return max(abs(a[i][j] - b[i][j]) for i in range(4) for j in range(4))


def abilita_gltf():
    """Abilita io_scene_gltf2 se l'operatore glTF non e' disponibile.

    Ritorna (disponibile, abilitato_ora): con --factory-startup il bundled
    addon e' di solito gia' attivo, ma il test non deve dipenderne.
    """
    if hasattr(bpy.ops.export_scene, 'gltf') and hasattr(bpy.ops.import_scene, 'gltf'):
        return True, False
    import addon_utils
    addon_utils.enable('io_scene_gltf2', default_set=False, persistent=False)
    disponibile = hasattr(bpy.ops.export_scene, 'gltf') and hasattr(bpy.ops.import_scene, 'gltf')
    return disponibile, True


def armature_in_scena():
    return [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']


def max_delta_roundtrip(arm_obj, ref):
    """Delta massimo del round-trip per tutte le osso e i frame campionati."""
    return max(
        delta_mat(matrice_mondo_eval(arm_obj, b, f), ref[(b, f)])
        for (b, f) in ref
    )


def setup_rig(src_bones, dst_bones):
    """Rig sorgente animato + rig destinazione con constraint generati."""
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature("Src", src_bones)
    dst = make_armature("Dst", dst_bones)
    for nome in src_bones_nomi(src_bones):
        anima_sorgente(src, nome, FRAMES)
    base_settings(src)
    activate(dst, pose=True)
    res = bpy.ops.actd.apply_transforms()
    return src, dst, res


def src_bones_nomi(defs):
    return [d[0] for d in defs]


BONE_DEFS_SRC = [
    ("DEF-root", (0, 0, 0), (0, 0, 1), None),
    ("DEF-spine", (0, 0, 1), (0, 0, 2), "DEF-root"),
    ("DEF-arm.L", (0, 0, 2), (0.5, 0, 2), "DEF-spine"),
]
BONE_DEFS_DST = [
    ("MCH-root", (0, 0, 0), (0, 0, 1), None),
    ("MCH-spine", (0, 0, 1), (0, 0, 2), "MCH-root"),
    ("MCH-arm.L", (0, 0, 2), (0.5, 0, 2), "MCH-spine"),
]
BONES_DST = src_bones_nomi(BONE_DEFS_DST)


print("===== TEST EXPORT GLTF (bake -> glb -> reimport) =====", flush=True)

with tempfile.TemporaryDirectory(prefix="actd_gltf_") as tmpdir:

    # -----------------------------------------------------------------------
    print("\n[0] Operatore glTF disponibile o abilitato esplicitamente", flush=True)
    try:
        addon.register()
        disponibile, abilitato = abilita_gltf()
        check("modulo io_scene_gltf2 disponibile (abilitato=%s)" % abilitato, disponibile)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[0] eccezione")

    # -----------------------------------------------------------------------
    print("\n[1] Test A: export_prep MUTE -> glTF -> reimport -> pose invariata", flush=True)
    try:
        reset_scene()
        src, dst, res_apply = setup_rig(BONE_DEFS_SRC, BONE_DEFS_DST)
        check("apply FINISHED", res_apply == {'FINISHED'}, res_apply)
        check("tre constraint generati sulla destinazione",
              sum(len(pb.constraints) for pb in dst.pose.bones) == 3)
        # Riferimento PRE-bake: constraint attivi, matrici mondiali valutate.
        ref = riferimento(dst, BONES_DST, FRAMES)
        res_prep = bpy.ops.actd.export_prep()
        check("export_prep FINISHED", res_prep == {'FINISHED'}, res_prep)
        check("constraint tutti mutati dopo export_prep",
              all(pb.constraints[0].mute for pb in dst.pose.bones))
        # Export: solo l'armatura destinazione, con animazioni.
        activate(dst)
        percorso = os.path.join(tmpdir, "test_mute.glb")
        res_exp = bpy.ops.export_scene.gltf(
            filepath=percorso,
            export_format='GLB',
            use_selection=True,
            export_animations=True,
        )
        check("export GLB FINISHED", res_exp == {'FINISHED'}, res_exp)
        check("file .glb scritto e non vuoto",
              os.path.isfile(percorso) and os.path.getsize(percorso) > 0, percorso)
        # Scena vuota e reimport.
        reset_scene()
        res_imp = bpy.ops.import_scene.gltf(filepath=percorso)
        check("reimport GLB FINISHED", res_imp == {'FINISHED'}, res_imp)
        armature = armature_in_scena()
        check("una sola armatura reimportata", len(armature) == 1,
              [o.name for o in armature])
        reimp = armature[0]
        check("ossa reimportate con gli stessi nomi",
              sorted(pb.name for pb in reimp.pose.bones) == sorted(BONES_DST),
              sorted(pb.name for pb in reimp.pose.bones))
        dmax = max_delta_roundtrip(reimp, ref)
        print("  INFO delta round-trip MUTE totale=%.3g" % dmax, flush=True)
        check("pose mondiale invariata su tutti i frame (delta<%g)" % SOGLIA_GLTF,
              dmax < SOGLIA_GLTF, dmax)
        per_bone = {b: max(delta_mat(matrice_mondo_eval(reimp, b, f), ref[(b, f)])
                           for f in FRAMES) for b in BONES_DST}
        print("  INFO delta round-trip MUTE per osso " +
              " ".join("%s=%.3g" % (b, d) for b, d in sorted(per_bone.items())), flush=True)
        check("delta per osso sotto soglia",
              all(d < SOGLIA_GLTF for d in per_bone.values()), per_bone)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[1] eccezione")

    # -----------------------------------------------------------------------
    print("\n[2] Test B: bake REMOVE -> glTF -> reimport -> nessun constraint, pose invariata", flush=True)
    try:
        reset_scene()
        src, dst, res_apply = setup_rig(BONE_DEFS_SRC, BONE_DEFS_DST)
        check("apply FINISHED", res_apply == {'FINISHED'}, res_apply)
        ref = riferimento(dst, BONES_DST, FRAMES)
        s = settings()
        s.bake_after = 'REMOVE'
        res_bake = bpy.ops.actd.bake_generated()
        check("bake REMOVE FINISHED", res_bake == {'FINISHED'}, res_bake)
        check("constraint rimossi dal rig sorgente destinazione",
              sum(len(pb.constraints) for pb in dst.pose.bones) == 0)
        check("registro svuotato dopo REMOVE", not addon._read_registry(dst),
              addon._read_registry(dst))
        activate(dst)
        percorso = os.path.join(tmpdir, "test_remove.glb")
        res_exp = bpy.ops.export_scene.gltf(
            filepath=percorso,
            export_format='GLB',
            use_selection=True,
            export_animations=True,
        )
        check("export GLB FINISHED", res_exp == {'FINISHED'}, res_exp)
        reset_scene()
        res_imp = bpy.ops.import_scene.gltf(filepath=percorso)
        check("reimport GLB FINISHED", res_imp == {'FINISHED'}, res_imp)
        armature = armature_in_scena()
        check("una sola armatura reimportata", len(armature) == 1,
              [o.name for o in armature])
        reimp = armature[0]
        check("nessun constraint sull'armatura reimportata",
              sum(len(pb.constraints) for pb in reimp.pose.bones) == 0)
        dmax = max_delta_roundtrip(reimp, ref)
        print("  INFO delta round-trip REMOVE totale=%.3g" % dmax, flush=True)
        check("pose mondiale invariata su tutti i frame (delta<%g)" % SOGLIA_GLTF,
              dmax < SOGLIA_GLTF, dmax)
        per_bone = {b: max(delta_mat(matrice_mondo_eval(reimp, b, f), ref[(b, f)])
                           for f in FRAMES) for b in BONES_DST}
        print("  INFO delta round-trip REMOVE per osso " +
              " ".join("%s=%.3g" % (b, d) for b, d in sorted(per_bone.items())), flush=True)
        check("delta per osso sotto soglia",
              all(d < SOGLIA_GLTF for d in per_bone.values()), per_bone)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[2] eccezione")

# -----------------------------------------------------------------------
print("\n[3] Pulizia file temporanei", flush=True)
check("directory temporanea rimossa dal context manager", not os.path.exists(tmpdir), tmpdir)

print("\n===== RIEPILOGO TEST EXPORT GLTF =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
