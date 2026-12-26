# multinative — design

Data: 2026-12-26
Stato: in revisione
Nome `multinative`: provvisorio, da confermare alla pubblicazione su GitHub.

## 1. Scopo

Un plugin per Claude Code che permette di costruire e mantenere la stessa app
su più piattaforme **native**, partendo solo da una specifica funzionale.

La tesi da verificare: i framework cross-platform risolvevano un problema di
costo, competenze e time to market, pagandolo con uno strato di astrazione
sopra le API native. Se un agente AI scrive il codice nativo di ogni
piattaforma, ciò che si condivide non è più il codice ma la **specifica**, e
ciò che tiene allineate le piattaforme sono i **test di accettazione**.

Il lavoro è diviso in tre sottoprogetti, in quest'ordine:

1. il plugin (questo documento);
2. una demo generata con il plugin, che serve da verifica (sezione 9);
3. un articolo Medium scritto con i risultati reali della demo (fuori da
   questo documento).

## 2. Decisioni prese

| Tema | Decisione |
|---|---|
| Piattaforme v1 | iOS (Swift, SwiftUI) e Android (Kotlin, Jetpack Compose) |
| Estendibilità | Una piattaforma = un file agente. Desktop previsto, non in v1 |
| Contratto tra piattaforme | Scenari di accettazione con ID stabile nella specifica |
| Test | Nativi per piattaforma (XCUITest, Compose UI Test), tracciati per ID |
| Parte visiva | Specifica funzionale + token di brand condivisi; UI idiomatica per piattaforma |
| Architettura | Plugin Claude Code: skill di orchestrazione, agenti isolati, script di tracciabilità |
| Lingua | File del plugin in inglese; la specifica dell'app nella lingua scelta nel wizard |

## 3. Regole invarianti

1. **Prima la specifica.** Nessuna modifica al codice di produzione senza uno
   scenario che la giustifichi.
2. **Agenti isolati.** Ogni agente di piattaforma legge `spec/`,
   `multinative.json` e la propria cartella. Non legge le cartelle delle altre
   piattaforme.
3. **Le ambiguità si risolvono nella specifica.** Un agente che trova un punto
   non chiaro non decide: restituisce la domanda. La risposta viene scritta
   nella specifica e vale per tutte le piattaforme.
4. **Finito significa matrice verde.** Ogni scenario ha un test che passa su
   ogni piattaforma a cui si applica.
5. **Gli agenti non toccano la specifica** e non indeboliscono un test per
   farlo passare.

## 4. Repository del plugin

```
multinative/
├── .claude-plugin/
│   ├── plugin.json
│   └── marketplace.json
├── skills/
│   ├── init/SKILL.md
│   ├── feature/SKILL.md
│   ├── fix/SKILL.md
│   └── status/SKILL.md
├── agents/
│   ├── ios-swift.md
│   └── android-kotlin.md
├── scripts/
│   ├── traceability.py     matrice scenari × piattaforme
│   ├── scaffold.py         crea il repo app dai template
│   └── tests/              test dei due script
├── templates/
│   ├── spec/<lingua>/      product.md, feature di avvio, tokens.json
│   ├── ios/                progetto minimo con lo scenario di avvio
│   └── android/            progetto minimo con lo scenario di avvio
└── docs/
```

Il repository è anche il proprio marketplace: si installa con
`/plugin marketplace add <utente>/multinative`.

### Unità e responsabilità

| Unità | Cosa fa | Da cosa dipende |
|---|---|---|
| `init` | Wizard, controllo strumenti, scaffold del repo app | `templates/` |
| `feature` | Scrive o modifica una funzionalità nella specifica, poi orchestra gli agenti | agenti, `traceability.py` |
| `fix` | Classifica un bug, aggiunge lo scenario di regressione, orchestra la correzione | agenti, `traceability.py` |
| `status` | Esegue `traceability.py` e spiega i disallineamenti | `traceability.py` |
| agente di piattaforma | Implementa scenari assegnati: test, codice, esecuzione | solo la propria toolchain |
| `traceability.py` | Costruisce la matrice scenari × piattaforme | nessuna (Python 3.9+, solo libreria standard) |
| `scaffold.py` | Copia i template nel repo app sostituendo nome e identificativi | `templates/` (Python 3.9+, solo libreria standard) |

