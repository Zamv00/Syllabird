# Syllabird

Portale locale per consultare e studiare appunti universitari: server Python e pagina web, da clonare e usare sul proprio PC. Tutto in italiano: file, codice, commit, issue.

- Com'è fatta l'app: `ARCHITECTURE.md`. Va aggiornato quando cambia la struttura.
- La repo è pubblica: niente appunti, dati personali, voti, docenti o email, nemmeno nelle issue, nei test e negli screenshot. I dati dell'utente stanno nella cartella scelta al primo avvio, fuori da qui.
- Niente valori legati a un corso o a una persona: quello che è personale sta in `.dati/`, nella cartella dei dati.

## Semplicità (regola principale)

- Codice e documentazione devono essere semplici, concisi e comprensibili.
- Codice lineare e funzionante. Si commenta solo il perché non ovvio, mai cosa fa il codice.
- Niente file enormi: un file che cresce troppo si divide per argomento (`backend/*.py`, `web/js/*.js`).
- Documentazione breve e chiara, soprattutto `ARCHITECTURE.md`.

## Scrittura

- Niente lineette lunghe (— e –, né "--" al loro posto): in interfaccia, documentazione, codice, commit e issue. Sanno di testo generato. Il trattino normale "-" va bene, anche negli intervalli (1-24).
- Testi naturali, come li scriverebbe una persona: frasi semplici e dirette, niente formule fatte.

## Portale: vincoli

- Python 3.7+ solo standard library; pagina in JavaScript senza framework, librerie o CDN (deve funzionare offline). Unica eccezione: KaTeX per le formule, copiato in `web/katex/` (solo `.min.js`, `.min.css`, font `.woff2`, licenza).
- Il server ascolta solo su `127.0.0.1`: aprire sempre `http://127.0.0.1:<porta>`, non `localhost` (niente IPv6).
- Porte provate in ordine: 4765, 3765, 5765, 6765, poi una scelta dal sistema (Windows riserva porte diverse su ogni PC).
- Sicurezza, da non allentare:
  - ogni percorso passa da `safe_path()`, che esclude il portale e le cartelle nascoste come `.dati/`, e rifiuta i percorsi di rete prima di toccare il disco;
  - il server risponde solo se `Host` è `127.0.0.1:<porta>`;
  - tutti i POST richiedono Origin della pagina e JSON; quelli che scrivono file stanno in `ENDPOINT_SCRITTURA` (`backend/rotte.py`);
  - i file di codice si aprono in un editor (`azioni.apri()`), mai con l'app predefinita, che potrebbe eseguirli;
  - la pagina ha una Content Security Policy (`CSP` in `backend/http_comune.py`): niente script in linea in `index.html`, e un sito nuovo da contattare va aggiunto lì;
  - `/api/importa` riceve il file come corpo: richiede Origin della pagina e `application/octet-stream`, e non sovrascrive senza `se_esiste`;
  - le scritture usano `scrivi_atomico()` sotto `LOCK_SCRITTURA`, che non è rientrante;
  - l'HTML dei Word è generato solo da `backend/docx_html.py`, con tutto il testo escapato.
