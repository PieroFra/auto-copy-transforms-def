# --- inizio blocco generato dalla build (non modificare a mano) ---
# Importa i nomi dei moduli precedenti del pacchetto: nel monolite erano
# nello stesso spazio dei nomi, qui vanno riportati a mano.
import importlib as _actd_imp

_actd_prec = ("actd_header", "actd_i18n", "actd_tokens", "actd_registry", "actd_logic", "actd_properties", "actd_operators",)
for _actd_nome in _actd_prec:
    for _actd_k, _actd_v in vars(
            _actd_imp.import_module("." + _actd_nome, __package__)).items():
        if not _actd_k.startswith("__"):
            globals().setdefault(_actd_k, _actd_v)
del _actd_imp, _actd_prec, _actd_nome, _actd_k, _actd_v
# --- fine blocco generato dalla build ---

# =============================================================================
#  BAKE DEI CONSTRAINT GENERATI
# =============================================================================
from mathutils import Matrix  # matrici per il controllo dello shear
# I constraint Copy Transforms non si esportano in glTF/FBX: chi porta il rig
# in un motore deve trasformare il risultato dei constraint in keyframe.
# Questo modulo fa il bake dei SOLI constraint generati dall'addon (fonte:
# il registro), in due fasi:
#
#   1. RACCOLTA: per ogni frame legge la matrice visuale valutata dal
#      depsgraph (constraint attivi, nessuna scrittura: la lettura resta pura).
#   2. SCRITTURA: per ogni frame converte la matrice visuale in matrice
#      "basis-equivalent" (i canali locali dell'osso senza constraint) e
#      inserisce i keyframe su location/rotation/scale.
#
# La conversione visuale -> basis e' la stessa matematica gia' verificata per
# save_pose: osso radice ``rest⁻¹ @ eval``; osso figlio
# ``rest_rel⁻¹ @ (parent_eval⁻¹ @ eval)`` con
# ``rest_rel = parent_rest⁻¹ @ bone_rest``. Cosi' il keyframe riproduce la
# posa visuale ANCHE dopo che il constraint e' stato mutato o rimosso.


def _safe_inverted(mat):
    """Inversa della matrice con fallback sicuro su matrici singolari."""
    try:
        return mat.inverted()
    except ValueError:
        return mat.inverted_safe()


def _bake_basis_matrix(bone_rest, parent_rest, parent_eval, eval_mat):
    """Converte la matrice visuale in matrice basis-equivalent (locale).

    Funzione pura (nessun bpy): testabile senza scena. ``bone_rest`` e
    ``parent_rest`` sono le matrici rest in spazio armatura; ``parent_eval`` e
    ``eval_mat`` le matrici valutate nello stesso frame.
    """
    if parent_rest is None or parent_eval is None:
        return _safe_inverted(bone_rest) @ eval_mat
    rest_rel = _safe_inverted(parent_rest) @ bone_rest
    return _safe_inverted(rest_rel) @ (_safe_inverted(parent_eval) @ eval_mat)


def _bake_rotation_path(pose_bone):
    """Data path di rotazione coerente con rotation_mode dell'osso."""
    mode = getattr(pose_bone, "rotation_mode", 'QUATERNION')
    return {
        'QUATERNION': "rotation_quaternion",
        'XYZ': "rotation_euler",
        'XZY': "rotation_euler",
        'YXZ': "rotation_euler",
        'YZX': "rotation_euler",
        'ZXY': "rotation_euler",
        'ZYX': "rotation_euler",
        'AXIS_ANGLE': "rotation_axis_angle",
    }.get(mode, "rotation_quaternion")


def _bake_write_channels(pose_bone, basis_mat):
    """Scompone la matrice basis nei canali locali e li assegna all'osso.

    Ritorna ``(loc, quat, scale)`` gia' calcolati: il controllo dello shear
    riusa la stessa scomposizione senza rifarla.
    """
    loc, quat, scale = basis_mat.decompose()
    pose_bone.location = loc
    pose_bone.scale = scale
    mode = getattr(pose_bone, "rotation_mode", 'QUATERNION')
    if mode == 'AXIS_ANGLE':
        # Quirk Blender (verificato empiricamente su 5.2): il canale
        # rotation_axis_angle e' (angolo, x, y, z) — l'ANGOLO e' il primo
        # elemento, non l'ultimo (il roundtrip di Blender stesso scrive
        # Rz(90) come (1.5708, 0, 0, 1)).
        axis, angle = quat.to_axis_angle()
        pose_bone.rotation_axis_angle = (
            angle, axis.x, axis.y, axis.z,
        )
    elif mode == 'QUATERNION':
        pose_bone.rotation_quaternion = quat
    else:
        pose_bone.rotation_euler = quat.to_euler(mode)
    return loc, quat, scale


