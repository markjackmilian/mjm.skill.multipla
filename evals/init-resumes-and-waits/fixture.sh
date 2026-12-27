#!/bin/bash
set -eu
cat > multipla-init.md <<'EOF'
# Appunti della creazione

## Lingue
- Conversazione: it
- Spec: en

## Scoperta, confermata dall'utente
- Prodotto: un promemoria per annaffiare le piante di casa.
- Chi lo usa: una persona sola, a casa sua.
- Dove e per quanto: pochi secondi alla volta, in piedi vicino alle piante.
- Cosa fa più spesso: guarda quali piante vanno annaffiate oggi e segna quelle annaffiate.
- Dispositivi: un iPhone.
- Cosa serve dal dispositivo: le notifiche.

## Piattaforme scelte
- `ios`: iOS, con verticale

## Impostazioni
- Nome dell'app: Annaffia
- iOS, identificatore (`bundle_id`): com.example.annaffia
- iOS, versione minima (`min_os`): 18.0

## Skill per gli agenti
- nessuna
EOF
