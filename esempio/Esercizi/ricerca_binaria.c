/* Ricerca binaria di un numero in un array ordinato */
#include <stdio.h>

int ricerca_binaria(const int v[], int n, int cercato) {
    int inizio = 0, fine = n - 1;
    while (inizio <= fine) {
        int centro = inizio + (fine - inizio) / 2;
        if (v[centro] == cercato) return centro;
        if (v[centro] < cercato) inizio = centro + 1;
        else fine = centro - 1;
    }
    return -1;
}

int main(void) {
    int v[] = {2, 5, 8, 12, 16, 23, 38, 56};
    int n = sizeof(v) / sizeof(v[0]), x;
    printf("Numero da cercare: ");
    if (scanf("%d", &x) != 1) return 1;
    int posto = ricerca_binaria(v, n, x);
    if (posto < 0) printf("%d non c'è\n", x);
    else printf("%d è in posizione %d\n", x, posto);
    return 0;
}
