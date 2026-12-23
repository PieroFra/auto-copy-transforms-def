# -*- coding: utf-8 -*-
"""Test headless dei profili di mappatura per ecosistemi (v1.7.0, milestone M2).

Copre: registrazione e default di `mapping_profile`, percorso storico 'NONE'
intatto, mappatura a tre stadi (coppie JSON esplicite, chiave normalizzata,
chiave canonica di ecosistema) per Mixamo -> Rigify DEF, UE5 Mannequin -> VRM e
Auto-Rig Pro -> UE5, sicurezza del rilevamento del lato, round-trip del profilo
JSON (serialize, parse con validazione, operatori di export/import, anteprima
aggiornata), apply end-to-end con constraint reali e le etichette IT/EN.
"""

import json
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
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for arm in list(bpy.data.armatures):
        bpy.data.armatures.remove(arm)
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


def scenario(src_bones, dst_bones, src_token="", dst_token="", profile="MIXAMO",
             raw_json="", resolve_ambiguous=False, same_rig=False):
    """Prepara il rig e le impostazioni del profilo, poi calcola la mappatura.

    Con `same_rig` i due elenchi di ossa convivono in una sola armatura e la
    sorgente resta la destinazione (percorso storico a token/regex).
    """
    reset_scene()
    if same_rig:
        rig = make_armature("Rig", list(src_bones) + list(dst_bones))
        src = dst = rig
    else:
        src = make_armature("Src", src_bones)
        dst = make_armature("Dst", dst_bones)
    s = settings()
    s.source_token = src_token
    s.dest_token = dst_token
    s.source_token_type = 'PREFIX'
    s.dest_token_type = 'PREFIX'
    s.custom_pattern = ""
    s.use_regex = False
    s.source_object = None if same_rig else src
    s.mapping_profile = profile
    s.mapping_profile_json = raw_json
    s.resolve_ambiguous = resolve_ambiguous
    return src, dst, addon.compute_mapping(dst, s)


def coppie(results):
    """Solo le coppie risolte, come dizionario sorgente -> destinazione."""
    return {r.source: r.dest for r in results if r.status in ('match', 'resolved')}


def stati(results):
    """Stato di ogni osso sorgente, per diagnosticare ambigue e senza match."""
    return {r.source: r.status for r in results if r.source}


def incroci(pairs):
    """Coppie che incrociano il lato: sorgente Left verso destinazione .R e via."""
    trovati = []
    for sorgente, destinazione in sorted(pairs.items()):
        lato_src = 'L' if 'Left' in sorgente else ('R' if 'Right' in sorgente else None)
        lato_dst = 'L' if destinazione.endswith('.L') else (
            'R' if destinazione.endswith('.R') else None)
        if lato_src and lato_dst and lato_src != lato_dst:
            trovati.append((sorgente, destinazione))
    return trovati


MIXAMO_SRC = [
    "mixamorig:Hips", "mixamorig:Spine",
    "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
    "mixamorig:LeftUpLeg", "mixamorig:LeftLeg", "mixamorig:LeftFoot",
    "mixamorig:LeftToeBase", "mixamorig:LeftHandThumb1",
    "mixamorig:RightArm", "mixamorig:RightUpLeg",
]
RIGIFY_DST = [
    "DEF-spine", "DEF-spine.001", "DEF-spine.002",
    "DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L",
    "DEF-thigh.L", "DEF-shin.L", "DEF-foot.L", "DEF-toe.L",
    "DEF-thumb.01.L", "DEF-upper_arm.R", "DEF-thigh.R",
]
# Attese della convenzione Rigify DEF: 'spine' e' il primo osso della catena
# (le anche), quindi le anche Mixamo finiscono li' e la spina slitta su .001.
ATTESE_MIXAMO = {
    "mixamorig:Hips": "DEF-spine",
    "mixamorig:Spine": "DEF-spine.001",
    "mixamorig:LeftArm": "DEF-upper_arm.L",
    "mixamorig:LeftForeArm": "DEF-forearm.L",
    "mixamorig:LeftHand": "DEF-hand.L",
    "mixamorig:LeftUpLeg": "DEF-thigh.L",
    "mixamorig:LeftLeg": "DEF-shin.L",
    "mixamorig:LeftFoot": "DEF-foot.L",
    "mixamorig:LeftToeBase": "DEF-toe.L",
    "mixamorig:LeftHandThumb1": "DEF-thumb.01.L",
    "mixamorig:RightArm": "DEF-upper_arm.R",
}

UE5_SRC = ["pelvis", "clavicle_l", "upperarm_l", "lowerarm_l",
           "thigh_l", "calf_l", "ball_l"]
