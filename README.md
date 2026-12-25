# Syllabird

Raccoglie gli appunti dell'università in una pagina web sul tuo PC: Word, PDF, slide, Markdown ed esercizi divisi per materia, con il programma del corso e quanto ne hai già coperto.

È gratuita e non serve un account. È ancora in beta.

![Home: materie con avanzamento del programma, preparazione e prossime scadenze](screenshot/home.png)

| Materia e programma | Appunto Markdown con formule |
|---|---|
| ![Pagina di una materia con scadenze e avanzamento del programma per aree](screenshot/materia.png) | ![Visualizzatore di un appunto Markdown con formule e tabella](screenshot/appunto.png) |

![Libretto con medie, base di laurea ed esami da sostenere](screenshot/libretto.png)

<sub>Materie, docenti e voti degli screenshot sono inventati.</sub>

## Installazione

### Windows

1. Installa [Python](https://www.python.org/downloads/) (3.7 o più recente). Durante l'installazione spunta "Add python.exe to PATH".
2. Scarica [lo zip di Syllabird](https://github.com/Zamv00/Syllabird/archive/refs/heads/main.zip) ed estrailo.
3. Fai doppio clic su `Avvia Syllabird.bat`. Se Windows mostra un avviso, scegli "Ulteriori informazioni" e poi "Esegui comunque".

### Mac e Linux

Scarica lo zip come sopra, apri il terminale nella cartella estratta e scrivi `python3 server.py`. I test automatici girano solo su Windows: se qualcosa non va, [segnalalo](https://github.com/Zamv00/Syllabird/issues).

### Primo avvio

Il browser si apre da solo e Syllabird chiede dove tenere i tuoi file: scegli una cartella fuori da quella dell'app. Per provarla subito, dalla home puoi aggiungere una **materia di esempio** e poi toglierla.

Per chiudere Syllabird chiudi la sua finestra, che su Windows parte ridotta a icona.

### Aggiornamento

Scarica di nuovo lo zip e, al primo avvio, indica la stessa cartella dei dati. Con git basta `git pull`.

## Funzioni

- **Materie** per anno e semestre, con CFU, scadenze (anche verso Google Calendar o `.ics`) e note rapide
- **Visualizzatore** per Word, Markdown, PDF, slide `.pptx` e codice
- **Ricerca** nel testo di appunti, PDF e slide
- **Programma** del corso: incolli gli argomenti e vedi quali sono già negli appunti e quali ripassare
- **Appunti Markdown** scritti nel portale, con formule, tabelle e immagini; anche convertiti da un Word
- **Libretto** con medie, base di laurea e simulazione dei voti
- **Ripasso con l'AI**, facoltativo: domande, riassunto e mappa concettuale, con una tua chiave di Gemini
- **Esercizi in C** compilati ed eseguiti con un clic, se hai `gcc`
- **Repository GitHub** collegati a una materia
- **Backup** di tutto in uno zip

Il tasto `?` mostra le scorciatoie da tastiera.

## I tuoi file

Ogni materia è una cartella normale, `Anno/Semestre/Materia`:

```
Primo Anno/
└── Primo Semestre/
    └── Fisica/
        ├── Cinematica.docx
        └── Slide/
```

Puoi crearla dal portale o a mano, e i file che ci metti compaiono da soli. I dati del portale stanno accanto, in `.dati/`. Per cambiare cartella scrivi il nuovo percorso in `cartella-dati.txt` e riavvia.

## Privacy

Il portale si apre solo da questo PC e i file restano lì. Se attivi il ripasso con l'AI, il testo dell'appunto che ripassi viene inviato a Gemini. La chiave di Gemini e il token di GitHub restano nel browser e vanno solo a quei servizi.

## Per chi sviluppa

Com'è fatta l'app: [ARCHITECTURE.md](ARCHITECTURE.md). Licenza [MIT](LICENSE), come KaTeX in `web/katex/`.