def _bake_frame_range(context, settings):
    """Range frame del bake: custom se richiesto, altrimenti quello di scena."""
    if settings.bake_use_custom_range:
        return int(settings.bake_frame_start), int(settings.bake_frame_end)
    scene = context.scene
    return int(scene.frame_start), int(scene.frame_end)


def _bake_target_bones(arm_obj, only_selected):
    """Pose bone da baked: chiavi del registro esistenti, filtrate opzionalmente."""
    pose_bones = []
    for bone_name in _read_registry(arm_obj):
        pose_bone = arm_obj.pose.bones.get(bone_name)
        if pose_bone is None:
            continue
        # Voce orfana (constraint cancellato a mano): niente keyframe inutili.
        if not _find_all_generated(arm_obj, pose_bone):
            continue
        if only_selected and not _is_pose_bone_selected(pose_bone):
            continue
        pose_bones.append(pose_bone)
    return pose_bones


def _bake_collect_matrices(context, arm_obj, pose_bones, frame_start, frame_end):
    """Fase 1: matrici valutate per ogni frame, senza scrivere nulla.

    Ritorna ``{frame: {nome_osso: matrice}}`` con, per ogni osso target, anche
    la matrice del padre valutata (serve alla conversione basis del figlio).
    """
    scene = context.scene
    parent_names = set()
    for pose_bone in pose_bones:
        anc = pose_bone.parent
        while anc is not None:
            if anc.name in parent_names:
                break
            parent_names.add(anc.name)
            anc = anc.parent

    per_frame = {}
    for frame in range(frame_start, frame_end + 1):
        scene.frame_set(frame)
        context.view_layer.update()
        deps = context.evaluated_depsgraph_get()
        eval_obj = arm_obj.evaluated_get(deps)
        mats = {}
        for pose_bone in pose_bones:
            mats[pose_bone.name] = (
                eval_obj.pose.bones[pose_bone.name].matrix.copy()
            )
        for parent_name in parent_names:
            eval_pb = eval_obj.pose.bones.get(parent_name)
            if eval_pb is not None:
                mats[parent_name] = eval_pb.matrix.copy()
        per_frame[frame] = mats
    return per_frame


def _bake_ha_shear(basis_mat, loc, quat, scale):
    """True se la matrice basis non e' rappresentabile come T/R/S (shear).

    ``decompose()`` butta via lo shear: con un padre scalato non in modo
    uniforme il risultato non riproduce la posa. Meglio saperlo e dirlo nel
    report che promettere fedelta' assoluta.
    """
    ricostruita = Matrix.LocRotScale(loc, quat, scale)
    return any(
        abs(basis_mat[i][j] - ricostruita[i][j]) > 1e-5
        for i in range(3) for j in range(3)
    )


# Soglia di uniformita' della scala: sotto questa differenza max-min la
# scala e' uniforme a tutti gli effetti pratici (stessa soglia usata dalla
# diagnostica pre-flight di diagnose_rig).
_SHEAR_SCALE_TOL = 1e-3

# Voci di dettaglio shear mostrate nei report prima della coda "e altri N".
_SHEAR_MAX_VOCI = 6


