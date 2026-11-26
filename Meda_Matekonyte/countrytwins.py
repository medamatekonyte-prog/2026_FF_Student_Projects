"""
Country Twin Passport (2015-2019)
---------------------------------
Type a country and get its "twin" on every OTHER continent - the country whose
rankings look most like yours.
Continents: Africa, Asia, Europe, North America, South America
(Australia / New Zealand / Antarctica are left out.)

HOW "SIMILAR" IS MEASURED (all from your CSV files)
  Each year, every country is ranked on 7 things:
    happiness score, GDP per capita, family / social support,
    healthy life expectancy, freedom, trust in government, generosity.
  A rank is turned into a percentile (0 = best in the world, 1 = worst) so
  years with different numbers of countries can be compared.
  Distance between two countries = the average gap between their percentiles
  over those 7 rankings. The twin on a continent is the country with the
  smallest distance. "Alike %" = 100% - distance.
  "All years" averages the distance over the years where BOTH countries have
  complete data.

WHAT IS *NOT* IN YOUR FILES
  Your CSVs do not say which continent a country is on, so the CONTINENT
  table below is typed in by hand. If a country is missing from it, the
  script stops and tells you instead of guessing. Check the "judgement calls"
  comments if you disagree with where a country is placed.

CHECKS
  Before the page is saved, the script recomputes every rank, value and best
  match a second time with a separate, plain-Python method and compares it with
  what goes on the page. If anything differs, it stops with an error.

Install once (in the Terminal):
    python3 -m pip install pandas numpy
"""

import json
import webbrowser
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Folder with 2015.csv ... 2019.csv (the page is saved here too)
# ---------------------------------------------------------------------------
DATA_DIR = Path("/Users/meda/Documents/Meda_Matekonyte/2026_FF_Student_Projects/Meda_Matekonyte")
YEARS = [2015, 2016, 2017, 2018, 2019]
OUTPUT_HTML = DATA_DIR / "country_twins.html"

MERGE_AMERICAS = False   # True = treat North + South America as one "Americas"
TOP_N = 3                # how many close matches to keep per continent

# ---------------------------------------------------------------------------
# The rankings compared. Column names change between years, so each ranking
# lists every name it goes by. Delete a line to leave a ranking out.
# (Dystopia residual, standard error and confidence bounds are NOT used.)
# ---------------------------------------------------------------------------
COUNTRY_COLS = ["Country", "Country or region"]
METRICS = [
    ("score", "Happiness score", ["Happiness Score", "Happiness.Score", "Score"]),
    ("gdp", "GDP per capita", ["Economy (GDP per Capita)", "Economy..GDP.per.Capita.", "GDP per capita"]),
    ("social", "Family / social support", ["Family", "Social support"]),
    ("health", "Healthy life expectancy", ["Health (Life Expectancy)", "Health..Life.Expectancy.", "Healthy life expectancy"]),
    ("freedom", "Freedom", ["Freedom", "Freedom to make life choices"]),
    ("trust", "Trust in government", ["Trust (Government Corruption)", "Trust..Government.Corruption.", "Perceptions of corruption"]),
    ("generosity", "Generosity", ["Generosity"]),
]

# Same country, different spelling in different years -> one name
RENAME = {
    "Hong Kong S.A.R., China": "Hong Kong",
    "Taiwan Province of China": "Taiwan",
    "Macedonia": "North Macedonia",
    "North Cyprus": "Northern Cyprus",
    "Somaliland Region": "Somaliland region",
    "Trinidad & Tobago": "Trinidad and Tobago",
}

