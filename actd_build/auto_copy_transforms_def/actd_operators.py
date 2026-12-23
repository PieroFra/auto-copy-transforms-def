# --- inizio blocco generato dalla build (non modificare a mano) ---
# Importa i nomi dei moduli precedenti del pacchetto: nel monolite erano
# nello stesso spazio dei nomi, qui vanno riportati a mano.
import importlib as _actd_imp

_actd_prec = ("actd_header", "actd_i18n", "actd_tokens", "actd_registry", "actd_logic", "actd_properties",)
for _actd_nome in _actd_prec:
    for _actd_k, _actd_v in vars(
            _actd_imp.import_module("." + _actd_nome, __package__)).items():
        if not _actd_k.startswith("__"):
            globals().setdefault(_actd_k, _actd_v)
del _actd_imp, _actd_prec, _actd_nome, _actd_k, _actd_v
# --- fine blocco generato dalla build ---

# =============================================================================
#  OPERATORI
# =============================================================================

class ACTD_OT_set_source_object(Operator):
    """Imposta l'armatura sorgente sull'oggetto attivo selezionato (o la azzera)"."""

    bl_idname = "actd.set_source_object"
    bl_label = "Imposta armatura sorgente"
    bl_description = (
        "Usa l'oggetto attivo selezionato come armatura sorgente, oppure "
        "azzera il campo per tornare alla stessa armatura"
    )
    bl_options = {'REGISTER', 'UNDO'}

    clear: BoolProperty(
        name="Azzera",
        description="Rimuove l'armatura sorgente selezionata",
        default=False,
    )

    def execute(self, context):
        settings = _settings(context)
        if self.clear:
            settings.source_object = None
            self.report({'INFO'}, _translate_report_text("Armatura sorgente azzerata (stessa armatura)."))
            return {'FINISHED'}

        obj = context.active_object
        if obj is None:
            for candidate in context.selected_objects:
                if candidate.type == 'ARMATURE':
                    obj = candidate
                    break
        if obj is None or obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura da usare come sorgente."))
            return {'CANCELLED'}

        settings.source_object = obj
        settings.preview_is_stale = True
        self.report({'INFO'}, _translate_report_text(f"Armatura sorgente: {obj.name}"))
        return {'FINISHED'}


class ACTD_OT_dest_preset(Operator):
    """Imposta rapidamente il token destinazione a un valore predefinito."""

    bl_idname = "actd.dest_preset"
    bl_label = "Preset destinazione"
    bl_description = "Imposta rapidamente il token di destinazione"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    preset: StringProperty(default="MCH_")
    token_type: StringProperty(default="PREFIX")

    def execute(self, context):
        if not _apply_dest_preset(_settings(context), self.preset, self.token_type):
            self.report(
                {'WARNING'},
                _translate_report_text("Preset destinazione non valido."),
            )
            return {'CANCELLED'}
        return {'FINISHED'}


class ACTD_OT_refresh_constraint_name(Operator):
    """Ricalcola il nome del constraint dai token correnti."""

    bl_idname = "actd.refresh_constraint_name"
    bl_label = "Aggiorna nome constraint dai token"
    bl_description = "Calcola un nome constraint suggerito dai token sorgente/destinazione"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    def execute(self, context):
        settings = _settings(context)
        settings.constraint_name = _suggest_constraint_name(settings)
        return {'FINISHED'}


class ACTD_OT_guess_prefixes(Operator):
    """Deduce i prefissi piu' probabili dai nomi delle ossa."""

    bl_idname = "actd.guess_prefixes"
    bl_label = "Indovina prefissi"
    bl_description = (
        "Compila i token sorgente e destinazione con i prefissi piu' frequenti "
        "nelle due armature, senza cambiare i default se la stima non e' sicura"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj is not None and obj.type == 'ARMATURE'

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)
        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva."))
            return {'CANCELLED'}

        src_obj = _source_obj(arm_obj, settings)
        src_token, dst_token, reliable, detail = _guess_prefixes(
            src_obj, arm_obj
        )

        settings.source_token = src_token
        settings.dest_token = dst_token
        settings.source_token_type = 'PREFIX'
        settings.dest_token_type = 'PREFIX'
        _set_preview_report(
            settings,
            f"Prefissi: sorgente '{src_token}', destinazione '{dst_token}'.\n"
            f"{detail}",
        )

        if reliable:
            self.report({'INFO'}, _translate_report_text(f"Prefissi: {src_token} / {dst_token}"))
        else:
            self.report({'WARNING'}, _translate_report_text(detail))
        return {'FINISHED'}


class ACTD_OT_learn_pattern(Operator):
    """Impara la regola di mappatura da un constraint di copia esistente."""

    bl_idname = "actd.learn_pattern"
    bl_label = "Impara da constraint"
    bl_description = (
        "Ricava token, tipo, spazi, influenza e mix dal constraint attivo "
        "sull'osso selezionato e li riusa sul resto del rig"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.object
        if obj is None or obj.type != 'ARMATURE' or obj.mode != 'POSE':
            return False
        for pb in obj.pose.bones:
            if not _is_pose_bone_selected(pb):
                continue
            if any(c.type in CONSTRAINT_TYPE_LABELS for c in pb.constraints):
                return True
        return False

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)
        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva in Pose Mode."))
            return {'CANCELLED'}

        active_pb = getattr(context, "active_pose_bone", None)
        active_name = active_pb.name if active_pb is not None else None
        candidati = []
        for pb in arm_obj.pose.bones:
            if not _is_pose_bone_selected(pb):
                continue
            copie = [
                c for c in pb.constraints if c.type in CONSTRAINT_TYPE_LABELS
            ]
            if not copie:
                continue
            active = getattr(pb.constraints, "active", None)
            chosen = active if (active is not None and active.type in CONSTRAINT_TYPE_LABELS) else copie[0]
            if pb.name == active_name:
                candidati.insert(0, (pb, chosen))
            else:
                candidati.append((pb, chosen))

        if not candidati:
            self.report(
                {'ERROR'}, _translate_report_text("Nessun constraint di copia sull'osso selezionato.")
            )
            return {'CANCELLED'}

        regole = [
            _infer_token_rule(
                pb.name,
                _registry_entry(arm_obj, pb, con.name).get("bone") or con.subtarget,
            )
            for pb, con in candidati
        ]
        regola = _majority_token_rule(regole)
        primary_pb, primary_con = candidati[0]
        note = _apply_learned_settings(settings, primary_con)

        righe = [f"Imparato da '{primary_pb.name}' / '{primary_con.name}':"]
        if regola:
            src, dst, src_type, dst_type = regola
            settings.source_token = src
            settings.dest_token = dst
            settings.source_token_type = src_type
            settings.dest_token_type = dst_type
            righe.append(
                f"Token: sorgente '{src}', destinazione '{dst}' "
                f"({src_type}/{dst_type})."
            )
            if _META_RX & (set(src) | set(dst)):
                note.append(
                    "I token contengono metacaratteri: usati letteralmente."
                )
        else:
            righe.append(
                "Token non deducibili con maggioranza: campi invariati."
            )

        righe.extend(note)
        _set_preview_report(settings, "\n".join(righe))
        settings.preview_is_stale = True

        if regola:
            self.report(
                {'INFO'}, _translate_report_text(f"Pattern appreso: {regola[0]} / {regola[1]}")
            )
        else:
            self.report({'WARNING'}, _translate_report_text("Token non deducibili: campi invariati."))
        return {'FINISHED'}


class ACTD_OT_preview(Operator):
    """Calcola e mostra la mappatura senza applicare nulla."""

    bl_idname = "actd.preview"
    bl_label = "Anteprima mappatura"
    bl_description = "Mostra le coppie sorgente -> destinazione rilevate"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)

        pattern_err = _validate_pattern(settings)
        if pattern_err:
            self.report({'ERROR'}, _translate_report_text(pattern_err))
            return {'CANCELLED'}

        results = compute_mapping(arm_obj, settings)
        _store_preview(settings, arm_obj, results)

        ambiguous = sum(1 for r in results if r.status == 'ambiguous')
        unm_src = sum(1 for r in results if r.status == 'unmatched_src')
        unm_dst = sum(1 for r in results if r.status == 'unmatched_dst')
        valid = sum(1 for r in results if r.status in ('match', 'resolved'))

        _set_preview_report(
            settings,
            f"Anteprima completata su '{arm_obj.name}'.\n"
            f"Coppie valide: {valid}\n"
            f"Coppie ambigue: {ambiguous}\n"
            f"Ossa sorgente senza match: {unm_src}\n"
            f"Ossa destinazione senza match: {unm_dst}",
        )

        self.report(
            {'INFO'},
            _translate_report_text(
                f"Anteprima: {valid} coppie valide, {ambiguous} ambigue, "
                f"{unm_src + unm_dst} senza match."
            ),
        )
        return {'FINISHED'}