def _shear_padre_non_uniforme(armatura, nome_osso, per_frame=None):
    """Primo padre con scala valutata non uniforme nella catena dell'osso.

    Risale la catena parent del pose bone e restituisce
    ``(nome_padre, (sx, sy, sz))`` per il primo antenato con scala valutata
    non uniforme, altrimenti ``None``. Se ``per_frame`` e' fornito controlla
    tutti i frame gia' raccolti (evita di mancare scale non uniformi presenti
    solo su frame intermedi); altrimenti legge la matrice valutata corrente.
    """
    pose_bone = armatura.pose.bones.get(nome_osso)
    if pose_bone is None:
        return None
    eval_obj = None
    if per_frame is None:
        try:
            deps = bpy.context.evaluated_depsgraph_get()
            eval_obj = armatura.evaluated_get(deps)
        except Exception:
            eval_obj = armatura
    genitore = pose_bone.parent
    while genitore is not None:
        if per_frame:
            for frame in sorted(per_frame):
                matrice = per_frame[frame].get(genitore.name)
                if matrice is None:
                    continue
                scala = matrice.to_scale()
                if max(scala) - min(scala) > _SHEAR_SCALE_TOL:
                    return (genitore.name, (scala.x, scala.y, scala.z))
        else:
            eval_pb = eval_obj.pose.bones.get(genitore.name)
            matrice = eval_pb.matrix if eval_pb is not None else genitore.matrix
            scala = matrice.to_scale()
            if max(scala) - min(scala) > _SHEAR_SCALE_TOL:
                return (genitore.name, (scala.x, scala.y, scala.z))
        genitore = genitore.parent
    return None


def _shear_righe_report(shear_dettagli):
    """Righe di dettaglio shear per i report di bake_generated/export_prep.

    Una riga per voce con osso, padre responsabile e scala valutata
    (``osso (padre: nome, scala sx/sy/sz)``); oltre le prime 6 voci una coda
    esplicita ``e altri N`` invece del taglio silenzioso. Se il padre non e'
    determinabile (shear di altra origine) la riga lo dichiara.
    """
    righe = []
    for dettaglio in shear_dettagli[:_SHEAR_MAX_VOCI]:
        osso = dettaglio.get("osso", "")
        padre = dettaglio.get("padre", "")
        scala = dettaglio.get("scala")
        if padre and scala is not None:
            righe.append(
                "  %s (padre: %s, scala %.2f/%.2f/%.2f)"
                % (osso, padre, scala[0], scala[1], scala[2])
            )
        else:
            righe.append("  %s (padre non determinato)" % osso)
    eccedenza = len(shear_dettagli) - _SHEAR_MAX_VOCI
    if eccedenza > 0:
        righe.append("  e altri %d" % eccedenza)
    return righe


def _bake_write_keys(context, arm_obj, pose_bones, per_frame, frame_start, frame_end):
    """Fase 2: scrive i keyframe basis-equivalent sui canali degli ossi target.

    Ritorna ``(keyframe_scritti, nomi_ossa_con_shear)``.
    """
    scene = context.scene
    inserted = 0
    con_shear = []
    for frame in range(frame_start, frame_end + 1):
        scene.frame_set(frame)
        mats = per_frame[frame]
        for pose_bone in pose_bones:
            bone = arm_obj.data.bones[pose_bone.name]
            parent = bone.parent
            if parent is None:
                parent_rest = None
                parent_eval = None
            else:
                parent_rest = parent.matrix_local
                parent_eval = mats.get(parent.name)
            basis = _bake_basis_matrix(
                bone.matrix_local, parent_rest, parent_eval,
                mats[pose_bone.name],
            )
            loc, quat, scale = _bake_write_channels(pose_bone, basis)
            if _bake_ha_shear(basis, loc, quat, scale):
                if pose_bone.name not in con_shear:
                    con_shear.append(pose_bone.name)
            for path in ("location", _bake_rotation_path(pose_bone), "scale"):
                if pose_bone.keyframe_insert(data_path=path):
                    inserted += 1
    return inserted, con_shear


