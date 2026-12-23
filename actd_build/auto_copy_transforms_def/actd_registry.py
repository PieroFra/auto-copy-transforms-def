# --- inizio blocco generato dalla build (non modificare a mano) ---
# Importa i nomi dei moduli precedenti del pacchetto: nel monolite erano
# nello stesso spazio dei nomi, qui vanno riportati a mano.
import importlib as _actd_imp

_actd_prec = ("actd_header", "actd_i18n", "actd_tokens",)
for _actd_nome in _actd_prec:
    for _actd_k, _actd_v in vars(
            _actd_imp.import_module("." + _actd_nome, __package__)).items():
        if not _actd_k.startswith("__"):
            globals().setdefault(_actd_k, _actd_v)
del _actd_imp, _actd_prec, _actd_nome, _actd_k, _actd_v
# --- fine blocco generato dalla build ---

# --- Marcatura dei constraint generati -------------------------------------
# I Constraint NON supportano le ID properties (con['x'] = y solleva
# "id properties not supported for this type"), quindi il marcatore non puo'
# stare sul constraint. Usiamo un registro JSON salvato sull'armatura
# destinazione: {osso_dest: {nome_constraint: {"obj": ..., "bone": ...}}}.
_GENERATED_PROP = 'actd_generated'


def _read_registry(owner):
    """Legge il registro dei constraint generati dall'addon."""
    if owner is None:
        return {}
    try:
        raw = owner.get(_GENERATED_PROP)
    except Exception:
        return {}
    if not raw:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        data = json.loads(raw)
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_registry(owner, data):
    """Scrive il registro, rimuovendo la proprieta' quando e' vuoto."""
    if owner is None:
        return
    try:
        if data:
            owner[_GENERATED_PROP] = json.dumps(data, sort_keys=True)
        elif _GENERATED_PROP in owner:
            del owner[_GENERATED_PROP]
    except Exception:
        pass


def _mark_generated(owner, pose_bone, con, src_obj, src_bone, helper_obj=None,
                    helper_bone=""):
    """Registra un constraint come generato dall'addon.

    Prima di scrivere la voce corrente elimina gli alias di rinomina della
    stessa origine (stesso target/osso e nome non piu' presente tra i
    constraint dell'osso): il registro resta coerente dopo un UPDATE che
    rinomina un constraint generato. Se il constraint punta a un osso helper
    di rest, la voce ricorda anche l'oggetto dell'helper (``helper_obj``
    ricade sull'oggetto sorgente) e il nome dell'osso: la pulizia degli helper
    non puo' ricavarli dal constraint, che verra' rimosso.
    """
    reg = _read_registry(owner)
    bones = reg.setdefault(pose_bone.name, {})
    presenti = {c.name for c in pose_bone.constraints}
    src_name = src_obj.name if src_obj is not None else ""
    alias = [
        nome for nome, voce in bones.items()
        if nome not in presenti
        and isinstance(voce, dict)
        and voce.get("bone") == src_bone
        and voce.get("type") == con.type
        and (not voce.get("obj") or voce.get("obj") == src_name)
    ]
    for nome in alias:
        bones.pop(nome, None)
    bones[con.name] = {
        "obj": src_name,
        "bone": src_bone,
        "type": con.type,
    }
    # Solo i constraint agganciati a un helper portano i campi dell'helper:
    # le voci normali restano identiche a prima (registri vecchi compresi).
    if helper_bone:
        bones[con.name]["helper_obj"] = (
            helper_obj.name if helper_obj is not None else src_name
        )
        bones[con.name]["helper_bone"] = helper_bone
    _write_registry(owner, reg)


def _forget_generated(owner, pose_bone, con_name):
    """Rimuove una voce dal registro."""
    reg = _read_registry(owner)
    bones = reg.get(pose_bone.name)
    if not bones or con_name not in bones:
        return
    bones.pop(con_name, None)
    if not bones:
        reg.pop(pose_bone.name, None)
    _write_registry(owner, reg)


def _registry_constraint_names(owner, pose_bone):
    """Nomi dei constraint registrati per l'osso (sola lettura).

    Criterio di base condiviso con ``_is_generated`` (che aggiunge il solo
    fallback di rinomina) e con la classificazione REPLACE di
    ``actd_operators``: si legge soltanto il registro e si confrontano i nomi
    dei constraint. Nessuna scrittura durante una lettura: l'aggiornamento del
    registro spetta alle funzioni di marcatura.
    """
    if pose_bone is None:
        return frozenset()
    bones = _read_registry(owner).get(pose_bone.name)
    if not isinstance(bones, dict):
        return frozenset()
    return frozenset(bones.keys())