- La cartella di una materia non si sposta mai: il percorso è la chiave in tutti i JSON. Anno e semestre si cambiano con i campi di `materie.json`.
- Il portale non cancella mai appunti Word, slide o codice (unica eccezione: i file della materia di esempio, se nessuno li ha modificati): si eliminano solo materie senza file e appunti Markdown, sempre dopo conferma. Gli appunti Markdown vanno nel cestino (`.dati/cestino/`, `backend/cestino.py`), che non si svuota mai da solo e resta fuori da git. Un file importato con lo stesso nome di uno esistente lo sostituisce solo dopo conferma.
- Rinomina dei file (`backend/rinomina.py`, `web/js/rinomina.js`): l'estensione non cambia e non si sovrascrive mai. Un dato nuovo salvato con il percorso di un file va spostato anche lì.
- Nella pagina i file importati passano solo da `salvaFile()` (`web/js/importa.js`).
- `normalizza()` (`backend/word.py`) e `norm()` (`web/js/base.js`) devono restare equivalenti e non cambiare la lunghezza del testo.
- Appunti Markdown: un solo renderer, `markdown()` in `web/js/markdown.js`, anche per le note; contano nell'avanzamento e nella ricerca come i Word. `Note.md` resta escluso da entrambi. Le cose da fare delle note (`- [ ]`) si contano con la stessa regola in `backend/note.py` e `web/js/note.js`.
- Repository GitHub (`repo` in `materie.json`): le chiamate all'API partono dalla pagina (`web/js/github.js`), mai dal server. Il token resta solo in `localStorage` (`github-token`): mai su disco, nei JSON o nei log. I file dei repository sono in sola lettura e non contano nell'avanzamento né nella ricerca.
- Ripasso con l'AI (`web/js/ai.js`, `ripasso.js`): Gemini chiamato dalla pagina, chiave e risultati solo in `localStorage` (`ai-chiave`, `ai-modello`, `ai-modelli`, `ai:<scheda>:<percorso>`), mai su disco. Il modello non è fisso: si sceglie tra quelli Flash che la chiave vede (di base un Lite, i meno contesi), e se è sovraccarico (503, o nessun testo per 20 s) si passa da soli agli altri, prima i Lite. Senza chiave nessun pulsante AI oltre a quello delle impostazioni.
- Testo scritto dall'utente: non si butta mai senza chiedere. Note e appunti tengono `salvato` (il testo su disco): se è diverso da `testo` ci sono modifiche in sospeso, e un appunto si chiude solo passando da `dopoIlSalvataggio()`.
- Word in Markdown (`backend/docx_md.py`, `/api/converti`): crea il `.md` accanto al Word, che non viene mai modificato, e le immagini in `immagini/`; non sovrascrive senza `se_esiste`. Il Markdown usa gli escape standard (`\*`, `\$`, `\|`…), gestiti da `mdInline()`.
- Scadenze: dal portale con le azioni `aggiungi-scadenza` ed `elimina-scadenza` di `/api/materie`, validate da `valida_scadenze()` come quelle scritte a mano in `materie.json`. Verso i calendari (`web/js/calendario.js`) tutto nella pagina; nel `.ics` lo `UID` dipende da materia, data e tipo, così reimportando non si creano doppioni.
- Libretto (`libretto.json`, `backend/libretto.py`, `web/js/libretto.js`): un esame per riga, con `materia` (percorso) o `nome` (esami fuori dal portale); i CFU mancanti si prendono dalla materia. Le medie si calcolano solo nella pagina; la simulazione non si salva mai.
- Ricerca nei PDF: testo estratto da `backend/pdf.py` (niente librerie), salvato in `.dati/.cache-pdf.json` e preparato in sottofondo all'avvio; la ricerca usa solo i PDF già pronti. I PDF non contano nell'avanzamento del programma. Nei PDF scansionati non c'è testo.
- Backup (`backend/backup.py`): un dato nuovo salvato fuori da `.dati/` o dalle materie va aggiunto anche lì.
- Slide `.pptx`: testo letto da `backend/pptx.py` (niente librerie, nessuna cache su disco perché è veloce) e mostrato nel visualizzatore slide per slide. Come i PDF, non contano nell'avanzamento.
- In `programmi.json` ogni argomento sta su una riga: `imposta_stato_argomento()` riscrive solo quella. Dal portale il programma si modifica in `web/js/modulo-programma.js` e `backend/programma.py`: i campi che la finestra non mostra vanno conservati, e la preparazione segue l'argomento se cambia nome.
- Una finestra con modifiche che si possono perdere definisce `trattieni()` (`web/js/finestre.js`).
- Una scorciatoia nuova va aggiunta in `SCORCIATOIE` (`web/js/tastiera.js`), da cui è generata la finestra `?`.
- Tema: il CSS scuro sta sotto `:root[data-tema="scuro"]`, impostato da `web/js/tema.js` nel `<head>`; non usare `@media (prefers-color-scheme)` per i colori. Le variabili scure sono dentro `@media screen`: la stampa resta chiara.
- Contrasto del testo almeno 4,5 nei due temi: sopra un colore pieno (`--pdf`, `--word`, `--accent`…) si usa `--su-colore`, mai `#fff`; niente `opacity` per attenuare un testo.
- Per la materia di una pagina usare `trovaMateria()`: `materie` contiene solo quelle visibili.
- `carica()` ridisegna solo se i dati sono cambiati: il browser invia `focus` anche durante il caricamento, e un ridisegno annullerebbe le animazioni.

## Prove

- Test automatici: `python -m unittest discover -s test`, prima di ogni commit. Usano una copia dell'app in una cartella temporanea (`test/comune.py`). Ogni bug del server o del Markdown che si corregge va coperto con un test.
- `ROOT` si legge quando si importa `backend/base.py`: `server.py`, `cartella.py`, `http_comune.py` e `primo_avvio.py` non devono importarlo in cima, altrimenti la scelta del primo avvio non vale.
- La cartella dei dati si sceglie al primo avvio e si ricorda in `cartella-dati.txt` (fuori da git): nelle copie di prova controllare che non indichi quella vera.
- Le prove che scrivono file si fanno su una copia dell'app e su una cartella di dati inventati, fuori dalla repo e senza `.git`, `.porta` e `cartella-dati.txt`.
- Il server di prova va su un'altra porta. Va avviato con `avvia_server()` di `server.py` e `attiva()` di `backend/primo_avvio.py`: su Windows `ThreadingHTTPServer` da solo può aprire una porta già usata.
- Per vedere la pagina: Chrome headless sul server di prova. In headless la finestra è larga almeno 500 px; per schermate statiche usare `--force-prefers-reduced-motion`.

## GitHub e versioni

- Si lavora su `main`, remote `github.com/Zamv00/Syllabird`; commit in italiano, con l'email noreply di GitHub. Gli eseguibili compilati non vanno in git.
- Project **Syllabird** (`gh project` 2, owner `Zamv00`, pubblico): Backlog → Ready → In progress → Done. Label: `Feature`, `Bug`.
- Il portale è in beta (0.x): la 1.0 la decide l'utente.
- Ogni issue chiusa va in `versioni.json` nello stesso commit: `Feature` in `aggiunte`, `Bug` in `correzioni`, con `issue`.
- Versione nuova alla prima issue di un gruppo diverso: minore (0.5.0) per funzionalità, patch (0.4.1) per sole correzioni. Nel dubbio chiedere.

## Issue

Ogni modifica parte da una issue:

1. Crearla nel formato sotto e aggiungerla al project (Backlog, poi Ready). Una sola label, `Bug` o `Feature`, scelta da Claude senza chiedere.
2. Quando si inizia: In progress.
3. Commit che citano `#N`; l'ultimo chiude con `Closes #N`, dopo aver spuntato la Definition of Done e aggiornato `versioni.json`.
4. Done.

```markdown
Breve descrizione del problema o della funzionalità.

## Implementazione
- File da toccare: `...`
- Obiettivi:
  - ...

## Definition of Done
- [ ] ...
```