VRM_DST = ["J_Bip_C_Hips", "J_Bip_L_Shoulder", "J_Bip_L_UpperArm",
           "J_Bip_L_LowerArm", "J_Bip_L_UpperLeg", "J_Bip_L_LowerLeg",
           "J_Bip_L_ToeBase"]
ATTESE_VRM = {
    "pelvis": "J_Bip_C_Hips",
    "clavicle_l": "J_Bip_L_Shoulder",
    "upperarm_l": "J_Bip_L_UpperArm",
    "lowerarm_l": "J_Bip_L_LowerArm",
    "thigh_l": "J_Bip_L_UpperLeg",
    "calf_l": "J_Bip_L_LowerLeg",
    "ball_l": "J_Bip_L_ToeBase",
}

ARP_SRC = ["DEF_Pelvis", "DEF_UpperArm.L", "DEF_ForeArm.L",
           "DEF_Leg.L", "DEF_ForeLeg.L"]
UE5_DST = ["pelvis", "upperarm_l", "lowerarm_l", "thigh_l", "calf_l"]
ATTESE_ARP = {
    "DEF_Pelvis": "pelvis",
    "DEF_UpperArm.L": "upperarm_l",
    "DEF_ForeArm.L": "lowerarm_l",
    "DEF_Leg.L": "thigh_l",
    "DEF_ForeLeg.L": "calf_l",
}

print("===== TEST PROFILI DI MAPPATURA (v1.7.0, M2) =====", flush=True)

# ---------------------------------------------------------------------------
print("\n[1] Registrazione e default", flush=True)
try:
    addon.register()
    check("register() senza errori", hasattr(bpy.context.scene, "actd_settings"))
    s = settings()
    check("default mapping_profile e' 'NONE'", s.mapping_profile == 'NONE',
          s.mapping_profile)
    check("default mapping_profile_json e' vuoto", s.mapping_profile_json == "",
          s.mapping_profile_json)
    check("operatore export_mapping_profile registrato",
          hasattr(bpy.types, "ACTD_OT_export_mapping_profile"))
    check("operatore import_mapping_profile registrato",
          hasattr(bpy.types, "ACTD_OT_import_mapping_profile"))
    check("le due classi sono elencate in addon._classes",
          addon.ACTD_OT_export_mapping_profile in addon._classes
          and addon.ACTD_OT_import_mapping_profile in addon._classes)
    profili = [voce[0] for voce in addon.MAPPING_PROFILE_ITEMS]
    check("sette profili esposti (NONE, AUTO + cinque ecosistemi)",
          profili == ['NONE', 'AUTO', 'MIXAMO', 'UE5_MANNEQUIN', 'RIGIFY_DEF',
                      'VRM_BIP', 'AUTO_RIG_PRO'], profili)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[2] Default 'NONE': percorso storico a token/regex intatto", flush=True)
