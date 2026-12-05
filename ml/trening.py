import argparse
import json
import re
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")                     # zapis do pliku, bez okna
import matplotlib.pyplot as plt          # noqa: E402
from sklearn.compose import ColumnTransformer       # noqa: E402
from sklearn.pipeline import Pipeline               # noqa: E402
from sklearn.preprocessing import OneHotEncoder     # noqa: E402
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree  # noqa: E402

from podzial import wczytaj_trening      # noqa: E402

KATALOG_ML = Path(__file__).resolve().parent
KATALOG_PROJEKTU = KATALOG_ML.parent

KRYTERIUM = "gini"
RANDOM_STATE = 42

parser = argparse.ArgumentParser(description="Pierwsze drzewo decyzyjne (Z4)")
parser.add_argument("--glebokosc", type=int, default=0,
                    help="max_depth drzewa; 0 = bez limitu (domyślnie: drzewo główne, pliki drzewo.txt/png). "
                         "Inna wartość tworzy wariant z przyrostkiem _g<N>. "
                         "Dobór głębokości walidacją krzyżową: spotkanie 5")
args = parser.parse_args()
MAX_GLEBOKOSC = args.glebokosc or None
SUFIKS = f"_g{MAX_GLEBOKOSC}" if MAX_GLEBOKOSC else ""

trening, meta = wczytaj_trening()
WEJSCIA, CEL = meta["cechy_X"], meta["etykieta_y"]

SYMB = [n for n in WEJSCIA if "wartosci" in meta["reguly_probkowania"][n]]
NUM = [n for n in WEJSCIA if n not in SYMB]

X_train, y_train = trening[WEJSCIA], trening[CEL]
y_czysta = trening.get(CEL + "_czysta") 

# ---------------------------------------------------------------- Pipeline
kod = ColumnTransformer(
    [("sym", OneHotEncoder(handle_unknown="ignore"), SYMB)],
    remainder="passthrough",               # liczby bez zmian; drzewo samo szuka progów
    verbose_feature_names_out=False)       
model = Pipeline([
    ("kod", kod),
    ("drzewo", DecisionTreeClassifier(max_depth=MAX_GLEBOKOSC, criterion=KRYTERIUM,
                                      random_state=RANDOM_STATE)),
])
model.fit(X_train, y_train)           

drzewo = model.named_steps["drzewo"]
nazwy = list(model.named_steps["kod"].get_feature_names_out())
klasy = [str(k) for k in drzewo.classes_]

# ---------------------------------------------------------------- reguły drzewa: tekst i rysunek
reguly_tekst = export_text(drzewo, feature_names=nazwy, decimals=1, show_weights=False)
(KATALOG_ML / f"drzewo{SUFIKS}.txt").write_text(reguly_tekst, encoding="utf-8")

szer = max(16, 2.2 * drzewo.get_n_leaves())
fig, ax = plt.subplots(figsize=(szer, 2.0 * (drzewo.get_depth() + 1)))
for etykieta in plot_tree(drzewo, feature_names=nazwy, class_names=klasy, filled=True, rounded=True,
                          impurity=False, proportion=False, fontsize=8, ax=ax):

    etykieta.set_text(re.sub(r"value = \[.*?\]\n?", "", etykieta.get_text(), flags=re.S))
ax.set_title(f"{meta['etykieta_y']}: drzewo (max_depth={MAX_GLEBOKOSC}, {KRYTERIUM}), "
             f"trening n={len(trening)}")
fig.savefig(KATALOG_ML / f"drzewo{SUFIKS}.png", dpi=150, bbox_inches="tight")
plt.close(fig)

joblib.dump(model, KATALOG_ML / f"model{SUFIKS}.joblib")

# ---------------------------------------------------------------- materiał do porównania z regułami
pred = model.predict(X_train)
zgodnosc = float((pred == y_train).mean())
zgodnosc_czysta = float((pred == y_czysta).mean()) if y_czysta is not None else None