def _registry_entry(owner, pose_bone, con_name):
    """Voce di registro di un constraint sull'osso, ``{}`` se non esiste.

    Sola lettura: la voce mancante o malformata si presenta come dizionario
    vuoto, cosi' chi legge non deve distinguere i due casi.
    """
    if pose_bone is None:
        return {}
    bones = _read_registry(owner).get(pose_bone.name)
    if not isinstance(bones, dict):
        return {}
    entry = bones.get(con_name)
    return entry if isinstance(entry, dict) else {}


def _is_generated(owner, pose_bone, con):
    """True se il constraint e' stato creato dall'addon.

    Criterio principale: nome del constraint presente nel registro (lo stesso
    della classificazione REPLACE). In piu' si accetta il caso della rinomina
    manuale: una voce registrata vale come fallback solo se il suo nome non
    esiste piu' tra i constraint dell'osso (altrimenti sarebbe un omonimo
    manuale) e se target/subtarget coincidono: il subtarget puo' essere l'osso
    sorgente oppure l'osso helper di rest registrato nella voce. La lettura non
    scrive mai nel registro: l'allineamento spetta a ``_mark_generated``.
    """
    bones = _read_registry(owner).get(pose_bone.name)
    if not isinstance(bones, dict) or not bones:
        return False
    if con.name in bones:
        return True
    presenti = {c.name for c in pose_bone.constraints}
    target_obj = getattr(con, "target", None)
    target_name = target_obj.name if target_obj is not None else ""
    for old_name, entry in bones.items():
        if old_name in presenti or not isinstance(entry, dict):
            continue
        if entry.get("type") and entry.get("type") != con.type:
            continue
        subtarget = getattr(con, "subtarget", "")
        if (subtarget != entry.get("bone")
                and subtarget != entry.get("helper_bone", "")):
            continue
        if entry.get("obj") and entry.get("obj") != target_name:
            continue
        return True
    return False


def _constraint_subtarget_valid(con):
    """True se il subtarget del constraint esiste ancora nell'armatura target."""
    subtarget = getattr(con, "subtarget", "")
    if not subtarget:
        return True
    target = getattr(con, "target", None)
    if target is None or getattr(target, "type", None) != 'ARMATURE':
        return False
    # In Edit Mode le ossa non sono ancora nella collezione data.bones:
    # non e' un errore, si rimanda il controllo.
    if getattr(target, "mode", None) == 'EDIT':
        return True
    try:
        return subtarget in target.data.bones
    except (AttributeError, TypeError):
        return False


def _prune_registry(owner, pose_bones=None, removed_helpers=None):
    """Elimina dal registro le voci orfane o non piu' coerenti.

    Una voce viene rimossa se il constraint non esiste, se il tipo e' cambiato
    rispetto a quello registrato o se il subtarget non esiste piu'. Se
    ``removed_helpers`` e' un contenitore, le coppie ``(oggetto, osso)`` delle
    ossa helper di rest ricordate dalle voci rimosse ci finiscono dentro: chi
    chiama decide se ripulirle (qui non si tocca la scena).
    """
    reg = _read_registry(owner)
    if not reg:
        return 0
    if pose_bones is None:
        pose_bones = owner.pose.bones if owner is not None else ()
    removed = 0

    def _annotate_helper(entry):
        """Annota l'helper di rest di una voce che sta per essere rimossa."""
        if removed_helpers is None or not isinstance(entry, dict):
            return
        helper_bone = entry.get("helper_bone")
        if not helper_bone:
            return
        coppia = (entry.get("helper_obj") or owner.name, helper_bone)
        # Chi chiama puo' passare un set (bake) o una lista: si usa il metodo
        # del contenitore senza imporne il tipo.
        if hasattr(removed_helpers, "add"):
            removed_helpers.add(coppia)
        else:
            removed_helpers.append(coppia)

    for bone_name in list(reg.keys()):
        pose_bone = pose_bones.get(bone_name)
        if pose_bone is None:
            # Osso sparito: le voci se ne vanno comunque, ma prima si annotano
            # gli helper di rest da ripulire (qui non si tocca la scena).
            entries = reg.get(bone_name)
            if isinstance(entries, dict):
                for entry in entries.values():
                    _annotate_helper(entry)
            removed += len(reg.pop(bone_name, {}) or {})
            continue
        existing = {con.name: con for con in pose_bone.constraints}
        entries = reg.get(bone_name, {})
        if not isinstance(entries, dict):
            reg.pop(bone_name, None)
            continue
        for con_name in list(entries.keys()):
            con = existing.get(con_name)
            entry = entries.get(con_name)
            stale = con is None
            if not stale:
                registered_type = (
                    entry.get("type") if isinstance(entry, dict) else None
                )
                if registered_type and registered_type != con.type:
                    stale = True
                elif not _constraint_subtarget_valid(con):
                    stale = True
            if stale:
                _annotate_helper(entry)
                entries.pop(con_name, None)
                removed += 1
        if not entries:
            reg.pop(bone_name, None)
    _write_registry(owner, reg)
    return removed


