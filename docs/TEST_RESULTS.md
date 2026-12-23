# Test results

Environment: **Blender 5.2 LTS**, headless mode. Results recorded by the latest
regression run of the **v1.7.1** cycle (all **22 suites** rerun).

Command used for every suite:

```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe' `
  --background --factory-startup --python actd_build\<test>.py
```

Runner canonico (tutte le 22 suite **in parallelo, 8 istanze di Blender**,
conteggi attesi verificati):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File actd_build\run_all_tests.ps1
```

Verifica completa: build del pacchetto, controllo della sintassi e delle
suite Blender headless, con controllo dei conteggi attesi.

| Suite | Checks | Result |
|---|---:|---|
| `test_mod1.py` | 47/47 | SUPERATO |
| `test_mod2.py` | 18/18 | SUPERATO |
| `test_mod3.py` | 24/24 | SUPERATO |
| `test_mod4.py` | 47/47 | SUPERATO |
| `test_func1.py` | 5/5 | SUPERATO |
| `test_actd.py` | 106/106 | TUTTI I TEST SUPERATI |
| `test_mod_types.py` | 49/49 | SUPERATO |
| `test_keep_mixed_types.py` | 25/25 | SUPERATO |
| `test_mod_autoprefix.py` | 35/35 | SUPERATO |
| `test_mod_learn.py` | 40/40 | SUPERATO |
| `test_mod6.py` | 170/170 | SUPERATO |
| `test_i18n.py` | 67/67 | SUPERATO |
| `test_mod7.py` | 50/50 | SUPERATO |
| `test_mod_std.py` | 22/22 | SUPERATO |
| `test_mod_bake.py` | 80/80 | SUPERATO |
| `test_export_gltf.py` | 23/23 | SUPERATO |
| `test_mod_restore.py` | 76/76 | SUPERATO |
| `test_hunt_bake.py` | 19/19 | SUPERATO |
| `test_hunt_m2.py` | 16/16 | SUPERATO |
| `test_hunt_real_rig.py` | 31/31 | SUPERATO |
| `test_mod_profiles.py` | 57/57 | SUPERATO |
| `test_mod_rest_align.py` | 172/172 | SUPERATO |

**Total: 1,179/1,179 passed, 0 failures.**

Nell'esecuzione corrente `test_mod1.py`–`test_mod4.py` totalizzano **136/136**.

Esito delle suite: `SUPERATO`; la suite storica `test_actd.py` riporta
`TUTTI I TEST SUPERATI`.

L'immagine `docs/test-results.png` è un riepilogo grafico dei risultati,
non un output grezzo della console. Le schermate GUI in questa cartella sono
state catturate da una sessione Blender 5.2 reale tramite bridge locale, non
simulate.
