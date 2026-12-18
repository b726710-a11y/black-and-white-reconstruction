# Cele două insule pe calculatorul tău

Pentru începuturile celor două scenarii, deschide [Sesiune nativă](SESIUNE-NATIVA.md) cu **Ctrl+4** în Centru local. Din rădăcina kitului, ghidul se află în `docs/SESIUNE-NATIVA.md`. Sesiunea folosește un director separat de lume și fișiere `.bwslot`. Instrumentele de mai jos pentru profilurile clasice rămân independente.

În **Profil complet**, alege copia unui director sau o arhivă. Apasă **Compară cu o copie…** și alege o altă arhivă `.bwprofile` ca reper. Rezultatul enumeră ce lipsește, ce s-a modificat și ce a apărut în copia selectată. Poți derula lista. Compararea nu scrie în profil și nu pornește jocul. La restaurare alege un director nou. Compară-l cu arhiva inițială și verifică separat în joc continuarea progresului. Numele de fișiere afișate pot fi personale.

## Centrul local

Tastele **Ctrl+1**, **Ctrl+2** și **Ctrl+3** schimbă filele. Închide editorul cu **Ctrl+Q** după ce ai salvat lucrul, iar vizualizatorul cu **Esc**. În centru, **Ctrl+Q** închide aplicația când nu mai rulează nicio operație.

Pe Fedora deschide **Centru local** sau rulează `./center.sh`. Pe Windows încearcă `center.cmd`. Interfața folosește Python 3.11+ și PySide6. Alege ediția, verifică arhiva de referință, apoi deschide insula sau editorul. Pentru terenuri ai nevoie și de Pillow. Un mod de teren opțional se aplică numai ediției selectate. Lansatoarele directe de mai jos rămân disponibile.

În fila **Salvări**, închide jocul și alege dintr-o copie de test fișierul `Script_19.sav` sau `Script_20.sav`. Lasă toate fișierele alături. Folosește **Verifică**, apoi **Creează copie ZIP** într-un loc privat, criptat. Poți verifica ZIP-ul înainte să alegi **Restaurează din ZIP**. Scrie un nume nou pentru directorul de recuperare. Nu pune arhiva în moduri și nu o trimite altor persoane.

Copierea unui slot păstrează 3 fișiere pentru profilul de bază sau 11 în structura extensiei testate. Nu înlocuiește rezerva întregului profil și a registrului Wine. Copia se restaurează separat. Jocul original este necesar pentru a verifica lumea salvată.

În **Profil complet** alege copia directorului care conține `Saved Games`. Folosește **Verifică**, apoi **Creează copie**. Scrie un nume nou cu extensia `.bwprofile` în afara profilurilor. Selectează arhiva creată, verific-o și alege **Restaurează copia** într-un director nou. Sunt păstrate fișierele, inclusiv cele necunoscute, și directoarele goale. Formatele verificate cer cel puțin un slot complet 19 sau 20 pe unul dintre cele două terenuri de referință. Datele rămân private. Arhiva nu este criptată.

Kit privat de verificare 037 din 18 decembrie 2026. Primele secvențe rulează parțial cu date locale. Proba Windows descrisă aici e pentru instrumentele anterioare. Verificarea automată Windows 11 x64 a folosit Python 3.12.10, PySide6-Essentials 6.11.2 și Pillow 12.3.0 într-un mediu virtual activ. Interacțiunea la ecran pe Windows rămâne neverificată. Păstrează arhiva personală, imaginile și fișierele derivate în spațiul privat.

## Pornește

Pe Fedora deschide un terminal în directorul kitului Linux și rulează comanda de mai jos. Ai nevoie de Python 3.11+ și Pillow cu citire DDS/BC2. Nu trebuie să instalezi Godot sau un compilator. Pe stația de lucru am folosit Pillow 12.3.0.

~~~bash
./start.sh
~~~

Lansatorul caută arhiva în `$HOME/BW-Pentru-Chat/BW-Referinte-01.zip`. Pentru alt fișier sau pentru a porni cu extensia, indică explicit calea.

~~~bash
./start.sh "/calea ta/BW-Referinte-01.zip" --profile ci
~~~

Pe Windows x64, cu Python și Pillow, trage ZIP-ul peste `start.cmd` din kitul Windows. Acest pas rămâne de confirmat pe Windows nativ. Lasă biblioteca, executabilul și notificările Godot împreună în directorul platformei.

| Acțiune | Comandă |
|---|---|
| Alege insula | 1, 2 sau butoanele de sus |
| Află X, Z și altitudinea triunghiului | Click stânga pe teren |
| Rotește | Trage cu stânga |
| Deplasează camera | Trage cu dreapta, cu butonul din mijloc sau cu Shift |
| Apropie | Rotița |
| Vedere de sus și revenire | T și R sau Home |
| Ascunde ori arată panoul | H |
| Închide | Esc |

Înălțimea afișată folosește triunghiul selectat. Editorul verifică separat dacă punctele sunt potrivite pentru amplasare. Texturile sunt cele pentru distanță. Nici apa și nici comportamentul camerei originale nu sunt verificate prin această probă.

## Încearcă un mod propriu, fără joc

În kitul Linux, următoarele comenzi lucrează într-un director temporar și folosesc un bloc sintetic.

~~~bash
work=$(mktemp -d)
python3 -m sdk create-terrain --id org.exemplu.cota --author Ana --license LicenseRef-Unassigned --set x160_z320=50 -o "$work/Cota"
python3 -m sdk pack "$work/Cota" -o "$work/Cota.zip"
python3 -m sdk.landscape --client Linux/session.x86_64 --mod "$work/Cota.zip"
~~~

Deschide editorul cu `python3 -m sdk editor` dacă ai PySide6. Vezi `sdk/README.md` pentru parametri, modele glTF și reguli de recompensă. Pentru proba de salvare urmează ghidul cu CORE=Linux/kernel și CLIENT=Linux/session.x86_64. Folosește câte un fișier nou pentru configurații diferite. La actualizare lucrează pe copie și păstrează vechiul kit și pachetele originale până la verificarea reluării.

Documentele de dezvoltare din pachet fac referire și la fișiere aflate în depozitul sursă. Distribuirea și licențierea rămân decizii separate.
