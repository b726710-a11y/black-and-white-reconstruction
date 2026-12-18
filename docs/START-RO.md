# Primii pași în proiect

[Pagina în română](https://b726710-a11y.github.io/black-and-white-reconstruction/ro.html) · [Ghidul tehnic](START.md) · [Sarcini de început](https://github.com/b726710-a11y/black-and-white-reconstruction/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)

Scopul este să putem termina prima insulă în motorul propriu, cu salvare și reluare între sesiuni. Versiunea de dezvoltare 044 acoperă o parte din fiecare introducere. Reconstrucția istorică a codului și verificarea campaniilor rămân deschise.

## Un exemplu fără fișiere comerciale

Pe Linux ai nevoie de Git, Python 3.11 sau mai nou și g++ cu C++20.

```sh
git clone https://github.com/b726710-a11y/black-and-white-reconstruction.git
cd black-and-white-reconstruction
python3 tools/first_run.py
```

Ar trebui să vezi **Counter 2 / Reward 3 / Replay unchanged**. Comanda compilează nucleul SDK, combină două pachete create pentru proiect și verifică dacă reîncărcarea aceleiași acțiuni păstrează salvarea identică. Lucrează într-un director temporar.

## Cum poți ajuta

- **Documentație**. Urmărește etichetele din interfața românească și ajută-ne să explicăm pașii în engleză.
- **Testare**. Pe Windows ne ajută o probă nativă a exemplului de mai sus. Precizează versiunea sistemului, compilatorul și rezultatul.
- **Programare**. Începe cu un test mic din [tests](../tests), folosind date sintetice. Descrie atât situația acceptată, cât și cazul care trebuie refuzat.
- **Hărți**. Pornește de la una dintre cele [12 rețete proprii](../community/examples) și păstrează separat terenul importat din jocul tău.

Înainte de o modificare mare, scrie în [discuția corespunzătoare](https://github.com/b726710-a11y/black-and-white-reconstruction/issues) ce ai vrea să faci. Sunt binevenite mesajele în română și engleză. Citește [condițiile contribuțiilor](../RIGHTS.md). Nu încărca arhivele jocurilor, chei, fișiere media, salvări, capturi ale jocurilor sau jurnale brute.

## Ce poți încerca în client

Pentru o instalare separată urmează [construcția clientului](START.md) și [ghidul sesiunii](SESIUNE-NATIVA.md). În jocul de bază sunt verificate 12 replici și revenirea pe mal. Atelierul mâinii este o fereastră separată. În Creature Isle, pe traseul cu măsurători private și fundație, sunt verificate pozițiile a două felinare. Fără aceste date, secvența se oprește mai devreme. Nu distribuim un joc comercial, o campanie completă sau o instalare gata de jucat.
