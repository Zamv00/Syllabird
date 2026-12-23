# Syllabird

Una pagina web locale per consultare e studiare gli appunti dell'università: Word, Markdown, PDF, slide ed esercizi, divisi per materia, con il programma del corso e quanto ne hai già coperto.

Gira tutto sul tuo PC: niente account, niente cloud, niente da installare oltre a Python.

![Home: materie con avanzamento del programma, preparazione e prossime scadenze](screenshot/home.png)

| Materia e programma | Appunto Markdown con formule |
|---|---|
| ![Pagina di una materia con scadenze e avanzamento del programma per aree](screenshot/materia.png) | ![Visualizzatore di un appunto Markdown con formule e tabella](screenshot/appunto.png) |

![Libretto con medie, base di laurea ed esami da sostenere](screenshot/libretto.png)

<sub>Materie, docenti e voti degli screenshot sono inventati.</sub>

## Requisiti

- Python 3.7 o più recente, senza librerie aggiuntive
- un browser
- facoltativo: `gcc` per compilare ed eseguire gli esercizi in C (su Windows, ad esempio con MSYS2: `pacman -S mingw-w64-ucrt-x86_64-gcc`)

## Avvio

```
git clone https://github.com/Zamv00/Syllabird.git
cd Syllabird
python server.py
```

Su Windows basta un doppio clic su `Avvia Syllabird.bat`.

Il browser si apre da solo su <http://127.0.0.1:4765>. Se la porta è occupata o riservata da Windows, Syllabird ne usa un'altra (3765, 5765…) e la scrive nella sua finestra.

**Primo avvio:** Syllabird chiede la cartella dove tenere materie e appunti, e la crea se non esiste. Va scelta fuori dalla cartella dell'app, così aggiornare l'app non tocca i tuoi file. Dalla home vuota puoi aggiungere una **materia di esempio** per provarlo, e poi toglierla.

**Cambiare cartella:** scrivi il nuovo percorso in `cartella-dati.txt` e riavvia.

## Come si organizzano i file

Ogni materia è una cartella `Anno/Semestre/Materia/` dentro la cartella dei dati:

```
Primo Anno/
└── Primo Semestre/
    └── Fisica/
        ├── Cinematica.docx
        ├── Dinamica.md
        ├── Slide/
        └── Esercizi/
.dati/        materie, programmi, preparazione, scadenze, libretto
```

I file nuovi compaiono da soli. Le materie si creano anche dal portale.

## Funzioni

- **Materie** raggruppate per anno e semestre, con colore, CFU, docente e scadenze (esportabili in Google Calendar o in un file `.ics`)
- **Visualizzatore** per Word, Markdown, PDF, slide `.pptx`, codice e immagini, con indice e ricerca nel documento
- **Appunti Markdown** scritti nel portale, con formule (KaTeX), tabelle, immagini incollate e salvataggio automatico; un Word si può convertire in Markdown
- **Rinomina** di qualsiasi file della materia, senza perdere descrizione e ripassi
- **Programma** di ogni materia: si scrive o si incolla l'elenco degli argomenti, e Syllabird mostra quali sono già negli appunti
- **Preparazione** per argomento e lista di cosa ripassare
- **Ricerca** in nomi, appunti, PDF e slide (tasto `/`)
- **Note rapide** per materia, con le cose da fare
- **Compila ed esegui** i file `.c`, con gli errori cliccabili
- **Libretto** con media aritmetica e ponderata, base di laurea e simulazione dei voti
- **Repository GitHub** di una materia, letti dalla pagina
- **Ripasso con l'AI** (facoltativo, con una chiave di Gemini): domande, riassunto e mappa concettuale di un appunto
- **Cestino** per gli appunti Markdown eliminati e **backup** di tutto in uno zip
- Tema chiaro e scuro, scorciatoie da tastiera (tasto `?`), stampa degli appunti in PDF

## Privacy e sicurezza

Il server risponde solo da questo PC (`127.0.0.1`) e non apre file eseguibili. La chiave di Gemini e il token di GitHub restano nel browser e vanno solo a quei servizi. Syllabird non cancella mai Word, slide o codice.

Com'è fatta l'app: [ARCHITECTURE.md](ARCHITECTURE.md).

## Licenza

[MIT](LICENSE). KaTeX, in `web/katex/`, ha la sua licenza MIT.