def validate_source_object(arm_obj, target_obj):
    """Controlla che l'armatura sorgente sia utilizzabile.

    Ritorna una stringa di errore oppure None. Tenuto separato da apply()
    per poterlo testare anche quando l'operatore non e' invocabile.
    """
    if target_obj is None:
        return "Armatura sorgente non valida."
    if target_obj.type != 'ARMATURE':
        return "L'oggetto sorgente non e' un'armatura."
    if target_obj is arm_obj:
        return None
    if target_obj.mode == 'EDIT':
        return "L'armatura sorgente e' in Edit Mode."
    if target_obj.hide_viewport:
        return "L'armatura sorgente e' nascosta."
    if not len(target_obj.data.bones):
        return "L'armatura sorgente non ha ossa."
    return None


class ACTD_OT_diagnose(Operator):
    """Analizza il rig e segnala i problemi prima di applicare"""

    bl_idname = "actd.diagnose"
    bl_label = "Verifica rig"
    bl_description = (
        "Controlla mappatura, orientamento di rest, driver concorrenti e "
        "spazio consigliato senza modificare nulla"
    )
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)
        findings = diagnose_rig(arm_obj, settings)
        # La diagnostica scrive solo il proprio stato: il report di anteprima
        # resta intatto (prima entrambi usavano last_report).
        _store_diagnostics(settings, findings)

        errors = sum(1 for level, _ in findings if level == 'error')
        warnings = sum(1 for level, _ in findings if level == 'warning')
        infos = sum(1 for level, _ in findings if level == 'info')

        # `last_report` resta l'ultimo report generico (compatibilita').
        settings.last_report = settings.diagnostic_report

        self.report(
            {'INFO'} if not errors else {'WARNING'},
            _translate_report_text(f"Verifica: {errors} errori, {warnings} avvisi, {infos} suggerimenti."),
        )
        return {'FINISHED'}


def _is_generated_constraint(arm_obj, pose_bone, con):
    """True se il constraint e' dell'addon: voce di registro o rinomina.

    Criterio unico della modalita' REPLACE: un constraint e' "generato" solo se
    il suo nome compare nel registro dell'armatura (``_registry_constraint_names``)
    oppure fra quelli riconosciuti da ``_find_all_generated`` (che include il
    fallback di rinomina manuale). I constraint manuali, anche omonimi, restano
    tali.
    """
    return (
        con.name in _registry_constraint_names(arm_obj, pose_bone)
        or con.name in {c.name for c in _find_all_generated(arm_obj, pose_bone)}
    )


def _classifica_replace(arm_obj, results, selected, con_type):
    """Classifica i constraint toccati dalla modalita' REPLACE.

    Restituisce una lista di terne ``(pose_bone, constraint, generato)``
    applicando gli stessi risultati e lo stesso filtro ``selected`` del ciclo di
    applicazione: conteggi, backup e rimozione vedono cosi' la stessa
    classificazione (fonte di verita' unica).

    Un constraint e' "generato" solo se il suo nome compare nel registro
    dell'armatura: il criterio e' quello di ``_registry_constraint_names``,
    condiviso con ``_is_generated`` e basato sulla sola lettura del registro.
    """
    voci = []
    for res in results:
        if res.status not in ('match', 'resolved'):
            continue

        if selected is not None:
            if res.source not in selected and res.dest not in selected:
                continue

        pose_bone = arm_obj.pose.bones.get(res.dest)
        if pose_bone is None:
            continue

        # Solo le voci del registro contano come generate, con lo stesso
        # criterio di `_is_generated`; la lettura non modifica il registro.
        marcati = _registry_constraint_names(arm_obj, pose_bone)
        for con in pose_bone.constraints:
            if con.type != con_type:
                continue
            voci.append((pose_bone, con, con.name in marcati))

    return voci


def _count_replace_targets(arm_obj, results, selected, con_type):
    """Conta i constraint toccati dalla modalita' REPLACE di ``actd.apply_transforms``.

    Restituisce ``(generati, manuali)`` applicando gli stessi risultati e lo
    stesso filtro ``selected`` del ciclo di applicazione, cosi' i conteggi del
    popup corrispondono a quello che verrebbe davvero rimosso. La
    classificazione arriva da ``_classifica_replace``.
    """
    generated = 0
    manual = 0
    for _pose_bone, _con, generato in _classifica_replace(
        arm_obj, results, selected, con_type
    ):
        if generato:
            generated += 1
        else:
            manual += 1

    return generated, manual


def _replace_conferma_ok(settings, scelta, background):
    """True se la scelta REPLACE puo' procedere con la rimozione.

    'ALL' rimuove anche i constraint manuali solo con la checkbox
    ``replace_conferma_manuali`` attiva, tranne nel bypass headless dove non
    esiste popup; 'CANCEL' non rimuove nulla. Funzione pura: dipende solo dai
    parametri, cosi' il rifiuto e' verificabile senza toccare ``bpy``.
    """
    if scelta == 'ALL' and not background:
        return bool(settings.replace_conferma_manuali)
    if scelta == 'CANCEL':
        return False
    return True


def _replace_backup_dir():
    """Cartella del .blend salvato, altrimenti la TEMP di Blender."""
    path = getattr(bpy.context.blend_data, "filepath", "")
    if path:
        return os.path.dirname(path)
    return bpy.app.tempdir


def _collect_replace_targets(arm_obj, results, selected, con_type, scelta):
    """Righe di backup dei constraint che la modalita' REPLACE rimuovera'.

    Usa la stessa classificazione del ciclo di applicazione
    (``_classifica_replace``): con 'GENERATED_ONLY' i constraint manuali restano
    sull'osso e non entrano nel backup. Ogni riga segue lo schema di
    ``actd.export_json`` e in piu' dichiara se il constraint e' generato e
    l'istante della rilevazione. La sorgente si legge dal registro (l'osso
    logico della coppia, es. ``MCH_a``) invece che dal subtarget del constraint,
    che con la compensazione degli assi di rest punta all'helper
    ``ACTD_REST_*``: senza la voce di registro il ripristino non saprebbe quale
    osso ricreare ne' che l'helper serviva.
    """
    rows = []
    stamp = datetime.now().isoformat(timespec="seconds")
    for pose_bone, con, generato in _classifica_replace(
        arm_obj, results, selected, con_type
    ):
        if scelta == 'GENERATED_ONLY' and not generato:
            continue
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
            "generato": generato,
            "timestamp": stamp,
        }
        # Schema esteso (M6): proprietà che l'addon stesso imposta
        # all'applicazione o che l'utente puo' toccare su un constraint
        # generato. Salvate solo se il tipo di constraint le supporta: un
        # campo assente dal backup vale il default al restore.
        for campo in ("use_offset", "remove_target_shear", "head_tail"):
            if hasattr(con, campo):
                row[campo] = getattr(con, campo)
        # Solo le voci agganciate a un helper portano i campi dell'helper: il
        # ripristino ricrea l'osso e ripunta il subtarget.
        if reg_entry.get("helper_bone"):
            row["helper_bone"] = reg_entry["helper_bone"]
            row["helper_obj"] = reg_entry.get("helper_obj", "")
        rows.append(row)
    return rows


def _write_replace_backup(arm_obj, rows):
    """Scrive il backup JSON dei constraint in procinto di essere rimossi.

    Usa lo stesso schema di ``actd.export_json``. Restituisce il percorso
    scritto; solleva ``OSError`` se il file non si puo' creare, cosi' il
    chiamante annulla la sostituzione.
    """
    path = os.path.join(
        _replace_backup_dir(),
        # Timestamp a microsecondi: due REPLACE nello stesso secondo non
        # devono sovrascriversi il backup.
        "actd_replace_backup_%s_%s.json" % (
            arm_obj.name, datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        ),
    )
    _write_export_json(path, rows)
    return path