def _is_pose_bone_selected(pb) -> bool:
    """Compatibilità selezione PoseBone tra Blender 3.6 (pb.bone.select) e 4.0+/5.x (pb.select)."""
    if hasattr(pb, "select"):
        return bool(pb.select)
    return bool(pb.bone and pb.bone.select)


def _find_all_generated(arm_obj, pose_bone, con_type=None):
    """Ritorna i constraint creati da questo addon sull'osso."""
    return [
        con for con in pose_bone.constraints
        if (con_type is None or con.type == con_type)
        and _is_generated(arm_obj, pose_bone, con)
    ]


def _find_generated_constraint(arm_obj, pose_bone, con_type=None):
    """Ritorna il primo constraint creato da questo addon."""
    generated = _find_all_generated(arm_obj, pose_bone, con_type)
    return generated[0] if generated else None


def _find_matching_copy(pose_bone, target_obj, src_name, settings):
    """Cerca un constraint equivalente a quello che si vorrebbe creare.

    Considera anche il tipo: con Copy Rotation selezionato, un Copy Transforms
    presente sull'osso non e' un duplicato, e viceversa.
    """
    for con in pose_bone.constraints:
        if _configured_constraint_matches(con, target_obj, src_name, settings):
            return con
    return None


def _apply_stack_position(pose_bone, con, settings):
    """Sposta il constraint nella posizione richiesta dentro lo stack dell'osso.

    Blender indicizza lo stack dall'alto: 0 = primo eseguito, vince sugli altri.
    """
    position = getattr(settings, "stack_position", 'BOTTOM') or 'BOTTOM'
    constraints = pose_bone.constraints
    if len(constraints) < 2 or position == 'BOTTOM':
        return

    current_index = constraints.find(con.name)
    if current_index == -1:
        return

    if position == 'TOP':
        target_index = 0
    elif position == 'BEFORE_IK':
        # Primo constraint IK eseguito prima del nostro: ci mettiamo davanti
        target_index = None
        for i, other in enumerate(constraints):
            if i == current_index:
                continue
            if other.type == 'IK' and i < current_index:
                target_index = i
                break
        if target_index is None:
            return
    else:
        return

    if current_index == target_index:
        return
    constraints.move(current_index, target_index)


def _configure_constraint(con, con_name, target_obj, src_name, settings):
    """Imposta nome, target, subtarget, spazi, influenza e opzioni fini.

    Ritorna una lista di avvisi (stringhe) relativi a opzioni che il tipo di
    constraint scelto non supporta, cosi' l'operatore puo' riportarle.
    """
    warnings = []
    con_type = getattr(con, "type", _constraint_type(settings))

    con.name = con_name
    con.target = target_obj
    con.subtarget = src_name

    try:
        con.target_space = settings.target_space
    except (TypeError, ValueError):
        pass
    try:
        con.owner_space = settings.owner_space
    except (TypeError, ValueError):
        pass

    con.influence = settings.influence

    # --- Modulo 2 + 5: mix adattato al tipo di constraint ---
    mix_value, mix_note = _resolved_mix_mode(settings, con_type)
    if mix_note:
        warnings.append(mix_note)
    if mix_value and mix_value != 'REPLACE':
        try:
            con.mix_mode = mix_value
        except (AttributeError, TypeError, ValueError):
            warnings.append(
                f"Impossibile impostare il mix '{mix_value}' su {con_type}."
            )

    # use_offset autonomo solo su Copy Location/Scale (su Copy Rotation è mix)
    wants_offset = bool(getattr(settings, "use_offset", False))
    if _constraint_supports_offset(con_type):
        try:
            con.use_offset = wants_offset
        except (AttributeError, TypeError, ValueError):
            warnings.append("Impossibile impostare 'Usa offset'.")
    elif wants_offset:
        label = CONSTRAINT_TYPE_LABELS.get(con_type, con_type)
        if _constraint_supports(con_type, "use_offset"):
            warnings.append(
                f"Su {label} 'Usa offset' dipende da Mix: usa 'Mix' = Offset."
            )
        else:
            warnings.append(f"'Usa offset' non esiste su {label}: ignorato.")

    # remove_target_shear esiste solo su Copy Transforms
    if getattr(settings, "remove_target_shear", False):
        if _constraint_supports(con_type, "remove_target_shear"):
            try:
                con.remove_target_shear = True
            except (AttributeError, TypeError, ValueError):
                warnings.append("Impossibile impostare 'Rimuovi shear'.")
        else:
            warnings.append(
                f"'Rimuovi shear' non esiste su "
                f"{CONSTRAINT_TYPE_LABELS.get(con_type, con_type)}: ignorato."
            )

    return warnings