def _bake_backup_rows(arm_obj, pose_bones):
    """Righe di backup dei constraint generati che stanno per essere rimossi.

    Stesso schema dell'export JSON (e del backup REPLACE), con il marcatore
    ``generato`` e il timestamp di rilevazione. La sorgente si legge dal
    registro (l'osso logico della coppia, es. ``MCH_a``) invece che dal
    subtarget del constraint, che con la compensazione degli assi di rest punta
    all'helper ``ACTD_REST_*``: senza la voce di registro il ripristino non
    saprebbe piu' quale osso ricreare.
    """
    rows = []
    stamp = datetime.now().isoformat(timespec="seconds")
    for pose_bone in pose_bones:
        for con in _find_all_generated(arm_obj, pose_bone):
            target = getattr(con, "target", None)
            reg_entry = _registry_entry(arm_obj, pose_bone, con.name)
            row = {
                "armatura": arm_obj.name,
                "osso": pose_bone.name,
                "constraint": con.name,
                "tipo": con.type,
                "sorgente": (
                    reg_entry.get("bone") or getattr(con, "subtarget", "")
                ),
                "target_object": target.name if target is not None else "",
                "influenza": "%.3f" % con.influence,
                "mix_mode": getattr(con, "mix_mode", ""),
                "spazi": "%s/%s" % (
                    getattr(con, "target_space", ""),
                    getattr(con, "owner_space", ""),
                ),
                "stato": "muto" if con.mute else "attivo",
                "posizione": pose_bone.constraints.find(con.name),
                "generato": True,
                "timestamp": stamp,
            }
            # Schema esteso (M6): proprieta' aggiuntive supportate dal tipo di
            # constraint, cosi' il restore dopo bake REMOVE le ripristina come
            # nel backup REPLACE.
            for campo in ("use_offset", "remove_target_shear", "head_tail"):
                if hasattr(con, campo):
                    row[campo] = getattr(con, campo)
            # Solo le voci agganciate a un helper portano i campi dell'helper:
            # il ripristino ricrea l'osso e ripunta il subtarget.
            if reg_entry.get("helper_bone"):
                row["helper_bone"] = reg_entry["helper_bone"]
                row["helper_obj"] = reg_entry.get("helper_obj", "")
            rows.append(row)
    return rows


def _bake_esegui(context, arm_obj, pose_bones, frame_start, frame_end, dopo):
    """Core del bake condiviso da bake_generated ed export_prep.

    Fasi: raccolta matrici valutate -> scrittura keyframe basis -> azione
    post (KEEP / MUTE / REMOVE con backup). Ritorna un report dict:
    ``{ossa, keyframe, mutati, rimossi, backup, errore, shear,
    shear_dettagli}`` (``errore`` non
    None solo se il backup della REMOVE non e' scrivibile).
    """
    scene = context.scene
    frame_orig = scene.frame_current
    subframe_orig = scene.frame_subframe
    inserted = 0
    con_shear = []
    rimossi = 0
    mutati = 0
    backup_path = None
    errore = None
    try:
        return _bake_esegui_interno(
            context, arm_obj, pose_bones, frame_start, frame_end, dopo,
            frame_orig, subframe_orig,
        )
    finally:
        # Lo stato della scena si ripristina SEMPRE, anche se il bake solleva.
        scene.frame_set(frame_orig, subframe=subframe_orig)


def _bake_esegui_interno(context, arm_obj, pose_bones, frame_start, frame_end,
                         dopo, frame_orig, subframe_orig):
    """Corpo di _bake_esegui: le fasi vere, con lo stato gia' salvato."""
    per_frame = _bake_collect_matrices(
        context, arm_obj, pose_bones, frame_start, frame_end
    )
    inserted, con_shear = _bake_write_keys(
        context, arm_obj, pose_bones, per_frame, frame_start, frame_end
    )
    # Dettaglio shear (M5): padre responsabile e scala, rilevati PRIMA della
    # fase MUTE/REMOVE. Con i constraint ancora attivi la scala valutata del
    # padre riflette la causa; dopo il mute tornerebbe uniforme.
    shear_dettagli = []
    for nome_osso in con_shear:
        rilevato = _shear_padre_non_uniforme(arm_obj, nome_osso, per_frame)
        if rilevato is not None:
            shear_dettagli.append({
                "osso": nome_osso,
                "padre": rilevato[0],
                "scala": rilevato[1],
            })
        else:
            shear_dettagli.append({
                "osso": nome_osso,
                "padre": "",
                "scala": None,
            })

    rimossi = 0
    mutati = 0
    backup_path = None
    errore = None
    if dopo == 'MUTE':
        for pose_bone in pose_bones:
            for con in _find_all_generated(arm_obj, pose_bone):
                con.mute = True
                mutati += 1
    elif dopo == 'REMOVE':
        # Stessa protezione del REPLACE: niente rimozione senza backup
        # scritto. Se il backup fallisce i constraint restano al loro
        # posto (i keyframe scritti sono comunque validi).
        try:
            backup_path = _write_replace_backup(
                arm_obj, _bake_backup_rows(arm_obj, pose_bones)
            )
        except OSError:
            errore = (
                "Backup non scritto: constraint non rimossi "
                "(keyframe comunque creati)."
            )
        else:
            # Il registro va letto PRIMA di rimuovere: le voci sono l'ultima
            # memoria degli helper di rest agganciati ai constraint generati.
            reg = _read_registry(arm_obj)
            removed_helpers = set()
            for pose_bone in pose_bones:
                entries = reg.get(pose_bone.name)
                for con in _find_all_generated(arm_obj, pose_bone):
                    entry = (
                        entries.get(con.name, {})
                        if isinstance(entries, dict) else {}
                    )
                    if isinstance(entry, dict) and entry.get("helper_bone"):
                        removed_helpers.add(
                            (entry.get("helper_obj") or arm_obj.name,
                             entry["helper_bone"])
                        )
                    _forget_generated(arm_obj, pose_bone, con.name)
                    pose_bone.constraints.remove(con)
                    rimossi += 1
            if removed_helpers:
                # Gli helper si tolgono solo se nessun altro li referenzia.
                _cleanup_unreferenced_rest_helpers(removed_helpers)

    return {
        "ossa": len(pose_bones),
        "keyframe": inserted,
        "mutati": mutati,
        "rimossi": rimossi,
        "backup": backup_path,
        "errore": errore,
        "shear": con_shear,
        "shear_dettagli": shear_dettagli,
    }