class ACTD_OT_apply(Operator):
    """Crea i constraint di copia sulle ossa destinazione."""

    bl_idname = "actd.apply_transforms"
    bl_label = "Applica constraint"
    bl_description = (
        "Crea i constraint di copia sulle ossa destinazione, secondo il tipo "
        "selezionato"
    )
    bl_options = {'REGISTER', 'UNDO'}

    # Scelta della conferma in modalita' REPLACE: 'ASK' apre il popup,
    # 'GENERATED_ONLY' conserva i constraint manuali, 'ALL' li rimuove solo con
    # la checkbox di conferma (fuori dal bypass headless). SKIP_SAVE: e' un
    # parametro di una singola esecuzione, non uno stato da salvare nel file.
    replace_scelta: EnumProperty(
        name="Sostituzione",
        description=(
            "Cosa fare con i constraint già presenti in modalità Sostituisci"
        ),
        items=(
            ('ASK', "Chiedi conferma", "Chiedi conferma prima di rimuovere"),
            ('CANCEL', "Annulla", "Non rimuovere alcun constraint"),
            ('GENERATED_ONLY', "Rimuovi solo generati",
             "Rimuovi solo i constraint creati dall'add-on"),
            ('ALL', "Rimuovi tutto",
             "Rimuovi anche i constraint manuali, se confermato"),
        ),
        default='ASK',
        options={'SKIP_SAVE'},
    )

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def invoke(self, context, event):
        arm_obj = context.object
        settings = _settings(context)

        # Fuori dalla modalita' REPLACE, oppure con una scelta gia' esplicita,
        # non c'e' nulla da confermare.
        if arm_obj is None or arm_obj.type != 'ARMATURE':
            return self.execute(context)
        if settings.existing_mode != 'REPLACE' or self.replace_scelta != 'ASK':
            return self.execute(context)

        # In background/headless non c'e' popup da mostrare: execute applica il
        # bypass deterministico ASK -> ALL.
        if getattr(bpy.app, "background", False):
            return self.execute(context)

        results = compute_mapping(arm_obj, settings)
        selected = None
        if settings.apply_mode == 'SELECTED':
            selected = {
                pb.name for pb in arm_obj.pose.bones if _is_pose_bone_selected(pb)
            }

        generated, manual = _count_replace_targets(
            arm_obj, results, selected, _constraint_type(settings)
        )
        if manual <= 0:
            return self.execute(context)

        # I conteggi restano sull'istanza dell'operatore: draw li mostra,
        # execute li ricalcola prima di rimuovere.
        self._replace_counts = (generated, manual)
        return context.window_manager.invoke_popup(self, width=460)

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)

        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva in Pose Mode."))
            return {'CANCELLED'}

        pattern_err = _validate_pattern(settings)
        if pattern_err:
            self.report({'ERROR'}, _translate_report_text(pattern_err))
            return {'CANCELLED'}

        # Modulo 1: il target del constraint e' l'armatura sorgente (se impostata)
        target_obj = _source_obj(arm_obj, settings)
        src_err = validate_source_object(arm_obj, target_obj)
        if src_err:
            self.report({'ERROR'}, _translate_report_text(src_err))
            return {'CANCELLED'}

        results = compute_mapping(arm_obj, settings)

        ambiguous = sum(1 for r in results if r.status == 'ambiguous')
        unm_src = sum(1 for r in results if r.status == 'unmatched_src')
        unm_dst = sum(1 for r in results if r.status == 'unmatched_dst')

        selected = None
        if settings.apply_mode == 'SELECTED':
            selected = {pb.name for pb in arm_obj.pose.bones if _is_pose_bone_selected(pb)}
            if not selected:
                self.report({'WARNING'}, _translate_report_text("Nessun osso selezionato in Pose Mode."))
                _set_preview_report(
                    settings,
                    "Applicazione annullata: nessun osso selezionato.",
                )
                return {'CANCELLED'}

        created = 0
        updated = 0
        skipped = 0
        replaced = 0
        errors = []
        warnings = []
        con_name = _effective_constraint_name(settings)
        con_type = _constraint_type(settings)

        # Modalita' REPLACE: i constraint manuali si rimuovono solo su scelta
        # esplicita. Senza UI non c'e' popup da confermare, quindi 'ASK' vale
        # 'ALL' e la checkbox non viene richiesta (bypass deterministico).
        replace_choice = self.replace_scelta
        headless = bool(getattr(bpy.app, "background", False))
        if settings.existing_mode == 'REPLACE':
            _, replace_manual = _count_replace_targets(
                arm_obj, results, selected, con_type
            )
            if replace_manual > 0:
                if replace_choice == 'ASK' and headless:
                    replace_choice = 'ALL'
                if replace_choice == 'ASK':
                    self.report(
                        {'WARNING'},
                        _translate_report_text("Sostituzione annullata: serve la conferma nel popup "
                        "per rimuovere i constraint manuali."),
                    )
                    return {'CANCELLED'}
                if not _replace_conferma_ok(settings, replace_choice, headless):
                    if replace_choice == 'CANCEL':
                        self.report(
                            {'INFO'},
                            _translate_report_text("Sostituzione annullata: nessun constraint rimosso."),
                        )
                    else:
                        self.report(
                            {'WARNING'},
                            _translate_report_text("Rimozione dei constraint manuali non confermata: "
                            "nessun constraint rimosso."),
                        )
                    return {'CANCELLED'}

        # Backup obbligatorio: prima di rimuovere qualunque constraint si salva
        # su JSON l'elenco di quelli in procinto di sparire (stesso schema di
        # actd.export_json). Se la scrittura fallisce la sostituzione si annulla.
        backup_path = ""
        if settings.existing_mode == 'REPLACE':
            backup_rows = _collect_replace_targets(
                arm_obj, results, selected, con_type, replace_choice
            )
            try:
                backup_path = _write_replace_backup(arm_obj, backup_rows)
            except OSError:
                # Livello WARNING e non ERROR: un report ERROR su un operatore
                # che ritorna CANCELLED diventa RuntimeError per chi lo chiama
                # da script, mentre qui serve un annullamento pulito.
                self.report(
                    {'WARNING'},
                    _translate_report_text("Backup non riuscito: sostituzione annullata"),
                )
                _set_preview_report(
                    settings, "Backup non riuscito: sostituzione annullata"
                )
                return {'CANCELLED'}

        # v1.7.0: compensazione degli assi di rest. Con l'opzione attiva le
        # coppie con orientamenti di rest diversi ricevono un osso helper
        # nascosto sull'armatura sorgente. Le specifiche si raccolgono qui e si
        # creano tutte in UN SOLO passaggio di Edit Mode, prima del ciclo
        # principale: aprire la modalita' per ogni osso sarebbe lentissimo.
        compensate = bool(getattr(settings, "compensate_rest_offset", False))
        helper_specs = []
        helper_map = {}
        # Helper che potrebbero restare orfani dopo sostituzione o
        # aggiornamento: si annotano adesso, si ripuliscono a fine ciclo.
        cleanup_helpers = set()
        if compensate:
            target_bones = target_obj.data.bones
            for res in results:
                if res.status not in ('match', 'resolved'):
                    continue
                if selected is not None:
                    if res.source not in selected and res.dest not in selected:
                        continue

                # Sorgente e destinazione devono esistere davvero: una coppia
                # risolta su un osso sparito non produce helper.
                src_bone = target_bones.get(res.source)
                dst_bone = arm_obj.data.bones.get(res.dest)
                if src_bone is None or dst_bone is None:
                    continue

                # Armatura sorgente diversa: gli assi di rest non sono
                # confrontabili nello stesso spazio, quindi si compensa
                # sempre. Stessa armatura: solo se gli assi divergono.
                if target_obj is arm_obj and _matrix_axes_diff(
                    src_bone.matrix_local.to_3x3(),
                    dst_bone.matrix_local.to_3x3(),
                ) <= 0.5:
                    continue

                # REPLACE 'solo generati': un constraint manuale dello stesso
                # tipo resta sull'osso e il ciclo salta la creazione. Un helper
                # creato qui non verrebbe mai agganciato, quindi resta orfano
                # sull'armatura sorgente: la specifica non si raccoglie proprio.
                if (settings.existing_mode == 'REPLACE'
                        and replace_choice == 'GENERATED_ONLY'):
                    pose_bone = arm_obj.pose.bones.get(res.dest)
                    if pose_bone is not None and any(
                        c.type == con_type
                        and not _is_generated_constraint(arm_obj, pose_bone, c)
                        for c in pose_bone.constraints
                    ):
                        continue

                existing_helper = ""
                if settings.existing_mode != 'REPLACE':
                    # KEEP: il constraint generato che il ciclo trovera'
                    # decide se serve un helper nuovo.
                    pose_bone = arm_obj.pose.bones.get(res.dest)
                    if pose_bone is not None:
                        esistenti = [
                            c for c in _find_all_generated(arm_obj, pose_bone)
                            if c.type == con_type
                            and (
                                getattr(c, "subtarget", "") == res.source
                                or _registry_entry(
                                    arm_obj, pose_bone, c.name
                                ).get("bone") == res.source
                            )
                        ]
                        if esistenti and settings.update_mode != 'UPDATE':
                            # Constraint conservato com'e': nessun helper da
                            # creare, l'eventuale esistente resta invariate.
                            continue
                        if esistenti:
                            # UPDATE: si riusa l'helper gia' registrato, ma solo
                            # se vive sullo stesso oggetto sorgente attuale e
                            # esiste ancora tra le sue ossa (evita furti fra
                            # armature quando si cambia source_object).
                            voce = _registry_entry(
                                arm_obj, pose_bone, esistenti[0].name
                            )
                            helper_esistente = voce.get("helper_bone", "")
                            helper_obj_reg = voce.get("helper_obj") or arm_obj.name
                            if (helper_esistente
                                    and helper_obj_reg == target_obj.name
                                    and helper_esistente in target_bones):
                                existing_helper = helper_esistente

                helper_specs.append((res.dest, res.source, existing_helper))
            helper_map = _ensure_rest_helpers(
                target_obj, arm_obj, helper_specs, con_type=con_type
            )
            if (helper_map and getattr(settings, "target_space", 'WORLD')
                    in ('LOCAL', 'LOCAL_WITH_PARENT')):
                warnings.append(
                    "Compensazione assi rest con spazio target '%s': l'helper "
                    "e' figlio dell'osso sorgente e in questo spazio non "
                    "trasmette l'animazione (usa WORLD)."
                    % settings.target_space
                )

        # Stessa classificazione anche per la rimozione: in 'GENERATED_ONLY' un
        # constraint fuori dal registro resta sull'osso, come dice il backup.
        generati_replace = set()
        if settings.existing_mode == 'REPLACE':
            for pb, con, generato in _classifica_replace(
                arm_obj, results, selected, con_type
            ):
                if generato:
                    generati_replace.add((pb.name, con.name))

        for res in results:
            if res.status not in ('match', 'resolved'):
                continue

            if selected is not None:
                if res.source not in selected and res.dest not in selected:
                    skipped += 1
                    continue

            pose_bone = arm_obj.pose.bones.get(res.dest)
            if pose_bone is None:
                errors.append(f"Osso '{res.dest}' non trovato in Pose Mode.")
                continue

            # Helper di rest della coppia: se c'e', il constraint punta all'helper
            # e non all'osso sorgente. Vuoto quando la coppia non ne ha uno.
            eff_subtarget = helper_map.get(res.dest, res.source)
            h_obj = target_obj if res.dest in helper_map else None
            h_bone = helper_map.get(res.dest, "")

            # 1. Modalità REPLACE: rimuove i constraint esistenti dello stesso tipo
            if settings.existing_mode == 'REPLACE':
                keep_manual = False
                for con in list(pose_bone.constraints):
                    if con.type != con_type:
                        continue
                    # Un constraint e' "generato" solo se il suo nome compare nel
                    # registro dell'armatura OPPURE tra quelli rilevati da
                    # _find_all_generated (che include il fallback di rinomina).
                    # I constraint manuali, anche omonimi, restano intatti.
                    is_generated = _is_generated_constraint(
                        arm_obj, pose_bone, con
                    )
                    if replace_choice == 'GENERATED_ONLY' and not is_generated:
                        # Scelta esplicita di conservare i manuali: non si crea
                        # un doppione sopra il constraint che resta.
                        keep_manual = True
                        continue
                    # La voce di registro ricorda l'helper di rest: il constraint
                    # sta per sparire, quindi la coppia va raccolta adesso.
                    entry = _registry_entry(arm_obj, pose_bone, con.name)
                    if entry.get("helper_bone"):
                        cleanup_helpers.add((
                            entry.get("helper_obj") or arm_obj.name,
                            entry["helper_bone"],
                        ))
                    # Un constraint convertito in manuale non ha piu' una voce di
                    # registro, ma continua a puntare all'helper: la coppia si
                    # ricava dal constraint stesso, prima di rimuoverlo, altrimenti
                    # l'helper resterebbe orfano sull'armatura sorgente.
                    sub_t = getattr(con, "subtarget", "")
                    tgt_o = getattr(con, "target", None)
                    if sub_t.startswith(_REST_HELPER_PREFIX) and tgt_o is not None:
                        cleanup_helpers.add((tgt_o.name, sub_t))
                    _forget_generated(arm_obj, pose_bone, con.name)
                    pose_bone.constraints.remove(con)
                    replaced += 1

                if keep_manual:
                    skipped += 1
                    warnings.append(
                        f"Osso '{res.dest}': constraint manuale conservato, "
                        "creazione saltata."
                    )
                    continue

                con = pose_bone.constraints.new(con_type)
                warnings.extend(
                    _configure_constraint(con, con_name, target_obj, eff_subtarget, settings)
                )
                _apply_stack_position(pose_bone, con, settings)
                _mark_generated(
                    arm_obj, pose_bone, con, target_obj, res.source,
                    helper_obj=h_obj, helper_bone=h_bone,
                )
                created += 1
                continue

            # 2. Modalità KEEP: controlla prima i constraint generati dall'addon
            # Filtro sulla sorgente: un secondo constraint sullo stesso osso
            # verso un'altra sorgente (es. FK_ dopo MCH_) va creato, non skippato.
            # L'helper di rest puo' allontanare il subtarget dal nome dell'osso
            # sorgente: il nome resta scritto nella voce di registro, quindi la
            # corrispondenza si verifica su entrambi.
            generated_all = [
                c for c in _find_all_generated(arm_obj, pose_bone)
                if getattr(c, "subtarget", "") == res.source
                or _registry_entry(arm_obj, pose_bone, c.name).get("bone") == res.source
            ]
            same_type = [c for c in generated_all if c.type == con_type]

            if same_type:
                generated = same_type[0]
                extras = same_type[1:]
                if extras:
                    for extra in extras:
                        # Come sopra: l'helper va letto prima che la voce sparisca.
                        entry = _registry_entry(arm_obj, pose_bone, extra.name)
                        if entry.get("helper_bone"):
                            cleanup_helpers.add((
                                entry.get("helper_obj") or arm_obj.name,
                                entry["helper_bone"],
                            ))
                        _forget_generated(arm_obj, pose_bone, extra.name)
                        pose_bone.constraints.remove(extra)
                    warnings.append(
                        f"Osso '{res.dest}': rimossi {len(extras)} constraint generati duplicati."
                    )

                if settings.update_mode == 'UPDATE':
                    old_name = generated.name
                    # La voce vecchia si legge prima di riscrivere il registro:
                    # dopo la riscrittura l'helper non sarebbe piu' ricavabile.
                    entry = _registry_entry(arm_obj, pose_bone, old_name)
                    if entry.get("helper_bone"):
                        cleanup_helpers.add((
                            entry.get("helper_obj") or arm_obj.name,
                            entry["helper_bone"],
                        ))
                    warnings.extend(_configure_constraint(
                        generated, con_name, target_obj, eff_subtarget, settings
                    ))
                    _apply_stack_position(pose_bone, generated, settings)
                    if generated.name != old_name:
                        _forget_generated(arm_obj, pose_bone, old_name)
                    _mark_generated(
                        arm_obj, pose_bone, generated, target_obj, res.source,
                        helper_obj=h_obj, helper_bone=h_bone,
                    )
                    updated += 1
                else:
                    skipped += 1
                continue

            # 3. Controllo duplicati manuali equivalenti
            if settings.avoid_duplicates:
                duplicate = _find_matching_copy(pose_bone, target_obj, eff_subtarget, settings)
                if duplicate is not None:
                    if h_bone:
                        cleanup_helpers.add((target_obj.name, h_bone))
                    skipped += 1
                    warnings.append(
                        f"Osso '{res.dest}': esiste già un constraint manuale equivalente."
                    )
                    continue

            # 4. Creazione nuovo constraint
            con = pose_bone.constraints.new(con_type)
            warnings.extend(
                _configure_constraint(con, con_name, target_obj, eff_subtarget, settings)
            )
            _apply_stack_position(pose_bone, con, settings)
            _mark_generated(
                arm_obj, pose_bone, con, target_obj, res.source,
                helper_obj=h_obj, helper_bone=h_bone,
            )
            created += 1

        # Gli helper di rest raccolti durante il giro si valutano a giri
        # finiti: a questo punto il registro e' gia' aggiornato.
        if cleanup_helpers:
            _cleanup_unreferenced_rest_helpers(cleanup_helpers)

        # Gli avvisi di configurazione (mix non supportato, shear ignorato) sono
        # identici per ogni osso: si riportano una sola volta, e in testa, cosi'
        # non affogano quelli specifici di un osso.
        unique_warnings = []
        for warn in warnings:
            if warn not in unique_warnings:
                unique_warnings.append(warn)

        _store_preview(settings, arm_obj, results)
        report_text = _build_report(
            created, updated, skipped, replaced,
            ambiguous, unm_src, unm_dst, errors, unique_warnings,
        )
        if backup_path:
            report_text += f"\nBackup creato: {backup_path}"
        _set_preview_report(settings, report_text)

        self.report(
            {'INFO'},
            _translate_report_text(
                f"Creati {created}, aggiornati {updated}, saltati {skipped}, "
                f"ambigui {ambiguous}."
            ),
        )
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        settings = _settings(context)
        # Il pannello esiste solo dentro il popup: nel pannello "Ultima
        # operazione" non ci sono conteggi da mostrare.
        counts = getattr(self, "_replace_counts", None)
        if counts is None:
            return
        generated, manual = counts

        layout.label(
            text=bpy.app.translations.pgettext("Conferma sostituzione constraint"),
            icon='ERROR',
        )
        layout.label(
            text=_translate_report_text(
                f"Saranno rimossi: {generated} generati dall'add-on / "
                f"{manual} manuali"
            )
        )
        layout.prop(settings, "replace_conferma_manuali")

        # I tre pulsanti rilanciano l'operatore con la scelta gia' decisa: il
        # popup si chiude e execute applica quella scelta.
        row = layout.row(align=True)
        op = row.operator(
            "actd.apply_transforms",
            text=bpy.app.translations.pgettext("Annulla"),
        )
        op.replace_scelta = 'CANCEL'
        op = row.operator(
            "actd.apply_transforms",
            text=bpy.app.translations.pgettext("Rimuovi solo generati"),
        )
        op.replace_scelta = 'GENERATED_ONLY'
        op = row.operator(
            "actd.apply_transforms",
            text=bpy.app.translations.pgettext("Rimuovi tutto"),
        )
        op.replace_scelta = 'ALL'


