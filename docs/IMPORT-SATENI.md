# Modelele locale ale sătenilor din introducerea BW

Poți folosi cele trei modele din propria instalare Black & White 1.20 la începutul Land 1. Importul este opțional și funcționează local cu Python 3.11 sau mai nou. Kitul include convertorul. Fișierele jocului și rezultatele importului rămân în directorul tău privat.

## Pentru o lume pregătită

1. Închide sesiunea. Fă o copie a directorului lumii alese. Păstrează separat originalul și directorul de salvări.
2. În copia instalării jocului de bază localizează directorul Data/Misc/Intro. Păstrează numele celor trei fișiere din tabel.
3. Din directorul kitului rulează comanda de mai jos, cu căile tale. Directorul de ieșire residents trebuie să fie nou, în copia lumii.

~~~sh
python3 -BEs -m sdk.play_residents "Joc/Data/Misc/Intro" "Lume cu modele/residents"
~~~

Pentru cele 31 de animații din deschidere, folosește comanda următoare în locul celei de mai sus. Ai nevoie și de AllAnims.anm din aceeași instalare.

~~~sh
python3 -BEs -m sdk.play_residents "Joc/Data/Misc/Intro" "Lume cu modele/residents" --bw-clips "Joc/Data/AllAnims.anm"
~~~

Clientul citește fișierul intro.bwanm generat alături de cele trei modele. În scena cu patru replici, selectează băiatul cu V de trei ori pentru a vedea schimbarea de la alergare la înot. Durata unora dintre gesturi și sincronizarea pașilor sunt estimări.

Pe Windows poți înlocui python3 cu py -3. Comanda verifică cele trei modele și publică directorul numai după conversia tuturor. Refuză legăturile simbolice, datele trunchiate, o structură incompatibilă sau o destinație ocupată. Numele celorlalte fișiere din Intro nu sunt utilizate.

În [Sesiune nativă](SESIUNE-NATIVA.md) deschide copia lumii și alege BW. Folosește tasta V pentru a urmări pe rând sătenii. Poți reveni la directorul inițial al lumii. Modelele țin de afișare. Adăugarea lor singură păstrează identificatorul lumii și salvările existente. O altă selecție de voci sau un teren modificat poate folosi un slot diferit.

## Pentru o lume nouă

Adaugă opțiunea --bw-residents la comanda obișnuită de pregătire. Poți adăuga și --bw-clips "Joc/Data/AllAnims.anm" la aceeași comandă. Păstrează celelalte opțiuni pentru camere, voci, teren și ceasurile scenei.

~~~sh
python3 -BEs -m sdk.play "Referinte.zip" "Intrari" "Lume noua" --bw-residents "Joc/Data/Misc/Intro"
~~~

Un import de teren pornit dintr-o lume pregătită verifică și păstrează cele trei modele și animațiile importate, dacă există. O lume pregătită fără modele rămâne disponibilă. Nu adăuga fișiere .bwrig, .bwanm, .anm sau .l3d în modurile trimise comunității.

## Ce include conversia

| Rol în introducerea BW | Fișier local | Fișier în residents |
|---|---|---|
| 49, femeie | nors_woman.l3d | 49.bwrig |
| 53, bărbat | nors_man.l3d | 53.bwrig |
| 52, băiat | nors_boy.l3d | 52.bwrig |

Aceste roluri corespund cererilor de detaliu din deschiderea măsurată. Tipul 52 poate fi adult în altă scenă. Asocierea din tabel nu se extinde la alte scene sau la Creature Isle.

Convertorul citește varianta L3D0 cu o singură suprafață, 22 de oase, o singură legătură pe vârf și o textură integrată de 256 × 256 pixeli. Formatul BWRIG1 păstrează pozițiile și normalele în repaus, coordonatele UV, indicii triunghiurilor, ierarhia, transformările locale și textura RGBA8. Adaptează axa din față la +Z. Clientul aplică scara scenei. BWANM1 păstrează ierarhia, timpii și matricile locale pentru 1.089 de cadre din 31 de animații, inclusiv cele două gesturi de panică de pe țărm. Clientul citește în continuare versiunile cu 12, 15 sau 17 animații. Tratamentul separat al ochilor și efectele suplimentare de randare rămân în lucru.

Identificarea rolurilor și a formatului a folosit date locale și [referințele tehnice](DEPENDENCIES.md) ale proiectului. În bw1-decomp la 718eec1e am consultat ScriptGFX.cpp, VillagerInfo.h, Villager.cpp și declarațiile LH3D pentru plase, oase, materiale, texturi și vârfuri. Importatorul și testul cu triunghi sintetic sunt implementate în SDK.
