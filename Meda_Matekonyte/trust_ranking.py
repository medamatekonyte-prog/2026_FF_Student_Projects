"""
Trust in Government - Departures Board (2015-2019)
--------------------------------------------------
Builds a little train-station style flip board and opens it in your browser.
Pick a year (or use the left/right arrow keys) and the letters flip to:
  - the 5 most trusted countries
  - Lithuania and Latvia
  - the 5 least trusted countries
Each line shows: rank, country name, index number.

EVERY number comes straight from your CSV files. Before the page is saved the
script re-reads the files and checks each value and rank on the page against
them - if anything doesn't match, it stops with an error instead of saving.

Install once (in the Terminal):
    python3 -m pip install pandas
"""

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


def load_year(year: int):
    """Returns (table, info). Only values that exist in the file are used."""
    df = pd.read_csv(DATA_DIR / f"{year}.csv")
    country_col = first_existing(df, COUNTRY_COLS)
    trust_col = first_existing(df, TRUST_COLS)

    table = pd.DataFrame(
        {
            "country": df[country_col].str.strip(),
            "trust": pd.to_numeric(df[trust_col], errors="coerce"),
        }
    )
    missing = table[table["trust"].isna()]["country"].tolist()
    table = table.dropna(subset=["trust"])

    # Rank 1 = most trusted. Tied countries share the same (best) rank.
    table["rank"] = table["trust"].rank(ascending=False, method="min").astype(int)
    table = table.sort_values(["trust", "country"], ascending=[False, True]).reset_index(drop=True)

    info = {"column": trust_col, "ranked": len(table), "missing": missing}
    return table, info


def to_records(table: pd.DataFrame) -> list[dict]:
    # zip over plain columns (not itertuples) so nothing gets mixed up
    return [
        {"rank": int(rk), "country": c, "value": float(v), "hl": c in HIGHLIGHT}
        for rk, c, v in zip(table["rank"], table["country"], table["trust"])
    ]


def build_year(table: pd.DataFrame) -> dict:
    top = table.head(N_EXTREMES)
    bottom = table.tail(N_EXTREMES)
    picked = set(top["country"]) | set(bottom["country"])
    middle = table[table["country"].isin(HIGHLIGHT) & ~table["country"].isin(picked)]
    return {"top": to_records(top), "middle": to_records(middle), "bottom": to_records(bottom)}