class ACTD_OT_remove(Operator):
    """Rimuove i constraint creati dall'addon per il tipo selezionato."""

    bl_idname = "actd.remove_generated"
    bl_label = "Rimuovi constraint creati"
    bl_description = (
        "Rimuove solo i constraint generati dall'addon del tipo selezionato"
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

        selected = None
        if settings.apply_mode == 'SELECTED':
            selected = {pb.name for pb in arm_obj.pose.bones if _is_pose_bone_selected(pb)}
            if not selected:
                self.report({'WARNING'}, _translate_report_text("Nessun osso selezionato: rimozione annullata."))
                _set_preview_report(
                    settings,
                    "Rimozione annullata: nessun osso selezionato.",
                )
                return {'CANCELLED'}

        removed = 0
        # Coppie (oggetto, osso) degli helper di rest da valutare a fine giro.
        cleanup_helpers = set()
        con_type = _constraint_type(settings)
        for pose_bone in arm_obj.pose.bones:
            if selected is not None and pose_bone.name not in selected:
                continue
            for con in list(pose_bone.constraints):
                # Solo il tipo selezionato: gli altri generati restano intatti.
                if con.type == con_type and _is_generated(
                    arm_obj, pose_bone, con
                ):
                    # Il constraint sparisce: l'helper di rest va letto prima.
                    entry = _registry_entry(arm_obj, pose_bone, con.name)
                    if entry.get("helper_bone"):
                        cleanup_helpers.add((
                            entry.get("helper_obj") or arm_obj.name,
                            entry["helper_bone"],
                        ))
                    _forget_generated(arm_obj, pose_bone, con.name)
                    pose_bone.constraints.remove(con)
                    removed += 1

        _prune_registry(arm_obj, removed_helpers=cleanup_helpers)
        if cleanup_helpers:
            _cleanup_unreferenced_rest_helpers(cleanup_helpers)

        _set_preview_report(settings, f"Constraint rimossi: {removed}")
        self.report({'INFO'}, _translate_report_text(f"Rimossi {removed} constraint."))
        return {'FINISHED'}


class ACTD_OT_clean_registry(Operator):
    """Pulisce il registro dei constraint generati da voci orfane."""

    bl_idname = "actd.clean_registry"
    bl_label = "Pulisci registro"
    bl_description = (
        "Rimuove dal registro interno i riferimenti a ossa o constraint "
        "che non esistono piu'"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)
        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva."))
            return {'CANCELLED'}

        cleanup_helpers = set()
        removed = _prune_registry(arm_obj, removed_helpers=cleanup_helpers)
        if cleanup_helpers:
            _cleanup_unreferenced_rest_helpers(cleanup_helpers)
        _set_maintenance_report(
            settings, f"Voci orfane rimosse dal registro: {removed}"
        )
        self.report({'INFO'}, _translate_report_text(f"Registro pulito: {removed} voci orfane rimosse."))
        return {'FINISHED'}


# --- Export del registro -----------------------------------------------------
_EXPORT_FIELDS = (
    "armatura", "osso", "constraint", "tipo", "sorgente",
    "target_object", "influenza", "mix_mode", "spazi", "stato",
)


def _export_base_dir():
    """Cartella del .blend, oppure la cwd se il file non e' ancora salvato."""
    if bpy.data.filepath:
        return os.path.dirname(bpy.data.filepath)
    return os.getcwd()


def _export_timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _collect_generated_rows():
    """Una riga per ogni voce del registro, incluse quelle orfane."""
    rows = []
    for arm in bpy.data.objects:
        if getattr(arm, "type", None) != 'ARMATURE':
            continue
        for bone_name, entries in _read_registry(arm).items():
            if not isinstance(entries, dict):
                continue
            pose_bone = arm.pose.bones.get(bone_name)
            constraints = (
                {c.name: c for c in pose_bone.constraints}
                if pose_bone is not None else {}
            )
            for con_name, entry in entries.items():
                entry = entry if isinstance(entry, dict) else {}
                con = constraints.get(con_name)
                target = getattr(con, "target", None) if con is not None else None
                rows.append({
                    "armatura": arm.name,
                    "osso": bone_name,
                    "constraint": con_name,
                    "tipo": con.type if con is not None else entry.get("type", ""),
                    "sorgente": (
                        getattr(con, "subtarget", "")
                        if con is not None else entry.get("bone", "")
                    ),
                    "target_object": (
                        target.name if target is not None
                        else entry.get("obj", "")
                    ),
                    "influenza": (
                        "%.3f" % con.influence if con is not None else ""
                    ),
                    "mix_mode": (
                        getattr(con, "mix_mode", "") if con is not None else ""
                    ),
                    "spazi": (
                        "%s/%s" % (
                            getattr(con, "target_space", ""),
                            getattr(con, "owner_space", ""),
                        ) if con is not None else ""
                    ),
                    "stato": (
                        ("muto" if con.mute else "attivo")
                        if con is not None else "orfano"
                    ),
                })
    return rows


def _write_export_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(_EXPORT_FIELDS))
        writer.writeheader()
        writer.writerows(rows)


