import csv
import hashlib
import itertools
import json
import math
import platform
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

KATALOG_ML = Path(__file__).resolve().parent
KATALOG_PROJEKTU = KATALOG_ML.parent
sys.path.insert(0, str(KATALOG_PROJEKTU / "se"))
from silnik import wczytaj_baze, wnioskuj_w_przod  # noqa: E402

# ---------------------------------------------------------------- parametry
PLIK_BAZY = KATALOG_PROJEKTU / "wiedza" / "rowery.json"
SEED = 42            # ziarno losowania (trafia do metadanych)
N = 3000             # liczba losowań; dobrana tak, by najrzadsza klasa miała >= MIN_NA_KLASE przypadków
SZUM = 0.0           # opcjonalny szum etykiet, np. 0.10; 0.0 = bez szumu
MIN_NA_KLASE = 10    # minimum niezależnych przypadków (unikalnych wejść) na klasę (slajd 18)

baza = wczytaj_baze(PLIK_BAZY)
A = baza["atrybuty"]
CEL = baza["cel"]                                                    # nazwa kolumny y
KLASY = A[CEL]["wartosci"]
WEJSCIA = [n for n, o in A.items() if o["typ"] != "wniosek"]         # X: tylko dane od użytkownika
POSREDNIE = [n for n, o in A.items() if o["typ"] == "wniosek" and n != CEL]  # NIE do danych (przeciek)
CEL_CZYSTA = f"{CEL}_czysta"


# ---------------------------------------------------------------- domeny
def rozmiar_dziedziny(n):
    opis = A[n]
    if opis["typ"] == "liczba":
        lo, hi = opis["zakres"]          # brak "zakres" → KeyError: uzupełnij bazę
        return hi - lo + 1 if isinstance(lo, int) and isinstance(hi, int) else math.inf
    return len(opis["wartosci"])


def dziedzina(n):
    opis = A[n]
    if opis["typ"] == "liczba":
        lo, hi = opis["zakres"]
        return range(lo, hi + 1)
    return opis["wartosci"]


def losuj_wejscia(rng):
    x = {}
    for n in WEJSCIA:
        opis = A[n]
        if opis["typ"] == "liczba":
            lo, hi = opis["zakres"]
            if isinstance(lo, int) and isinstance(hi, int):
                x[n] = int(rng.integers(lo, hi + 1))
            else:
                x[n] = round(float(rng.uniform(lo, hi)), 2)
        else:
            x[n] = str(rng.choice(opis["wartosci"]))
    return x


def regula_probkowania(n):
    opis = A[n]
    if opis["typ"] == "liczba":
        return {"rozklad": "jednostajny", "zakres": opis["zakres"]}
    return {"rozklad": "jednostajny", "wartosci": opis["wartosci"]}


# ---------------------------------------------------------------- generowanie
def generuj():
    rng = np.random.default_rng(SEED)
    rozmiar = math.prod(rozmiar_dziedziny(n) for n in WEJSCIA)

    if rozmiar <= N:
        metoda = "wyliczenie wszystkich kombinacji"
        przypadki = [dict(zip(WEJSCIA, k)) for k in itertools.product(*(dziedzina(n) for n in WEJSCIA))]
    else:
        metoda = "losowanie jednostajne z domen"
        przypadki = [losuj_wejscia(rng) for _ in range(N)]

    wiersze, luki = [], []
    for i, x in enumerate(przypadki):
        fakty, slad = wnioskuj_w_przod(baza, x)
        y = fakty.get(CEL)
        if y is None:
            luki.append({"sample_id": i, "wejscia": x, "odpalone_reguly": slad})
            continue
        wiersze.append({"sample_id": i, **x, CEL: y, "label_source": "rule_engine"})

    if SZUM > 0:
        for w in wiersze:
            w[CEL_CZYSTA], w["zaszumiona"] = w[CEL], 0
        for idx in rng.choice(len(wiersze), size=round(SZUM * len(wiersze)), replace=False):
            w = wiersze[idx]
            w[CEL] = str(rng.choice([k for k in KLASY if k != w[CEL_CZYSTA]]))
            w["zaszumiona"] = 1

    return metoda, rozmiar, przypadki, wiersze, luki


def podsumuj_klasy(wiersze):
    """Liczności liczone na czystych etykietach silnika; 'niezależne' = unikalne kombinacje wejść."""
    kol_y = CEL_CZYSTA if SZUM > 0 else CEL
    liczba, unikalne = defaultdict(int), defaultdict(set)
    for w in wiersze:
        liczba[w[kol_y]] += 1
        unikalne[w[kol_y]].add(tuple(w[n] for n in WEJSCIA))
    return {k: {"wiersze": liczba[k], "unikalne_wejscia": len(unikalne[k])} for k in KLASY}


# ---------------------------------------------------------------- zapis
def zapisz_csv(wiersze):
    kolumny = ["sample_id", *WEJSCIA, CEL, "label_source"]
    if SZUM > 0:
        kolumny += [CEL_CZYSTA, "zaszumiona"]
    with open(KATALOG_ML / "dane.csv", "w", newline="", encoding="utf-8") as f:
        zapis = csv.DictWriter(f, fieldnames=kolumny)
        zapis.writeheader()
        zapis.writerows(wiersze)
    return kolumny


