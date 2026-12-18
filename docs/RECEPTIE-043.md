# Recepția versiunii 043 · 18 decembrie 2026

Sursa pachetelor este `24052e5f41471438bebca17ca9384d3cfc84b79b`. Versiunea conține două introduceri parțiale. Ghidul de [import, comenzi și revenire](SESIUNE-NATIVA.md) însoțește ambele pachete.

## Black & White 1.20

Din **Sesiune nativă**, alege **BW · 12 replici + film + efect + mână**, apoi **Pornește sesiunea**. La prima pauză apasă **C**, apoi **Spațiu**. Varianta implicită păstrează cele două replici și se oprește la pasul 304. Fiecare lume are propria salvare.

| Probă | Rezultat |
| --- | --- |
| Pregătire în Centru | Am obținut aceleași 46 de fișiere, 82.523.576 de octeți, cu și fără arhiva de referință alături de instalare. Am verificat sursele după fiecare import în director nou. |
| Cameră și film | Am salvat la pașii 180 și 312, inclusiv în timpul suprapunerii celor două voci. În film am salvat la cadrul 278. După F9 și Spațiu, filmul a ajuns la cadrul 1.601 și camera scenariului a arătat din nou familia. |
| Mâna din introducere | Model cu 137 de vârfuri, 22 de oase, două animații. Probele 650, 651 și 654–657 acoperă 78 de citiri de timp și schimbările de cameră. În două probe, ținta diferă cu o unitate de precizie pe o componentă. Am comparat și imaginile cu și fără mână în cadru. |
| Familie | Am urmărit revenirea băiatului pe mal, gesturile și cele 12 replici în mixerul de test. Am verificat 120 de răspunsuri privind încheierea animațiilor. Controlul liber al mâinii rămâne deschis. |
| Limită | Comanda 56 din scriptul 185, PC 46536, la pregătirea grupului. Avansarea manuală a ajuns la 804, iar varianta cu două așteptări audio măsurate la 815. În rularea cu afișaj și ceas în timp real am salvat și reîncărcat la 842. Duratele depind de intrări și de redare. |
| Salvări | Din 042 am verificat o stare anterioară și una oprită la lipsa modelului. Cu modelul importat am reîncărcat și la pașii 684, 692, 700, 718, 724 și 725. Două alterări au fost refuzate. Generația veche a putut fi restaurată. |

În traseul de referință 666, cu scenariul nemodificat și fără sunet, ultima replică începe la 750, față de 768 la avansare manuală aici. Urma are 1.409 actualizări și a fost întreruptă la limita de timp. Ne servește la compararea comenzilor. Nu conține salvare de ieșire. Sincronizarea exactă, fizica și redarea la difuzoare rămân de verificat.

## Creature Isle

Pe traseul cu fundația măsurată, cei trei destinatari au identitățile 108, 110 și 212. În pasul 17 primesc, în ordine, acțiunile 248, 75 și 163. Prima și ultima vizează clădirea 232. Cu tabelele private pentru cele două extrageri, comparația cu urma 167 a acoperit toate cele 490 de operații din pasul 17 și primele 45 din 118 în pasul 18. Sunt 3.669 de operații cumulate. Limita la pasul 18 este PC 105000 din scriptul 308, după 6.860 de instrucțiuni. Fără fundație măsurată se păstrează oprirea la 105318.

Am verificat atât deschiderea cu profil separat și navigarea cu Tab în lumea implicită, cât și lumea cu fundație în clientul Linux extras. Am redeschis salvarea 042 de la 102230 și am verificat recuperarea generației vechi. Așteptările și comenzile au fost comparate cu probele 642–647, 652, 653, 658 și 659. Construcția și ciclurile următoare sunt în lucru.

## Verificări și modding

Primul candidat 1535742 a eșuat la conversația fără film și la indicatorul de modificări pentru o stare neschimbată. Candidatul instalat include ambele corecții. În verificarea completă, cele 579 de teste principale au trecut în 205,091 s cu pragul de timp extins de la 200 la 268 s. Au trecut și cele 25 de teste ale editorului și modurilor, 12 amprente și 24 de comparații de timp. Prima încercare a probei grafice CI cu fundație a primit o eroare de alocare GLX sub sarcină. Aceeași probă a trecut separat.

Am verificat câte 86 de fișiere în kiturile Linux x64 și Windows x64, apoi arhivele extrase. Cele șase probe ale clienților includ redeschiderea în ambele direcții între Linux și Win64 prin Wine. Am folosit afișaje izolate și audio de test. Acceptanța umană și Windows nativ interactiv rămân deschise.

Editorul de teren și linia de comandă au produs aceeași arhivă BW, cu patru modificări de înălțime, un reper și un obiectiv cu două ținte. Am verificat și revenirea joc de bază → mod → joc de bază → mod, pentru fiecare ediție. Salvările și datele inițiale sunt separate. Regulile generale de misiune și plasarea liberă de obiecte rămân deschise.

[Registrul](../metadata/progress/games.json) are 154 de observații cu [dovezile 043](../evidence/native-play-043.json). G1 este blocat de mediul istoric. G4 și G6 sunt neevaluate. Celelalte șase criterii rămân parțiale. Nu avem un procent nou de potrivire binară ori o campanie încheiată.

## Revenire

Pe stația de lucru, păstrează salvarea anterioară înainte de o nouă scriere. Folosește lansatorul din `~/.local/share/black-and-white/native/042-60c38f0` cu lumea și generația aferente. Instalările originale au lansatoare separate.
