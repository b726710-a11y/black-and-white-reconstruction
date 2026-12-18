# A doua citire a importurilor PE

Pe Fedora, pornește de la [raportul privat objdump](IMPORTS.md). Cititorul opțional folosește pefile 2024.8.26 (MIT) din `~/.local/share/black-and-white/cache/pefile.whl`. Valoarea SHA-256 cerută pentru arhiva wheel este `76f8b485dcd3b1bb8166f1128d395fa3d87af26360c2358fb75b80019b957c6f`. Utilitarul importă copia verificată în memorie, fără instalare sau acces la rețea.

```bash
privat="$HOME/.local/share/black-and-white"
timeout 120s python3 tools/import_crosscheck.py "$privat/inputs/bw120" "$privat/inventory/pe-installed-bw120.json" --output "$privat/inventory/cross-installed-bw120.json"
timeout 120s python3 tools/import_crosscheck.py "$privat/inputs/ci" "$privat/inventory/pe-installed-ci.json" --output "$privat/inventory/cross-installed-ci.json"
```

Sunt inspectați exclusiv candidații raportului de intrare. Pentru fiecare fișier, numele trebuie să corespundă exact unei căi relative observate sub rădăcină, iar conținutul trebuie să corespundă SHA-256 din raport. Cititorul folosește modul rapid pe date, cu directoarele de import static și întârziat. Niciun program analizat nu este pornit. Păstrează rezultatul privat.

- `static_dlls` și `delay_dlls` numără fișierele care menționează fiecare bibliotecă, separat pentru cele două tipuri. Numele sunt normalizate cu litere mici. O listă nulă indică o citire incompletă.
- `agreement_counts` compară mulțimile numelor statice. `agree` înseamnă acord între cititoare, `different` semnalează diferențe, iar `unavailable` păstrează candidații fără două rezultate comparabile. Numărul de avertismente pefile este raportat separat. Numele întârziate provin numai din pefile.
- Codul 0 indică acord static și rezultate disponibile pentru întârziere. Codul 1 păstrează raportul parțial. Codul 2 indică o eroare de intrare, verificare sau destinație. Codul 124 poate indica expirarea limitei externe.

Acordul privește exclusiv numele importurilor declarate. Nu dovedește funcționarea bibliotecilor, încărcarea lor la rulare sau independența unei construcții din surse.
