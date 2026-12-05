# Dobór roweru: od reguł do danych (Z4)
 
System ekspertowy z Z2–Z3 (`wiedza/rowery.json`: 24 reguły, 15 typów rowerów) staje się nauczycielem drzewa decyzyjnego:
 
**silnik (reguły eksperta) → generator → `ml/dane.csv` → podział → drzewo → porównanie z regułami**
 
## Uruchomienie
 
```bash
python ml/generator.py                # dane.csv, luki.json, metadane.json, slownik_danych.md
python ml/podzial.py                  # podzial.json (test zamknięty do Z6)
python ml/trening.py                  # drzewo główne, bez limitu głębokości (drzewo.txt, drzewo.png)
python ml/trening.py --glebokosc 4    # wariant max_depth=4 do porównania (drzewo_g4.*)
```
 
Wymagania: Python 3, numpy, pandas, scikit-learn, matplotlib, joblib.
 
| plik | zawartość |
|---|---|
| `ml/generator.py` | losuje wejścia, etykietuje silnikiem (wnioskowanie w przód), zapisuje dane i raporty |
| `ml/dane.csv` | 3000 przypadków: `sample_id`, 8 wejść (X), `wybor_roweru` (y), `label_source` |
| `ml/luki.json` | wejścia, dla których silnik nie ustalił decyzji |
| `ml/metadane.json` | ziarno, reguły próbkowania, liczności klas, hash bazy wiedzy |
| `ml/slownik_danych.md` | słownik danych: rola, typ i dziedzina każdej kolumny |
| `ml/podzial.py`, `ml/podzial.json` | podział bez przecieku, identyfikatory testu |
| `ml/trening.py` | Pipeline (one-hot + drzewo), `export_text`, rysunek |
| `ml/drzewo.txt`, `ml/drzewo.png` | reguły drzewa głównego (`export_text`) i jego rysunek |
| `ml/drzewo_g4.*` | to samo dla wariantu `max_depth=4` |
| `ml/trening.json`, `ml/trening_g4.json` | parametry, zgodność na treningu, materiał do porównania |
 
## 1. Dane z silnika
 
- **Wejścia:** losowanie jednostajne z domen zadeklarowanych w bazie (`ile_km` – liczby całkowite 1–300, pozostałe – listy wartości). Domena ma 96 000 kombinacji, więc losujemy zamiast wyliczać wszystkie.
- **Etykieta:** `wnioskuj_w_przod` z `se/silnik.py`, kolumna `label_source = rule_engine`.
- **Parametry:** `N = 3000`, `SEED = 42`, bez szumu etykiet (`SZUM = 0.0`).
- **Wynik:** 3000 wierszy, 2965 unikalnych kombinacji wejść, 15 klas, **0 luk**. Baza jest kompletna dla wnioskowania w przód: każda wartość `przeznaczenie` ma reguły dla wszystkich wartości swoich pytań szczegółowych, a progi `ile_km` (20 i 100) dzielą zakres bez dziur.
 
**Dlaczego N = 3000, a nie 800 jak w przykładzie kawy:** do klasycznego dojazdu (R2: `ile_km ≤ 20`) prowadzi tylko 20 z 300 wartości `ile_km`. Klasy „rower miejski” i „rower składany” dostają po ok. 0,7% wierszy; przy N = 800 miały 5 i 4 przypadki, czyli mniej niż wymagane 10 niezależnych przypadków na klasę.
 
**Słownik danych** (pełny w `ml/slownik_danych.md`):
 
| kolumna | rola |
|---|---|
| `przeznaczenie`, `ile_km`, `duzo_miejsca`, `trudny_teren`, `spory_bagaz`, `wyscigi`, `teren_sport`, `teren_wyczynowy` | cechy X – odpowiedzi użytkownika, dostępne przy decyzji |
| `wybor_roweru` | etykieta y – decyzja silnika |
| `sample_id`, `label_source` | kolumny techniczne, nie do X |
 
Wnioski pośrednie silnika (`wspomaganie_dojazd`, `dystans_rekreacja`, `typ_wyprawy`, `styl_sportowy`) **nie trafiają do danych**: powstają w trakcie wnioskowania, więc jako cechy byłyby przeciekiem.
 
## 2. Podział bez przecieku
 
`StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)`, fold 0 jako test.
 
