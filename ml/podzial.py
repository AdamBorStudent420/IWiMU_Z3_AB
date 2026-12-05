import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

KATALOG_ML = Path(__file__).resolve().parent
PLIK_DANYCH = KATALOG_ML / "dane.csv"
PLIK_METADANYCH = KATALOG_ML / "metadane.json"
PLIK_PODZIALU = KATALOG_ML / "podzial.json"

RANDOM_STATE = 42    # ziarno podziału (trafia do podzial.json)
N_SPLITS = 5         # 1 z 5 foldów = ok. 20% na test


def sha256(sciezka):
    return hashlib.sha256(Path(sciezka).read_bytes()).hexdigest()


def wczytaj_dane():
    meta = json.loads(PLIK_METADANYCH.read_text(encoding="utf-8"))
    return pd.read_csv(PLIK_DANYCH), meta


def grupy(df, cechy):
    """Grupa = identyczna kombinacja wejść (powtórzenia nie mogą trafić do obu części)."""
    return df.groupby(cechy, sort=False).ngroup()


def kolumna_warstw(df, meta):
    """Warstwujemy po czystej etykiecie silnika, jeśli w danych jest szum."""
    czysta = meta["etykieta_y"] + "_czysta"
    return czysta if czysta in df.columns else meta["etykieta_y"]


def podziel(df, meta):
    y = df[kolumna_warstw(df, meta)]
    g = grupy(df, meta["cechy_X"])
    klasy = set(y)
    sgkf = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE)
    # pierwszy fold, w którym każda klasa jest i w treningu, i w teście
    for nr, (tr, te) in enumerate(sgkf.split(df, y, groups=g)):
        if set(y.iloc[tr]) == klasy and set(y.iloc[te]) == klasy:
            return nr, tr, te, g, y
    raise SystemExit("Żaden fold nie zawiera wszystkich klas w obu częściach: zwiększ N w generatorze.")


def wczytaj_trening():
    """Dla trening.py (i spotkania 5): zwraca (DataFrame treningu, metadane) bez wierszy testowych."""
    df, meta = wczytaj_dane()
    podzial = json.loads(PLIK_PODZIALU.read_text(encoding="utf-8"))
    if sha256(PLIK_DANYCH) != podzial["sha256_danych"]:
        raise SystemExit("dane.csv zmienił się po podziale. Uruchom generator i podział od nowa, świadomie.")
    return df[~df["sample_id"].isin(podzial["test_ids"])].reset_index(drop=True), meta


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nadpisz", action="store_true",
                        help="zastąp istniejący podział innym (np. po zmianie danych)")
    args = parser.parse_args()

    df, meta = wczytaj_dane()
    nr, tr, te, g, y = podziel(df, meta)

    # Kontrole: brak wspólnych grup i identyfikatorów
    assert not set(g.iloc[tr]) & set(g.iloc[te]), "ta sama kombinacja wejść w obu częściach"
    test_ids = sorted(int(i) for i in df["sample_id"].iloc[te])
    assert not set(test_ids) & set(df["sample_id"].iloc[tr])

    licz_tr, licz_te = y.iloc[tr].value_counts(), y.iloc[te].value_counts()
    klasy = {k: {"trening": int(licz_tr.get(k, 0)), "test": int(licz_te.get(k, 0))}
             for k in y.value_counts().index}

    podzial = {
        "opis": "sample_id zbioru testowego; test zamknięty do Z6 (nie używać do uczenia ani doboru modelu)",
        "plik_danych": "ml/dane.csv",
        "sha256_danych": sha256(PLIK_DANYCH),
        "metoda": "StratifiedGroupKFold, jeden fold jako test",
        "n_splits": N_SPLITS,
        "shuffle": True,
        "random_state": RANDOM_STATE,
        "fold_testowy": nr,
        "warstwowanie_po": y.name,
        "grupa": "identyczna kombinacja wejść: " + ", ".join(meta["cechy_X"]),
        "liczba_grup": int(g.nunique()),
        "rozmiar": {"trening": len(tr), "test": len(te)},
        "klasy": klasy,
        "test_ids": test_ids,
    }

    if PLIK_PODZIALU.exists() and not args.nadpisz:
        stary = json.loads(PLIK_PODZIALU.read_text(encoding="utf-8"))
        if stary.get("test_ids") != test_ids:
            raise SystemExit("ml/podzial.json już istnieje, a nowy podział byłby inny. "
                             "Test ma być stały do Z6; użyj --nadpisz tylko świadomie.")
    PLIK_PODZIALU.write_text(json.dumps(podzial, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"StratifiedGroupKFold({N_SPLITS}), fold {nr} jako test, random_state={RANDOM_STATE}")
    print(f"trening: {len(tr)} | test: {len(te)} ({len(te) / len(df):.1%}) | grupy: {g.nunique()} "
          f"| wspólne grupy: 0")
    print(f"  {'klasa':<30} {'trening':>8} {'test':>6} {'udział tr.':>11} {'udział test':>12}")
    for k, v in klasy.items():
        print(f"  {k:<30} {v['trening']:>8} {v['test']:>6} "
              f"{v['trening'] / len(tr):>10.1%} {v['test'] / len(te):>12.1%}")


if __name__ == "__main__":
    main()