class ACTD_OT_bake_generated(Operator):
    """Bake dei constraint generati: keyframe visivi pronti per l'export."""

    bl_idname = "actd.bake_generated"
    bl_label = "Bake dei generati"
    bl_description = (
        "Trasforma in keyframe i constraint generati dall'addon (registro), "
        "sul range frame scelto, e poi li lascia, muta o rimuove: il rig "
        "resta identico ma esportabile in glTF/FBX"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)
        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva in Pose Mode."))
            return {'CANCELLED'}

        pose_bones = _bake_target_bones(arm_obj, settings.bake_only_selected)
        if not pose_bones:
            if settings.bake_only_selected and _bake_target_bones(arm_obj, False):
                msg = (
                    "Nessun osso selezionato da baked: "
                    "deseleziona 'Solo ossa selezionate' o seleziona le ossa."
                )
            elif _read_registry(arm_obj):
                msg = ("Nessun constraint generato valido da baked: il "
                       "registro contiene solo voci orfane (usa 'Pulisci "
                       "registro').")
            else:
                msg = "Nessun constraint generato da baked: registro vuoto."
            _set_maintenance_report(settings, msg)
            self.report({'WARNING'}, _translate_report_text(msg))
            return {'CANCELLED'}

        frame_start, frame_end = _bake_frame_range(context, settings)
        if frame_end < frame_start:
            msg = "Range frame non valido: fine prima dell'inizio."
            _set_maintenance_report(settings, msg)
            self.report({'ERROR'}, _translate_report_text(msg))
            return {'CANCELLED'}

        esito = _bake_esegui(
            context, arm_obj, pose_bones, frame_start, frame_end,
            settings.bake_after,
        )

        if esito["errore"] is not None:
            msg = esito["errore"]
            _set_maintenance_report(settings, msg)
            self.report({'ERROR'}, _translate_report_text(msg))
            return {'FINISHED'}

        dopo = settings.bake_after
        esiti = {
            'KEEP': "constraint lasciati attivi",
            'MUTE': "constraint mutati: %d" % esito["mutati"],
            'REMOVE': "constraint rimossi: %d" % esito["rimossi"],
        }
        msg = (
            "Bake completato: %d ossa, %d keyframe, frame %d-%d; %s%s" % (
                esito["ossa"], esito["keyframe"], frame_start, frame_end,
                esiti[dopo],
                ("; backup: %s" % os.path.basename(esito["backup"]))
                if dopo == 'REMOVE' else "",
            )
        )
        if esito["shear"]:
            msg += (
                "\nAvviso: %d ossa con shear non rappresentabile nei canali "
                "T/R/S (padre con scala non uniforme): la posa puo' divergere."
                % len(esito["shear"])
            )
            # Dettaglio azionabile (M5): osso, padre responsabile e scala,
            # con coda 'e altri N' oltre le prime 6 voci.
            for riga_shear in _shear_righe_report(
                esito.get("shear_dettagli", ())
            ):
                msg += "\n" + riga_shear
        _set_maintenance_report(settings, msg)
        self.report({'INFO'}, _translate_report_text(msg))
        return {'FINISHED'}