def _configured_constraint_matches(con, target_obj, src_name, settings):
    """True se il constraint esistente corrisponde gia' alla configurazione.

    Usato dal controllo duplicati: se il tipo o le opzioni differiscono, il
    constraint non e' equivalente e va aggiornato o ignorato, non riusato.
    """
    if con.type != _constraint_type(settings):
        return False
    if con.target != target_obj or con.subtarget != src_name:
        return False
    if getattr(con, "owner_space", None) != settings.owner_space:
        return False
    if getattr(con, "target_space", None) != settings.target_space:
        return False
    if not _float_close(con.influence, settings.influence):
        return False

    mix_value, _ = _resolved_mix_mode(settings, con.type)
    if mix_value and getattr(con, "mix_mode", 'REPLACE') != mix_value:
        return False

    wants_offset = bool(getattr(settings, "use_offset", False))
    if _constraint_supports_offset(con.type):
        if bool(getattr(con, "use_offset", False)) != wants_offset:
            return False

    wants_shear = bool(getattr(settings, "remove_target_shear", False))
    if _constraint_supports(con.type, "remove_target_shear"):
        if bool(getattr(con, "remove_target_shear", False)) != wants_shear:
            return False

    return True


# --- Ossa helper di rest -----------------------------------------------------
# Per copiare la posa di rest di un osso che vive in un'altra armatura serve
# un osso di appoggio nell'armatura che ospita il constraint: un osso statico
# allineato alla posa di rest della destinazione. Il prefisso lo rende
# riconoscibile (e ripulibile) anche quando il registro e' perso: la pulizia
# non deve mai toccare le ossa del rig.
_REST_HELPER_PREFIX = "ACTD_REST_"
_REST_HELPER_COLLECTION = "ACTD_HELPERS"


def _truncate_utf8(text, max_bytes):
    """Tronca ``text`` entro ``max_bytes`` byte UTF-8 senza spezzare caratteri.

    Il limite di 63 byte dei nomi osso si misura sui byte, non sui caratteri:
    un nome accentato tagliato a meta' sequenza sarebbe invalido, quindi si
    tronca il testo e si scarta la sequenza incompleta.
    """
    if max_bytes <= 0 or not text:
        return ""
    dati = text.encode("utf-8")
    if len(dati) <= max_bytes:
        return text
    return dati[:max_bytes].decode("utf-8", "ignore")


def _make_rest_helper_name(dst_bone, existing_names):
    """Nome deterministico dell'osso helper di rest di ``dst_bone``.

    Prefisso fisso piu' il nome della destinazione, entro 63 byte UTF-8; se il
    nome e' gia' occupato si aggiunge ``_01``, ``_02``, ... sempre entro il
    limite. Stessa destinazione e stessi nomi occupati danno lo stesso nome,
    quindi rigenerare gli helper non ne accumula di nuovi.
    """
    nomi = existing_names or ()
    limite = 63
    base = _truncate_utf8(_REST_HELPER_PREFIX + (dst_bone or ""), limite)
    if base not in nomi:
        return base
    indice = 0
    while True:
        indice += 1
        suffisso = "_%02d" % indice
        radice = _truncate_utf8(
            _REST_HELPER_PREFIX + (dst_bone or ""), limite - len(suffisso)
        )
        candidato = radice + suffisso
        if candidato not in nomi:
            return candidato


def _is_rest_helper_referenced(helper_obj, helper_bone):
    """True se un constraint o una voce di registro usano ancora l'helper.

    Il constraint e' la prova diretta (target + subtarget); il registro copre
    le voci che ricordano l'helper anche quando il constraint e' stato
    rinominato o sta per essere ricreato. Si scorrono tutte le armature: la
    destinazione puo' stare in un oggetto diverso da quello dell'helper.
    """
    if not helper_bone:
        return False
    # Senza oggetto non si puo' provare che l'helper sia libero: si risponde
    # di si', cosi' un chiamante distratto non cancella ossa in uso.
    if helper_obj is None:
        return True
    nome_oggetto = helper_obj.name
    for arm in bpy.data.objects:
        if getattr(arm, "type", None) != 'ARMATURE':
            continue
        for pose_bone in arm.pose.bones:
            for con in pose_bone.constraints:
                if getattr(con, "subtarget", "") != helper_bone:
                    continue
                target = getattr(con, "target", None)
                if target is not None and target.name == nome_oggetto:
                    return True
        for entries in _read_registry(arm).values():
            if not isinstance(entries, dict):
                continue
            for entry in entries.values():
                if not isinstance(entry, dict):
                    continue
                if entry.get("helper_bone") != helper_bone:
                    continue
                if (entry.get("helper_obj") or arm.name) == nome_oggetto:
                    return True
    return False