- **grupa** = identyczna kombinacja wejść (2965 grup); żadna grupa nie występuje w obu częściach,
- **warstwowo**: udziały klas w treningu i teście różnią się najwyżej o 0,2 p.p.,
- **trening 2399, test 601 (20%)**; każda klasa jest w obu częściach,
- identyfikatory testu w `ml/podzial.json`; `trening.py` czyta dane wyłącznie przez `wczytaj_trening()`, więc test pozostaje zamknięty do Z6.
 
| klasa | wiersze | unikalne wejścia | trening | test |
|---|---:|---:|---:|---:|
| rower trekkingowy | 316 | 313 | 253 | 63 |
| rower fatbike | 307 | 302 | 245 | 62 |
| rower mtb full | 301 | 298 | 241 | 60 |
| rower mtb hardtail | 296 | 294 | 237 | 59 |
| rower bmx | 294 | 292 | 235 | 59 |
| rower miejski elektryczny | 270 | 269 | 216 | 54 |
| rower składany elektryczny | 266 | 262 | 213 | 53 |
| rower crossowy | 191 | 189 | 152 | 39 |
| rower triathlonowy | 157 | 155 | 125 | 32 |
| rower mtb xc | 155 | 154 | 124 | 31 |
| rower gravelowy | 155 | 149 | 124 | 31 |
| rower szosowy | 139 | 138 | 112 | 27 |
| rower mtb elektryczny | 116 | 113 | 93 | 23 |
| rower składany | 22 | 22 | 17 | 5 |
| rower miejski | 15 | 15 | 12 | 3 |
 
## 3. Drzewo decyzyjne
 
Pipeline: `OneHotEncoder(handle_unknown="ignore")` dla 7 cech kategorycznych, `ile_km` bez zmian, `DecisionTreeClassifier(criterion="gini", random_state=42)`; `fit` tylko na treningu.
 
| | `max_depth=4` | bez limitu |
|---|---:|---:|
| głębokość / liście | 4 / 8 | 6 / 15 |
| zgodność z etykietami silnika (trening) | 73,6% | 100% |
| klasy bez własnego liścia | 7 | 0 |
| progi `ile_km` | – | 19,0; 20,5; 100,5 |
 
Zgodność jest liczona na zbiorze treningowym: mówi, jak drzewo odtwarza reguły, a nie jak uogólnia (to sprawdzimy walidacją krzyżową w Z5 i na teście w Z6).
 
**Drzewo bez limitu głębokości**
 
![drzewo bez limitu](ml/drzewo.png)
 
<details><summary>Reguły drzewa (<code>export_text</code>, <code>ml/drzewo.txt</code>)</summary>
 
```
|--- przeznaczenie_dalekie trasy <= 0.5
|   |--- przeznaczenie_jazda wyczynowa <= 0.5
|   |   |--- przeznaczenie_dojazdy do pracy <= 0.5
|   |   |   |--- przeznaczenie_jazda rekreacyjna <= 0.5
|   |   |   |   |--- teren_sport_jazda po lesie <= 0.5
|   |   |   |   |   |--- wyscigi_tak <= 0.5
|   |   |   |   |   |   |--- class: rower triathlonowy
|   |   |   |   |   |--- wyscigi_tak >  0.5
|   |   |   |   |   |   |--- class: rower szosowy
|   |   |   |   |--- teren_sport_jazda po lesie >  0.5
|   |   |   |   |   |--- wyscigi_nie <= 0.5
|   |   |   |   |   |   |--- class: rower mtb xc
|   |   |   |   |   |--- wyscigi_nie >  0.5
|   |   |   |   |   |   |--- class: rower gravelowy
|   |   |   |--- przeznaczenie_jazda rekreacyjna >  0.5
|   |   |   |   |--- trudny_teren_nie <= 0.5
|   |   |   |   |   |--- class: rower fatbike
|   |   |   |   |--- trudny_teren_nie >  0.5
|   |   |   |   |   |--- ile_km <= 100.5
|   |   |   |   |   |   |--- class: rower mtb elektryczny
|   |   |   |   |   |--- ile_km >  100.5
|   |   |   |   |   |   |--- class: rower crossowy
|   |   |--- przeznaczenie_dojazdy do pracy >  0.5
|   |   |   |--- duzo_miejsca_tak <= 0.5
|   |   |   |   |--- ile_km <= 20.5
|   |   |   |   |   |--- class: rower składany
|   |   |   |   |--- ile_km >  20.5
|   |   |   |   |   |--- class: rower składany elektryczny
|   |   |   |--- duzo_miejsca_tak >  0.5
|   |   |   |   |--- ile_km <= 19.0
|   |   |   |   |   |--- class: rower miejski
|   |   |   |   |--- ile_km >  19.0
|   |   |   |   |   |--- class: rower miejski elektryczny
|   |--- przeznaczenie_jazda wyczynowa >  0.5
|   |   |--- teren_wyczynowy_jazda w skateparku <= 0.5
|   |   |   |--- class: rower mtb full
|   |   |--- teren_wyczynowy_jazda w skateparku >  0.5
|   |   |   |--- class: rower bmx
|--- przeznaczenie_dalekie trasy >  0.5
|   |--- spory_bagaz_tak <= 0.5
|   |   |--- class: rower mtb hardtail
|   |--- spory_bagaz_tak >  0.5
|   |   |--- class: rower trekkingowy
```
</details>
 
