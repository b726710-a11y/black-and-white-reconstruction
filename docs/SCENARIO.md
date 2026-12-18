# Jurnal de observații repetate

`tools/scenario.py` verifică un jurnal JSON UTF-8 sau compară două înregistrări ale aceluiași experiment. Acceptă Python 3.9+ cu biblioteca standard. Nu pornește procesele observate, nu reproduce comenzile și nu citește salvările. O potrivire dovedește doar că înregistrările declarate coincid. Autenticitatea datelor și repornirea efectivă cer dovezi separate.

## Probă locală

Rulează din rădăcina proiectului.

```sh
timeout 5s python3 tools/scenario.py validate examples/scenario-bw120.json
timeout 5s python3 tools/scenario.py validate examples/scenario-ci.json
timeout 5s python3 tools/scenario.py compare examples/scenario-ci.json examples/scenario-ci.json
timeout 15s python3 -m unittest discover -s tests -p test_scenario.py -v
```

Ambele exemple sunt contoare sintetice. Etichetele `bw120` și `ci` testează separarea profilurilor. Exemplul `bw120` folosește șirurile `counter-v1`, `0` și `1` pentru amprentele programului, stării inițiale și stării salvate. Exemplul `ci` folosește `counter-v2` și `3`. Am calculat SHA-256 pe octeții UTF-8 fără linie nouă. Compararea unui fișier cu el însuși testează doar comanda.

## Protocol pentru două observații private

1. Alege un director privat în afara depozitului, separat pentru fiecare profil. Lucrează pe copii ale stării inițiale. Păstrează acolo și materialele folosite la calculul amprentelor.
2. Scrie câte un fișier pentru fiecare repetare. Păstrează `schema` egală cu 1, `provenance` egală cu `private` și `profile` egal cu `bw120` sau `ci`. Folosește un identificator `scenario` stabil care include versiunea protocolului. Numai modul `exact` este implementat. Folosește-l când ai o justificare pentru comparația deterministă. Comparația statistică rămâne deschisă.
3. Calculează `build_sha256` și `initial_state_sha256` pe fișierele efective. Pentru ansambluri de fișiere calculează SHA-256 pe un manifest reproductibil, ordonat, care include amprenta fiecărei componente. Include mediul inițial, subiectul, configurația și sămânța generatorului aleator când sunt relevante. Notează toate amprentele în 64 de cifre hexazecimale minuscule. Validatorul verifică forma lor.
4. Înregistrează `duration_ms` și momentele `at_ms` în milisecunde întregi de simulare, de la 0 până la durata declarată inclusiv. Timpul rămâne monoton peste reporniri. Ordinea în `events` departajează evenimentele simultane. Include cel puțin o comandă `input` și o observație `observe`. Ambele au `name` și `value`. Valoarea este text, număr întreg sau boolean. Pentru fracții folosește o reprezentare textuală precisă, identică în toate înregistrările.
5. Pentru persistență, înregistrează o observație înainte de `save`. Urmează strict `save`, `exit`, `restart`, `load` și cel puțin o observație în procesul nou. La salvare și încărcare include `state_sha256` al aceluiași fișier. Păstrează separat dovada închiderii complete și a repornirii. Poți repeta ciclul.
6. Repetă experimentul din starea inițială și rulează `timeout 5s python3 tools/scenario.py compare "$PRIMA" "$A_DOUA"` cu variabilele setate la căile celor două jurnale.

Codul 0 indică validare reușită sau coincidență exactă a evenimentelor, după comandă. Codul 1 indică prima diferență de eveniment, cu indice de la zero. Codul 2 indică fișier invalid, eroare de citire sau antete incompatibile. Toate câmpurile antetului trebuie să coincidă, inclusiv amprenta programului. Ordinea cheilor JSON și spațierea nu contează. Schimbarea comenzilor sau timpilor este o diferență în jurnal și împiedică atribuirea rezultatului unei schimbări de comportament.