# --- Orientamento di rest dell'helper ---------------------------------------
# Con scale non uniformi sugli oggetti l'orientamento dell'helper non si ricava
# piu' moltiplicando quaternioni: la matrice del mondo porta anche la scala, e
# il quaternione di una matrice scalata non e' la rotazione che il constraint
# copia. Il solver lavora sulle matrici 3x3 e restituisce una rotazione
# ORTOGONALE, la sola rappresentabile da testa, coda e roll di un osso.
_SCALA_MINIMA = 1e-8


def _orth_y_bisector(mat3):
    """Rotazione ortogonale che conserva l'asse Y della matrice.

    L'asse Y (direzione testa-coda dell'osso) resta quello di ``mat3``; l'asse X
    si ricava dalla bisettrice fra la X proiettata e la X dedotta dalla Z
    (``y x z``), cosi' lo scarto di ortogonalita' portato dalla scala si divide
    fra i due assi invece di finire tutto su uno. Con colonne degeneri si
    ripiega sull'orientamento minimo che tiene comunque l'asse Y.
    """
    y_axis = mat3.col[1].to_3d()
    if y_axis.length <= _SCALA_MINIMA:
        return mathutils.Matrix.Identity(3)
    y_axis.normalize()
    x_raw = mat3.col[0].to_3d()
    z_raw = mat3.col[2].to_3d()
    x_flat = x_raw - y_axis * x_raw.dot(y_axis)
    z_flat = z_raw - y_axis * z_raw.dot(y_axis)
    candidati = []
    if x_flat.length > _SCALA_MINIMA:
        candidati.append(x_flat.normalized())
    if z_flat.length > _SCALA_MINIMA:
        candidati.append(y_axis.cross(z_flat.normalized()))
    if not candidati:
        return y_axis.to_track_quat('Y', 'Z').to_matrix()
    x_axis = candidati[0]
    if len(candidati) > 1:
        x_axis = x_axis + candidati[1]
        if x_axis.length <= _SCALA_MINIMA:
            x_axis = candidati[0]
    x_axis.normalize()
    z_axis = x_axis.cross(y_axis)
    return mathutils.Matrix((x_axis, y_axis, z_axis)).transposed()


def _q_err_vec(q_dst, q_cur):
    """Vettore errore asse*angolo sul cammino minimo fra due quaternioni."""
    q_err = q_dst @ q_cur.inverted()
    if q_err.w < 0.0:
        q_err = -q_err
    axis, ang = q_err.to_axis_angle()
    return axis * ang


def _lm_so3(residuo_fn, q_starts):
    """Levenberg-Marquardt smorzato su SO(3) con multi-start.

    A differenza del passo fisso (che puo' bloccarsi su assi antiparalleli a
    180 gradi o su scale molto anisotrope), ``lam`` si adatta ad ogni
    tentativo (diminuisce quando accetta, cresce quando rifiuta) e piu' punti
    iniziali evitano la discontinuita' a 180 gradi.
    """
    id3 = mathutils.Matrix.Identity(3)
    axes = (
        mathutils.Vector((1.0, 0.0, 0.0)),
        mathutils.Vector((0.0, 1.0, 0.0)),
        mathutils.Vector((0.0, 0.0, 1.0)),
    )
    eps = 1e-5
    best_q = q_starts[0].copy()
    best_err = residuo_fn(best_q).length
    for q0 in q_starts:
        q_cur = q0.copy()
        r = residuo_fn(q_cur)
        cur_err = r.length
        if cur_err < best_err:
            best_q, best_err = q_cur.copy(), cur_err
        lam = 1e-4
        for _ in range(48):
            if cur_err <= 1e-7:
                break
            cols = []
            for ax in axes:
                q_p = (mathutils.Quaternion(ax, eps) @ q_cur).normalized()
                cols.append((residuo_fn(q_p) - r) / eps)
            J = mathutils.Matrix((cols[0], cols[1], cols[2])).transposed()
            JT = J.transposed()
            JTJ = JT @ J
            JTr = JT @ r
            accepted = False
            for _ in range(12):
                A = JTJ + lam * id3
                try:
                    delta = -(A.inverted() @ JTr)
                except ValueError:
                    lam *= 10.0
                    continue
                d_len = delta.length
                if d_len <= 1e-12:
                    break
                if d_len > 0.5:
                    delta = delta * (0.5 / d_len)
                    d_len = 0.5
                d_axis = delta / d_len
                q_cand = (
                    mathutils.Quaternion(d_axis, d_len) @ q_cur
                ).normalized()
                r_cand = residuo_fn(q_cand)
                cand_err = r_cand.length
                if cand_err < cur_err:
                    q_cur, r, cur_err = q_cand, r_cand, cand_err
                    if cur_err < best_err:
                        best_q, best_err = q_cur.copy(), cur_err
                    lam = max(1e-8, lam * 0.25)
                    accepted = True
                    break
                lam *= 10.0
                if lam > 1e8:
                    break
            if not accepted:
                break
        if best_err <= 1e-7:
            break
    return best_q