def _versione_addon():
    """Versione dell'addon letta da ``bl_info`` (fonte unica, nessuna stringa cablata)."""
    return ".".join(str(parte) for parte in bl_info["version"])


def _write_export_json(path, rows):
    payload = {
        "versione": _versione_addon(),
        "generato_il": datetime.now().isoformat(timespec="seconds"),
        "righe": rows,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    return payload


class ACTD_OT_convert_to_manual(Operator):
    """Toglie dal registro i constraint generati, lasciandoli sulla riga."""

    bl_idname = "actd.convert_to_manual"
    bl_label = "Converti in manuali"
    bl_description = (
        "I constraint generati restano identici ma escono dal registro: non "
        "verranno piu' rimossi dall'addon"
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

        converted = 0
        for pose_bone in arm_obj.pose.bones:
            for con in list(pose_bone.constraints):
                if _is_generated(arm_obj, pose_bone, con):
                    _forget_generated(arm_obj, pose_bone, con.name)
                    converted += 1
        _prune_registry(arm_obj)

        _set_maintenance_report(
            settings, f"Constraint convertiti in manuali: {converted}"
        )
        self.report({'INFO'}, _translate_report_text(f"Convertiti {converted} constraint in manuali."))
        return {'FINISHED'}


class ACTD_OT_mute_all(Operator):
    """Muta o smuta tutti i constraint generati nella scena."""

    bl_idname = "actd.mute_all"
    bl_label = "Disattiva/Riattiva generati"
    bl_description = (
        "Attiva o disattiva il mute su tutti i constraint generati, senza "
        "toccare quelli manuali"
    )
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        settings = _settings(context)
        state = not bool(settings.mute_state)

        changed = 0
        for arm in bpy.data.objects:
            if getattr(arm, "type", None) != 'ARMATURE':
                continue
            for pose_bone in arm.pose.bones:
                for con in pose_bone.constraints:
                    if _is_generated(arm, pose_bone, con):
                        con.mute = state
                        changed += 1

        if changed:
            settings.mute_state = state

        azione = "mutati" if state else "riattivati"
        _set_maintenance_report(
            settings, f"Constraint generati {azione}: {changed}"
        )
        self.report({'INFO'}, _translate_report_text(f"Constraint generati {azione}: {changed}."))
        return {'FINISHED'}


# Tipi di constraint che il ripristino puo' ricreare (i tipi di copia
# gestiti dall'addon: gli altri tipi nel backup vengono saltati).
_RESTORE_TYPES = frozenset((
    'COPY_TRANSFORMS', 'COPY_ROTATION', 'COPY_LOCATION', 'COPY_SCALE',
))


def _restore_field(row, key):
    """Campo del backup come stringa: None o tipi non stringa non fanno crash."""
    val = row.get(key)
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    try:
        return str(val)
    except Exception:
        return ""


def _restore_influenza(row):
    """Influenza dalla riga di backup: 0.0 e' un valore legittimo.

    Solo un campo assente o illeggibile vale il default 1.0: il vecchio
    ``or 1.0`` trasformava anche uno zero esplicito in 1.0, riaccendendo un
    constraint salvato deliberatamente spento.
    """
    val = row.get("influenza")
    if val is None:
        return 1.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 1.0


def _fcurves_armatura(arm_obj):
    """Fcurve dell'azione dell'armatura, compatibile con le azioni slotted.

    Dalle 4.4 in poi i canali di posa vivono nei channelbag per slot dentro
    layers/strips: il percorso diretto ``azione.fcurves`` resta solo come
    fallback per azioni legacy. Restituisce una lista (eventualmente vuota),
    mai None, cosi' il chiamante non gestisce il caso speciale.
    """
    ad = getattr(arm_obj, "animation_data", None)
    azione = getattr(ad, "action", None) if ad is not None else None
    if azione is None:
        return []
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
        # Azione legacy senza layers/strips: si usa il percorso diretto.
        fcurves = []
    if not fcurves:
        try:
            fcurves.extend(azione.fcurves)
        except AttributeError:
            pass
    return fcurves


def _ossa_con_keyframe(arm_obj, nomi_ossa):
    """Quante delle ossa indicate hanno fcurve di posa nell'armatura.

    Confronta il prefisso ``pose.bones["nome"]`` dei data path delle fcurve
    con l'insieme dei nomi passati: il conteggio e' per osso, non per curva.
    """
    nomi = set(nomi_ossa)
    if not nomi:
        return 0
    prefisso = 'pose.bones["'
    trovate = set()
    for fcurve in _fcurves_armatura(arm_obj):
        percorso = getattr(fcurve, "data_path", "")
        if not percorso.startswith(prefisso):
            continue
        nome = percorso[len(prefisso):].split('"]', 1)[0]
        if nome in nomi:
            trovate.add(nome)
    return len(trovate)


def _invoke_backup_path(filepath):
    """Percorso iniziale del file browser del restore.

    Senza percorso l'utente atterra nella cartella dei backup
    (``_replace_backup_dir``) invece che nell'ultima cartella usata: e' li'
    che il bake REPLACE scrive i JSON. Il separatore finale fa aprire il
    browser dentro la cartella, non su di essa.
    """
    if filepath:
        return filepath
    return os.path.join(_replace_backup_dir(), "")


class ACTD_OT_restore_backup(Operator):
    """Ricrea i constraint rimossi da un file di backup JSON dell'addon."""

    bl_idname = "actd.restore_backup"
    bl_label = "Ripristina da backup"
    bl_description = (
        "Ricrea i constraint registrati in un backup "
        "actd_replace_backup_*.json (modalita' Sostituisci e bake con "
        "rimozione), con la stessa posizione nello stack, e li rimette nel "
        "registro dei generati"
    )
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(
        name="File di backup",
        description="File actd_replace_backup_*.json da ripristinare",
        subtype='FILE_PATH',
    )
    # Filtro del file browser: solo i backup scritti dall'addon.
    filter_glob: StringProperty(
        default="actd_replace_backup_*.json",
        options={'HIDDEN'},
    )

    def invoke(self, context, event):
        # M7: senza percorso preimpostato il browser parte dalla cartella
        # dei backup (_replace_backup_dir), non dall'ultima cartella usata.
        self.filepath = _invoke_backup_path(self.filepath)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        settings = _settings(context)
        if not self.filepath:
            msg = "Nessun file di backup selezionato."
            _set_maintenance_report(settings, msg)
            self.report({'WARNING'}, _translate_report_text(msg))
            return {'CANCELLED'}

        # Lettura e validazione minima dello schema (stesso formato
        # dell'export JSON: {"versione": ..., "righe": [...]}).
        try:
            with open(self.filepath, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError) as errore:
            msg = "Backup non leggibile: %s" % errore
            _set_maintenance_report(settings, msg)
            self.report({'ERROR'}, _translate_report_text(msg))
            return {'CANCELLED'}

        rows = payload.get("righe") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            msg = "Schema del backup non riconosciuto: manca l'elenco righe."
            _set_maintenance_report(settings, msg)
            self.report({'ERROR'}, _translate_report_text(msg))
            return {'CANCELLED'}

        # M7 (Feature 1): versione dello schema del backup. Un backup scritto
        # da una versione diversa dell'addon, o senza il campo 'versione',
        # resta ripristinabile, ma l'utente deve saperlo prima di fidarsi.
        versione_backup = (
            payload.get("versione") if isinstance(payload, dict) else None
        )
        versione_corrente = _versione_addon()
        avviso_versione = ""
        if not versione_backup or str(versione_backup) != versione_corrente:
            avviso_versione = (
                "Avviso: backup della versione %s dell'addon, la corrente e' "
                "%s: lo schema potrebbe essere diverso." % (
                    str(versione_backup) if versione_backup else "sconosciuta",
                    versione_corrente,
                )
            )

        ripristinati = 0
        gia_presenti = 0
        saltati = 0
        # M7 (Feature 2): ossa ripristinate per armatura, per contare dopo il
        # ciclo quante hanno gia' keyframe di bake nell'action.
        ossa_per_armatura = {}
        posizioni_pendenti = {}
        for row in rows:
            if not isinstance(row, dict):
                saltati += 1
                continue
            arm_name = _restore_field(row, "armatura")
            bone_name = _restore_field(row, "osso")
            con_name = _restore_field(row, "constraint")
            con_type = _restore_field(row, "tipo")
            arm = bpy.data.objects.get(arm_name) if arm_name else None
            pose_bone = (
                arm.pose.bones.get(bone_name)
                if (arm is not None and getattr(arm, "type", None) == 'ARMATURE'
                    and bone_name)
                else None
            )
            if pose_bone is None or con_type not in _RESTORE_TYPES:
                saltati += 1
                continue
            # Gia' presente se coincide NOME **e** TIPO (omonimo di tipo
            # diverso: si ricrea, Blender aggiunge il suffisso). Poi il
            # controllo per firma, perche' dopo un primo restore Blender puo'
            # aver rinominato (C1 -> C1.001) e il nome non basta piu'.
            esistenti = {(c.name, c.type) for c in pose_bone.constraints}
            if con_name and (con_name, con_type) in esistenti:
                gia_presenti += 1
                continue
            sorgente_row = _restore_field(row, "sorgente")
            target_row = _restore_field(row, "target_object")
            spazi_row = _restore_field(row, "spazi").split("/")
            spazi_row = (
                spazi_row if len(spazi_row) == 2
                else ["", ""]
            )
            influenza_row = _restore_influenza(row)
            mix_row = _restore_field(row, "mix_mode")
            helper_row = _restore_field(row, "helper_bone")
            firma_presente = False
            for esistente in pose_bone.constraints:
                if esistente.type != con_type:
                    continue
                if not _is_generated(arm, pose_bone, esistente):
                    continue
                # Il subtarget di un constraint ripristinato puo' essere
                # l'osso helper di rest invece dell'osso sorgente: la firma
                # coincide anche quando il subtarget e' l'helper scritto
                # nella riga, o quando il registro ricorda quell'osso
                # sorgente per il constraint rinominato.
                subtarget_esistente = getattr(esistente, "subtarget", "")
                if subtarget_esistente != sorgente_row:
                    if not helper_row:
                        continue
                    if subtarget_esistente != helper_row and _registry_entry(
                            arm, pose_bone, esistente.name).get(
                                "bone") != sorgente_row:
                        continue
                target_esistente = getattr(esistente, "target", None)
                nome_target = (
                    target_esistente.name if target_esistente is not None else ""
                )
                if nome_target != target_row:
                    continue
                # La firma comprende anche influenza, spazi e mix: due
                # constraint legittimi con la stessa coppia osso/target ma
                # influenza diversa restano entrambi ripristinabili.
                if abs(getattr(esistente, "influence", 1.0)
                       - influenza_row) > 1e-4:
                    continue
                if mix_row and getattr(esistente, "mix_mode", "") != mix_row:
                    continue
                if spazi_row[0] and getattr(
                        esistente, "target_space", "") != spazi_row[0]:
                    continue
                if spazi_row[1] and getattr(
                        esistente, "owner_space", "") != spazi_row[1]:
                    continue
                firma_presente = True
                break
            if firma_presente:
                gia_presenti += 1
                continue
            try:
                con = pose_bone.constraints.new(con_type)
            except (TypeError, RuntimeError):
                saltati += 1
                continue
            try:
                if con_name:
                    con.name = con_name
                target_name = _restore_field(row, "target_object")
                target = (
                    bpy.data.objects.get(target_name) if target_name else None
                )
                if target is not None:
                    con.target = target
                subtarget = _restore_field(row, "sorgente")
                # Un constraint salvato con l'helper di rest deve tornare a
                # puntare a un helper: la riga lo dichiara nel campo
                # 'helper_bone', oppure il subtarget e' gia' un nome di
                # helper che nell'armatura sorgente non esiste piu' (bake con
                # rimozione o pulizia). L'helper si ricrea prima di assegnare
                # il subtarget, altrimenti l'assegnazione fallirebbe e il
                # constraint copierebbe dalla posa di rest dell'osso
                # sorgente invece che dal suo spazio.
                wants_helper = bool(_restore_field(row, "helper_bone")) or (
                    subtarget.startswith(_REST_HELPER_PREFIX)
                    and target is not None
                    and subtarget not in target.data.bones
                )
                eff_subtarget = subtarget
                h_obj = None
                h_bone = ""
                if (wants_helper and target is not None
                        and getattr(target, "type", None) == 'ARMATURE'
                        and subtarget in target.data.bones):
                    recreated = _ensure_rest_helpers(
                        target, arm, [(pose_bone.name, subtarget, "")],
                        con_type=con_type,
                    )
                    if pose_bone.name in recreated:
                        eff_subtarget = recreated[pose_bone.name]
                        h_obj = target
                        h_bone = eff_subtarget
                if eff_subtarget:
                    try:
                        con.subtarget = eff_subtarget
                    except (TypeError, RuntimeError):
                        pass
                try:
                    con.influence = _restore_influenza(row)
                except (TypeError, ValueError):
                    pass
                spazi = _restore_field(row, "spazi").split("/")
                if len(spazi) == 2:
                    try:
                        con.target_space = spazi[0]
                    except (TypeError, ValueError):
                        pass
                    try:
                        con.owner_space = spazi[1]
                    except (TypeError, ValueError):
                        pass
                mix = _restore_field(row, "mix_mode")
                if mix:
                    try:
                        con.mix_mode = mix
                    except (AttributeError, TypeError, ValueError):
                        pass
                # Schema esteso (M6): campi ripristinati solo se presenti
                # nella riga e supportati dal constraint ricreato. Un campo
                # assente vale il default del constraint nuovo: i backup
                # della 1.5.0, che non li scrivono, restano validi.
                for campo in ("use_offset", "remove_target_shear", "head_tail"):
                    if campo not in row or not hasattr(con, campo):
                        continue
                    try:
                        setattr(con, campo, row[campo])
                    except (AttributeError, TypeError, ValueError):
                        pass
                con.mute = _restore_field(row, "stato") == "muto"
                # Posizione nello stack: il backup la registra, il ripristino
                # la rimette (altrimenti il constraint finisce in fondo e la
                # posa cambia quando convive con altri constraint). Solo una
                # posizione intera >= 0 muove il constraint: -1 o assente
                # significa "posizione non nota", non in cima allo stack.
                try:
                    posizione = int(row.get("posizione"))
                except (TypeError, ValueError):
                    posizione = None
                if posizione is not None and posizione >= 0:
                    posizioni_pendenti.setdefault(
                        (arm.name, pose_bone.name), (pose_bone, [])
                    )[1].append((posizione, len(posizioni_pendenti.get((arm.name, pose_bone.name), (None, []))[1]), con.name))
                # Il campo 'generato' decide se il constraint ricreato torna
                # nel registro: i manuali salvati da REPLACE "Rimuovi tutto"
                # devono restare manuali, altrimenti il primo "Rimuovi
                # generati" li cancellerebbe come se li avesse creati
                # l'addon. Assente = True (retrocompatibile con la 1.5.0,
                # quando il backup conteneva solo constraint generati).
                generato_row = row.get("generato")
                if generato_row is None:
                    generato_row = True
                if generato_row:
                    _mark_generated(
                        arm, pose_bone, con, target, subtarget,
                        helper_obj=h_obj, helper_bone=h_bone,
                    )
            except Exception:
                # Nessuno stato parziale: se la riga non si completa, il
                # constraint appena creato viene rimosso.
                try:
                    pose_bone.constraints.remove(con)
                except Exception:
                    pass
                saltati += 1
                continue
            ossa_per_armatura.setdefault(arm, set()).add(pose_bone.name)
            ripristinati += 1

        # Seconda passata per ripristinare l'ordine nello stack in ordine
        # crescente di posizione: evita inversioni quando le righe JSON non
        # sono ordinate dal basso verso l'alto.
        for pose_bone, moves in posizioni_pendenti.values():
            for posizione, _idx, nome_con in sorted(moves):
                corrente = pose_bone.constraints.find(nome_con)
                if (corrente != -1 and corrente != posizione
                        and posizione < len(pose_bone.constraints)):
                    pose_bone.constraints.move(corrente, posizione)

        msg = (
            "Ripristino completato: %d constraint ricreati; %d gia' presenti; "
            "%d saltati (armatura/osso/tipo non validi)." % (
                ripristinati, gia_presenti, saltati,
            )
        )

        # M7 (Feature 2): ossa ripristinate con keyframe di bake residui.
        # Dopo un REMOVE i keyframe restano nell'action: con owner_space
        # LOCAL la posa del constraint ricreato si somma ai canali animati.
        # Solo avviso, nessuna cancellazione automatica dei keyframe.
        avvisi = []
        if avviso_versione:
            avvisi.append(avviso_versione)
        for arm, ossa in ossa_per_armatura.items():
            n_keyframe = _ossa_con_keyframe(arm, ossa)
            if n_keyframe:
                avvisi.append(
                    "Avviso: %d ossa ripristinate hanno gia' keyframe "
                    "nell'action (bake precedente): con owner_space LOCAL "
                    "la posa si somma ai canali animati." % n_keyframe
                )
        if avvisi:
            msg = msg + "\n" + "\n".join(avvisi)

        _set_maintenance_report(settings, msg)
        self.report({'INFO'}, _translate_report_text(msg))
        # Gli avvisi escono anche come WARNING espliciti nel header di
        # Blender: il report INFO resta leggibile, l'avviso non si perde.
        for avviso in avvisi:
            self.report({'WARNING'}, _translate_report_text(avviso))
        return {'FINISHED'}


def _write_export_safe(filename, writer_fn, rows):
    """Scrive in _export_base_dir, ripiegando su tempdir se cwd non e' scrivibile."""
    base = _export_base_dir()
    path = os.path.join(base, filename)
    try:
        writer_fn(path, rows)
        return path
    except OSError:
        if bpy.data.filepath or os.path.normcase(base) == os.path.normcase(bpy.app.tempdir):
            raise
        fallback_path = os.path.join(bpy.app.tempdir, filename)
        writer_fn(fallback_path, rows)
        return fallback_path


class ACTD_OT_export_csv(Operator):
    """Esporta il registro dei constraint generati in CSV."""

    bl_idname = "actd.export_csv"
    bl_label = "Esporta CSV"
    bl_description = "Salva una riga per ogni constraint generato nel registro"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        settings = _settings(context)
        rows = _collect_generated_rows()
        try:
            path = _write_export_safe(
                f"actd_export_{_export_timestamp()}.csv",
                _write_export_csv,
                rows,
            )
        except OSError as exc:
            self.report({'ERROR'}, _translate_report_text(f"Impossibile scrivere il CSV: {exc}"))
            return {'CANCELLED'}

        _set_maintenance_report(
            settings,
            f"Report salvato in: {path}\nRighe esportate: {len(rows)}",
        )
        self.report({'INFO'}, _translate_report_text(f"CSV salvato: {path}"))
        return {'FINISHED'}


class ACTD_OT_export_json(Operator):
    """Esporta il registro dei constraint generati in JSON."""

    bl_idname = "actd.export_json"
    bl_label = "Esporta JSON"
    bl_description = "Salva il registro dei constraint generati in JSON"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def execute(self, context):
        settings = _settings(context)
        rows = _collect_generated_rows()
        try:
            path = _write_export_safe(
                f"actd_export_{_export_timestamp()}.json",
                _write_export_json,
                rows,
            )
        except OSError as exc:
            self.report({'ERROR'}, _translate_report_text(f"Impossibile scrivere il JSON: {exc}"))
            return {'CANCELLED'}

        _set_maintenance_report(
            settings,
            f"Report salvato in: {path}\nRighe esportate: {len(rows)}",
        )
        self.report({'INFO'}, _translate_report_text(f"JSON salvato: {path}"))
        return {'FINISHED'}


class ACTD_OT_show_info(Operator):
    """Mostra README, licenza e informazioni sull'autore."""

    bl_idname = "actd.show_info"
    bl_label = "Informazioni"
    bl_description = "Mostra README, licenza e creatore dell'addon"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=640)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        layout = self.layout
        english = _is_english_ui()
        layout.label(text="AUTO COPY TRANSFORMS DEF", icon='INFO')
        layout.label(
            text=bpy.app.translations.pgettext("Creatore: ") + CREATOR_NAME
        )

        row = layout.row(align=True)
        # Link cliccabile con etichetta umana/localizzata: l'ID numerico non
        # dice nulla all'utente.
        op = row.operator(
            "wm.url_open",
            text=bpy.app.translations.pgettext("Licenza GPL completa"),
            icon='URL',
        )
        op.url = LICENSE_URL

        box = layout.box()
        box.label(text="README", icon='TEXT')
        readme = README_TEXT_EN if english else README_TEXT
        for line in _wrap_text(readme):
            box.label(text=line if line else " ")

        box = layout.box()
        box.label(
            text=bpy.app.translations.pgettext("Licenza: ") + LICENSE_NAME,
            icon='INFO',
        )
        notice = LICENSE_NOTICE_EN if english else LICENSE_NOTICE
        for line in _wrap_text(notice):
            box.label(text=line if line else " ")

        row = layout.row(align=True)
        for label, filename, icon in (
            ("README EN", "README.txt", 'TEXT'),
            ("README IT", "README.it.txt", 'TEXT'),
            ("LICENSE", "LICENSE.txt", 'INFO'),
        ):
            doc_url = _local_doc_url(filename)
            if doc_url:
                op = row.operator(
                    "wm.url_open",
                    text=bpy.app.translations.pgettext("Apri ") + label,
                    icon=icon,
                )
                op.url = doc_url


class ACTD_OT_export_mapping_profile(Operator):
    """Esporta la mappatura corrente come profilo JSON riusabile."""

    bl_idname = "actd.export_mapping_profile"
    bl_label = "Esporta profilo JSON"
    bl_description = "Esporta la mappatura corrente come profilo JSON"
    bl_options = {'REGISTER'}

    filepath: StringProperty(
        name="File profilo JSON",
        subtype='FILE_PATH',
    )
    filter_glob: StringProperty(
        default="*.json",
        options={'HIDDEN'},
    )

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def invoke(self, context, event):
        # Nome proposto nella cartella del .blend: il browser file si apre gia'
        # sul percorso giusto e l'utente puo' solo confermare o cambiarlo.
        if not self.filepath:
            self.filepath = os.path.join(
                _export_base_dir(),
                f"actd_profile_{_export_timestamp()}.json",
            )
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)

        if arm_obj is None or arm_obj.type != 'ARMATURE':
            self.report({'ERROR'}, _translate_report_text("Seleziona un'armatura attiva."))
            return {'CANCELLED'}

        pattern_err = _validate_pattern(settings)
        if pattern_err:
            self.report({'ERROR'}, _translate_report_text(pattern_err))
            return {'CANCELLED'}

        results = compute_mapping(arm_obj, settings)
        payload = serialize_mapping_profile(arm_obj, settings, results)

        def _scrivi_profilo_json(path, dati):
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(dati, handle, ensure_ascii=False, indent=2)

        try:
            if self.filepath:
                _scrivi_profilo_json(self.filepath, payload)
                path = self.filepath
            else:
                # Nessun percorso scelto: si riusa la scrittura con ripiego in
                # tempdir gia' usata dalle altre esportazioni.
                path = _write_export_safe(
                    f"actd_profile_{_export_timestamp()}.json",
                    _scrivi_profilo_json,
                    payload,
                )
        except OSError as exc:
            self.report(
                {'ERROR'},
                _translate_report_text(f"Impossibile scrivere il profilo JSON: {exc}"),
            )
            return {'CANCELLED'}

        coppie = len(payload.get("pairs", []))
        _set_preview_report(
            settings,
            f"Profilo JSON salvato in: {path}\nCoppie esportate: {coppie}",
        )
        self.report(
            {'INFO'}, _translate_report_text(f"Profilo JSON salvato: {path}")
        )
        return {'FINISHED'}