class ACTD_OT_export_prep(Operator):
    """Prepara l'intera scena all'export: bake e muta i generati, un click."""

    bl_idname = "actd.export_prep"
    bl_label = "Prepara all'export"
    bl_description = (
        "Bake di tutti i constraint generati in ogni armatura della scena "
        "sul range frame di scena, poi li muta tutti: il rig resta "
        "identico ma i keyframe reggono la posa per glTF/FBX. Avvisa dei "
        "constraint di copia manuali ancora attivi, che il bake non tocca"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        # Basta un'armatura in Pose Mode attiva: il bake agisce su tutte
        # le armature della scena con voci di registro.
        return _poll_armature(context)

    def execute(self, context):
        settings = _settings(context)
        scene = context.scene
        frame_start = int(scene.frame_start)
        frame_end = int(scene.frame_end)
        if frame_end < frame_start:
            msg = "Range frame non valido: fine prima dell'inizio."
            _set_maintenance_report(settings, msg)
            self.report({'ERROR'}, _translate_report_text(msg))
            return {'CANCELLED'}

        bracciate = []
        totale_ossa = 0
        totale_key = 0
        totale_mutati = 0
        ossa_shear = []
        # Solo armature nel view layer corrente: oggetti esclusi o di altre
        # scene non vengono rivalutati dal depsgraph e produrrebbero keyframe
        # con matrici stantie (posa corrotta con report di successo).
        for arm in context.view_layer.objects:
            if getattr(arm, "type", None) != 'ARMATURE':
                continue
            pose_bones = _bake_target_bones(arm, False)
            if not pose_bones:
                continue
            esito = _bake_esegui(
                context, arm, pose_bones, frame_start, frame_end, 'MUTE'
            )
            totale_ossa += esito["ossa"]
            totale_key += esito["keyframe"]
            totale_mutati += esito["mutati"]
            for dettaglio in esito.get("shear_dettagli", ()):
                voce = "%s: %s" % (arm.name, dettaglio.get("osso", ""))
                padre = dettaglio.get("padre", "")
                scala = dettaglio.get("scala")
                if padre and scala is not None:
                    voce += " (padre: %s, scala %.2f/%.2f/%.2f)" % (
                        padre, scala[0], scala[1], scala[2],
                    )
                if voce not in ossa_shear:
                    ossa_shear.append(voce)
            bracciate.append(arm)

        if not bracciate:
            msg = ("Nessun constraint generato nel view layer corrente: "
                   "niente da preparare.")
            _set_maintenance_report(settings, msg)
            self.report({'WARNING'}, _translate_report_text(msg))
            return {'CANCELLED'}

        # Avviso sui constraint di copia MANUALI ancora attivi: il bake non
        # li tocca e l'export glTF/FBX non li valuta.
        manuali = []
        for arm in bracciate:
            for pose_bone in arm.pose.bones:
                for con in pose_bone.constraints:
                    if con.type in ('COPY_TRANSFORMS', 'COPY_LOCATION',
                                    'COPY_ROTATION', 'COPY_SCALE'):
                        if (not _is_generated(arm, pose_bone, con)
                                and not con.mute):
                            manuali.append(
                                "%s: %s su %s" % (
                                    arm.name, con.type, pose_bone.name
                                )
                            )

        righe = [
            "Preparazione all'export completata: %d armature, %d ossa, "
            "%d keyframe, frame %d-%d; constraint generati mutati: %d." % (
                len(bracciate), totale_ossa, totale_key, frame_start,
                frame_end, totale_mutati,
            )
        ]
        if ossa_shear:
            righe.append(
                "Avviso: %d ossa con shear non rappresentabile nei canali "
                "T/R/S (padre con scala non uniforme): la posa puo' divergere. "
                "Ossa: %s" % (
                    len(ossa_shear),
                    # Prime 6 voci con padre e scala, poi coda esplicita
                    # 'e altri N' (M5): niente tagli silenziosi.
                    ", ".join(ossa_shear[:6])
                    + (" e altri %d" % (len(ossa_shear) - 6)
                       if len(ossa_shear) > 6 else ""),
                )
            )
        if manuali:
            righe.append(
                "Constraint manuali attivi che non si esporteranno (%d): %s"
                % (len(manuali), ", ".join(manuali[:6])
                   + (" e altri" if len(manuali) > 6 else ""))
            )
        msg = "\n".join(righe)
        _set_maintenance_report(settings, msg)
        self.report({'INFO'}, _translate_report_text(msg))
        return {'FINISHED'}