def _solve_rest_helper_rot(target_obj, arm_obj, dst_bone, con_type):
    """Rotazione di rest da dare all'helper della coppia sorgente/destinazione.

    Il constraint copia la posa dell'helper: perche' la destinazione resti
    sulla propria posa di rest, l'helper deve avere l'orientamento che, visto
    dall'armatura della destinazione, coincide con quello di rest. Con scale
    uniformi basta ``q_local`` (la moltiplicazione di quaternioni usata fin
    dalla 1.7.0); con scale non uniformi o riflesse si ragiona sulle matrici
    3x3, perche' il quaternione di una matrice scalata non e' la rotazione
    copiata:

    - COPY_ROTATION copia solo la rotazione: Levenberg-Marquardt su SO(3) cerca
      la rotazione di mondo che produce ``q_dst`` in destinazione, poi su
      ``T3`` positivo fissa l'asse Y locale e rifinisce il roll (64 campioni +
      32 iterazioni ternarie sull'errore finale in destinazione), mentre con
      scala sorgente riflessa (``det(T3) < 0``) ottimizza direttamente contro
      la valutazione Euler di Blender;
    - COPY_TRANSFORMS (e i tipi su matrice intera) usano Levenberg-Marquardt
      su SO(3) direttamente contro ``D3^-1 @ T3``, cosi' convergono anche con
      scale estreme (25:1, 50:1, 100:1) e assi antiparalleli.

    Con matrici singolari (scala nulla su un asse) una rotazione migliore non
    e' definita e si ricade su ``q_local``.
    """
    world_src = target_obj.matrix_world
    world_dst = arm_obj.matrix_world
    T3 = world_src.to_3x3()
    D3 = world_dst.to_3x3()
    q_dst = dst_bone.matrix_local.to_quaternion()
    q_world = world_dst.to_quaternion() @ q_dst
    q_local = world_src.to_quaternion().inverted() @ q_world
    if (abs(T3.determinant()) <= _SCALA_MINIMA
            or abs(D3.determinant()) <= _SCALA_MINIMA):
        return q_local.to_matrix()

    def _errore(q_a, q_b):
        """Angolo (radianti) fra due rotazioni, insensibile alla copertura doppia."""
        coseno = abs(max(-1.0, min(1.0, q_a.normalized().dot(q_b.normalized()))))
        return 2.0 * math.acos(coseno)

    if con_type == 'COPY_ROTATION':
        d3_inv = D3.inverted()
        s_diag = mathutils.Matrix.Diagonal((D3 @ dst_bone.matrix_local.to_3x3()).to_scale())

        def _residuo(q):
            q_cur = (d3_inv @ q.to_matrix() @ s_diag).to_quaternion()
            return _q_err_vec(q_dst, q_cur)

        q_d3_guess = (D3 @ q_dst.to_matrix()).to_quaternion()
        starts = [
            q_world,
            q_d3_guess,
            (mathutils.Quaternion((1.0, 0.0, 0.0), math.pi) @ q_world).normalized(),
            (mathutils.Quaternion((0.0, 1.0, 0.0), math.pi) @ q_world).normalized(),
        ]
        best_q = _lm_so3(_residuo, starts)
        r_target = best_q.to_matrix()

        # Scala sorgente riflessa (det < 0): Blender scompone world_src
        # portando il segno fuori dalla rotazione oggetto e poi estrae Euler
        # XYZ dal bisector Y invertito.
        if T3.determinant() < 0.0:
            _, q_ob, s_ob = world_src.decompose()
            T3_eff = q_ob.to_matrix() @ mathutils.Matrix.Diagonal(
                (abs(s_ob.x), abs(s_ob.y), abs(s_ob.z))
            )

            def _residuo_neg(q):
                r_w = (
                    _orth_y_bisector(T3_eff @ q.to_matrix()) * -1.0
                ).to_euler('XYZ').to_matrix()
                q_cur = (d3_inv @ r_w @ s_diag).to_quaternion()
                return _q_err_vec(q_dst, q_cur)

            q_start_neg = q_ob.inverted() @ best_q
            neg_starts = [
                q_local,
                q_start_neg,
                (mathutils.Quaternion((1.0, 0.0, 0.0), math.pi) @ q_start_neg).normalized(),
                (mathutils.Quaternion((0.0, 1.0, 0.0), math.pi) @ q_start_neg).normalized(),
                (mathutils.Quaternion((0.0, 0.0, 1.0), math.pi) @ q_start_neg).normalized(),
            ]
            return _lm_so3(_residuo_neg, neg_starts).to_matrix()

        y_loc = T3.inverted() @ r_target.col[1].to_3d()
        if y_loc.length <= _SCALA_MINIMA:
            return q_local.to_matrix()
        y_loc.normalize()
        # Base di partenza con l'asse Y gia' sulla direzione scelta: il roll
        # deve cercare solo il giro attorno a quell'asse.
        base = y_loc.to_track_quat('Y', 'Z').to_matrix()

        def _errore_roll(angolo):
            rot = mathutils.Matrix.Rotation(angolo, 3, y_loc) @ base
            r_w = _orth_y_bisector(T3 @ rot)
            return _errore((d3_inv @ r_w @ s_diag).to_quaternion(), q_dst)

        n_grid = 64
        passo = (2.0 * math.pi) / n_grid
        migliore = -math.pi
        errore_minimo = _errore_roll(migliore)
        for indice in range(1, n_grid):
            angolo = -math.pi + passo * indice
            errore = _errore_roll(angolo)
            if errore < errore_minimo:
                errore_minimo = errore
                migliore = angolo
        # 32 iterazioni di rifinitura ternaria dentro il passo della griglia:
        # mantiene la precisione sub-millesimale anche a scale 100:1.
        basso = migliore - passo
        alto = migliore + passo
        for _ in range(32):
            terzo = (alto - basso) / 3.0
            primo = basso + terzo
            secondo = alto - terzo
            if _errore_roll(primo) <= _errore_roll(secondo):
                alto = secondo
            else:
                basso = primo
        return mathutils.Matrix.Rotation(
            0.5 * (basso + alto), 3, y_loc
        ) @ base

    # COPY_TRANSFORMS (e i tipi che copiano la matrice intera): Levenberg-
    # Marquardt su SO(3) diretto rispetto a ``D3^-1 @ T3``.
    M = D3.inverted() @ T3

    def _residuo_ct(q):
        q_cur = (M @ q.to_matrix()).to_quaternion()
        return _q_err_vec(q_dst, q_cur)

    q_inv_m = (M.inverted() @ q_dst.to_matrix()).to_quaternion()
    starts_ct = [
        q_local,
        q_inv_m,
        (mathutils.Quaternion((1.0, 0.0, 0.0), math.pi) @ q_local).normalized(),
        (mathutils.Quaternion((0.0, 1.0, 0.0), math.pi) @ q_local).normalized(),
    ]
    return _lm_so3(_residuo_ct, starts_ct).to_matrix()