class ACTD_OT_import_mapping_profile(Operator):
    """Importa una mappatura da profilo JSON e aggiorna l'anteprima."""

    bl_idname = "actd.import_mapping_profile"
    bl_label = "Importa profilo JSON"
    bl_description = "Importa una mappatura da file JSON e aggiorna l'anteprima"
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(
        name="File profilo JSON",
        subtype='FILE_PATH',
    )
    filter_glob: StringProperty(
        default="*.json",
        options={'HIDDEN'},
    )

    @classmethod
    def poll(cls, context):
        return _poll_armature(context)

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        arm_obj = context.object
        settings = _settings(context)

        if not self.filepath:
            self.report(
                {'WARNING'},
                _translate_report_text("Nessun file di profilo selezionato."),
            )
            return {'CANCELLED'}

        try:
            with open(self.filepath, "r", encoding="utf-8") as handle:
                text = handle.read()
            data = parse_mapping_profile_json(text)
        except (OSError, ValueError) as exc:
            self.report(
                {'ERROR'},
                _translate_report_text(f"Profilo JSON non leggibile: {exc}"),
            )
            return {'CANCELLED'}

        # La tabella importata viaggia nel campo JSON grezzo: e' la stessa che
        # compute_mapping legge gia', nessuna copia da mantenere allineata.
        settings.mapping_profile_json = json.dumps(data, ensure_ascii=False)
        if settings.mapping_profile == 'NONE':
            settings.mapping_profile = (
                data["profile"] if data["profile"] != 'NONE' else 'AUTO'
            )

        results = compute_mapping(arm_obj, settings)
        _store_preview(settings, arm_obj, results)
        _set_preview_report(
            settings,
            (
                f"Profilo importato da: {self.filepath}\n"
                f"Coppie nel profilo: {len(data.get('pairs', []))}"
            ),
        )
        self.report(
            {'INFO'},
            _translate_report_text(f"Profilo JSON importato: {self.filepath}"),
        )
        return {'FINISHED'}