**Drzewo `max_depth=4`**
 
![drzewo max_depth=4](ml/drzewo_g4.png)
 
<details><summary>Reguły drzewa (<code>export_text</code>, <code>ml/drzewo_g4.txt</code>)</summary>
 
```
|--- przeznaczenie_dalekie trasy <= 0.5
|   |--- przeznaczenie_jazda wyczynowa <= 0.5
|   |   |--- przeznaczenie_dojazdy do pracy <= 0.5
|   |   |   |--- przeznaczenie_jazda rekreacyjna <= 0.5
|   |   |   |   |--- class: rower triathlonowy
|   |   |   |--- przeznaczenie_jazda rekreacyjna >  0.5
|   |   |   |   |--- class: rower fatbike
|   |   |--- przeznaczenie_dojazdy do pracy >  0.5
|   |   |   |--- duzo_miejsca_tak <= 0.5
|   |   |   |   |--- class: rower składany elektryczny
|   |   |   |--- duzo_miejsca_tak >  0.5
|   |   |   |   |--- class: rower miejski elektryczny
|   |--- przeznaczenie_jazda wyczynowa >  0.5
|   |   |--- teren_wyczynowy_jazda po lesie <= 0.5
|   |   |   |--- class: rower bmx
|   |   |--- teren_wyczynowy_jazda po lesie >  0.5
|   |   |   |--- class: rower mtb full
|--- przeznaczenie_dalekie trasy >  0.5
|   |--- spory_bagaz_tak <= 0.5
|   |   |--- class: rower mtb hardtail
|   |--- spory_bagaz_tak >  0.5
|   |   |--- class: rower trekkingowy
```
</details>
 
## 4. Drzewo a reguły eksperta
 
### Porównanie 1. Zgodność: korzeń i progi takie jak w regułach
 
- Pierwsze pytania drzewa dotyczą `przeznaczenie` – tak samo jak pierwszy warunek reguł R1–R8 i R23–R24, od których zaczyna się każda ścieżka wnioskowania.
- Drzewo samo znalazło progi `ile_km ≤ 20,5` (dojazdy bez dużo miejsca) i `ile_km ≤ 100,5` (rekreacja). Dla liczb całkowitych to dokładnie podziały z reguł R1/R2 (`ile_km > 20`) i R3/R4 (`ile_km > 100`).
- Pozostałe liście odpowiadają regułom 1:1, np. `przeznaczenie = dalekie trasy` i `spory_bagaz = tak` → trekkingowy (R5 → R17), `jazda wyczynowa` i skatepark → BMX (R24).
 
### Porównanie 2. Za płytkie drzewo (`max_depth=4`)
 
- CART zadaje tylko pytania binarne, więc pięć wartości `przeznaczenie` rozdziela czterema kolejnymi pytaniami one-hot (`przeznaczenie_dalekie trasy ≤ 0,5`, `…_jazda wyczynowa ≤ 0,5` itd.). Reguły eksperta – jak ID3 – rozróżniają je jednym warunkiem `przeznaczenie == …`.
- Przy limicie 4 poziomów na pytania szczegółowe zostaje za mało miejsca: cała jazda sportowa trafia do jednego liścia „rower triathlonowy” (łączy szosowy, MTB XC i gravelowy), cała rekreacja do „rower fatbike” (łączy crossowy i MTB elektryczny), a rowery bez wspomagania do liści elektrycznych.
- Efekt: 7 z 15 klas nie ma żadnego liścia, `ile_km`, `wyscigi`, `teren_sport` i `trudny_teren` nie są użyte, zgodność na treningu spada do 73,6%.
 
### Porównanie 3. Dopasowanie do rzadkich danych: próg 19,0 zamiast 20
 
