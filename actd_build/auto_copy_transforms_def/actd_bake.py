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


def _bake_basis_matrix(bone_rest, parent_rest, parent_eval, eval_mat):
    """Converte la matrice visuale in matrice basis-equivalent (locale).

    Funzione pura (nessun bpy): testabile senza scena. ``bone_rest`` e
    ``parent_rest`` sono le matrici rest in spazio armatura; ``parent_eval`` e
    ``eval_mat`` le matrici valutate nello stesso frame.
    """
    if parent_rest is None or parent_eval is None:
        return bone_rest.inverted() @ eval_mat
    rest_rel = parent_rest.inverted() @ bone_rest
    return rest_rel.inverted() @ (parent_eval.inverted() @ eval_mat)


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
    """Scompone la matrice basis nei canali locali e li assegna all'osso."""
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
        if pose_bone.parent is not None:
            parent_names.add(pose_bone.parent.name)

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


def _bake_write_keys(context, arm_obj, pose_bones, per_frame, frame_start, frame_end):
    """Fase 2: scrive i keyframe basis-equivalent sui canali degli ossi target."""
    scene = context.scene
    inserted = 0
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
            _bake_write_channels(pose_bone, basis)
            for path in ("location", _bake_rotation_path(pose_bone), "scale"):
                if pose_bone.keyframe_insert(data_path=path):
                    inserted += 1
    return inserted


def _bake_backup_rows(arm_obj, pose_bones):
    """Righe di backup dei constraint generati che stanno per essere rimossi.

    Stesso schema dell'export JSON (e del backup REPLACE), con il marcatore
    ``generato`` e il timestamp di rilevazione.
    """
    rows = []
    stamp = datetime.now().isoformat(timespec="seconds")
    for pose_bone in pose_bones:
        for con in _find_all_generated(arm_obj, pose_bone):
            target = getattr(con, "target", None)
            rows.append({
                "armatura": arm_obj.name,
                "osso": pose_bone.name,
                "constraint": con.name,
                "tipo": con.type,
                "sorgente": getattr(con, "subtarget", ""),
                "target_object": target.name if target is not None else "",
                "influenza": "%.3f" % con.influence,
                "mix_mode": getattr(con, "mix_mode", ""),
                "spazi": "%s/%s" % (
                    getattr(con, "target_space", ""),
                    getattr(con, "owner_space", ""),
                ),
                "stato": "muto" if con.mute else "attivo",
                "generato": True,
                "timestamp": stamp,
            })
    return rows


def _bake_esegui(context, arm_obj, pose_bones, frame_start, frame_end, dopo):
    """Core del bake condiviso da bake_generated ed export_prep.

    Fasi: raccolta matrici valutate -> scrittura keyframe basis -> azione
    post (KEEP / MUTE / REMOVE con backup). Ritorna un report dict:
    ``{ossa, keyframe, mutati, rimossi, backup, errore}`` (``errore`` non
    None solo se il backup della REMOVE non e' scrivibile).
    """
    frame_orig = context.scene.frame_current
    per_frame = _bake_collect_matrices(
        context, arm_obj, pose_bones, frame_start, frame_end
    )
    inserted = _bake_write_keys(
        context, arm_obj, pose_bones, per_frame, frame_start, frame_end
    )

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
            for pose_bone in pose_bones:
                for con in _find_all_generated(arm_obj, pose_bone):
                    _forget_generated(arm_obj, pose_bone, con.name)
                    pose_bone.constraints.remove(con)
                    rimossi += 1

    context.scene.frame_set(frame_orig)
    return {
        "ossa": len(pose_bones),
        "keyframe": inserted,
        "mutati": mutati,
        "rimossi": rimossi,
        "backup": backup_path,
        "errore": errore,
    }


class ACTD_OT_bake_generated(Operator):
    """Bake dei constraint generati: keyframe visivi pronti per l'export."""

    bl_idname = "actd.bake_generated"
    bl_label = "Bake dei generati"
    bl_description = (
        "Trasforma in keyframe i constraint generati dall'addon (registro), "
        "sull'range frame scelto, e poi li lascia, muta o rimuove: il rig "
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
        _set_maintenance_report(settings, msg)
        self.report({'INFO'}, _translate_report_text(msg))
        return {'FINISHED'}


class ACTD_OT_export_prep(Operator):
    """Prepara l'intera scena all'export: bake e muta i generati, un click."""

    bl_idname = "actd.export_prep"
    bl_label = "Prepara all'export"
    bl_description = (
        "Bake di tutti i constraint generati in ogni armatura della scena "
        "sull'range frame di scena, poi li muta tutti: il rig resta "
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

        bracciate = []
        totale_ossa = 0
        totale_key = 0
        totale_mutati = 0
        errori_backup = 0
        for arm in bpy.data.objects:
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
            if esito["errore"] is not None:
                errori_backup += 1
            bracciate.append(arm.name)

        if not bracciate:
            msg = "Nessun constraint generato in scena: niente da preparare."
            _set_maintenance_report(settings, msg)
            self.report({'WARNING'}, _translate_report_text(msg))
            return {'CANCELLED'}

        # Avviso sui constraint di copia MANUALI ancora attivi: il bake non
        # li tocca e l'export glTF/FBX non li valuta.
        manuali = []
        for arm_name in bracciate:
            arm = bpy.data.objects.get(arm_name)
            for pose_bone in arm.pose.bones:
                for con in pose_bone.constraints:
                    if con.type in ('COPY_TRANSFORMS', 'COPY_LOCATION',
                                    'COPY_ROTATION', 'COPY_SCALE'):
                        if (not _is_generated(arm, pose_bone, con)
                                and not con.mute):
                            manuali.append(
                                "%s: %s su %s" % (
                                    arm_name, con.type, pose_bone.name
                                )
                            )

        righe = [
            "Preparazione all'export completata: %d armature, %d ossa, "
            "%d keyframe, frame %d-%d; constraint generati mutati: %d." % (
                len(bracciate), totale_ossa, totale_key, frame_start,
                frame_end, totale_mutati,
            )
        ]
        if errori_backup:
            righe.append("Avvisi (%d): %d armature senza backup"
                         % (errori_backup, errori_backup))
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