Ogni progetto nativo generato contiene uno script `run-tests.sh` che esegue i
test della piattaforma e lascia i risultati in una posizione fissa. Agenti e
skill usano sempre quello script, mai comandi composti a mano.

## 5. Repository dell'app generato

```
my-app/
├── multinative.json
├── spec/
│   ├── product.md
│   ├── brand/tokens.json
│   └── features/
│       └── F-001-<slug>.md
├── ios/
│   ├── CLAUDE.md           convenzioni iOS di questo progetto
│   ├── project.yml         definizione XcodeGen
│   ├── App/
│   └── UITests/
├── android/
│   ├── CLAUDE.md           convenzioni Android di questo progetto
│   ├── app/src/main/
│   └── app/src/androidTest/
└── trace/report.md         generato, mai scritto a mano
```

### multinative.json

```json
{
  "product": "mobile",
  "name": "Spesa",
  "spec_language": "it",
  "platforms": {
    "ios": { "bundle_id": "com.example.spesa", "min_os": "18.0", "simulator": "iPhone 17" },
    "android": { "application_id": "com.example.spesa", "min_sdk": 26, "avd": "Pixel_9_API_36" }
  }
}
```

Il formato è JSON e non YAML perché gli script usano solo la libreria
standard di Python, che non legge YAML.

### spec/product.md

Scopo del prodotto, glossario dei termini di dominio, modello dei dati
descritto a parole (entità, campi, vincoli). Nessun riferimento a tecnologie.

### spec/brand/tokens.json

```json
{
  "name": "Spesa",
  "colors": {
    "primary":    { "light": "#2E7D32", "dark": "#81C784" },
    "onPrimary":  { "light": "#FFFFFF", "dark": "#0B1F0D" },
    "background": { "light": "#FFFFFF", "dark": "#121212" },
    "text":       { "light": "#1B1B1B", "dark": "#EDEDED" }
  },
  "typography": { "family": "system" }
}
```

Ogni agente traduce i token nel tema nativo: asset catalog e `Color` su iOS,
`ColorScheme` Material 3 su Android. Navigazione, componenti e gesture restano
quelli idiomatici della piattaforma.

### Formato di una funzionalità

```markdown
# F-001 Lista della spesa

## Regole
- Un elemento ha un nome non vuoto.
- Gli elementi sono mostrati nell'ordine di inserimento.

## Schermate
### Lista
- Contenuto: elenco `items.list`; se vuoto, messaggio `items.empty`.
- Azioni: `items.add` apre l'inserimento.

## Scenari
### SC-002 Aggiungere un elemento
- Dati: nessun elemento
- Quando: tocco `items.add`, scrivo "Latte" in `item.name`, tocco `item.save`
- Allora: `items.list` contiene una riga con testo "Latte"
```

Regole del formato:

- Gli ID scenario sono `SC-` seguiti da tre cifre, unici in tutto il
  repository e mai riutilizzati.
- I nomi tra apici inversi sono **identificatori di accessibilità**
  obbligatori su ogni piattaforma (`accessibilityIdentifier` su iOS,
  `testTag` su Android).
- Ogni scenario dichiara dati iniziali, passi e risultato atteso. Ogni
  scenario parte da uno stato pulito.
- Uno scenario può limitarsi ad alcune piattaforme con la riga
  `- Piattaforme: android`. Senza quella riga vale per tutte.
- Uno scenario rimosso si cancella dalla specifica; i test rimasti senza
  scenario vengono segnalati da `status` e rimossi dagli agenti.

## 6. Agenti di piattaforma

