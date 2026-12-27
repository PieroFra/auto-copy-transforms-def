# -*- coding: utf-8 -*-
"""Test headless ACTD v1.7.0 (M2): compensazione degli assi di rest.

Copre: la proprieta' ``compensate_rest_offset`` e il suo default; il naming
UTF-8 delle ossa helper entro i 63 byte dei nomi osso, con suffissi di
collisione deterministici; il prima/dopo su rig con roll di rest 90 e 180
gradi, con trasferimento del delta di animazione; il caso di armatura
sorgente ruotata (mondi diversi); il round-trip glTF reale del bake MUTE e
REMOVE (nessuna doppia compensazione); il ciclo di vita delle ossa helper
(remove_generated, clean_registry, UPDATE, REPLACE con sorgente diversa,
convert_to_manual) e il benchmark su 120 ossa.

Nessun mock: ogni sezione usa gli operatori reali dell'addon sul pacchetto
generato, come la suite test_export_gltf.py.
"""

import math
import os
import sys
import tempfile
import time

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import auto_copy_transforms_def as addon  # noqa: E402

OK = []
FAIL = []

# Frame campionati (keyframe della sorgente su 1, 5, 10).
FRAMES = (1, 5, 10)
# 63 byte UTF-8: limite dei nomi osso di Blender.
LIMITE_NOME = 63
# Soglia della compensazione: l'helper deve riportare la destinazione sulla
# propria posa di rest, quindi il residuo e' solo rumore numerico delle
# matrici float, dieci volte sotto il decimale utile.
SOGLIA_REST = 0.1
# Soglia del round-trip glTF: il .glb memorizza float32, quindi il rumore
# atteso e' ~1e-6 e una divergenza semantica (doppia compensazione, asse
# scambiato, frame shift) sarebbe di ordini di grandezza maggiore.
SOGLIA_GLTF = 1e-4
# Budget del benchmark: oltre questo tempo l'operazione non e' usabile su un
# rig reale, quindi il test deve fallire invece di lasciar passare una
# regressione di prestazioni.
BUDGET_BENCHMARK = 15.0

PREFISSO_HELPER = "ACTD_REST_"
COLLEZIONE_HELPER = "ACTD_HELPERS"

# Rig di prova: sorgente e destinazione hanno head/tail identici e cambiano
# solo il roll, cosi' la differenza di orientamento di rest e' esattamente
# quella del roll (90 e 180 gradi).
OSSA_SRC = [
    ("MCH_bone90", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 90.0),
    ("MCH_bone180", (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), None, 180.0),
]
OSSA_DST = [
    ("DEF_bone90", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 0.0),
    ("DEF_bone180", (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), None, 0.0),
]
BONES_SRC = [d[0] for d in OSSA_SRC]
BONES_DST = [d[0] for d in OSSA_DST]


def check(name, cond, extra=""):
    if cond:
        OK.append(name)
        print("  OK   " + name, flush=True)
    else:
        FAIL.append(name + ("  [" + str(extra) + "]" if extra else ""))
        print("  FAIL " + name + ("  [" + str(extra) + "]" if extra else ""), flush=True)


def reset_scene():
    """Scena vuota senza deregistrare l'addon (gli oggetti e le azioni via)."""
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)
    bpy.context.view_layer.update()


def make_armature(name, bone_defs):
    """bone_defs: [(nome, head, tail, parent, roll_gradi)] -> oggetto armatura."""
    arm = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(obj)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for nome, head, tail, parent, roll in bone_defs:
        eb = arm.edit_bones.new(nome)
        eb.head = head
        eb.tail = tail
        eb.roll = math.radians(roll)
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


def base_settings(src_obj=None):
    s = settings()
    s.source_token = "MCH_"
    s.dest_token = "DEF_"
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


def crea_rig(nome_src="Src", nome_dst="Dst"):
    """Rig sorgente con roll 90/180 e destinazione con roll 0, entrambi pronti."""
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 10
    src = make_armature(nome_src, OSSA_SRC)
    dst = make_armature(nome_dst, OSSA_DST)
    base_settings(src)
    activate(dst, pose=True)
    return src, dst


def anima_ossa(src, nomi, frames):
    """Keyframe di rotazione sulle ossa indicate ai frame dati."""
    activate(src, pose=True)
    for nome in nomi:
        pb = src.pose.bones[nome]
        pb.rotation_mode = 'XYZ'
        for i, f in enumerate(frames):
            pb.rotation_euler = (math.radians(15 * i), math.radians(25 * i), math.radians(10 * i))
            pb.keyframe_insert("rotation_euler", frame=f)
    bpy.ops.object.mode_set(mode='OBJECT')


def somma_constraint(arm_obj):
    return sum(len(pb.constraints) for pb in arm_obj.pose.bones)


def oggetto_eval(arm_obj, frame):
    """Oggetto armatura valutato al frame dato (constraint attivi o mutati)."""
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


def angolo_fra_quat(quat_a, quat_b):
    """Angolo (gradi, 0..180) fra due rotazioni, insensibile alla doppia copertura."""
    a = quat_a.normalized()
    b = quat_b.normalized()
    coseno = abs(max(-1.0, min(1.0, a.dot(b))))
    return math.degrees(2.0 * math.acos(coseno))


def rotazione_mondo(arm_obj, bone_name, frame):
    """Rotazione MONDIALE valutata dell'osso al frame (posa o rest)."""
    ev = oggetto_eval(arm_obj, frame)
    return (ev.matrix_world.to_3x3()
            @ ev.pose.bones[bone_name].matrix.to_3x3()).to_quaternion()


def rotazione_rest(arm_obj, bone_name):
    """Rotazione MONDIALE di rest dell'osso (matrice locale dell'armatura)."""
    return (arm_obj.matrix_world.to_3x3()
            @ arm_obj.data.bones[bone_name].matrix_local.to_3x3()).to_quaternion()


def delta_rest_gradi(arm_obj, bone_name, frame):
    """Scarto (gradi) fra posa valutata e posa di rest dell'osso, in spazio mondo."""
    return angolo_fra_quat(
        rotazione_mondo(arm_obj, bone_name, frame),
        rotazione_rest(arm_obj, bone_name),
    )


def nomi_helper(arm_obj):
    """Nomi delle ossa helper di rest presenti nell'armatura."""
    return sorted(b.name for b in arm_obj.data.bones if b.name.startswith(PREFISSO_HELPER))


def collezione_helper(arm_obj):
    collezioni = getattr(arm_obj.data, "collections", None)
    if collezioni is None:
        return None
    return collezioni.get(COLLEZIONE_HELPER)


def voci_registro(arm_obj):
    """Voci del registro: lista di (osso, nome constraint, voce)."""
    voci = []
    for bone_name, entries in addon._read_registry(arm_obj).items():
        if not isinstance(entries, dict):
            continue
        for con_name, entry in entries.items():
            if isinstance(entry, dict):
                voci.append((bone_name, con_name, entry))
    return voci


def nomi_constraint_osso(arm_obj, bone_name):
    """Nomi dei constraint registrati sull'osso (registro dell'armatura)."""
    entries = addon._read_registry(arm_obj).get(bone_name) or {}
    return sorted(entries.keys()) if isinstance(entries, dict) else []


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
    """Delta massimo del round-trip per tutte le ossa e i frame campionati."""
    return max(
        delta_mat(matrice_mondo_eval(arm_obj, b, f), ref[(b, f)])
        for (b, f) in ref
    )


def esporta_glb(arm_obj, percorso):
    """Export GLB della sola armatura indicata, con animazioni."""
    activate(arm_obj)
    return bpy.ops.export_scene.gltf(
        filepath=percorso,
        export_format='GLB',
        use_selection=True,
        export_animations=True,
    )


print("===== TEST REST ALIGN (compensazione assi di rest, M2) =====", flush=True)

