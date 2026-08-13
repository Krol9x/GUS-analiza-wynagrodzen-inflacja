import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from scipy.stats import pearsonr
 
plt.rcParams["font.size"] = 10
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
 
ROK_OD, ROK_DO = 2010, 2025
PLIK_WYNAGRODZENIA = "WYNA_2687_CTAB_20260724133526.csv"
 
KOLOR_WYNAGRODZENIE = "#2E5EAA"
KOLOR_INFLACJA = "#D1495B"
KOLOR_DODATNI = "#2A9D8F"
KOLOR_UJEMNY = "#D1495B"
KOLOR_STRUKTURA = "#F4A261"
 

def wczytaj_wynagrodzenia_miesieczne(sciezka):
    df = pd.read_csv(sciezka, sep=";", decimal=",", encoding="utf-8")
    print(df.head(30))
    df = df.loc[:, ~df.columns.str.match(r"^Unnamed")]
 
    id_cols = ["Kod", "Nazwa"]
    value_cols = [c for c in df.columns if c not in id_cols]
 
    dlugi = df.melt(id_vars=id_cols, value_vars=value_cols,
                     var_name="col", value_name="Wartosc")
 
    def rozbij_naglowek(kolumna):
        miesiac, reszta = kolumna.split(";", 1)
        reszta_bez_jednostki, _jednostka = reszta.rsplit(";", 1)
        kategoria, rok = reszta_bez_jednostki.rsplit(";", 1)
        return miesiac, kategoria, int(rok)
 
    rozbite = dlugi["col"].apply(rozbij_naglowek)
    dlugi["Miesiac"] = rozbite.apply(lambda x: x[0])
    dlugi["Kategoria"] = rozbite.apply(lambda x: x[1])
    dlugi["Rok"] = rozbite.apply(lambda x: x[2])
    dlugi = dlugi.drop(columns=["col"])
 
    return dlugi
 
dane_miesieczne = wczytaj_wynagrodzenia_miesieczne(PLIK_WYNAGRODZENIA)
dane_df =  pd.read_csv(PLIK_WYNAGRODZENIA, sep=";", decimal=",", encoding="utf-8")
roczne_wg_regionu = (
    dane_miesieczne.dropna(subset=["Wartosc"])
    .groupby(["Kod", "Nazwa", "Kategoria", "Rok"], as_index=False)
    .agg(Wynagrodzenie=("Wartosc", "mean"), Liczba_miesiecy=("Wartosc", "count"))
)
roczne_wg_regionu["Rok_pelny"] = roczne_wg_regionu["Liczba_miesiecy"] == 12

try:
    df_inflacja = pd.read_excel("roczna_inflacja.xlsx")
    df_inflacja = df_inflacja.rename(columns={"Wartość": "Inflacja_wskaznik"})

    df_inflacja["Inflacja_%"] = df_inflacja["Inflacja_wskaznik"] - 100
    df_inflacja = df_inflacja[["Rok", "Inflacja_%"]].drop_duplicates(subset="Rok")
except FileNotFoundError:
    print("UWAGA: brak pliku roczna_inflacja.xlsx - sekcja inflacja/realny wzrost "
          "zostanie pominięta, ale analiza województw i branż zostanie wykonana.")
    df_inflacja = pd.DataFrame({"Rok": [], "Inflacja_%": []})
 
df_polska_roczne = roczne_wg_regionu[
    (roczne_wg_regionu["Nazwa"] == "POLSKA")
    & (roczne_wg_regionu["Kategoria"] == "ogółem")
    & (roczne_wg_regionu["Rok"] >= ROK_OD)
    & (roczne_wg_regionu["Rok"] <= ROK_DO)
].sort_values("Rok").reset_index(drop=True)[["Rok", "Wynagrodzenie"]]
 

df_polska_roczne["Wzrost_wynagrodzen_%"] = (
    df_polska_roczne["Wynagrodzenie"] / df_polska_roczne["Wynagrodzenie"].shift(1) - 1
) * 100
 
roczne = df_polska_roczne.merge(df_inflacja, on="Rok", how="left")
roczne["Realny_wzrost_%"] = roczne["Wzrost_wynagrodzen_%"] - roczne["Inflacja_%"]
 
roczne_kompletne = roczne.dropna(subset=["Wzrost_wynagrodzen_%", "Inflacja_%"])
 