# ---------------------------------------------------------------------------
# Continents (typed by hand - NOT from your files)
# Judgement calls: Russia, Cyprus and Northern Cyprus -> Europe;
# Turkey, Georgia, Armenia, Azerbaijan, Kazakhstan, Israel, Palestinian
# Territories -> Asia; Egypt -> Africa; Central America and the Caribbean
# (incl. Puerto Rico) -> North America.
# ---------------------------------------------------------------------------
_CONTINENT_LISTS = {
    "Africa": [
        "Algeria", "Angola", "Benin", "Botswana", "Burkina Faso", "Burundi", "Cameroon",
        "Central African Republic", "Chad", "Comoros", "Congo (Brazzaville)", "Congo (Kinshasa)",
        "Djibouti", "Egypt", "Ethiopia", "Gabon", "Gambia", "Ghana", "Guinea", "Ivory Coast",
        "Kenya", "Lesotho", "Liberia", "Libya", "Madagascar", "Malawi", "Mali", "Mauritania",
        "Mauritius", "Morocco", "Mozambique", "Namibia", "Niger", "Nigeria", "Rwanda", "Senegal",
        "Sierra Leone", "Somalia", "Somaliland region", "South Africa", "South Sudan", "Sudan",
        "Swaziland", "Tanzania", "Togo", "Tunisia", "Uganda", "Zambia", "Zimbabwe",
    ],
    "Asia": [
        "Afghanistan", "Armenia", "Azerbaijan", "Bahrain", "Bangladesh", "Bhutan", "Cambodia",
        "China", "Georgia", "Hong Kong", "India", "Indonesia", "Iran", "Iraq", "Israel", "Japan",
        "Jordan", "Kazakhstan", "Kuwait", "Kyrgyzstan", "Laos", "Lebanon", "Malaysia", "Mongolia",
        "Myanmar", "Nepal", "Oman", "Pakistan", "Palestinian Territories", "Philippines", "Qatar",
        "Saudi Arabia", "Singapore", "South Korea", "Sri Lanka", "Syria", "Taiwan", "Tajikistan",
        "Thailand", "Turkey", "Turkmenistan", "United Arab Emirates", "Uzbekistan", "Vietnam", "Yemen",
    ],
    "Europe": [
        "Albania", "Austria", "Belarus", "Belgium", "Bosnia and Herzegovina", "Bulgaria", "Croatia",
        "Cyprus", "Czech Republic", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece",
        "Hungary", "Iceland", "Ireland", "Italy", "Kosovo", "Latvia", "Lithuania", "Luxembourg",
        "Malta", "Moldova", "Montenegro", "Netherlands", "North Macedonia", "Northern Cyprus",
        "Norway", "Poland", "Portugal", "Romania", "Russia", "Serbia", "Slovakia", "Slovenia",
        "Spain", "Sweden", "Switzerland", "Ukraine", "United Kingdom",
    ],
    "North America": [
        "Belize", "Canada", "Costa Rica", "Dominican Republic", "El Salvador", "Guatemala", "Haiti",
        "Honduras", "Jamaica", "Mexico", "Nicaragua", "Panama", "Puerto Rico", "Trinidad and Tobago",
        "United States",
    ],
    "South America": [
        "Argentina", "Bolivia", "Brazil", "Chile", "Colombia", "Ecuador", "Paraguay", "Peru",
        "Suriname", "Uruguay", "Venezuela",
    ],
}
EXCLUDED = {"Australia", "New Zealand"}  # Oceania - left out on purpose

CONTINENT = {}
for _cont, _names in _CONTINENT_LISTS.items():
    for _n in _names:
        CONTINENT[_n] = "Americas" if (MERGE_AMERICAS and "America" in _cont) else _cont
