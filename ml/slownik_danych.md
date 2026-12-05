# Słownik danych: Dobór roweru

Plik `ml/dane.csv`, etykiety z silnika regułowego (`rowery.json`, wnioskowanie w przód).

| kolumna | rola | typ | dziedzina | opis | reguły |
|---|---|---|---|---|---|
| sample_id | techniczna (nie do X) | liczba całkowita | 0…N−1 | identyfikator przypadku | – |
| przeznaczenie | cecha X | kategoria | dojazdy do pracy, jazda rekreacyjna, dalekie trasy, jazda sportowa, jazda wyczynowa | Jakie jest główne przeznaczenie roweru? | R1, R2, R3, R4, R5, R6, R7, R8, R23, R24 |
| ile_km | cecha X | liczba | 1–300 | Ile kilometrów planujesz pokonywać (km)? | R1, R2, R3, R4 |
| duzo_miejsca | cecha X | kategoria | tak, nie | Czy masz dużo miejsca do przechowywania roweru? | R9, R10, R11, R12 |
| trudny_teren | cecha X | kategoria | tak, nie | Czy planujesz jazdę w trudnym terenie (piasek, śnieg, błoto)? | R13, R14, R15 |
| spory_bagaz | cecha X | kategoria | tak, nie | Czy planujesz wozić spory bagaż (sakwy)? | R5, R6 |
| wyscigi | cecha X | kategoria | tak, nie | Czy planujesz startować w wyścigach? | R7, R8 |
| teren_sport | cecha X | kategoria | jazda po lesie, jazda po asfalcie | Po jakim terenie będziesz głównie jeździć? | R19, R20, R21, R22 |
| teren_wyczynowy | cecha X | kategoria | jazda po lesie, jazda w skateparku | Gdzie planujesz jazdę wyczynową? | R23, R24 |
| wybor_roweru | etykieta y | kategoria | 15 klas (niżej) | decyzja silnika | – |
| label_source | techniczna (nie do X) | tekst | rule_engine | źródło etykiety | – |

**Nie ma w danych (przeciek):** wnioski pośrednie silnika: `wspomaganie_dojazd`, `dystans_rekreacja`, `typ_wyprawy`, `styl_sportowy`. Powstają z decyzji, więc nie są dostępne przed nią.

## Klasy

| klasa | wiersze | unikalne wejścia |
|---|---|---|
| rower miejski elektryczny | 270 | 269 |
| rower składany elektryczny | 266 | 262 |
| rower miejski | 15 | 15 |
| rower składany | 22 | 22 |
| rower fatbike | 307 | 302 |
| rower crossowy | 191 | 189 |
| rower mtb elektryczny | 116 | 113 |
| rower trekkingowy | 316 | 313 |
| rower mtb hardtail | 296 | 294 |
| rower mtb xc | 155 | 154 |
| rower szosowy | 139 | 138 |
| rower gravelowy | 155 | 149 |
| rower triathlonowy | 157 | 155 |
| rower mtb full | 301 | 298 |
| rower bmx | 294 | 292 |
