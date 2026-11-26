

import json
import webbrowser
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Folder with 2015.csv ... 2019.csv (the page is saved here too)
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent
YEARS = [2015, 2016, 2017, 2018, 2019]
OUTPUT_HTML = DATA_DIR / "trust_ranking.html"

HIGHLIGHT = ["Lithuania", "Latvia"]
N_EXTREMES = 5

# The trust column is named differently in different years
COUNTRY_COLS = ["Country", "Country or region"]
TRUST_COLS = [
    "Trust (Government Corruption)",
    "Trust..Government.Corruption.",
    "Perceptions of corruption",
]


def first_existing(df: pd.DataFrame, candidates: list[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise KeyError(f"None of {candidates} found in columns {list(df.columns)}")


def load_year(year: int) -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / f"{year}.csv")
    out = pd.DataFrame(
        {
            "Country": df[first_existing(df, COUNTRY_COLS)].str.strip(),
            "Index": pd.to_numeric(df[first_existing(df, TRUST_COLS)], errors="coerce"),
        }
    )
    dropped = out[out["Index"].isna()]["Country"].tolist()
    if dropped:
        print(f"  {year}: no trust value for {dropped} - left out of the ranking")
    out = out.dropna(subset=["Index"])

    # Rank 1 = most trusted. Ties share the same (best) rank.
    out["Rank"] = out["Index"].rank(ascending=False, method="min").astype(int)
    return out.sort_values(["Index", "Country"], ascending=[False, True])


def to_records(df: pd.DataFrame) -> list[dict]:
    return [
        {
            "rank": int(r.Rank),
            "country": r.Country,
            "index": round(float(r.Index), 3),
            "hl": r.Country in HIGHLIGHT,
        }
        for r in df.itertuples()
    ]


def build_year(df: pd.DataFrame) -> dict:
    top = df.head(N_EXTREMES)
    bottom = df.tail(N_EXTREMES)
    picked = set(top["Country"]) | set(bottom["Country"])
    middle = df[df["Country"].isin(HIGHLIGHT) & ~df["Country"].isin(picked)]
    return {
        "total": len(df),
        "top": to_records(top),
        "middle": to_records(middle),
        "bottom": to_records(bottom),
    }


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trust in Government</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #090b10;
    --panel: #11151d;
    --border: #1f2633;
    --text: #e8ecf4;
    --muted: #7d8799;
    --green: #34d399;
    --red: #f87171;
    --gold: #fbbf24;
    --blue: #60a5fa;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    min-height: 100vh;
    background:
      radial-gradient(900px 500px at 15% -10%, rgba(52, 211, 153, .08), transparent 60%),
      radial-gradient(900px 500px at 90% 110%, rgba(248, 113, 113, .08), transparent 60%),
      var(--bg);
    color: var(--text);
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    -webkit-font-smoothing: antialiased;
    padding: 56px 24px 72px;
  }
  .wrap { max-width: 1120px; margin: 0 auto; }
  header { margin-bottom: 36px; }
  .eyebrow {
    font-size: 12px; letter-spacing: .18em; text-transform: uppercase;
    color: var(--muted); font-weight: 600; margin-bottom: 12px;
  }
  h1 { font-size: clamp(30px, 5vw, 46px); font-weight: 700; letter-spacing: -.02em; }
  .sub { color: var(--muted); margin-top: 10px; font-size: 15px; max-width: 620px; line-height: 1.55; }

  .years {
    display: inline-flex; gap: 6px; padding: 5px; margin: 30px 0 34px;
    background: var(--panel); border: 1px solid var(--border); border-radius: 999px;
  }
  .years button {
    all: unset; cursor: pointer; padding: 9px 20px; border-radius: 999px;
    font-size: 14px; font-weight: 600; color: var(--muted);
    transition: color .2s, background .2s;
  }
  .years button:hover { color: var(--text); }
  .years button.active { background: var(--text); color: var(--bg); }
  .years button:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }

  .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }
  @media (max-width: 960px) { .grid { grid-template-columns: 1fr; } }

  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 20px; padding: 24px 22px 14px;
  }
  .card h2 {
    display: flex; align-items: center; gap: 10px;
    font-size: 13px; letter-spacing: .12em; text-transform: uppercase;
    font-weight: 600; margin-bottom: 8px;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; }
  .card.top h2 { color: var(--green); }   .card.top .dot { background: var(--green); }
  .card.mid h2 { color: var(--gold); }    .card.mid .dot { background: var(--gold); }
  .card.bot h2 { color: var(--red); }     .card.bot .dot { background: var(--red); }

  .cols {
    display: grid; grid-template-columns: 64px 1fr auto; gap: 12px;
    padding: 6px 0 10px; font-size: 11px; letter-spacing: .1em;
    text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--border);
  }
  .row {
    display: grid; grid-template-columns: 64px 1fr auto; gap: 12px; align-items: center;
    padding: 15px 0; border-bottom: 1px solid var(--border);
    opacity: 0; animation: rise .45s ease forwards;
  }
  .row:last-child { border-bottom: none; }
  @keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }

  .rank { font-size: 15px; font-weight: 600; color: var(--muted); font-variant-numeric: tabular-nums; }
  .rank small { font-size: 11px; font-weight: 500; opacity: .7; }
  .country { font-size: 16px; font-weight: 500; }
  .index { font-size: 16px; font-weight: 600; font-variant-numeric: tabular-nums; }
  .card.top .index { color: var(--green); }
  .card.bot .index { color: var(--red); }
  .card.mid .index { color: var(--gold); }

  .row.hl { background: rgba(251, 191, 36, .07); margin: 0 -12px; padding-left: 12px; padding-right: 12px; border-radius: 12px; border-bottom-color: transparent; }
  .row.hl .country { color: var(--gold); font-weight: 600; }
  .row.hl .rank { color: var(--gold); }
  .row.hl .index { color: var(--gold); }

  footer { margin-top: 30px; color: var(--muted); font-size: 12.5px; line-height: 1.6; max-width: 760px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="eyebrow">World Happiness Report &middot; 2015&ndash;2019</div>
    <h1>Trust in Government</h1>
    <p class="sub">The five most trusted countries, Lithuania and Latvia, and the five least trusted &mdash; year by year.</p>
  </header>

  <nav class="years" id="years" aria-label="Year"></nav>

  <main class="grid" id="grid"></main>

  <footer>
    Index = the &ldquo;Trust (Government Corruption)&rdquo; value in the 2015&ndash;2017 files and
    &ldquo;Perceptions of corruption&rdquo; in 2018&ndash;2019. Higher means more trust. Rank 1 is the most trusted;
    tied countries share a rank. Use the &larr; &rarr; keys to switch years.
  </footer>
</div>

<script>
const DATA = __DATA__;
const years = Object.keys(DATA).sort();
let current = years[0];

const yearsEl = document.getElementById("years");
const gridEl = document.getElementById("grid");

years.forEach(y => {
  const b = document.createElement("button");
  b.textContent = y;
  b.onclick = () => show(y);
  yearsEl.appendChild(b);
});

function card(cls, title, rows, total, offset) {
  if (!rows.length) return "";
  const body = rows.map((r, i) => `
    <div class="row ${r.hl ? "hl" : ""}" style="animation-delay:${(offset + i) * 45}ms">
      <div class="rank">#${r.rank} <small>/ ${total}</small></div>
      <div class="country">${r.country}</div>
      <div class="index">${r.index.toFixed(3)}</div>
    </div>`).join("");
  return `
    <section class="card ${cls}">
      <h2><span class="dot"></span>${title}</h2>
      <div class="cols"><span>Rank</span><span>Country</span><span>Index</span></div>
      ${body}
    </section>`;
}

function show(y) {
  current = y;
  const d = DATA[y];
  [...yearsEl.children].forEach(b => b.classList.toggle("active", b.textContent === y));
  gridEl.innerHTML =
    card("top", "Most trusted", d.top, d.total, 0) +
    card("mid", "Lithuania &amp; Latvia", d.middle, d.total, 2) +
    card("bot", "Least trusted", d.bottom, d.total, 4);
}

document.addEventListener("keydown", e => {
  const i = years.indexOf(current);
  if (e.key === "ArrowRight" && i < years.length - 1) show(years[i + 1]);
  if (e.key === "ArrowLeft" && i > 0) show(years[i - 1]);
});

show(current);
</script>
</body>
</html>
"""


def main() -> None:
    data = {str(y): build_year(load_year(y)) for y in YEARS}
    html = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Saved: {OUTPUT_HTML}")
    webbrowser.open(OUTPUT_HTML.as_uri())


if __name__ == "__main__":
    main()