def _ensure_rest_helpers(target_obj, arm_obj, specs, con_type='COPY_TRANSFORMS'):
    """Crea o aggiorna le ossa helper di rest su ``target_obj``.

    ``specs`` e' una lista di ``(dst_name, src_name, existing_helper_name)``:
    la destinazione e' l'osso di ``arm_obj`` di cui si copia la posa di rest,
    la sorgente e' l'osso di ``target_obj`` sotto cui appendere l'helper,
    ``existing_helper_name`` il nome gia' registrato (vuoto se non c'e').
    ``con_type`` e' il tipo di constraint che usera' l'helper: decide il
    criterio con cui si risolve l'orientamento (rotazione pura o matrice
    intera).
    Una sola transizione OBJECT -> EDIT -> OBJECT per tutte le voci, con
    oggetto attivo e modo iniziali sempre ripristinati. Ritorna
    ``{dst_name: nome_osso_helper}``.
    """
    if (target_obj is None or getattr(target_obj, "type", None) != 'ARMATURE'
            or arm_obj is None or not specs):
        return {}
    mappa = {}
    view_layer = bpy.context.view_layer
    attivo_orig = view_layer.objects.active
    modo_orig = (
        getattr(attivo_orig, "mode", 'OBJECT')
        if attivo_orig is not None else 'OBJECT'
    )
    dst_bones = arm_obj.data.bones
    entrato_in_edit = False
    try:
        # L'oggetto attivo puo' stare in Pose Mode: prima si torna in OBJECT,
        # poi si passa all'armatura che ospita gli helper.
        if (attivo_orig is not None and attivo_orig is not target_obj
                and attivo_orig.mode != 'OBJECT'):
            bpy.ops.object.mode_set(mode='OBJECT')
        view_layer.objects.active = target_obj
        if target_obj.mode != 'EDIT':
            bpy.ops.object.mode_set(mode='EDIT')
        entrato_in_edit = True
        data = target_obj.data
        edit_bones = data.edit_bones
        col = None
        collezioni = getattr(data, "collections", None)
        if collezioni is not None:
            col = collezioni.get(_REST_HELPER_COLLECTION)
            if col is None:
                col = collezioni.new(_REST_HELPER_COLLECTION)
            # Collezione nascosta: gli helper non devono sporcare il rig.
            if hasattr(col, "is_visible"):
                col.is_visible = False
        for dst_name, src_name, existing in specs:
            dst_bone = dst_bones.get(dst_name)
            src_eb = edit_bones.get(src_name)
            if dst_bone is None or src_eb is None:
                continue
            nome = existing or _make_rest_helper_name(
                dst_name, set(edit_bones.keys())
            )
            eb = edit_bones.get(nome)
            if eb is None:
                eb = edit_bones.new(nome)
            eb.use_deform = False
            eb.use_connect = False
            eb.parent = src_eb
            # Testa sull'osso sorgente, lunghezza della destinazione e
            # orientamento di rest della destinazione riportato nello spazio
            # di target_obj (le due armature possono avere mondi e scale
            # diversi: il solver tiene conto anche delle scale non uniformi).
            testa = src_eb.head.copy()
            rot_mat = _solve_rest_helper_rot(
                target_obj, arm_obj, dst_bone, con_type
            )
            lunghezza = max(float(dst_bone.length or src_eb.length or 0.1), 0.05)
            eb.head = testa
            eb.tail = testa + rot_mat @ mathutils.Vector((0.0, lunghezza, 0.0))
            eb.align_roll(rot_mat @ mathutils.Vector((0.0, 0.0, 1.0)))
            if col is not None:
                col.assign(eb)
            mappa[dst_name] = eb.name
    finally:
        if entrato_in_edit or target_obj.mode == 'EDIT':
            bpy.ops.object.mode_set(mode='OBJECT')
        if attivo_orig is not None:
            view_layer.objects.active = attivo_orig
            modo_attuale = getattr(attivo_orig, "mode", 'OBJECT')
            if modo_orig != 'OBJECT' and modo_attuale != modo_orig:
                try:
                    bpy.ops.object.mode_set(mode=modo_orig)
                except RuntimeError:
                    pass
    return mappa


