# Droga do HR managera

Aplikacja do realizacji celów na drodze do stanowiska HR managera. Jeden plik `index.html`, bez budowania.

- **Start**: samoocena 10 kompetencji, data i godziny w tygodniu. Z tego powstaje plan z terminami.
- **Plan**: schody postępu, najbliższe kroki, prognoza daty ukończenia, eksport terminów do kalendarza (.ics).
- **Cele**: kroki z terminami, własne cele, biblioteka gotowych celów, filtry i zmiana kolejności.
- **Kompetencje**: poziom obecny, docelowy i startowy.
- **Sukcesy**: dziennik w układzie sytuacja, działanie, wynik.
- **Rekrutacje**: oferty według etapu, z następnym krokiem i terminem.
- **Rozmowa**: 12 pytań rekrutacyjnych z miejscem na odpowiedzi.

Poziomy docelowe i liczby godzin są propozycją startową, nie wynikiem badania rynku.

Zapis: na claude.ai dane trafiają do prywatnej części bazy artefaktu (`data/users/<id>`; uprawnienia `db`, `user`, `downloads`). Plik otwarty lokalnie zapisuje dane w `localStorage` przeglądarki.
Treść (kompetencje `AREAS`, cele `LIB`, pytania `QS`) jest na początku skryptu.
