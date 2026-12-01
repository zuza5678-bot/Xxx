# Ewidencja Czasu Pracy

Narzędzie HR do prowadzenia ewidencji czasu pracy i rozliczania nadgodzin (system podstawowy, okres rozliczeniowy 1 miesiąc):

- **Karta ewidencji**: dzień po dniu, godziny od–do, przerwy niewliczane, rodzaje nieobecności (UW, UŻ, L4, OP, UO, UB, NU, NN, WS, WN), wypełnianie miesiąca wg harmonogramu.
- **Obliczenia**: wymiar wg art. 130 KP (z polskimi świętami, także Wigilia od 2025 r.), pora nocna, nadgodziny dobowe 50%/100%, nadgodziny średniotygodniowe, godziny ponadwymiarowe przy niepełnym etacie, saldo, nadgodziny narastająco w roku.
- **Kontrole**: odpoczynek dobowy 11 h i tygodniowy 35 h, limit 150 nadgodzin, praca w niedzielę i święto, nieobecność nieusprawiedliwiona.
- **Zestawienie miesiąca**: wszyscy pracownicy, szacunek wynagrodzenia za nadgodziny i dodatku nocnego, eksport CSV i kopiowanie do Excela.

Pliki: `src.html` (strona), `data.json` (dane), `generate_sample.py` (dane przykładowe), `build.py` (składa `index.html`).
