# -*- coding: utf-8 -*-
"""Test headless ripristino da backup JSON ACTD (v1.5.0 M2).

Copre: ciclo completo bake REMOVE -> restore (constraint ricreato identico e
rimesso nel registro), restore doppio (no duplicati), file non valido,
righe con armatura/osso/tipo non validi, stato muto ripristinato,
spazi/mix conservati, influence conservata.
"""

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


def make_armature(name, bone_names):
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        if o is not None:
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


def tmp_json(name, payload):
    """Scrive un file JSON temporaneo e ne ritorna il percorso."""
    path = os.path.join(bpy.app.tempdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    return path


def backup_pattern():
    return os.path.join(bpy.app.tempdir, "actd_replace_backup_Dst_*.json")


def cleanup_backups():
    for p in glob.glob(backup_pattern()):
        try:
            os.remove(p)
        except OSError:
            pass


print("===== TEST MODULO RESTORE (ripristino da backup JSON) =====", flush=True)
addon.register()
bpy.context.scene.frame_start = 1
bpy.context.scene.frame_end = 10

# ---------------------------------------------------------------------------
print("\n[R1] Ciclo completo: bake REMOVE -> restore ricrea il constraint", flush=True)
try:
    reset_scene()
    cleanup_backups()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    s.target_space = 'LOCAL'
    s.owner_space = 'WORLD'
    s.influence = 0.75
    activate(dst, pose=True)
    res = bpy.ops.actd.apply_transforms()
    check("R1 apply FINISHED", res == {'FINISHED'}, res)
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    nome_originale = con.name
    check("R1 spazi/influenza applicati",
          con.target_space == 'LOCAL' and con.owner_space == 'WORLD'
          and abs(con.influence - 0.75) < 1e-6)
    s.bake_after = 'REMOVE'
    res = bpy.ops.actd.bake_generated()
    check("R1 bake REMOVE FINISHED", res == {'FINISHED'}, res)
    check("R1 constraint rimosso",
          len(dst.pose.bones["MCH-arm.L"].constraints) == 0)
    backups = sorted(glob.glob(backup_pattern()))
    check("R1 backup JSON presente", len(backups) == 1, backups)
    res = bpy.ops.actd.restore_backup(filepath=backups[-1])
    check("R1 restore FINISHED", res == {'FINISHED'}, res)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R1 constraint ricreato", len(cons) == 1, len(cons))
    if len(cons) == 1:
        con2 = cons[0]
        check("R1 stesso nome", con2.name == nome_originale, con2.name)
        check("R1 stesso tipo", con2.type == 'COPY_TRANSFORMS', con2.type)
        check("R1 stesso target/subtarget",
              con2.target is src and con2.subtarget == "DEF-arm.L",
              (con2.target, con2.subtarget))
        check("R1 influence conservata",
              abs(con2.influence - 0.75) < 1e-6, con2.influence)
        check("R1 spazi conservati",
              con2.target_space == 'LOCAL' and con2.owner_space == 'WORLD',
              (con2.target_space, con2.owner_space))
        check("R1 di nuovo nel registro (generato)",
              addon._is_generated(dst, dst.pose.bones["MCH-arm.L"], con2))
    cleanup_backups()
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R1 eccezione")

# ---------------------------------------------------------------------------
print("\n[R2] Restore doppio: nessun duplicato", flush=True)
try:
    reset_scene()
    cleanup_backups()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    s.bake_after = 'REMOVE'
    bpy.ops.actd.bake_generated()
    backups = sorted(glob.glob(backup_pattern()))
    res1 = bpy.ops.actd.restore_backup(filepath=backups[-1])
    res2 = bpy.ops.actd.restore_backup(filepath=backups[-1])
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R2 due restore FINISHED", res1 == {'FINISHED'} and res2 == {'FINISHED'},
          (res1, res2))
    check("R2 un solo constraint dopo doppio restore", len(cons) == 1, len(cons))
    check("R2 report menziona gia' presenti",
          "gia' presenti" in bpy.context.scene.actd_settings.maintenance_report,
          bpy.context.scene.actd_settings.maintenance_report)
    cleanup_backups()
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R2 eccezione")

