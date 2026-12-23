AUTO COPY TRANSFORMS DEF v1.7.1
===============================

Creatore: Pierfrancesco Diodato
Licenza: GPL-3.0-or-later


COSA FA
-------
Crea constraint di copia sulle ossa di destinazione (DEF_, ORG_, ecc.)
mappando automaticamente i nomi delle ossa sorgente (MCH_).
Default: COPY_TRANSFORMS, token MCH_ / DEF_.


FUNZIONI PRINCIPALI
-------------------
- Anteprima della mappatura e applicazione dei constraint.
- Tipi Copy Transforms, Copy Rotation, Copy Location, Copy Scale.
- Mix, spazi, influenza, offset e posizione nello stack.
- Filtro per bone collection e solo ossa deform.
- Diagnostica pre-flight del rig.
- Auto-prefisso e apprendimento del pattern da un constraint esistente.
- Manutenzione: converti in manuali, pulisci registro, mute, export CSV/JSON.
- Bake per esportazione (1.5.0): trasforma i constraint generati in
  keyframe visivi (glTF/FBX-safe), poi li lascia, muta o rimuove.
- Preparazione all'export (1.5.0): un click fa il bake e muta tutti i
  constraint generati in scena, con avviso dei constraint manuali che non
  si esporteranno.
- Ripristino da backup (1.5.0): ricrea i constraint registrati in un file
  actd_replace_backup_*.json, con nome, tipo, target, influenza, spazi,
  stato muto e posizione nello stack, rimettendoli nel registro dei
  generati.
- Ripristino fedele (1.6.0): il backup salva anche use_offset,
  remove_target_shear e head_tail; influenza 0.0 resta 0.0 e i constraint
  manuali restano manuali.
- Export provato sul file vero (1.6.0): il round-trip glTF (export e
  reimport) e' verificato osso per osso da una suite di regressione, delta
  peggiore 5.36e-07.
- Nota shear (1.6.0): lo shear non e' rappresentabile nei canali T/R/S ne'
  in glTF/FBX; il report indica il padre responsabile e la sua scala. Un
  export glTF non trasporta lo shear ne' le ossa senza pesi.
- Profili ecosistema e mappatura JSON (1.7.0): profili Mixamo, UE5 Mannequin,
  Rigify DEF, VRM-Bip e Auto-Rig Pro piu' Auto-Detect e import/export JSON
  delle coppie (supporta prefissi mixamorigN:).
- Compensazione assi di rest (1.7.0 / 1.7.1): ossa helper nascoste
  ACTD_REST_* opzionali con solver Levenberg-Marquardt SO(3) adattivo
  verificato fino a scale 25:1/50:1/100:1, assi antiparalleli e scale
  riflesse, con cleanup completo del ciclo di vita e restore.
- Pulsante "Informazioni / README" nella sidebar con autore e licenza.


INSTALLAZIONE COME ESTENSIONE (Blender 4.2+ / 5.x)
--------------------------------------------------
1. Apri Blender.
2. Edit > Preferences > Get Extensions.
3. Freccia in alto a destra > "Install from Disk...".
4. Seleziona il file auto_copy_transforms_def-1.7.1.zip.
5. Attiva "Auto Copy Transforms DEF".
6. Nella 3D View premi N e cerca la scheda "Auto Copy Transforms".


INSTALLAZIONE COME ADD-ON CLASSICO (Blender 4.2+ / 5.x)
-------------------------------------------------------
Il file .py standalone legacy è incluso solo nel RAR abbinato, non nello ZIP
dell'estensione.
1. Edit > Preferences > Add-ons.
2. Freccia in alto a destra > "Install from Disk...".
3. Estrai legacy/auto_copy_transforms_def.py dal RAR e selezionalo.
4. Attiva "Rigging: Auto Copy Transforms DEF".


COMPATIBILITA
-------------
Testato ufficialmente solo su Blender 5.2 LTS. Entrambi i percorsi di
installazione (add-on classico e manifest dell'estensione) dichiarano
Blender 4.2+. Blender 4.2-5.1 sono dichiarate compatibili ma non sono state
verificate con le suite documentate.

L'interfaccia segue la lingua di Blender: italiano o inglese.


NOTA SULL'AI
------------
Sviluppato con l'assistenza di AI, sotto la direzione, la revisione e la
responsabilità dell'autore.


LICENZA
-------
GPL-3.0-or-later. Il testo completo e' in LICENSE.txt.
