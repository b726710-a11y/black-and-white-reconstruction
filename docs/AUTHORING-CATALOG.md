# Declarațiile utilitarelor CHL · 15 decembrie 2026

[Rezultatul integral](../evidence/authoring-catalog.json) include reviziile, legăturile permanente și amprentele SHA-256 ale celor patru surse Java. Analiza privește exclusiv instrumentele Daniels118. Numărul de declarații din instrumente nu stabilește acoperirea jocurilor, a modurilor unei instrucțiuni sau a efectelor funcțiilor.

| Măsură | [Bază · CHL 7](https://github.com/Daniels118/blackandwhite/blob/11081d435b95de7d7710df5d0f489e5aa3d268b3/chlasm/src/it/ld/bw/chl/model/NativeFunction.java) | [Extensie · CHL 8](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/model/NativeFunction.java) |
|---|---:|---:|
| Declarații de operații | 30 (0–29) | 45 (0–44) |
| Declarații native, inclusiv NONE | 464 (0–463) | 528 (0–527) |
| Native cu argumente fără tip precizat | 21 | 55 |
| Poziții fără tip în argumentele acestora | 45 | 131 |
| Dintre aceleași native, rezultat fără tip precizat | 5 | 7 |
| Constructori nativi fără argumente, inclusiv NONE | 17 | 18 |

Toate cele patru enumerări au etichete numerice consecutive în ordinea declarațiilor. Toate cele 30 de nume de operații comune păstrează poziția. Dintre cele 455 de nume native comune, 437 au poziții diferite. Textul argumentelor constructorului diferă pentru 94, inclusiv posibile diferențe de scriere. Alte 9 nume apar numai în instrumentul de bază și 73 numai în cel al extensiei. Un nume comun nu dovedește echivalență.

Instrumentul numără argumentele fără tip după constructorii care primesc un număr pozitiv de poziții în stivă. Pentru acești constructori, a doua valoare numerică 1 semnalează un rezultat de tip necunoscut. Un constructor gol poate descrie o funcție fără parametri și fără rezultat. Niciun nume nu conține un cuvânt separat UNKNOWN, UNK sau UNUSED, inclusiv cu sufix numeric. Fiecare tabel nativ are NONE la poziția 0. Comentariul „Never found” apare la 132 de native de bază și la nicio nativă din extensie, respectiv la câte o operație în fiecare. Aceste adnotări reflectă observațiile autorului și nu măsoară utilizarea în jocuri.

## Reproducere

Folosește copia locală pregătită în [proba utilitarelor](AUTHORING.md). Verificarea de mai jos citește surse fără rețea, fără a compila sau executa Java. Se oprește la un format de declarație nerecunoscut, un nume duplicat ori o etichetă care diferă de poziția sa.

```sh
timeout 10s python3 tools/authoring_catalog.py | diff -u evidence/authoring-catalog.json -
```
