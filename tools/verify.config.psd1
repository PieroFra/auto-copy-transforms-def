@{
    # Artefatto generato importato dai test (__init__.py del pacchetto) e
    # moduli sorgente da compilare.
    Monolith      = 'actd_build\auto_copy_transforms_def\__init__.py'
    Sources       = @('actd_build\actd_mods')
    # Runner dei test: produce sia la tabella per suite sia il riepilogo.
    Runner        = 'actd_build\run_all_tests.ps1'
    RunnerArgs    = @('-MaxParallel', '8')
    # Totale atteso della regressione completa (22 suite).
    ExpectedTotal = 1179
    # Path sui quali viene misurata l'ampiezza del diff: i moduli sorgente e
    # i file generati del pacchetto (esclusi dal conteggio come artefatti build).
    DiffPaths     = @('actd_build/actd_mods', 'actd_build/auto_copy_transforms_def')
    # Indice AST dei simboli (mappa per l'Architetto).
    IndexOutput   = 'actd_build\INDEX.md'
    # Build step: i moduli sono la fonte di verita', il pacchetto generato e'
    # l'artefatto che i test importano. Senza build i test girerebbero su
    # codice vecchio.
    Build         = 'packaging\build_package.py'
}


