# -*- coding: utf-8 -*-
"""Test headless ripristino da backup JSON ACTD (v1.5.0 M2 + M6 + M7).

Copre: ciclo completo bake REMOVE -> restore (constraint ricreato identico e
rimesso nel registro), restore doppio (no duplicati), file non valido,
righe con armatura/osso/tipo non validi, stato muto ripristinato,
spazi/mix conservati, influence conservata. M6: round-trip dei campi estesi
(use_offset, remove_target_shear, head_tail), influenza 0.0 che resta 0.0,
riga manuale (generato False) fuori dal registro, backup formato 1.5.0 senza
i campi nuovi, posizione -1/assente che non sposta nulla. M7: avviso sulla
versione dello schema del backup, avviso sulle ossa con keyframe di bake
residui (nessuna cancellazione) e default del filepath di invoke() sulla
cartella dei backup.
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
print("\n[R11] Round-trip use_offset / remove_target_shear / head_tail", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    path = tmp_json("actd_r11.json", {"versione": "1.5.1", "righe": [
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "OFF_LOC",
         "tipo": "COPY_LOCATION", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "1.0",
         "spazi": "WORLD/WORLD", "stato": "attivo", "use_offset": True},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "CT",
         "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "1.0",
         "spazi": "WORLD/WORLD", "stato": "attivo",
         "remove_target_shear": True, "head_tail": 0.75},
    ]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    pb = dst.pose.bones["MCH-arm.L"]
    check("R11 restore FINISHED", res == {'FINISHED'}, res)
    loc = pb.constraints.get("OFF_LOC")
    ct = pb.constraints.get("CT")
    check("R11 use_offset True ripristinato",
          loc is not None and loc.use_offset is True,
          None if loc is None else loc.use_offset)
    check("R11 remove_target_shear True ripristinato",
          ct is not None and ct.remove_target_shear is True,
          None if ct is None else ct.remove_target_shear)
    check("R11 head_tail ripristinato",
          ct is not None and abs(ct.head_tail - 0.75) < 1e-6,
          None if ct is None else ct.head_tail)
    # Lato scrittura: il backup raccoglie i campi estesi dal constraint
    # reale, solo se il tipo li supporta.
    s = settings(src)
    activate(dst, pose=True)
    ct.remove_target_shear = True
    ct.head_tail = 0.25
    loc2 = pb.constraints.new('COPY_LOCATION')
    loc2.name = "MANUALE_LOC"
    loc2.target = src
    loc2.subtarget = "DEF-arm.L"
    loc2.use_offset = True
    risultati = addon.compute_mapping(dst, s)
    righe_ct = addon._collect_replace_targets(
        dst, risultati, None, 'COPY_TRANSFORMS', 'ALL')
    righe_loc = addon._collect_replace_targets(
        dst, risultati, None, 'COPY_LOCATION', 'ALL')
    check("R11 backup scrive remove_target_shear/head_tail",
          any(r["constraint"] == ct.name and r.get("remove_target_shear") is True
              and abs(r.get("head_tail", -1.0) - 0.25) < 1e-6
              for r in righe_ct),
          [(r.get("constraint"), r.get("remove_target_shear"), r.get("head_tail"))
           for r in righe_ct])
    check("R11 backup scrive use_offset sul COPY_LOCATION",
          any(r["constraint"] == "MANUALE_LOC" and r.get("use_offset") is True
              for r in righe_loc),
          [(r.get("constraint"), r.get("use_offset")) for r in righe_loc])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R11 eccezione")

# ---------------------------------------------------------------------------
print("\n[R12] Influenza 0.0 resta 0.0 dopo il restore", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    path = tmp_json("actd_r12.json", {"versione": "1.5.1", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "SPENTO",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "0.000",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R12 restore FINISHED", res == {'FINISHED'}, res)
    check("R12 influenza 0.0 conservata (non riporta a 1.0)",
          len(cons) == 1 and cons[0].influence == 0.0,
          [c.influence for c in cons])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R12 eccezione")

# ---------------------------------------------------------------------------
print("\n[R13] Riga manuale (generato: False): ripristinata ma fuori dal registro", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    path = tmp_json("actd_r13.json", {"versione": "1.5.1", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "MANUALE",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "1.0",
        "spazi": "WORLD/WORLD", "stato": "attivo", "generato": False,
    }]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    pb = dst.pose.bones["MCH-arm.L"]
    check("R13 restore FINISHED", res == {'FINISHED'}, res)
    check("R13 constraint manuale ripristinato",
          len(pb.constraints) == 1 and pb.constraints[0].name == "MANUALE",
          [(c.name, c.type) for c in pb.constraints])
    check("R13 NON entra nel registro (non e' generato)",
          all(not addon._is_generated(dst, pb, c) for c in pb.constraints),
          [addon._is_generated(dst, pb, c) for c in pb.constraints])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R13 eccezione")

# ---------------------------------------------------------------------------
print("\n[R14] Backup formato 1.5.0 (senza i campi nuovi): si ripristina senza errori", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    # Nessun use_offset / remove_target_shear / head_tail / generato:
    # esattamente lo schema scritto dalla 1.5.0.
    path = tmp_json("actd_r14.json", {"versione": "1.5.0", "righe": [{
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "VECCHIO",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "0.500",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    pb = dst.pose.bones["MCH-arm.L"]
    # Default di head_tail letto da un constraint di riferimento: non si
    # cabla il valore, cambia tra versioni di Blender.
    riferimento = pb.constraints.new('COPY_TRANSFORMS')
    riferimento.name = "REF_DEFAULT"
    head_tail_default = riferimento.head_tail
    pb.constraints.remove(riferimento)
    check("R14 restore FINISHED", res == {'FINISHED'}, res)
    check("R14 campi assenti = default (remove_target_shear False)",
          len(pb.constraints) == 1 and pb.constraints[0].remove_target_shear is False,
          [c.remove_target_shear for c in pb.constraints])
    check("R14 campi assenti = default (head_tail al default)",
          len(pb.constraints) == 1
          and abs(pb.constraints[0].head_tail - head_tail_default) < 1e-6,
          [c.head_tail for c in pb.constraints])
    check("R14 senza campo 'generato' entra nel registro (default True)",
          all(addon._is_generated(dst, pb, c) for c in pb.constraints),
          [addon._is_generated(dst, pb, c) for c in pb.constraints])
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R14 eccezione")

# ---------------------------------------------------------------------------
print("\n[R15] Posizione -1 o assente: nessuno spostamento, nessun errore", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    pb = dst.pose.bones["MCH-arm.L"]
    altro = pb.constraints.new('LIMIT_ROTATION')
    altro.name = "LIMITE"
    path = tmp_json("actd_r15.json", {"versione": "1.5.1", "righe": [
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "NEG1",
         "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "1.0",
         "spazi": "WORLD/WORLD", "stato": "attivo", "posizione": -1},
        {"armatura": "Dst", "osso": "MCH-arm.L", "constraint": "SENZAPOS",
         "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
         "target_object": "Src", "influenza": "0.500",
         "spazi": "WORLD/WORLD", "stato": "attivo"},
    ]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    ordine = [c.name for c in pb.constraints]
    check("R15 restore con posizione -1: FINISHED", res == {'FINISHED'}, res)
    check("R15 posizione -1/assente: nessuno spostamento (in coda, ordine righe)",
          ordine == ["LIMITE", "NEG1", "SENZAPOS"], ordine)
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R15 eccezione")

# ---------------------------------------------------------------------------
print("\n[R16] Versione dello schema del backup: avviso esplicito", flush=True)
try:
    reset_scene()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    activate(dst, pose=True)
    riga = {
        "armatura": "Dst", "osso": "MCH-arm.L", "constraint": "V1",
        "tipo": "COPY_TRANSFORMS", "sorgente": "DEF-arm.L",
        "target_object": "Src", "influenza": "1.0",
        "spazi": "WORLD/WORLD", "stato": "attivo",
    }
    versione_corrente = addon._versione_addon()
    # Backup scritto da una versione diversa dell'addon.
    path = tmp_json("actd_r16a.json",
                    {"versione": "0.0.1-test", "righe": [dict(riga)]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("R16 restore con versione diversa: FINISHED", res == {'FINISHED'}, res)
    check("R16 avviso versione nel report", "Avviso: backup della versione" in rep,
          rep.replace("\n", " / "))
    check("R16 riporta la versione del backup", "0.0.1-test" in rep, rep)
    check("R16 riporta la versione corrente", versione_corrente in rep, rep)
    os.remove(path)
    # Backup senza il campo 'versione': avviso con versione sconosciuta.
    path = tmp_json("actd_r16b.json", {"righe": [dict(riga)]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("R16 senza campo versione: FINISHED", res == {'FINISHED'}, res)
    check("R16 senza campo versione: avviso 'sconosciuta'",
          "Avviso: backup della versione sconosciuta" in rep,
          rep.replace("\n", " / "))
    os.remove(path)
    # Backup della versione corrente: nessun avviso sulla versione.
    path = tmp_json("actd_r16c.json",
                    {"versione": versione_corrente, "righe": [dict(riga)]})
    res = bpy.ops.actd.restore_backup(filepath=path)
    rep = bpy.context.scene.actd_settings.maintenance_report
    check("R16 versione corrente: nessun avviso versione",
          res == {'FINISHED'} and "Avviso: backup della versione" not in rep,
          rep.replace("\n", " / "))
    os.remove(path)
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R16 eccezione")

# ---------------------------------------------------------------------------
print("\n[R17] Keyframe di bake residui: avviso con conteggio, niente cancellazione", flush=True)
try:
    reset_scene()
    cleanup_backups()
    src = make_armature("Src", ["DEF-arm.L"])
    dst = make_armature("Dst", ["MCH-arm.L"])
    anima(src, "DEF-arm.L", [1, 5, 10])
    s = settings(src)
    # owner_space LOCAL: lo scenario in cui la posa del constraint
    # ripristinato si somma ai canali animati.
    s.target_space = 'WORLD'
    s.owner_space = 'LOCAL'
    activate(dst, pose=True)
    bpy.ops.actd.apply_transforms()
    s.bake_after = 'REMOVE'
    res = bpy.ops.actd.bake_generated()
    check("R17 bake REMOVE FINISHED", res == {'FINISHED'}, res)
    n_fcurve_prima = len(addon._fcurves_armatura(dst))
    check("R17 fcurve di bake presenti sull'armatura", n_fcurve_prima > 0,
          n_fcurve_prima)
    backups = sorted(glob.glob(backup_pattern()))
    check("R17 backup presente", len(backups) == 1, backups)
    res = bpy.ops.actd.restore_backup(filepath=backups[-1])
    rep = bpy.context.scene.actd_settings.maintenance_report
    cons = dst.pose.bones["MCH-arm.L"].constraints
    check("R17 restore FINISHED", res == {'FINISHED'}, res)
    check("R17 avviso keyframe nel report",
          "Avviso:" in rep and "keyframe" in rep, rep.replace("\n", " / "))
    check("R17 conteggio ossa nel report (1 ossa)",
          "1 ossa ripristinate hanno gia' keyframe" in rep,
          rep.replace("\n", " / "))
    check("R17 keyframe non cancellati",
          len(addon._fcurves_armatura(dst)) == n_fcurve_prima,
          (n_fcurve_prima, len(addon._fcurves_armatura(dst))))
    check("R17 helper conta 1 osso con keyframe",
          addon._ossa_con_keyframe(dst, {"MCH-arm.L"}) == 1,
          addon._ossa_con_keyframe(dst, {"MCH-arm.L"}))
    check("R17 constraint ripristinato con owner_space LOCAL",
          len(cons) == 1 and cons[0].owner_space == 'LOCAL',
          [(c.name, c.owner_space) for c in cons])
    cleanup_backups()
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R17 eccezione")

# ---------------------------------------------------------------------------
print("\n[R18] Default filepath di invoke: la cartella dei backup", flush=True)
try:
    default = addon._invoke_backup_path("")
    check("R18 senza filepath: cartella di _replace_backup_dir",
          os.path.normcase(default.rstrip("\\/"))
          == os.path.normcase(addon._replace_backup_dir().rstrip("\\/")),
          (default, addon._replace_backup_dir()))
    check("R18 senza filepath: separatore finale presente",
          default.endswith(os.sep) or default.endswith("/")
          or os.path.isdir(default), default)
    fornito = os.path.join(bpy.app.tempdir, "attimo.json")
    check("R18 con filepath: invariato",
          addon._invoke_backup_path(fornito) == fornito,
          addon._invoke_backup_path(fornito))
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R18 eccezione")

# ---------------------------------------------------------------------------
print("\n[R19] bake_generated(REMOVE) -> restore_backup preserva campi estesi", flush=True)
try:
    reset_scene()
    cleanup_backups()
    src = make_armature("Src", ["MCH_a", "MCH_b"])
    dst = make_armature("Dst", ["DEF_a", "DEF_b"])
    s = settings(src)
    s.source_token = "MCH_"
    s.dest_token = "DEF_"
    s.constraint_type = 'COPY_TRANSFORMS'
    s.remove_target_shear = True
    activate(dst, pose=True)
    res_app = bpy.ops.actd.apply_transforms()
    dst.pose.bones["DEF_a"].constraints[0].head_tail = 0.4
    s.constraint_type = 'COPY_LOCATION'
    s.use_offset = True
    res_app2 = bpy.ops.actd.apply_transforms()
    check("R19 apply multiplo FINISHED",
          res_app == {'FINISHED'} and res_app2 == {'FINISHED'}, (res_app, res_app2))
    s.bake_after = 'REMOVE'
    res_bake = bpy.ops.actd.bake_generated()
    check("R19 bake REMOVE FINISHED", res_bake == {'FINISHED'}, res_bake)
    backups = sorted(glob.glob(backup_pattern()))
    res_rest = bpy.ops.actd.restore_backup(filepath=backups[-1])
    check("R19 restore FINISHED", res_rest == {'FINISHED'}, res_rest)
    cons_a = dst.pose.bones["DEF_a"].constraints
    ct_a = next((c for c in cons_a if c.type == 'COPY_TRANSFORMS'), None)
    loc_a = next((c for c in cons_a if c.type == 'COPY_LOCATION'), None)
    check("R19 remove_target_shear, head_tail e use_offset preservati",
          ct_a is not None and ct_a.remove_target_shear is True
          and abs(ct_a.head_tail - 0.4) < 1e-5
          and loc_a is not None and loc_a.use_offset is True,
          (None if ct_a is None else (ct_a.remove_target_shear, ct_a.head_tail),
           None if loc_a is None else loc_a.use_offset))
    cleanup_backups()
except Exception:
    import traceback
    traceback.print_exc()
    FAIL.append("R19 eccezione")

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST MODULO RESTORE =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