def zapisz_json(nazwa, obiekt):
    (KATALOG_ML / nazwa).write_text(json.dumps(obiekt, ensure_ascii=False, indent=2), encoding="utf-8")


def zapisz_slownik(kolumny, klasy):
    uzycie = {n: [r["id"] for r in baza["reguly"] if any(w[0] == n for w in r["jesli"])] for n in WEJSCIA}
    L = [f"# Słownik danych: {baza['nazwa']}", "",
         f"Plik `ml/dane.csv`, etykiety z silnika regułowego (`{PLIK_BAZY.name}`, wnioskowanie w przód).", "",
         "| kolumna | rola | typ | dziedzina | opis | reguły |", "|---|---|---|---|---|---|",
         "| sample_id | techniczna (nie do X) | liczba całkowita | 0…N−1 | identyfikator przypadku | – |"]
    for n in WEJSCIA:
        o = A[n]
        typ = "liczba" if o["typ"] == "liczba" else "kategoria"
        dz = f"{o['zakres'][0]}–{o['zakres'][1]}" if o["typ"] == "liczba" else ", ".join(o["wartosci"])
        L.append(f"| {n} | cecha X | {typ} | {dz} | {o.get('pytanie', '')} | {', '.join(uzycie[n]) or '–'} |")
    L.append(f"| {CEL} | etykieta y | kategoria | {len(KLASY)} klas (niżej) | decyzja silnika | – |")
    L.append("| label_source | techniczna (nie do X) | tekst | rule_engine | źródło etykiety | – |")
    if SZUM > 0:
        L.append(f"| {CEL_CZYSTA} | techniczna (nie do X) | kategoria | jak {CEL} | etykieta przed szumem | – |")
        L.append(f"| zaszumiona | techniczna (nie do X) | 0/1 | 0, 1 | 1 = etykietę zmienił szum ({SZUM:.0%}) | – |")
    L += ["", "**Nie ma w danych (przeciek):** wnioski pośrednie silnika: "
          + ", ".join(f"`{p}`" for p in POSREDNIE) + ". Powstają z decyzji, więc nie są dostępne przed nią.", "",
          "## Klasy", "", "| klasa | wiersze | unikalne wejścia |", "|---|---|---|"]
    L += [f"| {k} | {v['wiersze']} | {v['unikalne_wejscia']} |" for k, v in klasy.items()]
    (KATALOG_ML / "slownik_danych.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    metoda, rozmiar, przypadki, wiersze, luki = generuj()
    klasy = podsumuj_klasy(wiersze)
    za_malo = [k for k, v in klasy.items() if v["unikalne_wejscia"] < MIN_NA_KLASE]
    unikalne = len({tuple(w[n] for n in WEJSCIA) for w in wiersze})

    kolumny = zapisz_csv(wiersze)
    zapisz_json("luki.json", {
        "opis": "wejścia, dla których silnik nie ustalił celu: luki w bazie wiedzy",
        "liczba": len(luki),
        "unikalne_kombinacje": len({tuple(l["wejscia"].values()) for l in luki}),
        "przypadki": luki,
    })
    zapisz_json("metadane.json", {
        "utworzono": datetime.now().isoformat(timespec="seconds"),
        "baza_wiedzy": PLIK_BAZY.relative_to(KATALOG_PROJEKTU).as_posix(),
        "sha256_bazy": hashlib.sha256(PLIK_BAZY.read_bytes()).hexdigest(),
        "seed": SEED,
        "metoda": metoda,
        "rozmiar_domeny": rozmiar if math.isfinite(rozmiar) else "nieskończony",
        "liczba_przypadkow": len(przypadki),
        "reguly_probkowania": {n: regula_probkowania(n) for n in WEJSCIA},
        "wiersze": len(wiersze),
        "unikalne_wejscia": unikalne,
        "luki": len(luki),
        "szum": SZUM,
        "zaszumione_wiersze": sum(w.get("zaszumiona", 0) for w in wiersze),
        "cechy_X": WEJSCIA,
        "etykieta_y": CEL,
        "kolumny_nie_do_X": [k for k in kolumny if k not in WEJSCIA and k != CEL],
        "pominiete_wnioski_posrednie": POSREDNIE,
        "min_na_klase": MIN_NA_KLASE,
        "klasy": klasy,
        "klasy_ponizej_minimum": za_malo,
        "wersje": {"python": platform.python_version(), "numpy": np.__version__},
    })
    zapisz_slownik(kolumny, klasy)

    print(f"{metoda}: {len(przypadki)} przypadków, seed={SEED}")
    print(f"wiersze: {len(wiersze)} | unikalne wejścia: {unikalne} | luki: {len(luki)} | szum: {SZUM:.0%}")
    for k, v in sorted(klasy.items(), key=lambda kv: -kv[1]["wiersze"]):
        print(f"  {k:<30} {v['wiersze']:>5}  (unikalnych: {v['unikalne_wejscia']})")
    if za_malo:
        print(f"\nUWAGA: mniej niż {MIN_NA_KLASE} niezależnych przypadków: {', '.join(za_malo)}."
              " Zwiększ N albo zmień (i opisz w metadanych) reguły próbkowania.")


if __name__ == "__main__":
    main()