# ---------------------------------------------------------------------------
print("\n[R3] File non valido e filepath mancante", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    bad = os.path.join(bpy.app.tempdir, "actd_bad_backup.json")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("{non json valido")
    try:
        res = bpy.ops.actd.restore_backup(filepath=bad)
        check("R3 JSON invalido CANCELLED", res == {'CANCELLED'}, res)
    except RuntimeError as exc:
        check("R3 JSON invalido rifiutato con errore",
              "leggibile" in str(exc) or "readable" in str(exc), str(exc))
    os.remove(bad)
    res = bpy.ops.actd.restore_backup(filepath="")
    check("R3 filepath vuoto CANCELLED", res == {'CANCELLED'}, res)
    schema_bad = os.path.join(bpy.app.tempdir, "actd_schema_bad.json")
    with open(schema_bad, "w", encoding="utf-8") as fh:
        json.dump({"versione": "x"}, fh)
    try:
        res = bpy.ops.actd.restore_backup(filepath=schema_bad)
        check("R3 schema senza righe CANCELLED", res == {'CANCELLED'}, res)
    except RuntimeError as exc:
        check("R3 schema senza righe rifiutato con errore",
              "schema" in str(exc).lower(), str(exc))
    os.remove(schema_bad)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R3 eccezione")

# ---------------------------------------------------------------------------
print("\n[R4] Righe con armatura/osso/tipo non validi: saltate senza crash", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    path = os.path.join(bpy.app.tempdir, "actd_r4.json")
    rows = [
        {"armatura": "ArmaturaFantasma", "osso": "x", "constraint": "c",
         "tipo": "COPY_TRANSFORMS", "sorgente": "s", "target_object": "Src",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": "osso_inesistente", "constraint": "c2",
         "tipo": "COPY_TRANSFORMS", "sorgente": "s", "target_object": "",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "c3",
         "tipo": "TIPO_NON_VALIDO", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "", "stato": "attivo"},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "c4",
         "tipo": "COPY_ROTATION", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "", "stato": "attivo"},
        "riga non dict",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"versione": "1.5.0", "righe": rows}, fh, ensure_ascii=False)
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R4 restore FINISHED", res == {'FINISHED'}, res)
    check("R4 ricreato solo il tipo valido", len(cons) == 1
          and cons[0].type == 'COPY_ROTATION',
          [(c.name, c.type) for c in cons])
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("R4 report conta i saltati (4)", "4 saltati" in rep, rep)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R4 eccezione")

# ---------------------------------------------------------------------------
print("\n[R5] Stato muto ripristinato", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    settings(src)
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    con = dst.pose.bones["MCH-arm.L"].constraints[0]
    con.mute = True
    # backup costruito a mano con stato muto (come lo scriverebbe il bake)
    rows = [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": con.name,
        "tipo": con.type, "sorgente": "DEF-arm.L", "target_object": "Src",
        "influenza": "1.000", "mix_mode": "", "spazi": "WORLD/WORLD",
        "stato": "muto", "generato": True,
    }]
    path = addon._write_replace_backup(dst, rows)
    # rimuovo il constraint a mano: il restore lo ricrea muto
    nome_con = con.name
    dst.pose.bones["MCH-arm.L"].constraints.remove(con)
    addon._forget_generated(dst, dst.pose.bones["MCH-arm.L"], nome_con)
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R5 restore FINISHED", res == {'FINISHED'}, res)
    check("R5 constraint ricreato muto",
          len(cons) == 1 and cons[0].mute is True,
          [(c.name, c.mute) for c in cons])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R5 eccezione")

# ---------------------------------------------------------------------------
print("\n[R6] Campi null / non stringa: niente crash, niente stato parziale", flush=True)
try:
    reset_scene()
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    rows = [
        {"armatura": None, "osso": "MCH-arm.L", "constraint": "x",
         "tipo": "COPY_TRANSFORMS", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": None, "constraint": "y",
         "tipo": "COPY_TRANSFORMS", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": 5,
         "tipo": "COPY_ROTATION", "sorgente": "", "target_object": "",
         "influenza": "1.0", "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": ["lista"], "osso": {"d": 1}, "constraint": None,
         "tipo": None, "sorgente": None, "target_object": None,
         "influenza": None, "spazi": None, "stato": None},
    ]
    path = tmp_json("actd_r6.json", {"versione": "1.5.0", "righe": rows})
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R6 campi null/non stringa: FINISHED", res == {'FINISHED'}, res)
    check("R6 nessun constraint parziale fuori dal registro",
          all(addon._is_generated(dst, dst.pose.bones["MCH-arm.L"], c)
              for c in cons),
          [(c.name, c.type) for c in cons])
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("R6 report con saltati contati", "saltati" in rep, rep)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R6 eccezione")

