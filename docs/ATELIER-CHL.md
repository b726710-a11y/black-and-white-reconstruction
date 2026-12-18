# Atelier CHL pentru scripturi proprii

Pe Fedora poți compila un fișier text sau asambla un fișier ASM. Atelierul verifică rezultatul, îl dezasamblează și îl reasamblează pentru comparație. Aceste comenzi nu execută scripturi. Pentru decompilare și execuție explicită din editor, compilează mai întâi [modulul C++20](MOTOR-CHL.md). Exemplele sunt exerciții aritmetice originale, independente de jocuri.

## Editorul KDE

Folosește [ghidul scurt](ATELIER.md). Aplicația folosește Python de sistem și PySide6 (probă cu Qt 6.11.2). Directorul privat este `~/.local/share/black-and-white/workshop`. Ciornele persistă independent în `bw120.txt`, `bw120.asm`, `ci.txt` și `ci.asm`. Copiile surselor și rezultatele încercărilor pot conține text privat. Nu le distribui automat. O singură instanță poate folosi un director simultan. La import, editorul admite un singur fișier de maximum 1 MiB. Salvarea în copie nu înlocuiește fișiere.

```bash
/usr/bin/python3 workshop/install.py
/usr/bin/python3 workshop/atelier.py
timeout 95s /usr/bin/python3 workshop/test_atelier.py -v
```

Instalatorul validează intrarea cu desktop-file-validate și o scrie fără privilegii în `~/.local/share/applications/black-and-white-atelier.desktop`. Pentru dezactivare este suficientă mutarea acelei intrări, fără a muta sursele sau ciornele. Proba prin GIO a pornit comanda din lansator cu Qt fără afișaj și un director personal temporar. Testul interfeței folosește QtTest și medii temporare, simulează alegerea fișierelor și apelul către managerul de fișiere. Compilarea, validarea și citirile pe disc sunt reale. Nu a fost verificat vizual meniul KDE pe ecranul proprietarului.

## Prima probă

Pornește din directorul proiectului. Sunt necesare Python 3.10+, Git, un JDK cu țintă Java 11, Bubblewrap și [cache-ul de surse Daniels118](AUTHORING.md). Pe stația de lucru cache-ul există deja. Comenzile următoare creează un director privat de lucru, copiază exemplele pentru editare și generează două rezultate.

```bash
atelier=$(mktemp -d "$HOME/Atelier-CHL.XXXXXXXX")
cp examples/authoring/original.{txt,asm} "$atelier/"
timeout 45s python3 tools/author.py --profile bw120 --output "$atelier/baza" "$atelier/original.txt"
timeout 45s python3 tools/author.py --profile ci --output "$atelier/extensie" "$atelier/original.asm"
printf '%s\n' "$atelier"
```

[Exemplul text](../examples/authoring/original.txt) descrie media dintre 18 și 32. Modifică numerele într-un editor și compilează cu o destinație nouă, de exemplu `"$atelier/baza-2"`. [Exemplul ASM](../examples/authoring/original.asm) descrie o scădere. Instrucțiunile pot diferi între profiluri. Alege `bw120` pentru CHL 7 sau `ci` pentru CHL 8. Ambele profiluri acceptă ambele exemple.

Sursa este un singur fișier obișnuit în UTF-8 fără BOM. Nu se includ fișiere externe, antete sau directoare cu proiecte. Pentru ASM păstrează directivele pe linii separate, fiecare script între `begin` și `END` și doar instrucțiuni recunoscute de asamblorul selectat.

## Ce primești

Destinația trebuie să fie nouă, în afara Git, cu directorul părinte existent. Publicarea folosește pe Linux redenumire atomică fără înlocuire. Un eșec întoarce codul 2 și un diagnostic pe fluxul de erori. Un diagnostic de compilator poate include o porțiune din sursa proprie. Ține-l privat.

- `script.chl` conține rezultatul compilării sau asamblării.
- `roundtrip.asm` este reprezentarea ASM obținută din acel rezultat. Poți să o inspectezi sau să o reasamblezi cu același profil într-o destinație nouă.
- `report.json` conține revizia, profilul, amprentele SHA-256, dimensiunea, [statisticile structurale](CHL-STATS.md) și rezultatul comparației. Același JSON apare în terminal.

Java se compilează din sursele fixate, fără internet, într-un mediu Bubblewrap separat. Utilitarul vede o copie temporară a sursei, montată pentru citire. Directoarele utilizatorului rămân în afara mediului. În sursa compilată, numele de intrare implicit este `source.txt` sau `source.asm`. Compilatorul primește un fișier proiect generat automat pentru intrările text. Fiecare proces are o limită de 20 de secunde.

## Rezultate sintetice pe Fedora · 15 decembrie 2026

| Intrare | Profil | Octeți CHL | Instrucțiuni | Reasamblare identică |
|---|---|---:|---:|---|
| original.txt | bw120 | 402 | 16 | Nu |
| original.txt | ci | 4568 | 18 | Nu |
| original.asm | bw120 | 180 | 5 | Nu |
| original.asm | ci | 4306 | 5 | Nu |

Fiecare rezultat are un script și zero apeluri native. Apare o notificare despre lipsa scriptului de control specific profilului. `reassembly_exact` compară octeții CHL cu rezultatul reasamblării și poate fi fals chiar dacă validarea structurală trece. În aceste patru exemple au diferit numai numerele de linie, câte un octet pentru fiecare instrucțiune. [Rapoartele](../evidence/author-examples.json) separă egalitatea brută și clasificarea diferențelor. Pentru versiunile 7 și 8, `compare_roundtrip` verifică mai întâi lungimea, antetul, numărul de nume globale și numărul de instrucțiuni. Apoi compară octeții din afara blocului de cod și primii 16 octeți ai fiecărei instrucțiuni de 20. Doar ultimii patru octeți reprezintă linia. Probele negative modifică versiunea, codul operației, operandul, sfârșitul și lungimea și confirmă că aceste modificări nu trec drept simple linii schimbate. Nu a fost verificată echivalența comportamentului sau încărcarea într-un joc.

Repetă proba completă cu `timeout 65s python3 tools/test_author.py -v`. Include erori de operație necunoscută, apel nativ necunoscut, sursă fără END, extensie invalidă, destinație existentă și destinație în Git. Testele folosesc exclusiv exemplele proprii.