if len(roczne_kompletne) > 1:
    korelacja, p_value = pearsonr(
        roczne_kompletne["Inflacja_%"], roczne_kompletne["Wzrost_wynagrodzen_%"]
    )
    sredni_realny_wzrost = roczne_kompletne["Realny_wzrost_%"].mean()
    lata_dodatniego_realnego_wzrostu = roczne_kompletne[roczne_kompletne["Realny_wzrost_%"] > 0]["Rok"].tolist()
    lata_ujemnego_realnego_wzrostu = roczne_kompletne[roczne_kompletne["Realny_wzrost_%"] <= 0]["Rok"].tolist()
 
    print("--- KLUCZOWE WNIOSKI (Polska, wynagrodzenie ogółem) ---")
    print(f"Korelacja inflacja <-> wzrost wynagrodzeń: r = {korelacja:.2f} (p = {p_value:.3f})")
    print(f"Średni realny wzrost wynagrodzeń {ROK_OD}-{ROK_DO}: {sredni_realny_wzrost:.2f}%")
    print(f"Lata z DODATNIM realnym wzrostem: {lata_dodatniego_realnego_wzrostu}")
    print(f"Lata z UJEMNYM realnym wzrostem: {lata_ujemnego_realnego_wzrostu}")
 
woj_ogolem = roczne_wg_regionu[
    (roczne_wg_regionu["Nazwa"] != "POLSKA")
    & (roczne_wg_regionu["Kategoria"] == "ogółem")
    & (roczne_wg_regionu["Rok"] >= ROK_OD)
    & (roczne_wg_regionu["Rok"] <= ROK_DO)
]
 
pivot_woj = woj_ogolem.pivot(index="Nazwa", columns="Rok", values="Wynagrodzenie")
pivot_woj["Wzrost_%"] = (pivot_woj[ROK_DO] / pivot_woj[ROK_OD] - 1) * 100
pivot_woj = pivot_woj.sort_values("Wzrost_%", ascending=False)
 
print(f"\nWzrost przeciętnego wynagrodzenia ogółem wg województw ({ROK_OD}-{ROK_DO}):")
print(pivot_woj[[ROK_OD, ROK_DO, "Wzrost_%"]].round(1).to_string())
 

ranking_woj = pivot_woj.sort_values("Wzrost_%", ascending=True)
fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(ranking_woj.index, ranking_woj["Wzrost_%"], color=KOLOR_DODATNI)
ax.set_xlabel(f"Wzrost przeciętnego wynagrodzenia {ROK_OD}-{ROK_DO} (%)")
ax.set_title("Które województwa najszybciej zwiększyły wynagrodzenia ogółem?")
ax.grid(alpha=0.3, axis="x")
fig.tight_layout()
fig.savefig("wykres_wzrost_wojewodztwa.png", dpi=150)
 

fig, ax = plt.subplots(figsize=(11, 7))
kolory = plt.cm.tab20(np.linspace(0, 1, len(pivot_woj)))
lata_zakres = list(range(ROK_OD, ROK_DO + 1))
for kolor, (nazwa, wiersz) in zip(kolory, pivot_woj.iterrows()):
    dynamika = (wiersz[lata_zakres] / wiersz[ROK_OD] - 1) * 100
    ax.plot(lata_zakres, dynamika, color=kolor, linewidth=1.3, label=nazwa)
ax.set_title(f"Dynamika wynagrodzenia ogółem wg województw ({ROK_OD}=0%)")
ax.set_xlabel("Rok")
ax.set_ylabel(f"Wzrost względem {ROK_OD} (%)")
ax.grid(alpha=0.3)
ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig("wykres_dynamika_wojewodztwa.png", dpi=150)
 
branze_polska = roczne_wg_regionu[
    (roczne_wg_regionu["Nazwa"] == "POLSKA")
    & (~roczne_wg_regionu["Kategoria"].isin(["ogółem"]))
    & (roczne_wg_regionu["Rok"] >= ROK_OD)
    & (roczne_wg_regionu["Rok"] <= ROK_DO)
]
 
pivot_branze = branze_polska.pivot(index="Kategoria", columns="Rok", values="Wynagrodzenie")
pivot_branze["Wzrost_%"] = (pivot_branze[ROK_DO] / pivot_branze[ROK_OD] - 1) * 100
pivot_branze = pivot_branze.sort_values("Wzrost_%", ascending=False)
 
print(f"\nWzrost przeciętnego wynagrodzenia wg branż, Polska ({ROK_OD}-{ROK_DO}):")
print(pivot_branze[[ROK_OD, ROK_DO, "Wzrost_%"]].round(1).to_string())
 
ranking_branz = pivot_branze.sort_values("Wzrost_%", ascending=True)
fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(ranking_branz.index, ranking_branz["Wzrost_%"], color=KOLOR_STRUKTURA)
ax.set_xlabel(f"Wzrost przeciętnego wynagrodzenia {ROK_OD}-{ROK_DO} (%)")
ax.set_title("Które branże najszybciej zwiększyły wynagrodzenia?")
ax.grid(alpha=0.3, axis="x")
fig.tight_layout()
fig.savefig("wykres_wzrost_branze.png", dpi=150)
from textwrap import fill