CONT_LIST = sorted(set(CONTINENT.values()))


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
def first_existing(df: pd.DataFrame, candidates: list[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise KeyError(f"None of {candidates} found in columns {list(df.columns)}")


def canon(name: str) -> str:
    name = str(name).strip()
    return RENAME.get(name, name)


def load_year(year: int) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{year}.csv")
    out = pd.DataFrame({"country": df[first_existing(df, COUNTRY_COLS)].map(canon)})
    for key, _label, cols in METRICS:
        out[key] = pd.to_numeric(df[first_existing(df, cols)], errors="coerce")
    if out["country"].duplicated().any():
        raise ValueError(f"{year}: duplicate country names {out[out['country'].duplicated()]['country'].tolist()}")
    return out.set_index("country")


def main() -> None:
    keys = [m[0] for m in METRICS]
    labels = {m[0]: m[1] for m in METRICS}

    tables = {y: load_year(y) for y in YEARS}

    # Every country in the files must have a continent (or be deliberately excluded)
    seen = set().union(*[set(t.index) for t in tables.values()])
    unmapped = sorted(n for n in seen if n not in CONTINENT and n not in EXCLUDED)
    if unmapped:
        raise KeyError(f"No continent set for: {unmapped}. Add them to _CONTINENT_LISTS (or EXCLUDED).")

    countries = sorted(n for n in seen if n in CONTINENT)
    index = {c: i for i, c in enumerate(countries)}
    members = {cont: [index[c] for c in countries if CONTINENT[c] == cont] for cont in CONT_LIST}

    # ---- ranks -> percentiles -> distances, year by year ----
    ranks_out, meta = {}, {}
    year_D, year_valid = {}, {}
    for y in YEARS:
        t = tables[y]
        rank = t[keys].rank(ascending=False, method="min")        # 1 = best in the world
        n_ok = t[keys].notna().sum()                              # countries with a value
        pct = (rank - 1) / (n_ok - 1)                             # 0 = best, 1 = worst

        P = pct.reindex(countries).to_numpy(dtype=float)
        valid = ~np.isnan(P).any(axis=1)                          # complete data this year
        D = np.abs(P[:, None, :] - P[None, :, :]).mean(axis=2)
        year_D[y], year_valid[y] = D, valid

        ranks_out[str(y)] = {}
        for c in countries:
            if not valid[index[c]]:
                continue
            ranks_out[str(y)][c] = {
                "r": [int(rank.loc[c, k]) for k in keys],
                "v": [round(float(t.loc[c, k]), 6) for k in keys],
                "n": [int(n_ok[k]) for k in keys],
            }
        incomplete = [f"{c} ({labels[k]})" for c in countries if c in t.index for k in keys if pd.isna(t.loc[c, k])]
        meta[str(y)] = {"countries": int(len(t)), "incomplete": incomplete}

    # ---- "all years" = average distance over years where both have data ----
    sums = np.zeros_like(year_D[YEARS[0]])
    counts = np.zeros(sums.shape, dtype=int)
    for y in YEARS:
        pair_ok = year_valid[y][:, None] & year_valid[y][None, :]
        sums += np.where(pair_ok, year_D[y], 0.0)
        counts += pair_ok
    overall_D = np.where(counts > 0, sums / np.maximum(counts, 1), np.nan)

    modes = {"overall": (overall_D, counts > 0)}
    for y in YEARS:
        modes[str(y)] = (year_D[y], year_valid[y][:, None] & year_valid[y][None, :])

    # ---- best matches per country / continent / mode ----
    matches = {}
    for mode, (D, ok) in modes.items():
        matches[mode] = {}
        for i, a in enumerate(countries):
            entry = {}
            for cont in CONT_LIST:
                if cont == CONTINENT[a]:
                    continue
                cands = sorted((round(float(D[i, j]), 9), countries[j], j) for j in members[cont] if ok[i, j])
                rows = []
                for d, name, j in cands[:TOP_N]:
                    if mode == "overall":
                        yrs = [y for y in YEARS if year_valid[y][i] and year_valid[y][j]]
                    else:
                        yrs = [int(mode)]
                    rows.append([name, d, yrs])
                entry[cont] = rows
            if any(entry.values()):
                matches[mode][a] = entry

    data = {
        "continents": CONT_LIST,
        "countries": {c: CONTINENT[c] for c in countries},
        "metrics": [{"key": m[0], "label": m[1]} for m in METRICS],
        "years": YEARS,
        "ranks": ranks_out,
        "matches": matches,
        "meta": meta,
    }

    verify(data, countries)

    html = HTML.replace("__DATA__", json.dumps(data, allow_nan=False))
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Saved: {OUTPUT_HTML}")
    webbrowser.open(OUTPUT_HTML.as_uri())


# ---------------------------------------------------------------------------
# Independent check: recompute everything with plain loops straight from the
# raw CSV rows and compare with what is going on the page.
# ---------------------------------------------------------------------------
def verify(data: dict, countries: list[str]) -> None:
    K = len(METRICS)
    raw = {}
    for y in YEARS:
        df = pd.read_csv(DATA_DIR / f"{y}.csv")
        cc = first_existing(df, COUNTRY_COLS)
        cols = [first_existing(df, m[2]) for m in METRICS]
        table = {}
        for _, row in df.iterrows():
            table[canon(row[cc])] = [None if pd.isna(row[c]) else float(row[c]) for c in cols]
        raw[y] = table

    # ranks, percentiles
    pct, checked = {}, 0
    for y in YEARS:
        for k in range(K):
            column = [(n, v[k]) for n, v in raw[y].items() if v[k] is not None]
            n_ok = len(column)
            for name, val in column:
                rank = 1 + sum(1 for _, w in column if w > val)
                pct[(y, name, k)] = (rank - 1) / (n_ok - 1)
                shown = data["ranks"][str(y)].get(name)
                if shown is not None:
                    if shown["r"][k] != rank or shown["n"][k] != n_ok or abs(shown["v"][k] - val) > 1e-6:
                        raise ValueError(f"{y} {name} ranking {k}: page {shown['r'][k]}/{shown['n'][k]} "
                                         f"vs file {rank}/{n_ok}")
                    checked += 1

    def complete(y, name):
        return all((y, name, k) in pct for k in range(K))

    def dist(y, a, b):
        return sum(abs(pct[(y, a, k)] - pct[(y, b, k)]) for k in range(K)) / K

    # best matches
    n_matches = 0
    for mode, per_country in data["matches"].items():
        use_years = YEARS if mode == "overall" else [int(mode)]
        for a in countries:
            have_a = [y for y in use_years if complete(y, a)]
            for cont in CONT_LIST:
                if cont == CONTINENT[a]:
                    continue
                best = []
                for b in countries:
                    if CONTINENT[b] != cont:
                        continue
                    common = [y for y in have_a if complete(y, b)]
                    if common:
                        best.append((round(sum(dist(y, a, b) for y in common) / len(common), 9), b))
                best.sort()
                shown = per_country.get(a, {}).get(cont, [])
                expect = best[:TOP_N]
                got = [(r[1], r[0]) for r in shown]
                if len(expect) != len(got) or any(
                    e[1] != g[1] or abs(e[0] - g[0]) > 1e-9 for e, g in zip(expect, got)
                ):
                    raise ValueError(f"[{mode}] {a} / {cont}: page {got} vs recomputed {expect}")
                n_matches += 1
    print(f"Verified: {checked} ranking values and {n_matches} country/continent matches "
          f"re-computed independently - all agree with the page.")


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Country Twin Passport</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Special+Elite&family=Fraunces:wght@600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --desk: #10242f;
    --paper: #f3e9cf;
    --ink: #2b2417;
    --faded: #7a6d52;
    --gold: #b98d2f;
    --type: "Special Elite", "American Typewriter", "Courier New", monospace;
    --serif: "Fraunces", Georgia, "Times New Roman", serif;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    min-height: 100vh; padding: 44px 18px 80px; color: var(--ink);
    font-family: var(--type);
    background:
      repeating-linear-gradient(45deg, rgba(255,255,255,.018) 0 2px, transparent 2px 14px),
      linear-gradient(180deg, #0d1f29, var(--desk));
  }
  .passport {
    max-width: 1020px; margin: 0 auto; position: relative; border-radius: 10px; padding: 46px 48px 36px;
    background:
      repeating-radial-gradient(circle at 18% -10%, rgba(130,100,45,.07) 0 1.5px, transparent 1.5px 13px),
      var(--paper);
    box-shadow: 0 28px 60px rgba(0,0,0,.5), inset 0 0 0 6px rgba(185,141,47,.18), inset 0 0 90px rgba(120,85,25,.18);
  }
  @media (max-width: 640px) { .passport { padding: 30px 20px 26px; } }

  .top { text-align: center; margin-bottom: 26px; }
  .top .tiny { font-size: 12px; letter-spacing: .38em; color: var(--gold); text-transform: uppercase; }
  h1 { font-family: var(--serif); font-size: clamp(30px, 5.2vw, 50px); letter-spacing: -.01em; margin: 10px 0 8px; }
  .top p { color: var(--faded); font-size: 15px; }

  .form { display: flex; flex-wrap: wrap; gap: 18px 26px; align-items: flex-end; justify-content: center; margin: 30px 0 8px; }
  .field label { display: block; font-size: 11px; letter-spacing: .24em; color: var(--faded); text-transform: uppercase; margin-bottom: 4px; }
  .field input {
    font: 400 26px var(--type); color: var(--ink); background: transparent; border: none;
    border-bottom: 2px dashed var(--ink); padding: 4px 2px; width: min(340px, 78vw); outline: none;
  }
  .field input:focus { border-bottom-style: solid; border-color: var(--gold); }
  .go {
    all: unset; cursor: pointer; font: 400 16px var(--type); letter-spacing: .12em; text-transform: uppercase;
    padding: 10px 20px; border: 2px solid var(--ink); border-radius: 4px; transition: background .15s, color .15s, transform .1s;
  }
  .go:hover { background: var(--ink); color: var(--paper); }
  .go:active { transform: translateY(1px); }

  .years { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; margin: 20px 0 6px; }
  .years .lbl { font-size: 11px; letter-spacing: .24em; color: var(--faded); text-transform: uppercase; align-self: center; margin-right: 4px; }
  .years button {
    all: unset; cursor: pointer; padding: 5px 14px; border-radius: 999px; border: 1.5px solid var(--faded);
    font: 400 14px var(--type); color: var(--faded); transition: all .15s;
  }
  .years button:hover { border-color: var(--ink); color: var(--ink); }
  .years button.on { background: var(--ink); border-color: var(--ink); color: var(--paper); }
  .years button:focus-visible, .go:focus-visible, .more:focus-visible { outline: 2px solid var(--gold); outline-offset: 3px; }

  hr.rule { border: none; border-top: 2px dotted rgba(43,36,23,.35); margin: 26px 0; }

  .origin { text-align: center; font-size: 15px; color: var(--faded); }
  .origin b { display: block; font: 700 clamp(26px, 4vw, 38px) var(--serif); color: var(--ink); margin-top: 2px; }
  .origin small { letter-spacing: .2em; text-transform: uppercase; font-size: 11px; }
  .msg { text-align: center; color: #8a2f20; font-size: 17px; padding: 22px 6px; line-height: 1.5; }

  .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 34px 30px; margin-top: 30px; }
  @media (max-width: 760px) { .grid { grid-template-columns: 1fr; } }

  .slot { display: flex; flex-direction: column; align-items: center; }
  .stamp {
    --ink: var(--c); color: var(--c); width: 100%; max-width: 420px; text-align: center; padding: 18px 20px 16px;
    border: 3px solid var(--c); outline: 1.5px solid var(--c); outline-offset: 4px; border-radius: 14px;
    transform: rotate(var(--rot)); opacity: .94; mix-blend-mode: multiply;
    animation: thump .55s cubic-bezier(.2, 1.5, .4, 1) both; animation-delay: var(--delay);
  }
  @keyframes thump {
    0% { transform: rotate(calc(var(--rot) - 14deg)) scale(1.7); opacity: 0; }
    100% { transform: rotate(var(--rot)) scale(1); opacity: .94; }
  }
  .stamp .cont { font-size: 12px; letter-spacing: .34em; text-transform: uppercase; }
  .stamp .name { font: 700 clamp(26px, 3.6vw, 36px)/1.1 var(--serif); margin: 8px 0 6px; }
  .stamp .alike { font-size: 17px; }
  .stamp .alike span { font-size: 12px; letter-spacing: .14em; text-transform: uppercase; opacity: .85; }
  .stamp .runners { margin-top: 8px; font-size: 13px; opacity: .85; }
  .stamp .none { font-size: 16px; padding: 14px 0; opacity: .8; }

  .more {
    all: unset; cursor: pointer; margin-top: 18px; font-size: 13px; letter-spacing: .14em; text-transform: uppercase;
    color: var(--faded); border-bottom: 1px dashed var(--faded);
  }
  .more:hover { color: var(--ink); border-color: var(--ink); }

  table.cmp { width: 100%; max-width: 440px; margin-top: 12px; border-collapse: collapse; font-size: 13.5px; }
  table.cmp th { font-weight: 400; font-size: 11px; letter-spacing: .12em; text-transform: uppercase; color: var(--faded); text-align: left; padding: 4px 6px; border-bottom: 1.5px solid var(--faded); }
  table.cmp td { padding: 6px 6px; border-bottom: 1px dotted rgba(43,36,23,.3); vertical-align: top; }
  table.cmp td.gap { color: var(--faded); text-align: right; white-space: nowrap; }
  table.cmp small { display: block; color: var(--faded); font-size: 11px; }

  .notes { margin-top: 34px; font-size: 12.5px; line-height: 1.7; color: var(--faded); }
  .notes p { margin-bottom: 7px; }
  .notes b { color: var(--ink); font-weight: 400; text-decoration: underline dotted; }

  @media (prefers-reduced-motion: reduce) { .stamp { animation: none; } }
</style>
</head>
<body>
<div class="passport">
  <div class="top">
    <div class="tiny">Passport &middot; Passeport &middot; Pasaporte</div>
    <h1>Country Twin Passport</h1>
    <p>Every country has a lookalike on the other continents. Enter yours and find them.</p>
  </div>

  <div class="form">
    <div class="field">
      <label for="country">Country of origin</label>
      <input id="country" list="names" value="Lithuania" autocomplete="off" spellcheck="false">
      <datalist id="names"></datalist>
    </div>
    <button class="go" id="go">Stamp it</button>
  </div>
  <div class="years" id="years"><span class="lbl">Valid for</span></div>

  <hr class="rule">
  <div id="out"></div>

  <div class="notes" id="notes"></div>
</div>

<script>
const D = __DATA__;
const INK = { "Africa": "#b5541a", "Asia": "#a8203d", "Europe": "#1f4e9e", "North America": "#1b7a55", "South America": "#7a3fa0", "Americas": "#1b7a55" };
const ROT = [-4, 3, -2.5, 4.5];
const nameLookup = {};
Object.keys(D.countries).forEach(c => { nameLookup[c.toLowerCase()] = c; });
const OCEANIA = ["australia", "new zealand"];
let mode = "overall";

const $ = id => document.getElementById(id);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }

$("names").append(...Object.keys(D.countries).sort().map(c => { const o = document.createElement("option"); o.value = c; return o; }));

/* year chips */
const modes = [["overall", "All years"], ...D.years.map(y => [String(y), String(y)])];
modes.forEach(([key, label]) => {
  const b = el("button", key === mode ? "on" : "", label);
  b.dataset.key = key;
  b.onclick = () => { mode = key; [...$("years").querySelectorAll("button")].forEach(x => x.classList.toggle("on", x.dataset.key === key)); render(); };
  $("years").append(b);
});

function stat(country, years, i) {
  const ps = years.map(y => { const o = D.ranks[String(y)][country]; return (o.r[i] - 1) / (o.n[i] - 1); });
  const p = ps.reduce((a, b) => a + b, 0) / ps.length;
  if (years.length === 1) {
    const o = D.ranks[String(years[0])][country];
    return { p, text: "#" + o.r[i] + " of " + o.n[i], sub: "value " + o.v[i].toFixed(3) };
  }
  return { p, text: "top " + Math.max(1, Math.round(p * 100)) + "%", sub: "avg. over " + years.length + " years" };
}

function compareTable(a, b, years) {
  const t = el("table", "cmp");
  const head = el("tr");
  ["Ranking", a, b, "Gap"].forEach(h => head.append(el("th", "", h)));
  t.append(head);
  D.metrics.forEach((m, i) => {
    const sa = stat(a, years, i), sb = stat(b, years, i);
    const tr = el("tr");
    tr.append(el("td", "", m.label));
    [sa, sb].forEach(s => { const td = el("td", "", s.text); td.append(el("small", "", s.sub)); tr.append(td); });
    tr.append(el("td", "gap", Math.round(Math.abs(sa.p - sb.p) * 100) + " pts"));
    t.append(tr);
  });
  return t;
}

function render() {
  const out = $("out"); out.innerHTML = "";
  const q = $("country").value.trim().toLowerCase();
  if (!q) { out.append(el("div", "msg", "Type a country above.")); return; }
  if (OCEANIA.includes(q)) { out.append(el("div", "msg", "Australia and New Zealand are left out of this comparison (Oceania is not one of the five continents used).")); return; }
  const name = nameLookup[q];
  if (!name) {
    const near = Object.keys(D.countries).filter(c => c.toLowerCase().includes(q)).slice(0, 6);
    out.append(el("div", "msg", "No country called \u201c" + $("country").value.trim() + "\u201d in your files." + (near.length ? " Did you mean: " + near.join(", ") + "?" : "")));
    return;
  }
  const cont = D.countries[name];
  const mm = D.matches[mode][name];
  const modeLabel = mode === "overall" ? "all years 2015\u20132019" : mode;
  const origin = el("div", "origin");
  origin.append(el("small", "", "Country of origin \u00b7 " + cont), el("b", "", name));
  out.append(origin);
  if (!mm) { out.append(el("div", "msg", "Your files have no complete data for " + name + " in " + modeLabel + ", so it can't be compared for that choice.")); return; }

  const grid = el("div", "grid");
  D.continents.filter(c => c !== cont).forEach((c, idx) => {
    const list = mm[c] || [];
    const slot = el("div", "slot");
    const stamp = el("div", "stamp");
    stamp.style.setProperty("--c", INK[c] || "#333");
    stamp.style.setProperty("--rot", ROT[idx % ROT.length] + "deg");
    stamp.style.setProperty("--delay", (idx * 160) + "ms");
    stamp.append(el("div", "cont", c));
    if (!list.length) {
      stamp.append(el("div", "none", "No country on this continent has complete data to compare."));
      slot.append(stamp); grid.append(slot); return;
    }
    const [bestName, d, years] = list[0];
    stamp.append(el("div", "name", bestName));
    const alike = el("div", "alike", (100 * (1 - d)).toFixed(1) + "% ");
    alike.append(el("span", "", "alike"));
    stamp.append(alike);
    if (list.length > 1) stamp.append(el("div", "runners", "also close: " + list.slice(1).map(r => r[0] + " (" + (100 * (1 - r[1])).toFixed(1) + "%)").join(", ")));
    slot.append(stamp);

    const btn = el("button", "more", "Compare rank by rank");
    const holder = el("div");
    btn.onclick = () => {
      if (holder.firstChild) { holder.innerHTML = ""; btn.textContent = "Compare rank by rank"; }
      else { holder.append(compareTable(name, bestName, years)); btn.textContent = "Hide comparison"; }
    };
    slot.append(btn, holder);
    grid.append(slot);
  });
  out.append(grid);

  /* notes for this choice */
  const notes = $("notes"); notes.innerHTML = "";
  const p1 = el("p"); p1.append(el("b", "", "How it works: "), document.createTextNode(
    "each year every country is ranked on 7 things from your files (" + D.metrics.map(m => m.label.toLowerCase()).join(", ") +
    "). Ranks become percentiles, and \u201calike\u201d = 100% minus the average percentile gap across those 7 rankings. " +
    (mode === "overall" ? "\u201cAll years\u201d averages the gap over the years where both countries have complete data. " : "") +
    "Percentile gaps are shown in points (0 = identical)."));
  const p2 = el("p"); p2.append(el("b", "", "Not from your files: "), document.createTextNode(
    "which continent each country belongs to. That list is typed into the script (Russia and Cyprus are placed in Europe; Turkey, Georgia, Armenia, Azerbaijan, Kazakhstan and Israel in Asia)."));
  notes.append(p1, p2);
  const gaps = (mode === "overall" ? D.years : [Number(mode)]).map(y => [y, D.meta[String(y)].incomplete]).filter(x => x[1].length);
  if (gaps.length) {
    const p3 = el("p"); p3.append(el("b", "", "Missing in the files: "), document.createTextNode(
      gaps.map(([y, l]) => y + ": " + l.join(", ")).join(" \u00b7 ") + " \u2014 left out of comparisons for that year, not estimated."));
    notes.append(p3);
  }
  const p4 = el("p"); p4.append(el("b", "", "Naming: "), document.createTextNode(
    "\u201cFamily\u201d (2015\u20132017) and \u201cSocial support\u201d (2018\u20132019) are treated as the same ranking, as are \u201cFreedom\u201d and \u201cFreedom to make life choices\u201d, and \u201cTrust (Government Corruption)\u201d and \u201cPerceptions of corruption\u201d."));
  notes.append(p4);
}

$("go").onclick = render;
$("country").addEventListener("keydown", e => { if (e.key === "Enter") render(); });
$("country").addEventListener("input", () => { if (nameLookup[$("country").value.trim().toLowerCase()]) render(); });
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()