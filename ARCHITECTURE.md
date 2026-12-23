# Architettura di Syllabird

Syllabird è una pagina web locale per consultare e studiare gli appunti. Ha due parti:

- un **server** Python (`server.py` e `backend/`) che legge i file della cartella dei dati e risponde in JSON;
- una **pagina** (`index.html` e `web/`) che chiede i dati al server e li mostra.

Non usa database né build: bastano Python 3.7+ e un browser. L'unica libreria esterna è KaTeX (formule), copiata in `web/katex/` per funzionare offline.

```
Browser ── index.html + web/ ──HTTP/JSON──▶ server.py + backend/ ──▶ cartella dei dati
```

## Dati

App e dati sono separati. La cartella dei dati è quella scritta in `cartella-dati.txt` (una riga con il percorso, solo su questo PC, fuori da git). Senza il file, o se la cartella non c'è più, il server risponde con `benvenuto.html`, dove la si sceglie, e poi diventa il portale senza riavviarsi. Dentro ci sono le materie e `.dati/`, con i file JSON personali. Solo `versioni.json` sta con l'app.

| File | Contenuto | Chi lo scrive |
|---|---|---|
| `Anno/Semestre/Materia/` | appunti, slide, codice | l'utente |
| appunti `.md` | appunti Markdown; le immagini incollate vanno in `immagini/` accanto | il portale o l'utente |
| `materie.json` | per materia: `nome`, `anno`, `semestre`, `colore`, `ordine`, `cfu`, `docente`, `nascosta`, `repo` (repository GitHub), `scadenze` | l'utente o il portale |
| `programmi.json` | argomenti di ogni materia (`chiavi`, `codice`, `peso`, `stato`), con `soglia` ed `escludi` | il portale o l'utente |
| `studio.json` | livello di preparazione per argomento | il portale |
| `libretto.json` | esiti degli esami (uno per riga) e impostazioni di media e base di laurea | il portale |
| `.cache-pdf.json` | testo dei PDF per la ricerca, rigenerato quando un PDF cambia (fuori da git) | il portale |
| `descrizioni.json` | descrizioni dei file | l'utente |
| `versioni.json` | versioni e note di aggiornamento, dalla più recente | lo sviluppo |
| `Note.md` | note rapide, nella cartella della materia | il portale |

La chiave di ogni materia è il percorso della sua cartella. La cartella non si sposta mai: anno e semestre mostrati sono campi di `materie.json`.

Un errore in un file JSON non blocca il portale: diventa un avviso in cima alla pagina.

## Server

| File | Compito |
|---|---|
| `server.py` | avvio: sceglie la porta e apre il browser |
| `backend/cartella.py` | dove stanno i dati |
| `backend/primo_avvio.py` | pagina di benvenuto, finché la cartella non è scelta |
| `backend/http_comune.py` | controlli di sicurezza, errori e risposte di ogni richiesta |
| `backend/rotte.py` | smista le richieste HTTP del portale |
| `backend/base.py` | percorsi, tipi di file, `safe_path()`, `scrivi_atomico()`, cache per data di modifica |
| `backend/albero.py` | albero dei file con descrizioni, configurazione, avanzamento e studio |
| `backend/materie.py` | lettura e validazione di `materie.json` |
| `backend/gestione_materie.py` | crea, modifica, riordina ed elimina materie |
| `backend/avanzamento.py` | argomenti trovati negli appunti e nel codice |
| `backend/studio.py` | livelli di preparazione |
| `backend/libretto.py` | libretto: validazione e salvataggio degli esiti |
| `backend/note.py` | note rapide |
| `backend/appunti.py` | appunti Markdown: crea, salva, elimina |
| `backend/rinomina.py` | rinomina un file con i dati legati al suo percorso (descrizione, `escludi`) |
| `backend/importa.py` | file importati in una materia |
| `backend/word.py` | testo e sezioni degli appunti (Word e Markdown), normalizzazione |
| `backend/ricerca.py` | ricerca nel testo di appunti, PDF e slide `.pptx`, con le pagine dei PDF e il numero delle slide |
| `backend/pdf.py` | testo dei PDF pagina per pagina, senza librerie |
| `backend/pptx.py` | testo delle slide `.pptx` (titolo, testo e note del relatore), senza librerie |
| `backend/indice_pdf.py` | cache del testo dei PDF, preparata in sottofondo all'avvio |
| `backend/docx_html.py` | Word convertito in HTML sicuro per il visualizzatore |
| `backend/docx_md.py` | conversione di un Word in appunto Markdown, partendo dall'HTML del visualizzatore |
| `backend/omml.py` | formule di Word (OMML) in LaTeX |
| `backend/codice_c.py` | descrizione dei file C ricavata dal codice |
| `backend/azioni.py` | apri file, mostra nella cartella, compila ed esegui C |
| `backend/programma.py` | crea e modifica il programma di una materia |
| `backend/cestino.py` | appunti Markdown eliminati |
| `backend/backup.py` | zip con tutti i dati |
| `backend/esempio.py` | materia di esempio (`esempio/`): la aggiunge e la toglie |
| `backend/git.py` | modifiche non ancora su GitHub (sola lettura) |
| `backend/versioni.py` | note di versione |