ranking_poziom = pivot_branze.sort_values(ROK_DO, ascending=True)

etykiety = [fill(x, width=35) for x in ranking_poziom.index]

fig, ax = plt.subplots(figsize=(11, 7))
ax.barh(etykiety, ranking_poziom[ROK_DO], color=KOLOR_WYNAGRODZENIE)

ax.set_xlabel(f"Przeciętne wynagrodzenie brutto w {ROK_DO} r. (zł)")
ax.set_title(f"Ranking branż wg przeciętnego wynagrodzenia ({ROK_DO} r.)")
ax.grid(alpha=0.3, axis="x")

plt.subplots_adjust(left=0.42)   
fig.tight_layout()
fig.savefig("wykres_poziom_branze.png", dpi=150)

fig, ax = plt.subplots(figsize=(11, 7))
kolory = plt.cm.tab20.colors[:len(pivot_branze)]
for kolor, (kategoria, wiersz) in zip(kolory, pivot_branze.iterrows()):
    dynamika = (wiersz[lata_zakres] / wiersz[ROK_OD] - 1) * 100
    ax.plot(lata_zakres, dynamika, color=kolor, linewidth=1.5, label=kategoria)
ax.set_title(f"Dynamika wynagrodzenia wg branż ({ROK_OD}=0%)")
ax.set_xlabel("Rok")
ax.set_ylabel(f"Wzrost względem {ROK_OD} (%)")
ax.grid(alpha=0.3)
ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig("wykres_dynamika_branze.png", dpi=150)
  
fig, ax = plt.subplots(figsize=(9, 5))
ax.plot(roczne["Rok"], roczne["Wynagrodzenie"], marker="o", color=KOLOR_WYNAGRODZENIE,
        linewidth=2, label="Przeciętne wynagrodzenie roczne (GUS)")
ax.set_title("Przeciętne wynagrodzenie brutto w Polsce (2010-2025)")
ax.set_xlabel("Rok")
ax.set_ylabel("Wynagrodzenie (zł)")
ax.legend()
ax.grid(alpha=0.3)
fig.tight_layout()
fig.savefig("wykres1_wynagrodzenie_trend.png", dpi=150)
 