# ---------------------------------------------------------------------------
print("\n[R7] Omonimo di tipo diverso: viene ricreato (D8)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    pb = dst.pose.bones["MCH-arm.L"]
    # constraint manuale con lo stesso nome che portera' il backup
    pre = pb.constraints.new('COPY_LOCATION')
    pre.name = "C1"
    path = tmp_json("actd_r7.json", {"versione": "1.5.0", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "C1",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "1.0",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    tipi = sorted(c.type for c in pb.constraints)
    check("R7 omonimo tipo diverso: FINISHED", res == {'FINISHED'}, res)
    check("R7 crea COPY_TRANSFORMS accanto al COPY_LOCATION",
          tipi == ['COPY_LOCATION', 'COPY_TRANSFORMS'], tipi)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R7 eccezione")

# ---------------------------------------------------------------------------
print("\n[R8] Posizione nello stack ripristinata (D5)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    pb = dst.pose.bones["MCH-arm.L"]
    # backup con posizione 0 su un osso che ha gia' un altro constraint
    altro = pb.constraints.new('LIMIT_ROTATION')
    altro.name = "LIMITE"
    path = tmp_json("actd_r8.json", {"versione": "1.5.0", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "RIPRISTINATO",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "1.0",
        "spazi": "WORLD/WORLD", "stato": "attivo", "posizione": 0,
    }]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    ordine = [c.name for c in pb.constraints]
    check("R8 restore con posizione: FINISHED", res == {'FINISHED'}, res)
    check("R8 constraint in cima allo stack",
          ordine and ordine[0] == "RIPRISTINATO", ordine)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R8 eccezione")

# ---------------------------------------------------------------------------
print("\n[R9] Idempotenza dopo rename (R2)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    pb = dst.pose.bones["MCH-arm.L"]
    pre = pb.constraints.new('COPY_LOCATION')
    pre.name = "C1"
    path = tmp_json("actd_r9.json", {"versione": "1.5.0", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "C1",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "1.0",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }]})
    res1 = bpy.ops.actd.restore_backup(filepath=path)
    tipi_dopo_primo = sorted(c.type for c in pb.constraints)
    res2 = bpy.ops.actd.restore_backup(filepath=path)
    tipi_dopo_secondo = sorted(c.type for c in pb.constraints)
    check("R9 due restore FINISHED", res1 == {'FINISHED'} and res2 == {'FINISHED'},
          (res1, res2))
    check("R9 primo restore crea il COPY_TRANSFORMS",
          tipi_dopo_primo == ['COPY_LOCATION', 'COPY_TRANSFORMS'], tipi_dopo_primo)
    check("R9 secondo restore non duplica (rename C1.001)",
          tipi_dopo_secondo == ['COPY_LOCATION', 'COPY_TRANSFORMS'],
          tipi_dopo_secondo)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R9 eccezione")

# ---------------------------------------------------------------------------
print("\n[R10] Due righe legittime con stessa firma ma influenza diversa (N3)", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    path = tmp_json("actd_r10.json", {"versione": "1.5.0", "righe": [
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "G1",
         "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "1.0",
         "spazi": "WORLD/WORLD", "stato": "attivo"},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "G2",
         "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "0.5",
         "spazi": "WORLD/WORLD", "stato": "attivo"},
    ]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    influenze = sorted(round(c.influence, 3) for c in cons)
    check("R10 restore FINISHED", res == {'FINISHED'}, res)
    check("R10 entrambi i constraint ripristinati (influenza diversa)",
          len(cons) == 2 and influenze == [0.5, 1.0],
          influenze)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R10 eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST MODULO RESTORE =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