I calcoli pesanti (testo dei Word, avanzamento, descrizioni) sono in cache e si rifanno solo quando un file cambia.

### API

| Metodo | Percorso | Risposta |
|---|---|---|
| GET | `/api/albero` | albero dei file, configurazione, avanzamento, studio |
| GET | `/api/versioni` | note di versione |
| GET | `/api/cerca?q=` | appunti (Word e Markdown), PDF e slide `.pptx` che contengono il testo cercato |
| GET | `/api/testo`, `/api/docx`, `/api/docx-media`, `/api/pptx` | contenuto di un file per il visualizzatore (`/api/testo` anche con `mtime`) |
| GET | `/api/git` | file e commit non ancora su GitHub |
| GET | `/file?p=` | il file così com'è, ad esempio un PDF per il visualizzatore |
| GET, POST | `/api/note` | note rapide di una materia |
| POST | `/api/materie` | azioni `crea`, `modifica`, `organizza`, `elimina` |
| POST | `/api/appunti` | azioni `crea`, `salva` (con controllo di `mtime`), `elimina` (nel cestino) |
| POST | `/api/rinomina` | nome nuovo di un file; senza `forza` si ferma se un appunto Markdown ha un link al file |
| GET, POST | `/api/cestino` | appunti eliminati; azioni `ripristina`, `elimina`, `svuota` |
| POST | `/api/esempio` | azioni `aggiungi`, `togli` |
| GET, POST | `/api/cartella` | solo al primo avvio: propone e imposta la cartella dei dati |
| POST, GET | `/api/backup` | prepara lo zip dei dati, poi lo scarica |
| POST | `/api/importa?materia=&cartella=&nome=&se_esiste=` | il corpo è il file; `se_esiste`: `chiedi`, `sostituisci`, `tieni` |
| GET, POST | `/api/programma` | argomenti del programma di una materia; `firma` evita di sovrascrivere modifiche fatte altrove |
| POST | `/api/studio/livello`, `/api/programma/stato` | preparazione e stato di un argomento |
| POST | `/api/apri`, `/api/mostra`, `/api/esegui` | azioni sul PC |

### Sicurezza

- Il server ascolta solo su `127.0.0.1` e risponde solo se `Host` è quell'indirizzo, contro il DNS rebinding.
- Ogni percorso passa da `safe_path()`: resta nella cartella dei dati, mai nel portale o in cartelle nascoste. I percorsi di rete vengono rifiutati prima di contattare il server.
- Tutti i POST richiedono l'Origin della pagina e il Content-Type JSON (`application/octet-stream` per l'import).
- L'import accetta solo i tipi di `TIPI`, fino a 200 MB, dentro la cartella della materia, e non sovrascrive senza conferma.
- Le scritture sono atomiche e una alla volta.
- Il codice si apre in un editor, mai con un'app che potrebbe eseguirlo.
- Una Content Security Policy limita la pagina ai suoi script, a GitHub e a Gemini.
- Compila ed esegui lavora in una cartella temporanea, mai nella repo.

## Pagina

`index.html` contiene solo l'HTML; lo stile è in `web/stile.css`, il logo in `web/logo.svg` e la sua versione per la scheda del browser in `web/icona.svg`. Gli script sono file normali, caricati in ordine, che condividono le variabili globali.