# progi liczbowe: drzewo vs reguły eksperta
baza = json.loads((KATALOG_PROJEKTU / meta["baza_wiedzy"]).read_text(encoding="utf-8"))
progi = {}
for n in NUM:
    i = nazwy.index(n)
    progi[n] = {
        "drzewo": sorted({round(float(t), 2) for f, t in zip(drzewo.tree_.feature, drzewo.tree_.threshold)
                          if f == i}),
        "reguly": sorted({w for r in baza["reguly"] for a, op, w in r["jesli"]
                          if a == n and op in ("<", "<=", ">", ">=")}),
    }

enc = model.named_steps["kod"].named_transformers_["sym"]
wejscie_kolumny = [s for s, kat in zip(SYMB, enc.categories_) for _ in kat] + NUM
uzyte_drzewo = sorted({wejscie_kolumny[f] for f in drzewo.tree_.feature if f >= 0})
uzyte_reguly = sorted({a for r in baza["reguly"] for a, _, _ in r["jesli"] if a in WEJSCIA})
waznosc = {n: round(float(v), 3) for n, v in sorted(zip(nazwy, drzewo.feature_importances_),
                                                   key=lambda p: -p[1]) if v > 0}

# klasy, których drzewo nie przewiduje w żadnym liściu (połączone z innymi przez zbyt małą głębokość)
liscie = drzewo.tree_.children_left == -1
przewidywane = {klasy[k] for k in drzewo.tree_.value[liscie].argmax(axis=-1).ravel()}
nieprzewidywane = [k for k in klasy if k not in przewidywane]

wyniki = {
    "dane": {"trening": len(trening), "test": "zamknięty do Z6"},
    "pipeline": {"one_hot": SYMB, "bez_zmian": NUM},
    "drzewo": {"max_depth": MAX_GLEBOKOSC, "criterion": KRYTERIUM, "random_state": RANDOM_STATE,
               "glebokosc": int(drzewo.get_depth()), "liscie": int(drzewo.get_n_leaves())},
    "zgodnosc_trening": zgodnosc,
    "zgodnosc_trening_z_czystymi_etykietami": zgodnosc_czysta,
    "progi_liczbowe": progi,
    "wejscia_uzyte_przez_drzewo": uzyte_drzewo,
    "wejscia_uzyte_przez_reguly": uzyte_reguly,
    "wejscia_pominiete_przez_drzewo": [n for n in uzyte_reguly if n not in uzyte_drzewo],
    "waznosc_cech": waznosc,
    "klasy_bez_wlasnego_liscia": nieprzewidywane,
    "uwaga": "zgodność liczona na treningu: mówi, jak drzewo odtwarza reguły silnika, nie o trafności w dziedzinie",
}
(KATALOG_ML / f"trening{SUFIKS}.json").write_text(json.dumps(wyniki, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")

# ---------------------------------------------------------------- podsumowanie
print(reguly_tekst)
print(f"głębokość {drzewo.get_depth()}, liście {drzewo.get_n_leaves()}, trening n={len(trening)}")
if zgodnosc_czysta is None:
    print(f"zgodność z etykietami silnika (trening): {zgodnosc:.1%}")
else:
    print(f"zgodność z etykietami zaszumionymi (trening): {zgodnosc:.1%}")
    print(f"zgodność z czystymi etykietami silnika (trening): {zgodnosc_czysta:.1%}")
for n, p in progi.items():
    print(f"progi {n}: drzewo {p['drzewo']} | reguły {p['reguly']}")
print("wejścia pominięte przez drzewo:", ", ".join(wyniki["wejscia_pominiete_przez_drzewo"]) or "brak")
print("klasy bez własnego liścia:", ", ".join(nieprzewidywane) or "brak")
print(f"zapisano: ml/drzewo{SUFIKS}.txt, ml/drzewo{SUFIKS}.png, ml/model{SUFIKS}.joblib, "
      f"ml/trening{SUFIKS}.json")