with tempfile.TemporaryDirectory(prefix="actd_rest_") as tmpdir:

    # -----------------------------------------------------------------------
    print("\n[1] Registrazione e default della compensazione", flush=True)
    try:
        addon.register()
        s = settings()
        check("proprieta' compensate_rest_offset esposta",
              hasattr(s, "compensate_rest_offset"))
        check("compensate_rest_offset vale False di default",
              s.compensate_rest_offset is False, s.compensate_rest_offset)
        reset_scene()
        src, dst = crea_rig()
        settings().compensate_rest_offset = False
        res = bpy.ops.actd.apply_transforms()
        check("apply senza compensazione FINISHED", res == {'FINISHED'}, res)
        check("due constraint creati sulla destinazione",
              somma_constraint(dst) == 2, somma_constraint(dst))
        check("nessuna osso ACTD_REST_* creata sulla sorgente",
              nomi_helper(src) == [], nomi_helper(src))
        check("nessuna collezione ACTD_HELPERS creata",
              collezione_helper(src) is None)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[1] eccezione")

    # -----------------------------------------------------------------------
    print("\n[2] Naming UTF-8 delle osse helper entro 63 byte", flush=True)
    try:
        nome_ascii = "a" * 80
        base_ascii = addon._make_rest_helper_name(nome_ascii, set())
        byte_ascii = len(base_ascii.encode("utf-8"))
        check("nome ASCII da 80 caratteri entro 63 byte",
              byte_ascii <= LIMITE_NOME, byte_ascii)
        check("nome ASCII troncato davvero", len(base_ascii) < len(nome_ascii),
              len(base_ascii))
        check("nome ASCII con prefisso ACTD_REST_",
              base_ascii.startswith(PREFISSO_HELPER), base_ascii)

        nome_multi = "spalla_destra_è_molto_lunga_àèìòù_測試_1234567890_extra"
        base_multi = addon._make_rest_helper_name(nome_multi, set())
        byte_multi = len(base_multi.encode("utf-8"))
        check("nome multi-byte entro 63 byte", byte_multi <= LIMITE_NOME, byte_multi)
        check("nome multi-byte con prefisso ACTD_REST_",
              base_multi.startswith(PREFISSO_HELPER), base_multi)
        check("nome multi-byte valido (nessun carattere sostitutivo)",
              "\ufffd" not in base_multi, base_multi)
        check("nome multi-byte e' un prefisso del nome richiesto (nessuna corruzione)",
              nome_multi.startswith(base_multi[len(PREFISSO_HELPER):]), base_multi)

        # Taglio esattamente a meta' di un carattere a 2 byte: 40 "è" = 80 byte.
        base_2byte = addon._make_rest_helper_name("è" * 40, set())
        byte_2byte = len(base_2byte.encode("utf-8"))
        check("troncamento dentro un carattere multi-byte scarta la sequenza incompleta",
              byte_2byte <= LIMITE_NOME and byte_2byte % 2 == 0
              and "\ufffd" not in base_2byte, (byte_2byte, base_2byte))

        con_01 = addon._make_rest_helper_name(nome_ascii, {base_ascii})
        con_02 = addon._make_rest_helper_name(nome_ascii, {base_ascii, con_01})
        check("collisione ASCII: suffisso _01", con_01.endswith("_01"), con_01)
        check("collisione ASCII: suffisso _02", con_02.endswith("_02"), con_02)
        check("suffissi di collisione entro 63 byte",
              len(con_01.encode("utf-8")) <= LIMITE_NOME
              and len(con_02.encode("utf-8")) <= LIMITE_NOME,
              (len(con_01.encode("utf-8")), len(con_02.encode("utf-8"))))
        check("naming deterministico a parita' di nomi occupati",
              addon._make_rest_helper_name(nome_ascii, {base_ascii, con_01}) == con_02)

        multi_01 = addon._make_rest_helper_name(nome_multi, {base_multi})
        check("collisione multi-byte: suffisso _01 entro 63 byte",
              multi_01.endswith("_01")
              and len(multi_01.encode("utf-8")) <= LIMITE_NOME
              and "\ufffd" not in multi_01, multi_01)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[2] eccezione")

    # -----------------------------------------------------------------------
    print("\n[3] Prima/dopo su roll 90 e 180 e trasferimento del delta di animazione", flush=True)
    try:
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.compensate_rest_offset = False
        res = bpy.ops.actd.apply_transforms()
        check("apply FINISHED (compensazione spenta)", res == {'FINISHED'}, res)
        check("due constraint generati sulla destinazione",
              somma_constraint(dst) == 2, somma_constraint(dst))
        before_90 = delta_rest_gradi(dst, "DEF_bone90", 1)
        before_180 = delta_rest_gradi(dst, "DEF_bone180", 1)
        print("  INFO before_90=%.3fdeg before_180=%.3fdeg" % (before_90, before_180), flush=True)
        check("rest 90 non compensato: circa 90 gradi",
              80.0 < before_90 < 100.0, before_90)
        check("rest 180 non compensato: oltre 170 gradi",
              before_180 > 170.0, before_180)

        # Dopo: REPLACE con la compensazione attiva.
        s.compensate_rest_offset = True
        s.existing_mode = 'REPLACE'
        res = bpy.ops.actd.apply_transforms()
        check("apply REPLACE con compensazione FINISHED", res == {'FINISHED'}, res)
        atteso_90 = addon._make_rest_helper_name("DEF_bone90", set())
        atteso_180 = addon._make_rest_helper_name("DEF_bone180", set())
        helper = nomi_helper(src)
        check("due osse ACTD_REST_* create sulla sorgente",
              helper == sorted([atteso_90, atteso_180]), helper)
        check("osse helper non deformanti",
              all(src.data.bones[n].use_deform is False for n in helper),
              [src.data.bones[n].use_deform for n in helper])
        check("helper agganciati all'osso sorgente corrispondente",
              src.data.bones[atteso_90].parent is not None
              and src.data.bones[atteso_90].parent.name == "MCH_bone90"
              and src.data.bones[atteso_180].parent is not None
              and src.data.bones[atteso_180].parent.name == "MCH_bone180",
              [src.data.bones[n].parent.name for n in helper])
        col = collezione_helper(src)
        check("collezione ACTD_HELPERS presente sulla sorgente", col is not None)
        check("collezione ACTD_HELPERS nascosta",
              col is not None and col.is_visible is False,
              None if col is None else col.is_visible)
        check("entrambi gli helper dentro la collezione ACTD_HELPERS",
              col is not None and sorted(b.name for b in col.bones) == sorted(helper),
              None if col is None else sorted(b.name for b in col.bones))
        voci_90 = [v for v in voci_registro(dst) if v[0] == "DEF_bone90"]
        check("registro: helper_obj e helper_bone annotati sulla voce",
              len(voci_90) == 1
              and voci_90[0][2].get("helper_obj") == src.name
              and voci_90[0][2].get("helper_bone") == atteso_90,
              voci_90)
        con_90 = dst.pose.bones["DEF_bone90"].constraints[0]
        check("constraint agganciato all'helper e non all'osso sorgente",
              con_90.subtarget == atteso_90, con_90.subtarget)
        after_90 = delta_rest_gradi(dst, "DEF_bone90", 1)
        after_180 = delta_rest_gradi(dst, "DEF_bone180", 1)
        print("  INFO after_90=%.6fdeg after_180=%.6fdeg" % (after_90, after_180), flush=True)
        check("rest 90 compensato: delta < 0.1 gradi", after_90 < SOGLIA_REST, after_90)
        check("rest 180 compensato: delta < 0.1 gradi", after_180 < SOGLIA_REST, after_180)

        # Animazione: il delta di rotazione della destinazione deve seguire
        # quello della sorgente (l'angolo e' invariante per coniugazione, quindi
        # il confronto regge anche a roll diversi).
        anima_ossa(src, BONES_SRC, FRAMES)
        check("l'animazione muove davvero la sorgente",
              delta_rest_gradi(src, "MCH_bone90", 5) > 10.0,
              delta_rest_gradi(src, "MCH_bone90", 5))
        coppie = (("MCH_bone90", "DEF_bone90"), ("MCH_bone180", "DEF_bone180"))
        peggiore = 0.0
        for nome_src, nome_dst in coppie:
            for frame in FRAMES:
                a_src = delta_rest_gradi(src, nome_src, frame)
                a_dst = delta_rest_gradi(dst, nome_dst, frame)
                peggiore = max(peggiore, abs(a_dst - a_src))
                check("frame %d: delta animazione %s = %s"
                      % (frame, nome_dst, nome_src),
                      abs(a_dst - a_src) < SOGLIA_REST, (a_src, a_dst))
        print("  INFO delta_animazione_max=%.6fdeg" % peggiore, flush=True)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[3] eccezione")

    # -----------------------------------------------------------------------
    print("\n[4] Sorgente con rotazione oggetto diversa (35 gradi su Z)", flush=True)
    try:
        reset_scene()
        src, dst = crea_rig()
        src.rotation_euler = (0.0, 0.0, math.radians(35.0))
        bpy.context.view_layer.update()
        s = settings()
        s.compensate_rest_offset = True
        res = bpy.ops.actd.apply_transforms()
        check("apply con compensazione FINISHED", res == {'FINISHED'}, res)
        rot_z = math.degrees(abs(src.matrix_world.to_quaternion().to_euler().z))
        check("rotazione dell'oggetto sorgente applicata (~35 gradi)",
              abs(rot_z - 35.0) < 0.01, rot_z)
        delta_90 = delta_rest_gradi(dst, "DEF_bone90", 1)
        delta_180 = delta_rest_gradi(dst, "DEF_bone180", 1)
        print("  INFO oggetto_ruotato_90=%.6fdeg oggetto_ruotato_180=%.6fdeg"
              % (delta_90, delta_180), flush=True)
        check("rest 90 con mondi disallineati: delta < 0.1 gradi",
              delta_90 < SOGLIA_REST, delta_90)
        check("rest 180 con mondi disallineati: delta < 0.1 gradi",
              delta_180 < SOGLIA_REST, delta_180)
        check("helper creati anche con mondi disallineati",
              len(nomi_helper(src)) == 2, nomi_helper(src))
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[4] eccezione")

    # -----------------------------------------------------------------------
    print("\n[5] Bake e round-trip glTF reale (MUTE e REMOVE)", flush=True)
    try:
        disponibile, abilitato = abilita_gltf()
        check("modulo io_scene_gltf2 disponibile (abilitato=%s)" % abilitato,
              disponibile)

        # --- Test A: bake MUTE -> glb -> reimport ---
        reset_scene()
        src, dst = crea_rig()
        anima_ossa(src, BONES_SRC, FRAMES)
        s = settings()
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res = bpy.ops.actd.apply_transforms()
        check("MUTE: apply FINISHED", res == {'FINISHED'}, res)
        ref = riferimento(dst, BONES_DST, FRAMES)
        check("MUTE: l'animazione muove davvero la destinazione",
              delta_mat(ref[("DEF_bone90", 5)], ref[("DEF_bone90", 1)]) > 1e-3,
              delta_mat(ref[("DEF_bone90", 5)], ref[("DEF_bone90", 1)]))
        s.bake_after = 'MUTE'
        res_bake = bpy.ops.actd.bake_generated()
        check("MUTE: bake FINISHED", res_bake == {'FINISHED'}, res_bake)
        check("MUTE: constraint tutti mutati dopo il bake",
              all(pb.constraints[0].mute for pb in dst.pose.bones))
        percorso_mute = os.path.join(tmpdir, "rest_mute.glb")
        res_exp = esporta_glb(dst, percorso_mute)
        check("MUTE: export GLB FINISHED", res_exp == {'FINISHED'}, res_exp)
        check("MUTE: file .glb scritto e non vuoto",
              os.path.isfile(percorso_mute) and os.path.getsize(percorso_mute) > 0,
              percorso_mute)
        reset_scene()
        res_imp = bpy.ops.import_scene.gltf(filepath=percorso_mute)
        check("MUTE: reimport GLB FINISHED", res_imp == {'FINISHED'}, res_imp)
        armature = armature_in_scena()
        check("MUTE: una sola armatura reimportata", len(armature) == 1,
              [o.name for o in armature])
        reimp = armature[0]
        check("MUTE: ossa reimportate con gli stessi nomi",
              sorted(pb.name for pb in reimp.pose.bones) == sorted(BONES_DST),
              sorted(pb.name for pb in reimp.pose.bones))
        dmax = max_delta_roundtrip(reimp, ref)
        print("  INFO delta round-trip MUTE totale=%.3g" % dmax, flush=True)
        check("MUTE: nessuna doppia compensazione (delta<%g)" % SOGLIA_GLTF,
              dmax < SOGLIA_GLTF, dmax)

        # --- Test B: bake REMOVE -> glb -> reimport ---
        reset_scene()
        src, dst = crea_rig()
        anima_ossa(src, BONES_SRC, FRAMES)
        s = settings()
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res = bpy.ops.actd.apply_transforms()
        check("REMOVE: apply FINISHED", res == {'FINISHED'}, res)
        check("REMOVE: helper presenti prima del bake",
              len(nomi_helper(src)) == 2, nomi_helper(src))
        ref = riferimento(dst, BONES_DST, FRAMES)
        s.bake_after = 'REMOVE'
        res_bake = bpy.ops.actd.bake_generated()
        check("REMOVE: bake FINISHED", res_bake == {'FINISHED'}, res_bake)
        check("REMOVE: constraint generati rimossi",
              somma_constraint(dst) == 0, somma_constraint(dst))
        check("REMOVE: actd_generated vuoto",
              addon._read_registry(dst) == {}, addon._read_registry(dst))
        check("REMOVE: osse helper ACTD_REST_* rimaste orfane rimosse",
              nomi_helper(src) == [], nomi_helper(src))
        check("REMOVE: collezione ACTD_HELPERS vuota rimossa",
              collezione_helper(src) is None)
        dposa = max(delta_mat(matrice_mondo_eval(dst, b, f), ref[(b, f)])
                    for (b, f) in ref)
        check("REMOVE: posa invariata dopo il bake (delta<%g)" % SOGLIA_GLTF,
              dposa < SOGLIA_GLTF, dposa)
        percorso_remove = os.path.join(tmpdir, "rest_remove.glb")
        res_exp = esporta_glb(dst, percorso_remove)
        check("REMOVE: export GLB FINISHED", res_exp == {'FINISHED'}, res_exp)
        reset_scene()
        res_imp = bpy.ops.import_scene.gltf(filepath=percorso_remove)
        check("REMOVE: reimport GLB FINISHED", res_imp == {'FINISHED'}, res_imp)
        armature = armature_in_scena()
        check("REMOVE: una sola armatura reimportata", len(armature) == 1,
              [o.name for o in armature])
        reimp = armature[0]
        check("REMOVE: nessun constraint sull'armatura reimportata",
              somma_constraint(reimp) == 0)
        dmax = max_delta_roundtrip(reimp, ref)
        print("  INFO delta round-trip REMOVE totale=%.3g" % dmax, flush=True)
        check("REMOVE: nessuna doppia compensazione (delta<%g)" % SOGLIA_GLTF,
              dmax < SOGLIA_GLTF, dmax)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[5] eccezione")

    # -----------------------------------------------------------------------
    print("\n[6] Ciclo di vita delle osse helper", flush=True)
    try:
        # 6a - remove_generated
        reset_scene()
        src, dst = crea_rig()
        settings().compensate_rest_offset = True
        bpy.ops.actd.apply_transforms()
        check("remove_generated: helper creati prima della rimozione",
              len(nomi_helper(src)) == 2, nomi_helper(src))
        activate(dst, pose=True)
        res = bpy.ops.actd.remove_generated()
        check("remove_generated FINISHED", res == {'FINISHED'}, res)
        check("remove_generated: constraint rimossi", somma_constraint(dst) == 0)
        check("remove_generated: helper non referenziati rimossi",
              nomi_helper(src) == [], nomi_helper(src))
        check("remove_generated: collezione ACTD_HELPERS rimossa",
              collezione_helper(src) is None)

        # 6b - clean_registry su constraint cancellato a mano
        reset_scene()
        src, dst = crea_rig()
        settings().compensate_rest_offset = True
        bpy.ops.actd.apply_transforms()
        atteso_90 = addon._make_rest_helper_name("DEF_bone90", set())
        atteso_180 = addon._make_rest_helper_name("DEF_bone180", set())
        activate(dst, pose=True)
        pb = dst.pose.bones["DEF_bone90"]
        pb.constraints.remove(pb.constraints[0])
        check("clean_registry: voce orfana presente prima della pulizia",
              nomi_constraint_osso(dst, "DEF_bone90") != [],
              nomi_constraint_osso(dst, "DEF_bone90"))
        res = bpy.ops.actd.clean_registry()
        check("clean_registry FINISHED", res == {'FINISHED'}, res)
        check("clean_registry: voce orfana rimossa dal registro",
              nomi_constraint_osso(dst, "DEF_bone90") == [],
              nomi_constraint_osso(dst, "DEF_bone90"))
        check("clean_registry: voce ancora valida conservata",
              nomi_constraint_osso(dst, "DEF_bone180") != [],
              nomi_constraint_osso(dst, "DEF_bone180"))
        check("clean_registry: helper orfano di DEF_bone90 rimosso",
              atteso_90 not in src.data.bones, nomi_helper(src))
        check("clean_registry: helper di DEF_bone180 ancora referenziato conservato",
              atteso_180 in src.data.bones, nomi_helper(src))

        # 6c - apply UPDATE con compensazione spenta
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.compensate_rest_offset = True
        bpy.ops.actd.apply_transforms()
        check("UPDATE: helper creati prima dell'aggiornamento",
              len(nomi_helper(src)) == 2, nomi_helper(src))
        s.compensate_rest_offset = False
        s.existing_mode = 'KEEP'
        s.update_mode = 'UPDATE'
        activate(dst, pose=True)
        res = bpy.ops.actd.apply_transforms()
        check("UPDATE senza compensazione FINISHED", res == {'FINISHED'}, res)
        check("UPDATE: vecchi helper non referenziati rimossi",
              nomi_helper(src) == [], nomi_helper(src))
        check("UPDATE: collezione ACTD_HELPERS rimossa",
              collezione_helper(src) is None)
        check("UPDATE: constraint ripuntato all'osso sorgente",
              dst.pose.bones["DEF_bone90"].constraints[0].subtarget == "MCH_bone90",
              dst.pose.bones["DEF_bone90"].constraints[0].subtarget)

        # 6d - apply REPLACE con source_object cambiato
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.compensate_rest_offset = True
        bpy.ops.actd.apply_transforms()
        check("REPLACE altra sorgente: helper su Src prima del cambio",
              len(nomi_helper(src)) == 2, nomi_helper(src))
        src2 = make_armature("Src2", OSSA_SRC)
        s.source_object = src2
        s.existing_mode = 'REPLACE'
        activate(dst, pose=True)
        res = bpy.ops.actd.apply_transforms()
        check("REPLACE con sorgente diversa FINISHED", res == {'FINISHED'}, res)
        check("REPLACE con sorgente diversa: helper sulla prima sorgente rimossi",
              nomi_helper(src) == [], nomi_helper(src))
        check("REPLACE con sorgente diversa: collezione della prima sorgente rimossa",
              collezione_helper(src) is None)
        check("REPLACE con sorgente diversa: nuovi helper sulla seconda sorgente",
              len(nomi_helper(src2)) == 2, nomi_helper(src2))
        check("REPLACE con sorgente diversa: constraint punta alla nuova sorgente",
              dst.pose.bones["DEF_bone90"].constraints[0].target is src2,
              dst.pose.bones["DEF_bone90"].constraints[0].target)

        # 6e - convert_to_manual non deve toccare gli helper
        reset_scene()
        src, dst = crea_rig()
        settings().compensate_rest_offset = True
        bpy.ops.actd.apply_transforms()
        atteso_90 = addon._make_rest_helper_name("DEF_bone90", set())
        activate(dst, pose=True)
        res = bpy.ops.actd.convert_to_manual()
        check("convert_to_manual FINISHED", res == {'FINISHED'}, res)
        check("convert_to_manual: actd_generated svuotato",
              addon._read_registry(dst) == {}, addon._read_registry(dst))
        check("convert_to_manual: constraint resta sul rig", somma_constraint(dst) == 2)
        check("convert_to_manual: osse helper non cancellate",
              nomi_helper(src) == sorted([addon._make_rest_helper_name("DEF_bone90", set()),
                                          addon._make_rest_helper_name("DEF_bone180", set())]),
              nomi_helper(src))
        bpy.ops.actd.clean_registry()
        check("clean_registry dopo convert_to_manual: helper del constraint manuale intatto",
              atteso_90 in src.data.bones, nomi_helper(src))
        bpy.ops.actd.remove_generated()
        check("remove_generated dopo convert_to_manual: constraint manuale intatto",
              somma_constraint(dst) == 2, somma_constraint(dst))
        check("remove_generated dopo convert_to_manual: helper del constraint manuale intatto",
              atteso_90 in src.data.bones, nomi_helper(src))
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[6] eccezione")

    # -----------------------------------------------------------------------
    print("\n[7] Benchmark su 120 ossa", flush=True)
    try:
        reset_scene()
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = 5
        ossa_src = []
        ossa_dst = []
        for i in range(120):
            x = (i % 12) * 0.25
            y = (i // 12) * 0.25
            ossa_src.append(("MCH_b%03d" % i, (x, y, 0.0), (x, y, 0.5), None, 90.0))
            ossa_dst.append(("DEF_b%03d" % i, (x, y, 0.0), (x, y, 0.5), None, 0.0))
        src = make_armature("Src120", ossa_src)
        dst = make_armature("Dst120", ossa_dst)
        s = base_settings(src)
        animate = ["MCH_b000", "MCH_b007", "MCH_b023"]
        activate(src, pose=True)
        for nome in animate:
            pb = src.pose.bones[nome]
            pb.rotation_mode = 'XYZ'
            for i, f in enumerate(range(1, 6)):
                pb.rotation_euler = (math.radians(9 * i), math.radians(12 * i), math.radians(6 * i))
                pb.keyframe_insert("rotation_euler", frame=f)
        bpy.ops.object.mode_set(mode='OBJECT')
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        inizio = time.perf_counter()
        res_apply = bpy.ops.actd.apply_transforms()
        apply_s = time.perf_counter() - inizio
        check("benchmark: apply FINISHED", res_apply == {'FINISHED'}, res_apply)
        check("benchmark: 120 constraint creati",
              somma_constraint(dst) == 120, somma_constraint(dst))
        check("benchmark: 120 osse helper create",
              len(nomi_helper(src)) == 120, len(nomi_helper(src)))
        nomi_dst120 = [d[0] for d in ossa_dst]
        ref = riferimento(dst, nomi_dst120, (1, 5))
        s.bake_after = 'REMOVE'
        inizio = time.perf_counter()
        res_bake = bpy.ops.actd.bake_generated()
        bake_s = time.perf_counter() - inizio
        print("  INFO benchmark_120bones apply=%.2fs bake=%.2fs" % (apply_s, bake_s), flush=True)
        check("benchmark: bake REMOVE FINISHED", res_bake == {'FINISHED'}, res_bake)
        check("benchmark: 120 constraint rimossi dal bake",
              somma_constraint(dst) == 0, somma_constraint(dst))
        check("benchmark: registro vuoto dopo il bake",
              addon._read_registry(dst) == {})
        check("benchmark: tutte le 120 osse helper ripulite",
              nomi_helper(src) == [], len(nomi_helper(src)))
        check("benchmark: collezione ACTD_HELPERS rimossa",
              collezione_helper(src) is None)
        dp = max(delta_mat(matrice_mondo_eval(dst, b, f), ref[(b, f)])
                 for (b, f) in ref)
        check("benchmark: posa delle 120 ossa invariata dopo il bake (delta<%g)" % SOGLIA_GLTF,
              dp < SOGLIA_GLTF, dp)
        check("benchmark: apply sotto %g s" % BUDGET_BENCHMARK,
              apply_s < BUDGET_BENCHMARK, apply_s)
        check("benchmark: bake sotto %g s" % BUDGET_BENCHMARK,
              bake_s < BUDGET_BENCHMARK, bake_s)
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[7] eccezione")

    # -----------------------------------------------------------------------
    print("\n[7b] Regressioni Gate 2", flush=True)
    try:
        def errore_locale_gradi(arm_obj, bone_name, frame=1):
            ev = oggetto_eval(arm_obj, frame)
            q_eval = ev.pose.bones[bone_name].matrix.to_quaternion()
            q_rest = arm_obj.data.bones[bone_name].matrix_local.to_quaternion()
            return angolo_fra_quat(q_eval, q_rest)

        # 7b.1a - REPLACE GENERATED_ONLY con constraint manuale su DEF_bone90:
        # nessun helper orfano creato su Src.
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.constraint_type = 'COPY_TRANSFORMS'
        con_man = dst.pose.bones["DEF_bone90"].constraints.new('COPY_TRANSFORMS')
        con_man.name = "ManualCopy"
        con_man.target = src
        con_man.subtarget = "MCH_bone90"
        s.compensate_rest_offset = True
        s.existing_mode = 'REPLACE'
        activate(dst, pose=True)
        res = bpy.ops.actd.apply_transforms(replace_scelta='GENERATED_ONLY')
        atteso_90 = addon._make_rest_helper_name("DEF_bone90", set())
        atteso_180 = addon._make_rest_helper_name("DEF_bone180", set())
        check("7b.1a REPLACE GENERATED_ONLY FINISHED", res == {'FINISHED'}, res)
        check("7b.1a nessun helper orfano creato per DEF_bone90 con constraint manuale",
              atteso_90 not in src.data.bones and nomi_helper(src) == [atteso_180],
              nomi_helper(src))
        check("7b.1a constraint manuale su DEF_bone90 conservato",
              "ManualCopy" in [c.name for c in dst.pose.bones["DEF_bone90"].constraints])

        # 7b.1b - apply con compensazione -> convert_to_manual -> REPLACE ALL
        # rimuove il constraint convertito e ripulisce gli helper ACTD_REST_*.
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        bpy.ops.actd.apply_transforms()
        res_conv = bpy.ops.actd.convert_to_manual()
        check("7b.1b convert_to_manual FINISHED", res_conv == {'FINISHED'}, res_conv)
        s.compensate_rest_offset = False
        s.existing_mode = 'REPLACE'
        activate(dst, pose=True)
        res_rep = bpy.ops.actd.apply_transforms(replace_scelta='ALL')
        check("7b.1b REPLACE ALL dopo convert_to_manual FINISHED",
              res_rep == {'FINISHED'}, res_rep)
        check("7b.1b constraint convertito sostituito",
              somma_constraint(dst) == 2
              and all(c.subtarget in ("MCH_bone90", "MCH_bone180")
                      for pb in dst.pose.bones for c in pb.constraints),
              [(pb.name, c.subtarget) for pb in dst.pose.bones for c in pb.constraints])
        check("7b.1b helper ACTD_REST_* ripuliti dopo REPLACE ALL",
              nomi_helper(src) == [], nomi_helper(src))

        # 7b.2a - Scale non uniformi + rotazioni oggetto su ossa diagonali: COPY_TRANSFORMS
        reset_scene()
        src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
        dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
        src.scale = (2.0, 0.5, 1.5)
        src.rotation_euler = (0.2, -0.3, 0.6)
        dst.scale = (0.7, 1.8, 1.1)
        dst.rotation_euler = (-0.1, 0.25, -0.4)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_ct = bpy.ops.actd.apply_transforms()
        err_ct = errore_locale_gradi(dst, "DEF_diag", 1)
        print("  INFO 7b.2a COPY_TRANSFORMS non-uniform err=%.6fdeg" % err_ct, flush=True)
        check("7b.2a COPY_TRANSFORMS scale non uniformi FINISHED",
              res_ct == {'FINISHED'}, res_ct)
        check("7b.2a COPY_TRANSFORMS errore rest < 0.1 deg",
              err_ct < SOGLIA_REST, err_ct)

        # 7b.2b - Scale non uniformi + rotazioni oggetto su ossa diagonali: COPY_ROTATION
        reset_scene()
        src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
        dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
        src.scale = (2.0, 0.5, 1.5)
        src.rotation_euler = (0.2, -0.3, 0.6)
        dst.scale = (1.0, 1.0, 1.0)
        dst.rotation_euler = (-0.1, 0.25, -0.4)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_cr = bpy.ops.actd.apply_transforms()
        err_cr = errore_locale_gradi(dst, "DEF_diag", 1)
        print("  INFO 7b.2b COPY_ROTATION non-uniform err=%.6fdeg" % err_cr, flush=True)
        check("7b.2b COPY_ROTATION scale non uniformi FINISHED",
              res_cr == {'FINISHED'}, res_cr)
        check("7b.2b COPY_ROTATION errore rest < 0.1 deg",
              err_cr < SOGLIA_REST, err_cr)
        s.constraint_type = 'COPY_TRANSFORMS'

        # 7b.2c - Scale non uniformi su ENTRAMBE le armature + ossa diagonali 90/180: COPY_ROTATION
        reset_scene()
        src = make_armature("Src", [
            ("MCH_diag90", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0),
            ("MCH_diag180", (1.0, 0.0, 0.0), (1.4, 0.6, 0.8), None, 180.0),
        ])
        dst = make_armature("Dst", [
            ("DEF_diag90", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0),
            ("DEF_diag180", (1.0, 0.0, 0.0), (1.4, 0.6, 0.8), None, 0.0),
        ])
        src.scale = (2.0, 0.5, 1.5)
        src.rotation_euler = (0.2, -0.3, 0.6)
        dst.scale = (0.7, 1.8, 1.1)
        dst.rotation_euler = (-0.1, 0.25, -0.4)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_cr2 = bpy.ops.actd.apply_transforms()
        err_cr90 = errore_locale_gradi(dst, "DEF_diag90", 1)
        err_cr180 = errore_locale_gradi(dst, "DEF_diag180", 1)
        print("  INFO 7b.2c COPY_ROTATION both-non-uniform err90=%.6fdeg err180=%.6fdeg"
              % (err_cr90, err_cr180), flush=True)
        check("7b.2c COPY_ROTATION scale non uniformi dst+src FINISHED",
              res_cr2 == {'FINISHED'}, res_cr2)
        check("7b.2c COPY_ROTATION diag90 errore rest < 0.1 deg",
              err_cr90 < SOGLIA_REST, err_cr90)
        check("7b.2c COPY_ROTATION diag180 errore rest < 0.1 deg",
              err_cr180 < SOGLIA_REST, err_cr180)
        s.constraint_type = 'COPY_TRANSFORMS'

        # 7b.2d - Scale non uniformi estreme (25:1) su dst + osso diagonale: COPY_ROTATION
        for label, dst_scale in (("25x", (25.0, 1.0, 1.0)), ("25z", (1.0, 1.0, 25.0))):
            reset_scene()
            src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
            dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
            src.scale = (2.0, 0.5, 1.5)
            src.rotation_euler = (0.2, -0.3, 0.6)
            dst.scale = dst_scale
            dst.rotation_euler = (-0.1, 0.25, -0.4)
            bpy.context.view_layer.update()
            s = base_settings(src)
            s.constraint_type = 'COPY_ROTATION'
            s.compensate_rest_offset = True
            activate(dst, pose=True)
            res_ext = bpy.ops.actd.apply_transforms()
            err_ext = errore_locale_gradi(dst, "DEF_diag", 1)
            print("  INFO 7b.2d COPY_ROTATION extreme %s err=%.6fdeg" % (label, err_ext), flush=True)
            check("7b.2d COPY_ROTATION %s FINISHED" % label,
                  res_ext == {'FINISHED'}, res_ext)
            check("7b.2d COPY_ROTATION %s errore rest < 0.1 deg" % label,
                  err_ext < SOGLIA_REST, err_ext)
            s.constraint_type = 'COPY_TRANSFORMS'

        # 7b.3 - bake_generated('REMOVE') -> restore_backup ricrea gli helper
        reset_scene()
        src, dst = crea_rig()
        anima_ossa(src, BONES_SRC, FRAMES)
        blend_path = os.path.join(tmpdir, "gate2_restore.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend_path)
        s = settings()
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_app = bpy.ops.actd.apply_transforms()
        check("7b.3 apply con compensazione FINISHED", res_app == {'FINISHED'}, res_app)
        s.bake_after = 'REMOVE'
        res_bake = bpy.ops.actd.bake_generated()
        check("7b.3 bake REMOVE FINISHED", res_bake == {'FINISHED'}, res_bake)
        backups = sorted(
            os.path.join(tmpdir, f)
            for f in os.listdir(tmpdir)
            if f.startswith("actd_replace_backup_") and f.endswith(".json")
        )
        check("7b.3 backup JSON scritto in tmpdir", len(backups) == 1, backups)
        res_rest = bpy.ops.actd.restore_backup(filepath=backups[-1]) if backups else {'CANCELLED'}
        check("7b.3 restore_backup FINISHED", res_rest == {'FINISHED'}, res_rest)
        cons = dst.pose.bones["DEF_bone90"].constraints
        check("7b.3 constraint ricreato su DEF_bone90", len(cons) == 1, len(cons))
        subtarget_90 = cons[0].subtarget if len(cons) == 1 else ""
        check("7b.3 subtarget ricreato esiste in src.data.bones",
              len(cons) == 1 and subtarget_90 in src.data.bones, subtarget_90)
        check("7b.3 subtarget ricreato ha prefisso ACTD_REST_",
              len(cons) == 1 and subtarget_90.startswith(PREFISSO_HELPER), subtarget_90)
        reg = addon._read_registry(dst)
        reg_entry = (reg.get("DEF_bone90") or {}).get(cons[0].name, {}) if len(cons) == 1 else {}
        check("7b.3 registro helper_bone == con.subtarget",
              len(cons) == 1 and reg_entry.get("helper_bone") == subtarget_90,
              (reg_entry, subtarget_90))
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[7b] eccezione")

    # -----------------------------------------------------------------------
    print("\n[7c] Regressioni solver SO(3) e ciclo di vita helper (v1.7.1)", flush=True)
    try:
        def errore_locale_gradi_7c(arm_obj, bone_name, frame=1):
            ev = oggetto_eval(arm_obj, frame)
            q_eval = ev.pose.bones[bone_name].matrix.to_quaternion()
            q_rest = arm_obj.data.bones[bone_name].matrix_local.to_quaternion()
            return angolo_fra_quat(q_eval, q_rest)

        # 7c.1 - COPY_ROTATION con scale estreme su ENTRAMBE le armature (src 50y + dst 25z)
        reset_scene()
        src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
        dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
        src.scale = (1.0, 50.0, 1.0)
        src.rotation_euler = (0.2, -0.3, 0.6)
        dst.scale = (1.0, 1.0, 25.0)
        dst.rotation_euler = (-0.1, 0.25, -0.4)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_7c1 = bpy.ops.actd.apply_transforms()
        err_7c1 = errore_locale_gradi_7c(dst, "DEF_diag", 1)
        check("7c.1 CR src 50y+dst 25z FINISHED", res_7c1 == {'FINISHED'}, res_7c1)
        check("7c.1 CR src 50y+dst 25z errore < 0.1 deg", err_7c1 < SOGLIA_REST, err_7c1)

        # 7c.2 - COPY_ROTATION con dst 100x
        reset_scene()
        src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
        dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
        src.scale = (2.0, 0.5, 1.5)
        src.rotation_euler = (0.2, -0.3, 0.6)
        dst.scale = (100.0, 1.0, 1.0)
        dst.rotation_euler = (-0.1, 0.25, -0.4)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_7c2 = bpy.ops.actd.apply_transforms()
        err_7c2 = errore_locale_gradi_7c(dst, "DEF_diag", 1)
        check("7c.2 CR dst 100x FINISHED", res_7c2 == {'FINISHED'}, res_7c2)
        check("7c.2 CR dst 100x errore < 0.1 deg", err_7c2 < SOGLIA_REST, err_7c2)

        # 7c.3 - COPY_ROTATION assi antiparalleli 180 deg su osso diagonale + 25x
        reset_scene()
        src = make_armature("Src", [
            ("MCH_a1", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 0.0),
            ("MCH_a2", (1.0, 0.0, 0.0), (1.0, 0.0, 1.0), None, 45.0),
        ])
        dst = make_armature("Dst", [
            ("DEF_a1", (0.0, 0.0, 0.0), (0.0, -1.0, 0.0), None, 0.0),
            ("DEF_a2", (1.0, 0.0, 0.0), (1.0, 0.0, -1.0), None, 135.0),
        ])
        src.scale = (2.0, 0.5, 1.5)
        src.rotation_euler = (0.3, 0.4, -0.5)
        dst.scale = (25.0, 1.0, 1.0)
        dst.rotation_euler = (0.2, -0.7, 0.1)
        bpy.context.view_layer.update()
        s = base_settings(src)
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        res_7c3 = bpy.ops.actd.apply_transforms()
        err_7c3_1 = errore_locale_gradi_7c(dst, "DEF_a1", 1)
        err_7c3_2 = errore_locale_gradi_7c(dst, "DEF_a2", 1)
        check("7c.3 CR antiparallelo 180 FINISHED", res_7c3 == {'FINISHED'}, res_7c3)
        check("7c.3 CR antiparallelo a1 < 0.1 deg", err_7c3_1 < SOGLIA_REST, err_7c3_1)
        check("7c.3 CR antiparallelo a2 < 0.1 deg", err_7c3_2 < SOGLIA_REST, err_7c3_2)

        # 7c.4 - COPY_ROTATION con scala negativa/riflessa su sorgente o destinazione
        for tag, ss, ds in (
            ("src(-2,0.5,1.5)", (-2.0, 0.5, 1.5), (1.0, 1.0, 1.0)),
            ("dst(-2,1,1)", (1.0, 1.0, 1.0), (-2.0, 1.0, 1.0)),
        ):
            reset_scene()
            src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
            dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
            src.scale = ss
            src.rotation_euler = (0.2, -0.3, 0.6)
            dst.scale = ds
            dst.rotation_euler = (-0.1, 0.25, -0.4)
            bpy.context.view_layer.update()
            s = base_settings(src)
            s.constraint_type = 'COPY_ROTATION'
            s.compensate_rest_offset = True
            activate(dst, pose=True)
            res_n = bpy.ops.actd.apply_transforms()
            err_n = errore_locale_gradi_7c(dst, "DEF_diag", 1)
            check("7c.4 CR riflessa %s FINISHED" % tag, res_n == {'FINISHED'}, res_n)
            check("7c.4 CR riflessa %s < 0.1 deg" % tag, err_n < SOGLIA_REST, err_n)

        # 7c.5 - COPY_TRANSFORMS con scale estreme (50x) e riflessa
        for tag, ss, ds in (
            ("dst50x", (2.0, 0.5, 1.5), (50.0, 1.0, 1.0)),
            ("src50x", (50.0, 1.0, 1.0), (1.0, 1.0, 1.0)),
            ("src_ref", (-2.0, 0.5, 1.5), (1.0, 1.0, 1.0)),
        ):
            reset_scene()
            src = make_armature("Src", [("MCH_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 90.0)])
            dst = make_armature("Dst", [("DEF_diag", (0.0, 0.0, 0.0), (0.5, 0.7, 0.5), None, 0.0)])
            src.scale = ss
            src.rotation_euler = (0.2, -0.3, 0.6)
            dst.scale = ds
            dst.rotation_euler = (-0.1, 0.25, -0.4)
            bpy.context.view_layer.update()
            s = base_settings(src)
            s.constraint_type = 'COPY_TRANSFORMS'
            s.compensate_rest_offset = True
            activate(dst, pose=True)
            res_ct = bpy.ops.actd.apply_transforms()
            err_ct = errore_locale_gradi_7c(dst, "DEF_diag", 1)
            check("7c.5 CT %s FINISHED" % tag, res_ct == {'FINISHED'}, res_ct)
            check("7c.5 CT %s < 0.1 deg" % tag, err_ct < SOGLIA_REST, err_ct)

        # 7c.6 - KEEP + UPDATE cambio source_object non ruba l'helper di un'altra armatura
        reset_scene()
        src1 = make_armature("Src1", [("MCH_a", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 90.0)])
        src2 = make_armature("Src2", [("MCH_a", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 90.0)])
        dst1 = make_armature("Dst1", [("DEF_a", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 0.0)])
        dst2 = make_armature("Dst2", [("DEF_a", (0.0, 0.0, 0.0), (0.0, 1.0, 0.0), None, 45.0)])
        s = base_settings(src1)
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        activate(dst1, pose=True)
        bpy.ops.actd.apply_transforms()
        s.source_object = src2
        activate(dst2, pose=True)
        bpy.ops.actd.apply_transforms()
        dst2_helper = dst2.pose.bones["DEF_a"].constraints[0].subtarget
        s.update_mode = 'UPDATE'
        activate(dst1, pose=True)
        res_upd = bpy.ops.actd.apply_transforms()
        dst1_helper = dst1.pose.bones["DEF_a"].constraints[0].subtarget
        err_dst2 = errore_locale_gradi_7c(dst2, "DEF_a", 1)
        check("7c.6 UPDATE cambio source_object FINISHED", res_upd == {'FINISHED'}, res_upd)
        check("7c.6 Dst1 crea nuovo helper _01 invece di rubare quello di Dst2",
              dst1_helper != dst2_helper and dst1_helper.endswith("_01"),
              (dst1_helper, dst2_helper))
        check("7c.6 posa di rest di Dst2 preservata (< 0.1 deg)",
              err_dst2 < SOGLIA_REST, err_dst2)

        # 7c.7 - learn_pattern su constraint agganciato ad helper ACTD_REST_*
        s.source_token = "WRONG_"
        s.dest_token = "WRONG_"
        for pb in dst1.pose.bones:
            set_osso_selezionato(pb, True)
        dst1.data.bones.active = dst1.data.bones["DEF_a"]
        res_learn = bpy.ops.actd.learn_pattern()
        check("7c.7 learn_pattern su helper FINISHED", res_learn == {'FINISHED'}, res_learn)
        check("7c.7 learn_pattern risolve token logici MCH_/DEF_",
              s.source_token == "MCH_" and s.dest_token == "DEF_",
              (s.source_token, s.dest_token))

        # 7c.8 - Avviso se compensate_rest_offset=True con target_space='LOCAL'
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        s.target_space = 'LOCAL'
        activate(dst, pose=True)
        bpy.ops.actd.apply_transforms()
        check("7c.8 avviso spazio target LOCAL con compensazione",
              "non trasmette l'animazione" in s.preview_report,
              s.preview_report)
        s.target_space = 'WORLD'

        # 7c.9 - KEEP + avoid_duplicates + helper manuale gia' agganciato all'helper
        reset_scene()
        src, dst = crea_rig()
        s = settings()
        s.constraint_type = 'COPY_TRANSFORMS'
        s.compensate_rest_offset = True
        activate(dst, pose=True)
        bpy.ops.actd.apply_transforms()
        bpy.ops.actd.convert_to_manual()
        # Con manuale che punta gia' all'helper, un ri-apply con avoid_duplicates non deve
        # lasciare helper orfani se salta la creazione.
        helpers_before = nomi_helper(src)
        s.existing_mode = 'KEEP'
        s.avoid_duplicates = True
        res_dup = bpy.ops.actd.apply_transforms()
        check("7c.9 apply con manuale esistente FINISHED", res_dup == {'FINISHED'}, res_dup)
        # Se ha creato nuovi constraint li ha marcati, nessun helper orfano non referenziato
        orphans = [
            h for h in nomi_helper(src)
            if not addon._is_rest_helper_referenced(src, h)
        ]
        check("7c.9 nessun helper orfano non referenziato dopo apply",
              orphans == [], (orphans, helpers_before, nomi_helper(src)))
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[7c] eccezione")

    # -----------------------------------------------------------------------
    print("\n[7d] Caso reale: Mixamo -> Rigify multi-catena + mesh skinnata + glTF", flush=True)
    try:
        disponibile, _abilitato = abilita_gltf()
        reset_scene()
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = 10
        mix_defs = [
            ("mixamorig:Hips", (0.0, 0.0, 1.0), (0.0, 0.0, 1.2), None, 0.0),
            ("mixamorig:Spine", (0.0, 0.0, 1.2), (0.0, 0.0, 1.5), "mixamorig:Hips", 90.0),
            ("mixamorig:Neck", (0.0, 0.0, 1.5), (0.0, 0.0, 1.65), "mixamorig:Spine", 45.0),
            ("mixamorig:Head", (0.0, 0.0, 1.65), (0.0, 0.0, 1.85), "mixamorig:Neck", 0.0),
            ("mixamorig:LeftShoulder", (0.05, 0.0, 1.5), (0.2, 0.0, 1.5), "mixamorig:Spine", 180.0),
            ("mixamorig:LeftArm", (0.2, 0.0, 1.5), (0.5, 0.0, 1.5), "mixamorig:LeftShoulder", 90.0),
            ("mixamorig:LeftForeArm", (0.5, 0.0, 1.5), (0.8, 0.0, 1.5), "mixamorig:LeftArm", 90.0),
            ("mixamorig:LeftHand", (0.8, 0.0, 1.5), (0.95, 0.0, 1.5), "mixamorig:LeftForeArm", 180.0),
            ("mixamorig:LeftUpLeg", (0.1, 0.0, 1.0), (0.1, 0.0, 0.55), "mixamorig:Hips", 90.0),
            ("mixamorig:LeftLeg", (0.1, 0.0, 0.55), (0.1, 0.0, 0.1), "mixamorig:LeftUpLeg", 90.0),
            ("mixamorig:LeftFoot", (0.1, 0.0, 0.1), (0.1, -0.15, 0.0), "mixamorig:LeftLeg", 0.0),
            ("mixamorig:RightArm", (-0.2, 0.0, 1.5), (-0.5, 0.0, 1.5), "mixamorig:Spine", -90.0),
        ]
        rig_defs = [
            ("DEF-spine", (0.0, 0.0, 1.0), (0.0, 0.0, 1.2), None, 0.0),
            ("DEF-spine.001", (0.0, 0.0, 1.2), (0.0, 0.0, 1.5), "DEF-spine", 0.0),
            ("DEF-neck", (0.0, 0.0, 1.5), (0.0, 0.0, 1.65), "DEF-spine.001", 0.0),
            ("DEF-head", (0.0, 0.0, 1.65), (0.0, 0.0, 1.85), "DEF-neck", 0.0),
            ("DEF-shoulder.L", (0.05, 0.0, 1.5), (0.2, 0.0, 1.5), "DEF-spine.001", 0.0),
            ("DEF-upper_arm.L", (0.2, 0.0, 1.5), (0.5, 0.0, 1.5), "DEF-shoulder.L", 0.0),
            ("DEF-forearm.L", (0.5, 0.0, 1.5), (0.8, 0.0, 1.5), "DEF-upper_arm.L", 0.0),
            ("DEF-hand.L", (0.8, 0.0, 1.5), (0.95, 0.0, 1.5), "DEF-forearm.L", 0.0),
            ("DEF-thigh.L", (0.1, 0.0, 1.0), (0.1, 0.0, 0.55), "DEF-spine", 0.0),
            ("DEF-shin.L", (0.1, 0.0, 0.55), (0.1, 0.0, 0.1), "DEF-thigh.L", 0.0),
            ("DEF-foot.L", (0.1, 0.0, 0.1), (0.1, -0.15, 0.0), "DEF-shin.L", 0.0),
            ("DEF-upper_arm.R", (-0.2, 0.0, 1.5), (-0.5, 0.0, 1.5), "DEF-spine.001", 0.0),
        ]
        src_m = make_armature("MixamoSrc", mix_defs)
        dst_r = make_armature("RigifyDst", rig_defs)
        src_m.scale = (1.5, 1.5, 1.5)
        bpy.context.view_layer.update()

        # Modi di rotazione misti su destinazione
        dst_r.pose.bones["DEF-spine.001"].rotation_mode = 'XYZ'
        dst_r.pose.bones["DEF-upper_arm.L"].rotation_mode = 'AXIS_ANGLE'

        # Mesh skinnata su RigifyDst (tutti i vertici appartengono a facce reali)
        mesh_data = bpy.data.meshes.new("HumanMesh")
        mesh_data.from_pydata(
            [(0.0, 0.0, 1.0), (0.2, 0.0, 1.0), (0.2, 0.0, 1.5), (0.0, 0.0, 1.5),
             (0.5, 0.0, 1.5), (0.8, 0.0, 1.4), (0.1, 0.0, 0.55), (-0.5, 0.0, 1.5)],
            [],
            [(0, 1, 2, 3), (2, 4, 5, 3), (0, 1, 6, 3), (3, 2, 7, 0)],
        )
        mesh_obj = bpy.data.objects.new("HumanMesh", mesh_data)
        bpy.context.scene.collection.objects.link(mesh_obj)
        for bn, vids in (
            ("DEF-spine", [0, 1]), ("DEF-spine.001", [2, 3]),
            ("DEF-upper_arm.L", [4]), ("DEF-forearm.L", [5]),
            ("DEF-thigh.L", [6]), ("DEF-upper_arm.R", [7]),
        ):
            vg = mesh_obj.vertex_groups.new(name=bn)
            vg.add(vids, 1.0, 'REPLACE')
        mod = mesh_obj.modifiers.new("Armature", 'ARMATURE')
        mod.object = dst_r
        mesh_obj.parent = dst_r

        # Animazione su MixamoSrc
        anima_ossa(src_m, ["mixamorig:Spine", "mixamorig:LeftArm", "mixamorig:LeftUpLeg"], FRAMES)

        def eval_verts_world(mobj, frame):
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            ev_m = mobj.evaluated_get(deps)
            me = ev_m.to_mesh()
            pts = sorted(
                ((ev_m.matrix_world @ v.co).x, (ev_m.matrix_world @ v.co).y,
                 (ev_m.matrix_world @ v.co).z)
                for v in me.vertices
            )
            ev_m.to_mesh_clear()
            return pts

        def eval_heads_world(arm, frame):
            ev = oggetto_eval(arm, frame)
            return {
                d[0]: (ev.matrix_world @ ev.pose.bones[d[0]].matrix).translation.copy()
                for d in rig_defs
            }

        s = settings()
        s.source_object = src_m
        s.mapping_profile = 'MIXAMO'
        s.mapping_profile_json = ""
        s.source_token = "MCH_"
        s.dest_token = "DEF_"
        s.constraint_type = 'COPY_ROTATION'
        s.compensate_rest_offset = True
        s.existing_mode = 'REPLACE'
        activate(dst_r, pose=True)
        res_m_app = bpy.ops.actd.apply_transforms()
        check("7d Mixamo->Rigify apply FINISHED", res_m_app == {'FINISHED'}, res_m_app)
        check("7d tutte le 12 ossa Rigify ricevono constraint",
              somma_constraint(dst_r) == 12, somma_constraint(dst_r))
        check("7d 12 ossa helper create su MixamoSrc",
              len(nomi_helper(src_m)) == 12, len(nomi_helper(src_m)))
        rest_err_12 = max(delta_rest_gradi(dst_r, d[0], 1) for d in rig_defs)
        check("7d posa di rest Mixamo->Rigify compensata (< 0.1 deg)",
              rest_err_12 < SOGLIA_REST, rest_err_12)

        dst_names_12 = [d[0] for d in rig_defs]
        ref_12 = riferimento(dst_r, dst_names_12, FRAMES)
        ref_verts = {f: eval_verts_world(mesh_obj, f) for f in FRAMES}
        ref_heads = {f: eval_heads_world(dst_r, f) for f in FRAMES}
        res_prep_12 = bpy.ops.actd.export_prep()
        check("7d export_prep FINISHED", res_prep_12 == {'FINISHED'}, res_prep_12)
        dmax_prep = max_delta_roundtrip(dst_r, ref_12)
        check("7d tutti i 12 constraint mutati e posa post-bake intatta (<1e-4)",
              all(pb.constraints[0].mute for pb in dst_r.pose.bones)
              and dmax_prep < SOGLIA_GLTF, dmax_prep)

        glb_real = os.path.join(tmpdir, "humanoid_real.glb")
        activate(dst_r)
        mesh_obj.select_set(True)
        # export_anim_single_armature=False: con il default True l'export
        # glTF di Blender 4.2, esportando una sola armatura, raccoglie TUTTE
        # le azioni armatura del file (anche quella della sorgente Mixamo,
        # i cui canali non esistono nella destinazione): elaborando l'azione
        # estranea per prima (ordine alfabetico) reimposta la posa prima del
        # campionamento e il GLB risulta con animazione di rest. Con False
        # si esporta solo l'azione attiva (il bake di export_prep), su ogni
        # versione. Su 5.x il comportamento di default e' gia' corretto.
        res_gexp = bpy.ops.export_scene.gltf(
            filepath=glb_real, export_format='GLB', use_selection=True,
            export_animations=True, export_animation_mode='ACTIVE_ACTIONS',
            export_anim_single_armature=False,
        )
        check("7d export GLB con mesh skinnata FINISHED", res_gexp == {'FINISHED'}, res_gexp)
        reset_scene()
        res_gimp = bpy.ops.import_scene.gltf(filepath=glb_real)
        check("7d reimport GLB FINISHED", res_gimp == {'FINISHED'}, res_gimp)
        reimp_arms = armature_in_scena()
        reimp_mesh = bpy.data.objects.get("HumanMesh")
        check("7d armatura e mesh skinnata presenti dopo reimport",
              len(reimp_arms) == 1 and reimp_mesh is not None and reimp_mesh.type == 'MESH',
              (len(reimp_arms), [o.name for o in bpy.context.scene.objects]))
        dmax_heads = max(
            (eval_heads_world(reimp_arms[0], f)[b] - ref_heads[f][b]).length
            for f in FRAMES for b in dst_names_12
        ) if reimp_arms else 999.0
        def max_vert_hausdorff(pts_a, pts_b):
            return max(
                max(min(math.sqrt(sum((a[k] - b[k]) ** 2 for k in range(3))) for b in pts_b) for a in pts_a),
                max(min(math.sqrt(sum((a[k] - b[k]) ** 2 for k in range(3))) for a in pts_a) for b in pts_b),
            )

        dmax_verts = max(
            max_vert_hausdorff(eval_verts_world(reimp_mesh, f), ref_verts[f])
            for f in FRAMES
        ) if reimp_mesh is not None else 999.0
        check("7d round-trip GLB posizioni ossa e vertici skinnati < 1e-4",
              dmax_heads < SOGLIA_GLTF and dmax_verts < SOGLIA_GLTF,
              (dmax_heads, dmax_verts))
        s.mapping_profile = 'NONE'
    except Exception:
        import traceback
        traceback.print_exc()
        FAIL.append("[7d] eccezione")

# -----------------------------------------------------------------------
print("\n[8] Pulizia file temporanei", flush=True)
check("directory temporanea rimossa dal context manager",
      not os.path.exists(tmpdir), tmpdir)

print("\n===== RIEPILOGO TEST REST ALIGN =====" , flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