| File | Compito |
|---|---|
| `tema.js` | tema chiaro o scuro, prima del primo disegno |
| `base.js` | costanti, funzioni comuni, `postJSON()`, `blocco()` |
| `markdown.js` | Markdown in HTML sicuro, per appunti e note: tabelle, codice, caselle, formule |
| `dati.js` | `carica()` dal server, `buildMaterie()` |
| `pagine.js` | `render()`, `go()`, righe dei file, ricerca |
| `home.js` | home: materie, ultimo file, scadenze |
| `materia.js` | pagina di una materia: intestazione, scadenze, note e file |
| `programma.js` | avanzamento del programma (aree a tendina, filtri), preparazione con il suo menu, «Da ripassare» |
| `modulo-programma.js` | finestra per creare e modificare il programma |
| `sezioni.js` | barra delle sezioni della materia: salta a programma, appunti, slide, codice e repository |
| `note.js` | note rapide in un pannello laterale (dalla materia, dal visualizzatore, dalla home), salvataggio automatico e conteggio delle cose da fare |
| `nav.js` | barra laterale e riordino delle materie |
| `visualizzatore.js` | codice, testo, PDF e appunti Markdown; compila ed esegui; stampa degli appunti |
| `visualizzatore-word.js` | Word e testo delle slide `.pptx`, indice e ricerca nel documento |
| `finestre.js` | finestre: scorciatoie, modulo della materia, conferme, `chiedi()` |
| `importa.js` | import con il pulsante o trascinando i file; `salvaFile()` è l'unico punto che invia i file |
| `appunti.js` | editor degli appunti Markdown nel visualizzatore, con anteprima e salvataggio automatico |
| `rinomina.js` | finestra per rinominare un file; sposta anche recenti e ripassi AI |
| `github.js` | repository GitHub delle materie: informazioni, commit e file, letti dall'API di GitHub |
| `libretto.js` | pagina del libretto: medie, base di laurea, simulazione, modulo degli esiti |
| `scadenze.js` | modulo per aggiungere una scadenza ed eliminazione dalla sua riga |
| `calendario.js` | scadenze verso i calendari: link a Google Calendar e file `.ics` |
| `cestino.js`, `backup.js`, `esempio.js` | appunti eliminati; zip con tutti i dati; materia di esempio |
| `benvenuto.js` | pagina del primo avvio, senza gli altri script |
| `ai.js` | chiave e modello di Gemini, chiamata al modello, risultati salvati nel browser |
| `ripasso.js` | finestra del ripasso di un appunto: domande, riassunto e mappa concettuale (SVG) |
| `novita.js` | novità e nuvoletta delle modifiche da salvare su GitHub |
| `tastiera.js` | scorciatoie da tastiera |
| `avvio.js` | clic, menu, pulsante del tema e primo caricamento |

- **Navigazione**: la pagina aperta è nell'hash dell'URL (`#home` o il percorso della materia).
- **Disegno**: `render()` ridisegna la pagina, `renderNav()` solo la barra laterale.
- **Aggiornamento**: i dati vengono richiesti all'avvio, quando la finestra torna in primo piano e dopo ogni modifica.
- **Scrittura**: `postJSON()` mostra gli errori in un messaggio a comparsa. Il riordino delle materie aggiorna subito la pagina e salva dopo.
- **GitHub**: la pagina chiama direttamente `api.github.com`, non il server; le risposte restano in memoria 10 minuti. Il token, facoltativo, resta in `localStorage` e va solo a GitHub.
- **Stampa**: con un appunto Word o Markdown aperto, `<html>` ha la classe `stampa-appunto` e le regole `@media print` stampano solo l'appunto, con titolo e materia; vale anche per Ctrl+P. Il tema scuro è sotto `@media screen`, così la stampa è sempre su sfondo bianco. Il PDF si fa con "Salva come PDF" del browser.
- **AI**: il server dà solo il testo dell'appunto (`/api/testo-appunto`); la pagina chiama Gemini con una richiesta per scheda (domande, riassunto, mappa) e salva ogni risultato in `localStorage` con la data di modifica dell'appunto.
