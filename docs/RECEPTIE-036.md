# Recepție locală 036 · 18 decembrie 2026

Sursa compilată este `c18a298859f05a276a145b8b4e94c6f3613f5f28`. Clona curată a folosit Godot 4.8 și extensia C++ cu cititorul și interpretul de scenarii. [Ghidul curent](SESIUNE-NATIVA.md) corectează ordinea de navigare din kit. Vezi și [reluarea](NEXT-SESSION.md) și [exemplul editorului](../sdk/README.md).

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Mers | Programele proprii 583 și 584 au încheiat fiecare 2.148 instrucțiuni, cu 105 verificări de poziție și 104 de viteză. În 584 la 0,3 s-a observat mersul 427. În 583 la 0,6 s-a observat sosirea cu acțiunea 385. Nu s-a măsurat durata animației 351. |
| Cameră | 585 și 586 separă repoziționarea de zbor. Cele 5 și 7 citiri din 299 păstrează imaginea anterioară. După schimbarea cadrului, în 586 se mișcă poziția timp de 40 s și centrul timp de 20 s. Din 99 poziții s-a dedus timpul pe Y. Eroarea maximă la cele 495 componente rămase a fost 0,0001220703125 la un prag de 0,0005. Cu fazele deduse, motorul distribuit a reprodus exact 156 componente pe 576 și 54 pe 586. Faza nu este determinată unic. |
| Dialog | 589 și 590 confirmă intervalele până la 304 și 308 cu 853 și 874 instrucțiuni. La 304 mixerul este întrebat despre 4412. Lumea 032 se oprește la cererea 4414, script 185, PC 45605, 41.495 instrucțiuni fără selecție. Întârzierea primei voci cu trei pași mută oprirea la 307. |
| Import opțional | În lumea 036 replica 4414 folosește 35.094 cadre PCM16 mono la 22.050 Hz. Abaterea maximă între două decodoare a fost o unitate. Clientul se oprește la 308, PC 45623, după 42.056 instrucțiuni. Urmează vocea suplimentară 4413. |
| Salvare | Reluare de la 299 din 035, salvare la 301, continuare la 304, refuz al înregistrării modificate și revenire. Prin cele două lansatoare am salvat la 180 cu cursorul 55.424. Primul cursor de după reluare a fost 57.599. În varianta cu trei voci cursorul ultimei replici a ajuns la 8.320. |
| Modding | Qt și CLI au produs ZIP-uri identice cu patru înălțimi, un reper și un obiectiv cu două ținte. Reperul se aprinde, progresul și prima selecție se restaurează inclusiv prin Wine. Selectarea repetată nu schimbă scorul. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Casă | 580–582 au reprodus 356, 358 și 358 operații. Poziția imediată rămâne distinctă de domiciliu. Distanța 137,75 s-a trunchiat la 137. |
| Sarcină | 587 și 588 au reprodus 358 și 359 operații, respectiv 547 și 549 instrucțiuni. Copilul sintetic a citit clasa 12 inclusiv după cererea de eliberare. Evoluția ulterioară a proprietăților și corpul original rămân de probat. |
| Scenă calibrată | Script 313, sarcina 12, pas 16, PC 108639, 5.605 instrucțiuni, 18 sarcini în coadă. La tratarea interioară EXCEPT se cere 109413. O copie instrumentată a reprodus 3.039 operații din urma 167, inclusiv 177 din 272 la pasul 16. Cele două extrageri și starea suplimentară pentru forță provin din probe private. |
| Client | În profilul separat, după F5 și F9, Tab trece de la 112 prin steagurile 10 și 11 la casa cu distanța 350. Am verificat traseul în lansator. În ghidul din arhiva 036 este omisă trecerea prin steaguri. Migrarea din 035 și revenirea au trecut. |

## Integritate și limite

Au trecut 502 teste și 25 de verificări, 12 amprente de arhivă și 24 de comparații de timp. Fiecare kit extras separat are 71 de fișiere în lista verificată. Au trecut recuperarea, centrul, vizualizatorul, schimbarea hărții, reluările din versiunile precedente și transferurile în ambele sensuri între Linux și Win64 prin Wine. Varianta cu trei voci a fost probată din Linux în Wine. Ecranul virtual și mixerul Dummy au permis verificarea programatică a imaginii și a semnalului audio. Pe Linux, în BW, cele 47 de intervale inițiale au avut mediana 16,663 ms, maximul 27,298 ms. Pentru 304 actualizări mediana a fost 351 µs. O salvare a durat 2.127 µs.

| Kit local | SHA-256 |
| --- | --- |
| Linux x64 | `1431994440e47e6de83145f5cff3343d45e59c896c5e0ec34383042b5b5a8f03` |
| Windows x64 | `6e6b1d018287ea79d2a626d1f6fa1f4cd8ad0bf5d07f77f0defd543899ffc20b` |

G1 rămâne blocată la dependențele istorice. G4 și G6 sunt neevaluate. G0, G2, G3, G5, G7 și G8 sunt parțiale. Nu avem procent local de echivalență. Rămân de probat campaniile, restaurarea completă, animațiile și modelele originale, inițializarea autonomă a creaturii, sesiunile lungi, Windows x64 nativ și sunetul la difuzoare.
