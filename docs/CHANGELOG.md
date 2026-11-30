# Changelog

Tutte le modifiche rilevanti di A.C.T.D. (Auto Copy Transforms DEF) sono
documentate in questo file. Le date si riferiscono all'anno 2026.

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