try:
    _src, _dst, risultati = scenario(MIXAMO_SRC, RIGIFY_DST, profile='NONE')
    check("NONE: Mixamo -> Rigify DEF non produce alcuna coppia",
          len(coppie(risultati)) == 0, coppie(risultati))
    check("NONE: l'osso Mixamo resta 'unmatched_src'",
          stati(risultati).get("mixamorig:Hips") == 'unmatched_src',
          stati(risultati).get("mixamorig:Hips"))

    _src, _dst, risultati = scenario(
        ["MCH_arm.L", "MCH_arm.R"], ["DEF_arm.L", "DEF_arm.R"],
        src_token="MCH_", dst_token="DEF_", profile='NONE', same_rig=True)
    check("NONE: MCH_arm.L -> DEF_arm.L mappato come prima",
          coppie(risultati).get("MCH_arm.L") == "DEF_arm.L", coppie(risultati))
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[3] Mixamo -> Rigify DEF con 'MIXAMO' e 'AUTO'", flush=True)
try:
    _src, _dst, risultati = scenario(MIXAMO_SRC, RIGIFY_DST, profile='MIXAMO')
    trovate = coppie(risultati)
    for sorgente, attesa in ATTESE_MIXAMO.items():
        check("MIXAMO: %s -> %s" % (sorgente, attesa),
              trovate.get(sorgente) == attesa, (sorgente, trovate.get(sorgente)))
    check("MIXAMO: nessuna coppia incrocia il lato L/R",
          incroci(trovate) == [], incroci(trovate))
    check("MIXAMO: LeftArm non finisce su DEF-upper_arm.R",
          trovate.get("mixamorig:LeftArm") != "DEF-upper_arm.R",
          trovate.get("mixamorig:LeftArm"))

    _src, _dst, risultati_auto = scenario(MIXAMO_SRC, RIGIFY_DST, profile='AUTO')
    attese_auto = {k: coppie(risultati_auto).get(k) for k in ATTESE_MIXAMO}
    check("AUTO: riconosce il rig Mixamo e produce le stesse coppie",
          attese_auto == ATTESE_MIXAMO,
          {k: (ATTESE_MIXAMO[k], attese_auto[k])
           for k in ATTESE_MIXAMO if attese_auto[k] != ATTESE_MIXAMO[k]})
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[4] UE5 Mannequin -> VRM con 'UE5_MANNEQUIN' e 'VRM_BIP'", flush=True)
try:
    _src, _dst, risultati = scenario(UE5_SRC, VRM_DST, profile='UE5_MANNEQUIN')
    trovate = coppie(risultati)
    for sorgente, attesa in ATTESE_VRM.items():
        check("UE5_MANNEQUIN: %s -> %s" % (sorgente, attesa),
              trovate.get(sorgente) == attesa, (sorgente, trovate.get(sorgente)))

    _src, _dst, risultati_vrm = scenario(UE5_SRC, VRM_DST, profile='VRM_BIP')
    attese_vrm = {k: coppie(risultati_vrm).get(k) for k in ATTESE_VRM}
    check("VRM_BIP: stessa tabella di UE5_MANNEQUIN",
          attese_vrm == ATTESE_VRM,
          {k: (ATTESE_VRM[k], attese_vrm[k])
           for k in ATTESE_VRM if attese_vrm[k] != ATTESE_VRM[k]})
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[5] Auto-Rig Pro -> UE5 con 'AUTO_RIG_PRO'", flush=True)
try:
    _src, _dst, risultati = scenario(ARP_SRC, UE5_DST, profile='AUTO_RIG_PRO')
    trovate = coppie(risultati)
    for sorgente, attesa in ATTESE_ARP.items():
        check("AUTO_RIG_PRO: %s -> %s" % (sorgente, attesa),
              trovate.get(sorgente) == attesa, (sorgente, trovate.get(sorgente)))
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[6] Sicurezza del rilevamento del lato", flush=True)
try:
    # La 'L' iniziale di Leg/LowerArm/Little e quella interna di Clavicle,
    # Pelvis e Middle non sono marcatori di lato: solo "_L"/".L"/"Left" lo sono.
    ambigui = {}
    for nome in ("Leg", "LowerArm", "Clavicle", "Pelvis", "Little", "Middle"):
        chiave, lato = addon._ecosystem_core_and_side(nome, 'AUTO')
        if lato is not None:
            ambigui[nome] = (chiave, lato)
    check("nessun falso lato in Leg, LowerArm, Clavicle, Pelvis, Little, Middle",
          ambigui == {}, ambigui)
    check("il marcatore vero resta riconosciuto (LeftHand -> mano sinistra)",
          addon._ecosystem_core_and_side("mixamorig:LeftHand", 'AUTO')
          == ('hand', 'L'),
          addon._ecosystem_core_and_side("mixamorig:LeftHand", 'AUTO'))
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[7] Priorita' dei tre stadi e conflitti simmetrici", flush=True)
try:
    # Stadio 1: la coppia esplicita del JSON vince sulle euristiche degli altri.
    profilo_json = json.dumps({
        "schema_version": 1,
        "profile": "MIXAMO",
        "pairs": [{"source": "mixamorig:LeftArm", "dest": "DEF-custom"}],
    })
    _src, _dst, risultati = scenario(
        ["mixamorig:LeftArm"], ["DEF-custom", "DEF-upper_arm.L"],
        profile='MIXAMO', raw_json=profilo_json)
    prima = [(r.source, r.dest, r.status, r.note) for r in risultati
             if r.source == "mixamorig:LeftArm"]
    check("stadio 1: la coppia JSON vince sull'alias canonico",
          prima and prima[0][1] == "DEF-custom" and prima[0][3] == "JSON profile",
          prima)

    # Stadio 2: la chiave normalizzata esatta vince sull'alias di ecosistema.
    # "mixamorig:Arm.L" ha core 'arm' come "DEF-arm.L", mentre lo stadio 3
    # vedrebbe due candidati canonici 'upper_arm' e resterebbe ambiguo.
    _src, _dst, risultati = scenario(
        ["mixamorig:Arm.L"], ["DEF-arm.L", "DEF-upper_arm.L"],
        src_token="mixamorig:", dst_token="DEF-", profile='MIXAMO')
    seconda = [(r.source, r.dest, r.status) for r in risultati
               if r.source == "mixamorig:Arm.L"]
    check("stadio 2: la chiave normalizzata vince sull'alias canonico",
          seconda and seconda[0][1] == "DEF-arm.L" and seconda[0][2] == 'match',
          seconda)

    # Stadio 3: due sorgenti che puntano alla stessa destinazione.
    _src, _dst, risultati = scenario(
        ["pelvis", "DEF_Pelvis"], ["J_Bip_C_Hips"], profile='AUTO',
        resolve_ambiguous=False)
    esiti = stati(risultati)
    check("stadio 3: destinazione contesa da due sorgenti -> 'ambiguous'",
          esiti.get("pelvis") == 'ambiguous'
          and esiti.get("DEF_Pelvis") == 'ambiguous',
          esiti)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[8] Round-trip del profilo JSON ed errori di schema", flush=True)