if len(roczne_kompletne) > 1:
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(roczne_kompletne["Rok"], roczne_kompletne["Wzrost_wynagrodzen_%"],
            marker="o", color=KOLOR_WYNAGRODZENIE, linewidth=2, label="Wzrost wynagrodzeń r/r (%)")
    ax.plot(roczne_kompletne["Rok"], roczne_kompletne["Inflacja_%"],
            marker="o", color=KOLOR_INFLACJA, linewidth=2, label="Inflacja r/r (%)")
    ax.set_title("Wzrost wynagrodzeń a inflacja (rok do roku)")
    ax.set_xlabel("Rok")
    ax.set_ylabel("Zmiana r/r (%)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig("wykres2_wzrost_vs_inflacja.png", dpi=150)
 
    fig, ax = plt.subplots(figsize=(9, 5))
    kolory_bar = [KOLOR_DODATNI if v > 0 else KOLOR_UJEMNY for v in roczne_kompletne["Realny_wzrost_%"]]
    ax.bar(roczne_kompletne["Rok"], roczne_kompletne["Realny_wzrost_%"], color=kolory_bar)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_title("Realny wzrost wynagrodzeń (wzrost płac minus inflacja)")
    ax.set_xlabel("Rok")
    ax.set_ylabel("Realny wzrost (p.p.)")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig("wykres3_realny_wzrost.png", dpi=150)
 
branze_polska = roczne_wg_regionu[
    (roczne_wg_regionu["Nazwa"] == "POLSKA")
    & (~roczne_wg_regionu["Kategoria"].isin(["ogółem"]))
    & (roczne_wg_regionu["Rok"] >= ROK_OD)
    & (roczne_wg_regionu["Rok"] <= ROK_DO)
]

pivot_branze = branze_polska.pivot(index="Kategoria", columns="Rok", values="Wynagrodzenie")
lata_zakres = list(range(ROK_OD, ROK_DO + 1))
kolumny_lat = [r for r in lata_zakres if r in pivot_branze.columns]

# --- NOWE: znajdź pierwszy dostępny rok dla każdej branży zamiast sztywnego ROK_OD ---
def pierwsza_wartosc(wiersz, lata):
    for rok in lata:
        if rok in wiersz.index and pd.notna(wiersz[rok]):
            return rok, wiersz[rok]
    return None, None

startowe = pivot_branze[kolumny_lat].apply(lambda w: pierwsza_wartosc(w, kolumny_lat), axis=1)
pivot_branze["Rok_startowy"] = startowe.apply(lambda x: x[0])
pivot_branze["Wartosc_startowa"] = startowe.apply(lambda x: x[1])

# wzrost liczony: (ostatni dostępny rok / pierwszy dostępny rok - 1), z pominięciem braków
pivot_branze["Wzrost_%"] = np.where(
    pivot_branze[ROK_DO].notna() & pivot_branze["Wartosc_startowa"].notna(),
    (pivot_branze[ROK_DO] / pivot_branze["Wartosc_startowa"] - 1) * 100,
    np.nan
)
pivot_branze = pivot_branze.sort_values("Wzrost_%", ascending=False)

print(f"\nWzrost przeciętnego wynagrodzenia wg branż, Polska (rok bazowy = pierwszy dostępny, do {ROK_DO}):")
print(pivot_branze[["Rok_startowy", "Wartosc_startowa", ROK_DO, "Wzrost_%"]].round(1).to_string())

# --- WYKRES 1: ranking wzrostu branż — pomijamy te bez policzonego wzrostu ---
pivot_branze_wzrost = pivot_branze.dropna(subset=["Wzrost_%"])
ranking_branz = pivot_branze_wzrost.sort_values("Wzrost_%", ascending=True)

etykiety_wzrost = [
    f"{kat} (od {int(rok)})" if rok != ROK_OD else kat
    for kat, rok in zip(ranking_branz.index, ranking_branz["Rok_startowy"])
]

fig, ax = plt.subplots(figsize=(9, 7))
ax.barh(etykiety_wzrost, ranking_branz["Wzrost_%"], color=KOLOR_STRUKTURA)
ax.set_xlabel(f"Wzrost przeciętnego wynagrodzenia do {ROK_DO} r. (%) — okres różny dla części branż")
ax.set_title("Które branże najszybciej zwiększyły wynagrodzenia?")
ax.grid(alpha=0.3, axis="x")
fig.tight_layout()
fig.savefig("wykres_wzrost_branze.png", dpi=150)

# --- WYKRES 2: poziom wynagrodzenia w ROK_DO — pomijamy branże bez danych za ROK_DO ---
from textwrap import fill

pivot_branze_poziom = pivot_branze.dropna(subset=[ROK_DO])
ranking_poziom = pivot_branze_poziom.sort_values(ROK_DO, ascending=True)
etykiety = [fill(x, width=35) for x in ranking_poziom.index]

fig, ax = plt.subplots(figsize=(11, 7))
ax.barh(etykiety, ranking_poziom[ROK_DO], color=KOLOR_WYNAGRODZENIE)
ax.set_xlabel(f"Przeciętne wynagrodzenie brutto w {ROK_DO} r. (zł)")
ax.set_title(f"Ranking branż wg przeciętnego wynagrodzenia ({ROK_DO} r.)")
ax.grid(alpha=0.3, axis="x")
plt.subplots_adjust(left=0.42)
fig.tight_layout()
fig.savefig("wykres_poziom_branze.png", dpi=150)

# --- WYKRES 3: dynamika — rysujemy tylko lata i branże z realnymi danymi ---
fig, ax = plt.subplots(figsize=(11, 7))
branze_do_wykresu = pivot_branze.dropna(subset=["Rok_startowy"])
kolory = plt.cm.tab20.colors[:len(branze_do_wykresu)]

for kolor, (kategoria, wiersz) in zip(kolory, branze_do_wykresu.iterrows()):
    rok_startowy = wiersz["Rok_startowy"]
    wartosc_startowa = wiersz["Wartosc_startowa"]
    lata_dostepne = [r for r in kolumny_lat if r >= rok_startowy and pd.notna(wiersz.get(r))]
    if len(lata_dostepne) < 3:
        continue  # za mało punktów, żeby sensownie pokazać dynamikę
    dynamika = (wiersz[lata_dostepne] / wartosc_startowa - 1) * 100
    etykieta = kategoria if rok_startowy == ROK_OD else f"{kategoria} (od {int(rok_startowy)})"
    ax.plot(lata_dostepne, dynamika, color=kolor, linewidth=1.5, label=etykieta)

ax.set_title("Dynamika wynagrodzenia wg branż (rok bazowy = pierwszy dostępny)")
ax.set_xlabel("Rok")
ax.set_ylabel("Wzrost względem roku bazowego (%)")
ax.grid(alpha=0.3)
ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig("wykres_dynamika_branze.png", dpi=150)