- W gałęzi „dojazdy, dużo miejsca” drzewo bez limitu podzieliło klasy progiem `ile_km ≤ 19,0`, choć reguła R2 ma próg 20.
- Przyczyna: w treningu jest tylko 12 przykładów „rower miejski” (największe `ile_km` = 17), a najmniejsze `ile_km` dla „rower miejski elektryczny” to 21. Drzewo kładzie próg w połowie luki: (17 + 21) / 2 = 19.
- Skutek: dla `przeznaczenie = dojazdy do pracy`, `ile_km = 20`, `duzo_miejsca = tak` drzewo przewiduje „rower miejski elektryczny”, a reguły R2 → R11 dają „rower miejski”. Zgodność 100% na treningu nie oznacza więc, że drzewo odtworzyło regułę – tylko że nie popełnia błędów na przykładach, które widziało. W gałęzi „bez dużo miejsca” był przykład z `ile_km = 20` i tam próg wyszedł poprawnie (20,5).
 
### Dodatkowo: drzewo prostsze od reguł
 
Reguły R13 i R15 (fatbike przy trudnym terenie dla długiego i krótkiego dystansu) drzewo połączyło w jeden liść `jazda rekreacyjna` i `trudny_teren = tak` → fatbike, bez pytania o dystans. Kolejność pytań jest odwrotna niż u eksperta: najpierw teren, potem `ile_km ≤ 100,5`. Przy okazji widać, że R16 (`dystans_rekreacja == krotki` → MTB elektryczny) nakłada się na R15 i działa poprawnie tylko dlatego, że silnik w przód sprawdza R15 wcześniej.
 
### Co mierzy to porównanie
 
| wynik | co mierzy |
|---|---|
| zgodność z czystymi etykietami silnika | czy drzewo odtwarza reguły – **u nas tylko to** |
| jakość względem etykiet zaszumionych | odporność na błędne etykiety – nie badana (szum = 0) |
| jakość względem etykiet eksperta | trafność w dziedzinie – poza zakresem danych z silnika |
 
## 5. Ograniczenia
 
1. **Etykiety pochodzą z silnika.** Wysoka zgodność oznacza, że drzewo odtwarza reguły, a nie że poleca dobry rower. Ewentualne błędy wiedzy eksperckiej (np. zakres `ile_km` do 300 km także dla dojazdów do pracy) drzewo przejmuje bez zmian.
2. **Rozkład danych to artefakt próbkowania.** Losowanie jednostajne nie odpowiada rzeczywistym użytkownikom; udziały klas (np. 0,5% „rower miejski”) wynikają z szerokości przedziałów w regułach, nie z popularności rowerów.
3. **Pytania nieistotne są losowym szumem.** Wszystkie wejścia są losowane w każdym wierszu, także te, o które system przy danym przeznaczeniu by nie zapytał (np. `teren_wyczynowy` u osoby dojeżdżającej do pracy). Drzewo je pomija, ale w realnym użyciu tych danych mogłoby nie być.
4. **Rzadkie klasy dają nieprecyzyjne progi** (porównanie 3); 12 i 17 przykładów treningowych to minimum, a nie zapas.
5. **Konflikty reguł rozstrzyga kolejność** (R15 przed R16). Drzewo uczy się wyniku tej kolejności, a nie struktury reguł.
6. **Ocena tylko na treningu.** Głębokość nie była dobierana walidacją krzyżową – dwa warianty służą porównaniu. Dobór głębokości (Z5) i ocena na teście (Z6) dopiero przed nami.
7. **Bez szumu etykiet.** Opcjonalny wariant (`SZUM = 0.10` w `ml/generator.py`) dodaje kolumny `wybor_roweru_czysta` i `zaszumiona`; wtedy trzeba raportować osobno zgodność z czystą bazą i z etykietami zaszumionymi.
 
## Reprodukowalność
 
Ziarna: generator `SEED = 42`, podział `random_state = 42`, drzewo `random_state = 42`. `ml/metadane.json` zawiera hash bazy wiedzy, a `ml/podzial.json` hash `dane.csv`; po zmianie danych `wczytaj_trening()` zatrzymuje się z błędem zamiast mieszać identyfikatory. Liczby w tym README pochodzą z uruchomienia na numpy 2.5 i scikit-learn 1.9; przy innych wersjach mogą się nieznacznie różnić – wtedy wystarczy uruchomić skrypty i przepisać wyniki.
 