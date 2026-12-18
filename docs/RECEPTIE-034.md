# Recepție locală 034 · 18 decembrie 2026

Sursa aplicației `ed2c8787f86272a3c5ef142f61c3d65ed119f42a` pe ramura `sesiune-persistenta-1812`. Pachetele sunt construite dintr-o clonă curată și rămân private. [Folosire, obiectiv și revenire](SESIUNE-NATIVA.md). [Exemplu pentru autorii de moduri](../sdk/README.md#a-collection-objective-on-land-1).

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Editorul din kit | Am deschis ZIP-ul de teren cu patru înălțimi, am ales două ținte cu tastele, am exportat cu butonul și am redeschis în editor. ZIP-ul din CLI are aceleași valori și aceeași lume importată. Ordinea de enumerare a coordonatelor schimbă octeții manifestului. Cu aceeași ordine X apoi Z, ZIP-urile coincid integral. |
| Harta și regula | Obiectul 9 a trecut de la Y 20,6889 la 28,8100. În client, click la 9, F5, trecere în CI și revenire. Progresul 1/2 rămâne. Un nou click pe 9 nu adaugă o țintă. Tab și click pe 10 încheie obiectivul. La redeschidere, 2.159 de pixeli ai inelului restaurat s-au schimbat la ascunderea lui, atât în Linux cât și cu Win64 prin Wine. |
| Persistență | Am comparat în motor execuția continuă și cea cu oprire după prima selecție. Jurnalele finale sunt identice. Primul obiect se păstrează la 9, ambele la 12, iar la 13 o nouă selecție ajunge la scenariu fără să schimbe regula deja îndeplinită. La redeschidere dintr-un alt proces se păstrează și finalizarea. Șapte reguli corupte, o legătură simbolică și o salvare incompatibilă au fost refuzate. S-a recuperat generația anterioară. |
| Lansator în afișaj izolat | Camera C și cele două replici, F5 la 180 cu poziția PCM 55.424, F9 și continuare. Primul cursor de după reluare a fost 57.599. La 274 s-a salvat și reîncărcat deplasarea vorbitorului. Script 185, PC 45494, SYS278 rămâne în lucru. |
| Continuitate | S-au repetat probele pentru ambele trasee, 304 poziții, 48 de citiri de viteză, închideri în mers și 416 răspunsuri pentru gesturile de înlocuire. Primul eșantion Linux de 47 de intervale a avut mediana 16,60 ms, p95 17,57 ms, maxim 30,18 ms. Acest eșantion scurt nu măsoară o campanie. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Controalele proprii 563 și 564 în mediul de referință | Fiecare are 266 operații de stivă și 389 de instrucțiuni. Numai ponderile acțiunilor se schimbă. Cele două fișe ale primelor creaturi rămân identice. În fișa celei de-a treia, la categoriile 21 și 22 perechea 19 și 11 devine 190 și 110. Proprietatea 20 ajunge la 0,3 fără să schimbe scara 0,2. Din această pereche nu rezultă o formulă generală de învățare. |
| Cele trei porniri | Două teste sintetice cu ordini de poziții diferite, 515 instrucțiuni și 334 operații fiecare, inclusiv atribuire, cedare și eliberare. 14 mutații respinse. În deschiderea cu datele proprietarului, 302 și două instanțe 309 intră în coadă. Sarcina părinte se oprește înainte de a le ceda execuția. |
| Deschidere condiționată | Script 313, sarcina 12, pas 16, 5.593 instrucțiuni, 17 sarcini în coadă, SYS473 la PC 108627. Pe copia instrumentată, 3.026 operații corespund urmei 167, inclusiv 164 din 272 pentru pasul 16. Lipsa sau schimbarea stării inițiale pentru forță păstrează oprirea la PC 108468. Fără cele două extrageri inițiale, pasul 8 cere starea aleatorie. |
| Interfață | Tab parcurge marcajul cu cinci acțiuni, cele trei marcaje individuale cu câte trei acțiuni și steagurile. La 112, interfața arată separat scara 0,20, câmpul 20 la 0,30 și ponderea 10. Profilul An a rămas separat de Ana. |

## Integritate și limite

490 de teste și 25 de teste suplimentare, 12 amprente de arhive și 24 de comparații de timp. Ambele kituri au trecut verificarea celor 70 de fișiere. Actualizare din 033, centru, vizualizator și recuperare verificate. Migrările 028–033 au păstrat traseele acceptate. Pentru jurnalele terminale din 032 și 033 s-au respins în total opt copii cu înregistrări alterate. Deschiderea nu scrie pe disc. Prima salvare păstrează versiunea anterioară.

În cele două ediții, prima salvare și actualizarea de după redeschidere au coincis în ambele sensuri Linux și Win64 prin Wine. Proba suplimentară de obiectiv a fost Linux spre Win64 prin Wine. Ruta prin SDK la motor a folosit atât stratul simplu cât și cel cu obiectiv, fiecare cu propria verificare a patru sloturi și opt generații. În această probă lansarea grafică este înlocuită cu apelul motorului. Afișarea și interacțiunile Godot au fost probate separat pe exporturile reale cu sunet Dummy.

Nu au fost verificate o stație Windows nativă, difuzoarele sau campanii complete. Marcajele sunt provizorii. Obiectivul se atașează unor obiecte existente. CI nu acceptă această regulă. Importul complet de salvări istorice, plasarea de obiecte noi, comportamentul creaturilor și reconstrucția istorică rămân deschise.
