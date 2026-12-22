# Ordinamento

## Selection sort

Si cerca il minimo tra gli elementi non ancora ordinati e lo si scambia con il primo di questi. Il selection sort fa sempre $\frac{n(n-1)}{2}$ confronti.

```c
for (int i = 0; i < n - 1; i++) {
    int min = i;
    for (int j = i + 1; j < n; j++)
        if (v[j] < v[min]) min = j;
    int t = v[i]; v[i] = v[min]; v[min] = t;
}
```

## Da completare

- [x] Selection sort
- [ ] Insertion sort
- [ ] Merge sort