# =============================================================================
#  TESTO DINAMICO DEI PANNELLI
# =============================================================================

def _token_display(token, token_type):
    """Token come compare nel nome osso: 'DEF_*' (prefisso) o '*_ctrl' (suffisso)."""
    token = (token or "").strip()
    if not token:
        return "-"
    if token_type == 'SUFFIX':
        return "*" + token
    return token + "*"


def _mapping_label_text(settings):
    """Riga con la mappatura attualmente impostata.

    Sostituisce la vecchia label statica "Default: DEF_ → MCH_", che restava
    vera solo finché l'utente non cambiava i token.
    """
    source = _token_display(settings.source_token, settings.source_token_type)
    dest = _token_display(settings.dest_token, settings.dest_token_type)
    prefix = bpy.app.translations.pgettext("Token attuali: ")
    return f"{prefix}{source} → {dest}"


def _learn_condition_note(context):
    """Testo e icona della condizione che abilita "Impara da constraint".

    Usa lo stesso poll dell'operatore, senza modificarne la semantica: serve
    solo a spiegare accanto al pulsante perché risulta grigio.
    """
    if ACTD_OT_learn_pattern.poll(context):
        return (
            bpy.app.translations.pgettext(
                "Legge il constraint di copia attivo sull'osso selezionato"
            ),
            'CHECKMARK',
        )
    return (
        bpy.app.translations.pgettext(
            "Serve un osso in Pose Mode con un constraint di copia"
        ),
        'INFO',
    )