def verify(data: dict) -> None:
    """Re-read the raw CSVs and compare every shown value and rank."""
    checked = 0
    for year in YEARS:
        raw = pd.read_csv(DATA_DIR / f"{year}.csv")
        c_col, t_col = first_existing(raw, COUNTRY_COLS), first_existing(raw, TRUST_COLS)
        names = raw[c_col].str.strip()
        values = pd.to_numeric(raw[t_col], errors="coerce")
        lookup = dict(zip(names, values))
        all_values = values.dropna()

        for group in ("top", "middle", "bottom"):
            for rec in data[str(year)][group]:
                raw_value = lookup.get(rec["country"])
                if raw_value is None or pd.isna(raw_value) or abs(raw_value - rec["value"]) > 1e-12:
                    raise ValueError(f"{year} {rec['country']}: page value {rec['value']} != file value {raw_value}")
                expected_rank = int((all_values > raw_value).sum()) + 1
                if expected_rank != rec["rank"]:
                    raise ValueError(f"{year} {rec['country']}: page rank {rec['rank']} != expected {expected_rank}")
                checked += 1
    print(f"Verified: all {checked} rows on the page match the CSV files.")


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trust in Government - Departures</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600&family=Roboto+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
  :root {
    --bg: #100e0c;
    --board: #1a1714;
    --edge: #2f2a24;
    --cream: #f4ead3;
    --amber: #ffc24d;
    --brass: #c9a24b;
    --muted: #8d836f;
    --green: #5be08a;
    --red: #ff6b5e;
    --tw: clamp(11px, 2.2vw, 22px);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    min-height: 100vh; background: var(--bg); color: var(--cream);
    font-family: "Oswald", "Arial Narrow", sans-serif;
    padding: 40px 20px 70px;
  }
  .station { max-width: 980px; margin: 0 auto; }

  /* ---------- header ---------- */
  .sign { text-align: center; margin-bottom: 30px; }
  .title-tiles { display: inline-flex; gap: 3px; flex-wrap: wrap; justify-content: center; }
  .small { color: var(--muted); letter-spacing: .28em; text-transform: uppercase; font-size: 13px; margin-top: 14px; }

  .picker { display: flex; justify-content: center; align-items: center; gap: 10px; margin-bottom: 30px; flex-wrap: wrap; }
  .picker .lbl { color: var(--muted); letter-spacing: .22em; font-size: 12px; text-transform: uppercase; margin-right: 6px; }
  .picker button {
    all: unset; cursor: pointer; padding: 8px 18px; border-radius: 5px;
    background: #231f1a; border: 2px solid var(--edge); color: var(--cream);
    font: 600 17px "Oswald", sans-serif; letter-spacing: .08em;
    transition: transform .12s, background .2s, color .2s, border-color .2s;
  }
  .picker button:hover { transform: translateY(-2px); border-color: var(--brass); }
  .picker button.active { background: var(--amber); color: #1b1305; border-color: var(--amber); box-shadow: 0 0 18px rgba(255,194,77,.35); }
  .picker button:focus-visible { outline: 2px solid var(--green); outline-offset: 3px; }

  /* ---------- boards ---------- */
  .board {
    position: relative; background: var(--board); border: 3px solid var(--edge);
    border-radius: 16px; padding: 26px 26px 20px; margin-bottom: 26px; overflow-x: auto;
  }
  .board::before, .board::after {            /* little brass screws */
    content: ""; position: absolute; top: 10px; width: 8px; height: 8px; border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, #e8cf8c, #8a6d2b);
  }
  .board::before { left: 12px; } .board::after { right: 12px; }

  .plate {
    display: inline-flex; align-items: center; gap: 10px; margin-bottom: 18px;
    background: var(--brass); color: #1b1405; padding: 5px 16px 5px 12px; border-radius: 4px;
    font-weight: 600; letter-spacing: .16em; text-transform: uppercase; font-size: 15px;
  }
  .lamp { width: 11px; height: 11px; border-radius: 50%; background: var(--c); box-shadow: 0 0 10px var(--c), inset 0 0 3px rgba(255,255,255,.6); }

  .line { display: flex; align-items: center; gap: calc(var(--tw) * 1.1); padding: 7px 8px; border-radius: 8px; width: max-content; }
  .line.head { padding-bottom: 6px; }
  .line.head span { color: var(--muted); font-size: 12px; letter-spacing: .2em; text-transform: uppercase; }
  .group { display: inline-flex; gap: 3px; }
  .rankcol { width: calc(var(--tw) * 3.8 + 6px); }
  .countrycol { width: calc(var(--tw) * 1.15 * __CTILES__ + 3px * (__CTILES__ - 1)); }
  .valuecol { width: calc(var(--tw) * 1.15 * 5 + 12px); }

  .line.hl { background: rgba(255, 194, 77, .10); box-shadow: inset 4px 0 0 var(--amber); }
  .line.hl .tile { color: var(--amber); }

  /* ---------- flip tiles ---------- */
  .tile {
    width: calc(var(--tw) * 1.15); height: calc(var(--tw) * 1.75);
    display: grid; place-items: center; border-radius: 4px;
    font: 700 calc(var(--tw) * 1.2) "Roboto Mono", ui-monospace, Menlo, monospace;
    color: var(--cream); user-select: none;
    background: linear-gradient(#2a2520 0 48%, #0c0a08 48% 52%, #221e19 52% 100%);
    box-shadow: 0 2px 4px rgba(0,0,0,.55);
  }
  .tile.big { width: calc(var(--tw) * 1.55); height: calc(var(--tw) * 2.3); font-size: calc(var(--tw) * 1.7); color: var(--amber); }
  .tile.gap { background: none; box-shadow: none; width: calc(var(--tw) * .9); }

  footer { margin-top: 10px; color: var(--muted); font-size: 14px; line-height: 1.7; letter-spacing: .03em; font-family: "Roboto Mono", ui-monospace, monospace; }
  footer b { color: var(--cream); font-weight: 700; }
  footer p { margin-bottom: 8px; }
</style>
</head>
<body>
<div class="station">
  <div class="sign">
    <div class="title-tiles" id="title"></div>
    <div class="small">Departures &middot; World Happiness Report 2015&ndash;2019</div>
  </div>

  <div class="picker" id="picker"><span class="lbl">Select year</span></div>

  <section class="board" id="board-top">
    <div class="plate"><span class="lamp" style="--c:var(--green)"></span>Most trusted</div>
    <div class="line head"><span class="rankcol">Rank</span><span class="countrycol">Country</span><span class="valuecol">Index</span></div>
    <div class="rows"></div>
  </section>

  <section class="board" id="board-middle">
    <div class="plate"><span class="lamp" style="--c:var(--amber)"></span>Lithuania &amp; Latvia</div>
    <div class="line head"><span class="rankcol">Rank</span><span class="countrycol">Country</span><span class="valuecol">Index</span></div>
    <div class="rows"></div>
  </section>

  <section class="board" id="board-bottom">
    <div class="plate"><span class="lamp" style="--c:var(--red)"></span>Least trusted</div>
    <div class="line head"><span class="rankcol">Rank</span><span class="countrycol">Country</span><span class="valuecol">Index</span></div>
    <div class="rows"></div>
  </section>

  <footer id="notes"></footer>
</div>

<script>
const DATA = __DATA__;
const META = __META__;
const CTILES = __CTILES__;
const years = Object.keys(DATA).sort();
const CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
const reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let current = null;

function makeTiles(container, n, extraClass) {
  container.innerHTML = "";
  const tiles = [];
  for (let i = 0; i < n; i++) {
    const t = document.createElement("span");
    t.className = "tile" + (extraClass ? " " + extraClass : "");
    t.textContent = " ";
    container.appendChild(t);
    tiles.push(t);
  }
  return tiles;
}

function setTile(tile, ch, delay) {
  const target = ch === " " ? "\u00a0" : ch;
  if (tile.dataset.ch === ch) return;
  tile.dataset.ch = ch;
  if (reduce) { tile.textContent = target; return; }
  const steps = ch === " " ? 2 : 3 + Math.floor(Math.random() * 4);
  let i = 0;
  setTimeout(function tick() {
    const last = i === steps;
    tile.textContent = last ? target : CHARS[Math.floor(Math.random() * CHARS.length)];
    tile.animate(
      [{ transform: "rotateX(85deg)" }, { transform: "rotateX(0deg)" }],
      { duration: 110, easing: "ease-out" }
    );
    i++;
    if (!last) setTimeout(tick, 55);
  }, delay);
}

function writeText(tiles, text, baseDelay) {
  const chars = text.toUpperCase().padEnd(tiles.length, " ").slice(0, tiles.length).split("");
  chars.forEach((ch, i) => setTile(tiles[i], ch, baseDelay + i * 14));
}

/* title */
const titleEl = document.getElementById("title");
const titleTiles = makeTiles(titleEl, "TRUST IN GOVERNMENT".length, "big");
titleTiles.forEach((t, i) => { if ("TRUST IN GOVERNMENT"[i] === " ") t.classList.add("gap"); });
setTimeout(() => writeText(titleTiles, "TRUST IN GOVERNMENT", 0), 150);

/* boards: build the line elements once, reuse them when the year changes */
const boards = {};
["top", "middle", "bottom"].forEach(name => {
  boards[name] = { section: document.getElementById("board-" + name),
                   rowsEl: document.querySelector("#board-" + name + " .rows"), lines: [] };
});

function ensureLines(board, n) {
  while (board.lines.length < n) {
    const line = document.createElement("div");
    line.className = "line";
    const r = document.createElement("div"); r.className = "group rankcol";
    const c = document.createElement("div"); c.className = "group countrycol";
    const v = document.createElement("div"); v.className = "group valuecol";
    line.append(r, c, v);
    board.rowsEl.appendChild(line);
    board.lines.push({ el: line, rank: makeTiles(r, 3), country: makeTiles(c, CTILES), value: makeTiles(v, 5) });
  }
  board.lines.forEach((l, i) => { l.el.style.display = i < n ? "flex" : "none"; });
}

function show(y) {
  current = y;
  [...document.querySelectorAll("#picker button")].forEach(b => b.classList.toggle("active", b.textContent === y));
  let rowNo = 0;
  ["top", "middle", "bottom"].forEach(name => {
    const board = boards[name];
    const recs = DATA[y][name];
    board.section.style.display = recs.length ? "block" : "none";
    ensureLines(board, recs.length);
    recs.forEach((rec, i) => {
      const line = board.lines[i];
      line.el.classList.toggle("hl", rec.hl);
      const d = rowNo * 70;
      writeText(line.rank, String(rec.rank).padStart(3, " "), d);
      writeText(line.country, rec.country, d);
      writeText(line.value, rec.value.toFixed(3), d);
      rowNo++;
    });
  });

  const m = META[y];
  let html = `<p><b>${y}</b> &middot; ${m.ranked} countries ranked on the column &ldquo;${m.column}&rdquo; from ${y}.csv.</p>`;
  if (m.missing.length) html += `<p>No value in the file for ${m.missing.join(", ")} &mdash; not ranked.</p>`;
  html += `<p>Index = the value in that column (higher = more trust). Rank 1 = most trusted; tied countries share a rank. Use &larr; &rarr; to change year.</p>`;
  document.getElementById("notes").innerHTML = html;
}

const picker = document.getElementById("picker");
years.forEach(y => {
  const b = document.createElement("button");
  b.textContent = y;
  b.onclick = () => show(y);
  picker.appendChild(b);
});

document.addEventListener("keydown", e => {
  const i = years.indexOf(current);
  if (e.key === "ArrowRight" && i < years.length - 1) show(years[i + 1]);
  if (e.key === "ArrowLeft" && i > 0) show(years[i - 1]);
});

show(years[0]);
</script>
</body>
</html>
"""


def main() -> None:
    tables, meta, data = {}, {}, {}
    for y in YEARS:
        tables[y], meta[str(y)] = load_year(y)
        data[str(y)] = build_year(tables[y])

    verify(data)  # stops here if anything on the page differs from the files

    longest = max(len(r["country"]) for d in data.values() for g in d.values() for r in g)
    html = (
        HTML.replace("__DATA__", json.dumps(data))
        .replace("__META__", json.dumps(meta))
        .replace("__CTILES__", str(longest))
    )
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Saved: {OUTPUT_HTML}")
    webbrowser.open(OUTPUT_HTML.as_uri())


if __name__ == "__main__":
    main()