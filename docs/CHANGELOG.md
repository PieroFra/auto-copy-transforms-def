# Changelog

Tutte le modifiche rilevanti di A.C.T.D. (Auto Copy Transforms DEF) sono
documentate in questo file. Le date si riferiscono all'anno 2026.

## [1.6.0] - 2026-12-04

### Aggiunto

- Report shear azionabile (M5): ogni riga del report bake/export prep porta
  l'osso con shear, il padre responsabile e la sua scala, con coda "e altri
  N" al posto del taglio silenzioso; `diagnose_rig` aggiunge un finding di
  livello warning per i padri con scala non uniforme, visibile in "Verifica
  rig" prima di applicare o fare il bake.
- Avviso di versione del backup (M7): il campo `versione` del payload JSON
  viene letto e riportato, con avviso esplicito quando il backup viene da una
  versione diversa dell'addon.
- Avviso keyframe dopo REMOVE (M7): il report del restore conta le ossa da
  ripristinare che hanno già keyframe di bake (rischio doppia posa con
  `owner_space` LOCAL); nessuna cancellazione automatica.
- `invoke` del restore apre il file browser nella cartella dei backup (M7).
- Nuova suite reale `test_export_gltf.py` (M8): rig con constraint generati,
  `actd.export_prep`, export `bpy.ops.export_scene.gltf`, reimport in scena
  vuota e confronto delle matrici mondiali osso per osso; round-trip con
  azione post-bake MUTE e REMOVE, delta peggiore 5.36e-07.
- Paragrafo shear/export nei README e in `SPEC.md` (M5, M10): limite
  intrinseco di T/R/S e di glTF/FBX, le due vie pratiche (padre a scala
  uniforme oppure osso correttivo manuale) e cosa l'export glTF non
  trasporta (shear, ossa senza pesi).

### Corretto

- Fedeltà del restore dal backup (M6): influenza 0.0 non viene più riportata
  a 1.0, i constraint manuali salvati da REPLACE non entrano più nel registro
  dei generati, la posizione -1 o assente non muove più il constraint e lo
  schema del backup salva ora anche `use_offset`, `remove_target_shear` e
  `head_tail` (lettura tollerante: i backup della 1.5.0 continuano a
  funzionare).

### Test

- `test_mod_bake.py` riscritta senza mock (M4): sezione shear con scena reale
  (padre a scala non uniforme e figlio COPY_TRANSFORMS da sorgente ruotata),
  asserzioni su nome osso, conteggio e delta misurato dopo MUTE.
- Regressione completa: 19 suite, 913/913 controlli superati, 0 fallimenti.

### Documentazione

- Riallineamento documentale (M10): `SPEC.md` allineato all'addon attivo
  (pacchetto generato da moduli), alla 1.6.0 e alla tabella delle 19 suite;
  `docs/DEVELOPMENT.md`, `docs/RELEASE_CHECKLIST.md` e `AGENTS.md` portati a
  19 suite / 913 controlli e alla versione corrente 1.6.0.

## [1.5.0] - 2026-11-30

### Aggiunto

- Bake per esportazione (`actd.bake_generated`): trasforma in keyframe
  visivi i soli constraint generati (registro), con azione post-bake
  lascia / muta / rimuovi (rimozione con backup JSON automatico).
- Preparazione all'export (`actd.export_prep`): un click fa bake e mute di
  tutti i generati in scena, con avviso dei constraint manuali che non si
  esporteranno e rilevamento dello shear non rappresentabile.
- Ripristino da backup (`actd.restore_backup`): ricrea i constraint da un
  file `actd_replace_backup_*.json` (nome, tipo, target, influenza, spazi,
  stato muto e posizione nello stack) e li rimette nel registro.
- Pannello dedicato "Bake ed esportazione"; pulsante Ripristina in
  Manutenzione.

### Corretto

- AXIS_ANGLE: `rotation_axis_angle` su Blender 5.2 è `(angolo, x, y, z)`;
  il bake scriveva `(x, y, z, angolo)` e la posa divergeva dopo mute.

### Test

- `test_mod_bake.py` (61 controlli), `test_mod_restore.py` (36) e le due
  suite di caccia (19 + 16): regressione completa 831 controlli su 18
  suite.

## [1.4.0] - 2026-11-30

### Cambiamenti incompatibili

- REPLACE protetto: i constraint manuali si rimuovono solo con conferma
  esplicita, e un backup JSON automatico viene scritto prima di ogni
  sostituzione (se il backup non si scrive, la sostituzione è annullata).

## [1.3.2] - 2026-11-16

### Corretto

- KEEP: il conteggio è per tipo di constraint. Sullo stesso bone coesistono
  Copy Location, Copy Rotation e Copy Scale, ciascuno controllato sul proprio
  tipo: niente più "esiste già" quando i tipi sono diversi.
- REPLACE: tocca solo i constraint generati dall'addon; quelli creati a mano
  restano al loro posto, anche senza passare dalla conferma.
- Nomi distinti per tipo per i constraint generati (uno per tipo invece di un
  nome unico), riconoscibili al volo nello stack del modifier.

## [1.3.1] - 2026-11-04

### Cambiato

- Allineamento di versione a 1.3.1: `bl_info`, manifest dell'estensione e
  testi del pacchetto.

## [1.3.0] - 2026-10-27

### Cambiato

- Direzione standard del rigging: i constraint Copy Transforms vengono ora
  creati sui bone `DEF_` (owner), con `MCH_` come sorgente, coerentemente
  con la convenzione dei rig di produzione.
- Rimossi i riferimenti testuali alla direzione inversa (constraint su `MCH_`
  con sorgente `DEF_`) da documentazione e testi della UI.

### Verifica

- 12 suite di test headless: 644/644 controlli verdi, 0 fallimenti.

## [1.2.0] - 2026-10-26

### Aggiunto

- Architettura "Moduli + Build Step": la fonte di verità sono i moduli in
  `actd_build\actd_mods\`, da cui `packaging\build_package.py` genera il
  pacchetto installabile `actd_build\auto_copy_transforms_def\`.

### Consolidato

- UI e diagnostica: pannelli, operatori e report di verifica riallineati
  alle nuove sorgenti modulari, senza cambiare il comportamento di default.