def _cleanup_unreferenced_rest_helpers(candidates):
    """Rimuove le ossa helper di rest che nessuno usa piu'.

    ``candidates`` e' un contenitore di coppie ``(oggetto, osso)`` raccolte
    dalle voci di registro rimosse. Si toccano solo le ossa con il prefisso
    degli helper e solo se nessun constraint o voce di registro le referenzia,
    con una sola transizione OBJECT -> EDIT -> OBJECT per armatura. Ritorna il
    numero di ossa rimosse.
    """
    if not candidates:
        return 0
    per_oggetto = {}
    for obj_name, bone_name in set(candidates):
        if not bone_name or not bone_name.startswith(_REST_HELPER_PREFIX):
            continue
        obj = bpy.data.objects.get(obj_name)
        if obj is None or getattr(obj, "type", None) != 'ARMATURE':
            continue
        if bone_name not in obj.data.bones:
            continue
        if _is_rest_helper_referenced(obj, bone_name):
            continue
        per_oggetto.setdefault(obj_name, (obj, []))[1].append(bone_name)
    rimossi = 0
    view_layer = bpy.context.view_layer
    for obj_name in sorted(per_oggetto):
        obj, nomi = per_oggetto[obj_name]
        attivo_orig = view_layer.objects.active
        modo_orig = (
            getattr(attivo_orig, "mode", 'OBJECT')
            if attivo_orig is not None else 'OBJECT'
        )
        entrato_in_edit = False
        try:
            if (attivo_orig is not None and attivo_orig is not obj
                    and attivo_orig.mode != 'OBJECT'):
                bpy.ops.object.mode_set(mode='OBJECT')
            view_layer.objects.active = obj
            if obj.mode != 'EDIT':
                bpy.ops.object.mode_set(mode='EDIT')
            entrato_in_edit = True
            data = obj.data
            edit_bones = data.edit_bones
            for nome in nomi:
                eb = edit_bones.get(nome)
                if eb is None:
                    continue
                edit_bones.remove(eb)
                rimossi += 1
        except RuntimeError:
            # Armatura nascosta o non editabile: la pulizia e' best-effort e
            # non deve interrompere chi chiama (bake, applica constraint).
            continue
        finally:
            if entrato_in_edit or obj.mode == 'EDIT':
                bpy.ops.object.mode_set(mode='OBJECT')
            collezioni = getattr(obj.data, "collections", None)
            if collezioni is not None:
                col = collezioni.get(_REST_HELPER_COLLECTION)
                if col is not None and len(col.bones) == 0:
                    collezioni.remove(col)
            if attivo_orig is not None:
                view_layer.objects.active = attivo_orig
                modo_attuale = getattr(attivo_orig, "mode", 'OBJECT')
                if modo_orig != 'OBJECT' and modo_attuale != modo_orig:
                    try:
                        bpy.ops.object.mode_set(mode=modo_orig)
                    except RuntimeError:
                        pass
    return rimossi
