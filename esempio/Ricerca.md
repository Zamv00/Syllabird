# Ricerca

> Questa è una materia di esempio: modificala pure per provare, oppure toglila dalla home.

## Ricerca lineare

Si guardano gli elementi uno alla volta, dal primo all'ultimo. La ricerca lineare funziona su qualsiasi elenco, anche non ordinato.

Nel caso peggiore si fanno $n$ confronti, quindi il costo è $O(n)$.

## Ricerca binaria

Serve un elenco **ordinato**. Si confronta l'elemento centrale e si scarta la metà che non può contenere il valore cercato.

Dopo $k$ passi restano $n / 2^k$ elementi, quindi il numero di passi è al massimo

$$\lfloor \log_2 n \rfloor + 1$$

| Elementi | Ricerca lineare | Ricerca binaria |
|---|---|---|
| 10 | 10 | 4 |
| 1000 | 1000 | 10 |
| 1000000 | 1000000 | 20 |

## Notazione O grande

La notazione O grande dice come cresce il tempo quando cresce la dimensione dei dati, senza contare le costanti: $3n + 5$ è $O(n)$.