try:
    def rifiutato(testo):
        try:
            addon.parse_mapping_profile_json(testo)
        except ValueError:
            return True
        return False

    casi_non_validi = {
        "vuoto": "",
        "json rotto": "{non json",
        "schema_version errato": '{"schema_version": 2, "pairs": []}',
        "non oggetto": "[]",
    }
    esiti = {chiave: rifiutato(testo) for chiave, testo in casi_non_validi.items()}
    check("parse_mapping_profile_json rifiuta i payload non validi",
          all(esiti.values()), esiti)

    valido = addon.parse_mapping_profile_json(json.dumps({
        "schema_version": 1,
        "profile": "MIXAMO",
        "pairs": [
            {"source": "mixamorig:Hips", "dest": "pelvis"},
            {"source": "", "dest": "scartata"},
        ],
    }))
    ignoto = addon.parse_mapping_profile_json(json.dumps({
        "schema_version": 1, "profile": "SCONOSCIUTO", "pairs": [],
    }))
    check("parse_mapping_profile_json accetta lo schema 1 e degrada il profilo",
          valido == {"schema_version": 1, "profile": "MIXAMO",
                     "pairs": [{"source": "mixamorig:Hips", "dest": "pelvis"}]}
          and ignoto["profile"] == 'AUTO',
          (valido, ignoto["profile"]))

    _src, dst, risultati = scenario(
        ["mixamorig:Hips", "mixamorig:LeftArm", "mixamorig:LeftUpLeg",
         "mixamorig:LeftLeg"],
        ["pelvis", "upperarm_l", "thigh_l", "calf_l"], profile='MIXAMO')
    coppie_apply = coppie(risultati)
    serializzato = addon.serialize_mapping_profile(dst, settings(), risultati)
    check("serialize_mapping_profile scrive schema 1 e solo le coppie risolte",
          serializzato.get("schema_version") == 1
          and serializzato.get("profile") == 'MIXAMO'
          and serializzato.get("armature") == dst.name
          and {c["source"]: c["dest"] for c in serializzato.get("pairs", [])}
          == coppie_apply,
          serializzato)

    with tempfile.TemporaryDirectory(prefix="actd_profilo_") as tmpdir:
        percorso = os.path.join(tmpdir, "profilo.json")
        activate(dst, pose=True)
        res_exp = bpy.ops.actd.export_mapping_profile(filepath=percorso)
        with open(percorso, "r", encoding="utf-8") as handle:
            scritto = json.load(handle)
        check("export_mapping_profile scrive il file schema 1 con le coppie",
              res_exp == {'FINISHED'}
              and os.path.isfile(percorso)
              and scritto.get("schema_version") == 1
              and scritto.get("profile") == 'MIXAMO'
              and len(scritto.get("pairs", [])) == len(coppie_apply),
              (res_exp, scritto))

        s = settings()
        s.mapping_profile = 'NONE'
        s.mapping_profile_json = ""
        addon._clear_collection(s.preview_items)
        res_imp = bpy.ops.actd.import_mapping_profile(filepath=percorso)
        check("import_mapping_profile carica il profilo e il campo JSON",
              res_imp == {'FINISHED'}
              and s.mapping_profile == 'MIXAMO'
              and s.mapping_profile_json.strip().startswith("{"),
              (res_imp, s.mapping_profile, s.mapping_profile_json[:60]))
        voci = [(i.source_name, i.dest_name, i.status) for i in s.preview_items]
        check("import_mapping_profile aggiorna l'anteprima con le coppie",
              len(voci) > 0 and any(v[2] == 'match' for v in voci)
              and ("mixamorig:Hips", "pelvis", 'match') in voci, voci)

    # End-to-end: Mixamo -> UE5 Mannequin con constraint reali.
    _src, dst, _risultati = scenario(
        ["mixamorig:Hips", "mixamorig:LeftArm", "mixamorig:LeftUpLeg",
         "mixamorig:LeftLeg"],
        ["pelvis", "upperarm_l", "thigh_l", "calf_l"], profile='MIXAMO')
    activate(dst, pose=True)
    res_apply = bpy.ops.actd.apply_transforms()
    creati = {(pb.name, c.subtarget)
              for pb in dst.pose.bones for c in pb.constraints}
    attesi = {("pelvis", "mixamorig:Hips"),
              ("upperarm_l", "mixamorig:LeftArm"),
              ("thigh_l", "mixamorig:LeftUpLeg"),
              ("calf_l", "mixamorig:LeftLeg")}
    check("apply end-to-end Mixamo -> UE5 crea quattro constraint",
          res_apply == {'FINISHED'} and len(creati) == 4, (res_apply, creati))
    check("apply end-to-end: subtarget e target corretti",
          creati == attesi
          and all(c.target is _src
                  for pb in dst.pose.bones for c in pb.constraints),
          (creati, attesi))
    check("apply end-to-end: registro dei generati scritto",
          bool(addon._read_registry(dst)), addon._read_registry(dst))

    # Regressioni v1.7.1: token default MCH_/DEF_ + osso omonimo isolato + mixamorigN:
    _src, _dst, ris_stray = scenario(
        ["mixamorig:Hips", "mixamorig:LeftArm", "MCH_stray"],
        ["DEF-spine", "DEF-upper_arm.L", "DEF_stray"],
        src_token="MCH_", dst_token="DEF_", profile='MIXAMO')
    p_stray = coppie(ris_stray)
    check("MIXAMO cross-armature con MCH_/DEF_ di default non esclude le ossa Mixamo",
          p_stray.get("mixamorig:Hips") == "DEF-spine"
          and p_stray.get("mixamorig:LeftArm") == "DEF-upper_arm.L", p_stray)
    check("MIXAMO cross-armature conserva anche lo stadio 2 sui token",
          p_stray.get("MCH_stray") == "DEF_stray", p_stray)

    _src, _dst, ris_num = scenario(
        ["mixamorig1:Hips", "mixamorig2:LeftArm"],
        ["DEF-spine", "DEF-upper_arm.L"],
        profile='MIXAMO')
    p_num = coppie(ris_num)
    check("MIXAMO gestisce prefissi numerati mixamorig1:Hips",
          p_num.get("mixamorig1:Hips") == "DEF-spine", p_num)
    check("MIXAMO gestisce prefissi numerati mixamorig2:LeftArm",
          p_num.get("mixamorig2:LeftArm") == "DEF-upper_arm.L", p_num)
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n[9] Etichette IT/EN delle nuove voci", flush=True)
try:
    attese_en = {
        "Profilo": "Profile",
        "Esporta profilo": "Export profile",
        "Importa profilo": "Import profile",
        "Compensa assi rest": "Compensate rest axes",
    }
    lingua = bpy.context.preferences.view.language
    bpy.context.preferences.view.language = 'en_US'
    tradotte_en = {chiave: bpy.app.translations.pgettext(chiave, "UI")
                   for chiave in attese_en}
    check("le quattro etichette sono tradotte in inglese",
          tradotte_en == attese_en, tradotte_en)
    bpy.context.preferences.view.language = 'it_IT'
    tradotte_it = {chiave: bpy.app.translations.pgettext(chiave, "UI")
                   for chiave in attese_en}
    check("le quattro etichette restano in italiano",
          tradotte_it == {chiave: chiave for chiave in attese_en}, tradotte_it)
    bpy.context.preferences.view.language = lingua
except Exception:
    traceback.print_exc()
    FAIL.append("ECCEZIONE: " + traceback.format_exc().strip().splitlines()[-1])

# ---------------------------------------------------------------------------
print("\n===== RIEPILOGO TEST PROFILI DI MAPPATURA =====", flush=True)
print("Passati: %d" % len(OK), flush=True)
print("Falliti: %d" % len(FAIL), flush=True)
for f in FAIL:
    print("  - " + f, flush=True)
print("\nRISULTATO: passati=%d falliti=%d totale=%d" % (len(OK), len(FAIL), len(OK) + len(FAIL)), flush=True)
print("RISULTATO: " + ("FALLITO" if FAIL else "SUPERATO"), flush=True)
sys.exit(1 if FAIL else 0)