Entrambi ricevono dall'orchestratore: elenco degli scenari da implementare o
correggere, percorsi di `spec/` rilevanti, cartella di lavoro.

Ciclo di lavoro, uguale per tutti:

1. leggere la funzionalità e i token;
2. scrivere i test degli scenari assegnati e vederli fallire;
3. implementare il minimo che li fa passare;
4. eseguire tutti i test della piattaforma;
5. restituire un rapporto: scenari completati, esito dei test, **domande sulla
   specifica**.

Vincoli comuni:

- Il nome di ogni test contiene l'ID dello scenario: `test_SC002_...` su iOS,
  `sc002_...` su Android.
- L'app espone un meccanismo di azzeramento dei dati usato solo dai test
  (argomento di lancio su iOS, pulizia dei dati dell'app su Android).
- Dopo tre tentativi falliti sullo stesso scenario l'agente si ferma e
  riporta, invece di modificare il test.

Specifiche per piattaforma:

| | iOS | Android |
|---|---|---|
| UI | SwiftUI | Jetpack Compose, Material 3 |
| Persistenza | SwiftData | Room |
| Progetto | XcodeGen (`project.yml`), mai modifiche manuali al `.pbxproj` | Gradle con wrapper incluso nel template |
| Test | XCUITest su simulatore | Compose UI Test strumentati su emulatore |
| Comando | `ios/run-tests.sh` (`xcodebuild test` + `xcresulttool`) | `android/run-tests.sh` (`./gradlew connectedDebugAndroidTest`) |
| Risultati | `ios/build/test-results.json` | XML JUnit in `android/app/build/outputs/androidTest-results/` |

In v1 l'isolamento tra agenti è garantito dalle istruzioni dell'agente e dal
fatto che l'orchestratore gli passa solo i percorsi consentiti. Un blocco
tecnico delle letture fuori cartella è fuori ambito (sezione 10).

## 7. Flussi

### init

1. Wizard: tipo di prodotto (in v1 solo mobile), piattaforme, nome,
   identificativi, versioni minime di OS, lingua della specifica.
2. Controllo strumenti: Xcode, XcodeGen, simulatore, Android SDK, emulatore,
   JDK. Se manca qualcosa, si ferma e indica come installarlo.
3. Scaffold dai template, con un solo scenario: `SC-001 L'app si avvia`.
4. Esegue i test su entrambe le piattaforme e `traceability.py`. Lo scaffold è valido
   solo se la matrice è verde.
5. Guida la scrittura di `product.md` e dei token, poi propone di passare a
   `feature`.

### feature

1. Dialogo a livello funzionale. Per una funzionalità nuova crea
   `F-nnn-<slug>.md`; per una modifica aggiorna regole e scenari esistenti.
2. L'utente approva la specifica. È l'unica conferma sempre richiesta. La
   modifica viene salvata in un commit dedicato, separato dal codice.
3. L'orchestratore avvia gli agenti in parallelo, uno per piattaforma attiva.
4. Se un agente restituisce domande sulla specifica, l'orchestratore le
   risolve con l'utente, aggiorna la specifica e rilancia **tutti** gli agenti
   interessati dallo scenario modificato.
5. `traceability.py`. La funzionalità è chiusa quando la matrice è verde.

### fix

1. L'utente descrive il bug e la piattaforma su cui l'ha visto.
2. Classificazione rispetto alla specifica:

   | Caso | Significato | Azione |
   |---|---|---|
   | Il comportamento contraddice la specifica | Bug di piattaforma | Corregge solo l'agente di quella piattaforma |
   | La specifica non dice nulla | Lacuna di specifica | Nuovo scenario, implementato su tutte le piattaforme |
   | L'app fa ciò che è scritto, ma è sbagliato | Errore di specifica | Si passa al flusso `feature` |

3. In ogni caso si scrive prima uno scenario di regressione con un nuovo ID.
4. Lo scenario viene implementato come test su tutte le piattaforme a cui si
   applica. Dove il bug non c'è il test passa subito; dove c'è, l'agente
   corregge il codice.
5. `traceability.py`.

### status

Esegue `traceability.py` e spiega i tre tipi di disallineamento: scenario senza
test, test che fallisce, test senza scenario.

## 8. traceability.py

Ingressi: la cartella del repo app.

1. Legge `multinative.json` per le piattaforme attive.
2. Estrae da `spec/features/*.md` i titoli `### SC-nnn ...` e l'eventuale
   riga `Piattaforme:` (accetta anche `Platforms:`).
3. Per ogni piattaforma cerca nei sorgenti dei test i nomi che contengono
   `SCnnn` (senza distinzione tra maiuscole e minuscole).
4. Legge gli esiti dai risultati dell'ultima esecuzione (sezione 6).
5. Scrive `trace/report.md`:

   ```
   | Scenario | iOS | Android |
   |---|---|---|
   | SC-001 L'app si avvia | passa | passa |
   | SC-002 Aggiungere un elemento | passa | fallisce |
   | SC-007 Rotazione | non applicabile | manca |
   ```

   seguito dall'elenco dei test senza scenario.
6. Codice di uscita 0 solo se ogni cella applicabile è `passa` e non ci sono
   test senza scenario.

Stati possibili di una cella: `passa`, `fallisce`, `manca` (nessun test),
`non eseguito` (test presente, nessun risultato), `non applicabile`.

`traceability.py` non esegue i test: legge soltanto. L'esecuzione spetta agli agenti
e alle skill.

### Test di traceability.py

Test con `unittest` su cartelle di esempio in `scripts/tests/`: matrice tutta
verde, scenario mancante su una piattaforma, test fallito, test senza
scenario, scenario limitato a una piattaforma, risultati assenti.

## 9. Verifica: la demo

Repository separato (`multinative-demo`), generato interamente con il plugin.
App "Spesa": lista della spesa locale, senza rete.

| Fase | Flusso | Contenuto |
|---|---|---|
| 1. Creazione | `init` + `feature` | Stato vuoto, aggiunta di un elemento, segno come comprato, persistenza al riavvio |
| 2. Evoluzione | `feature` | Eliminazione di un elemento, aggiunta solo dalla specifica |
| 3. Manutenzione | `fix` | Un bug reale emerso durante il lavoro; se non ne emergono, uno introdotto apposta su una sola piattaforma |

`docs/experiment-log.md` nella demo registra per ogni fase: durata,
interventi manuali, scenari passati al primo tentativo per piattaforma,
domande sulla specifica sollevate dagli agenti, problemi incontrati.

La tesi è sostenuta se le tre fasi si chiudono con matrice verde partendo
solo da modifiche alla specifica, e il registro mostra interventi manuali
limitati alle decisioni funzionali. Qualsiasi altro esito va riportato
nell'articolo così com'è.

## 10. Fuori ambito in v1

- Piattaforme desktop e web.
- Blocco tecnico dell'isolamento tra agenti (hook o permessi).
- Contratti API e backend condiviso.
- Integrazione continua e pubblicazione sugli store.
- Localizzazione dell'app.
- Verifica incrociata con un runner unico come Maestro.

## 11. Rischi noti

- **Test equivalenti solo per convenzione.** La matrice garantisce che un
  test esista e passi, non che i due test verifichino la stessa cosa. La
  mitigazione sono identificatori, dati e asserzioni scritti nello scenario.
- **Emulatore Android lento o instabile** nei test strumentati. Può gonfiare
  i tempi della demo e va annotato nel registro.
- **Generazione del progetto Xcode.** XcodeGen va verificato con la versione
  di Xcode installata come primo passo dell'implementazione.
- **Il termine "multiplatform"** nel titolo dell'articolo coincide con Kotlin
  Multiplatform, che è codice condiviso. Da risolvere in fase di scrittura.
