"""Render the reviewed Czech three-page report from the formal CRA measurements."""
from html import escape
from statistics import mean

from quality import SIZES
from cra_review import count, number
from results import PROFILES, lines, read, table

CSS = """
@page {size:A4; margin:15mm 16mm 13mm}
* {box-sizing:border-box}
body {font:10.25pt/1.35 Arial,sans-serif; color:#192e43; margin:0}
section {break-after:page; position:relative; min-height:267mm}
section:last-child {break-after:auto}
header,footer {display:flex; justify-content:space-between; color:#446075;
  font-size:8.5pt; letter-spacing:.25pt; font-weight:bold}
header {border-bottom:1.6pt solid #107368; padding-bottom:2.4mm}
footer {position:absolute; bottom:0; width:100%; padding-top:2mm; border-top:1px solid #c9d6db}
h1 {font-size:22.5pt; line-height:1.13; letter-spacing:-.55pt; margin:5mm 0 3mm}
h2 {font-size:12.4pt; color:#086357; margin:4mm 0 1.4mm}
p {margin:1.6mm 0 2.2mm}
aside {font-weight:bold; padding:3mm 3.5mm; border-left:3pt solid #08786d;
  background:#e9f5f2; color:#10463e; margin:3mm 0}
table {border-collapse:collapse; width:100%; font-size:9pt; font-variant-numeric:tabular-nums}
td,th {padding:1.16mm 1.65mm; text-align:right; border-bottom:.6pt solid #d5e0e5}
td:first-child,th:first-child {text-align:left}
th {background:#e5edf1; color:#173850}
small {display:block; font-size:8.75pt; line-height:1.32; color:#435c6e; margin:1.8mm 0}
.matrix td,.matrix th {padding:.53mm 1.1mm}
.matrix tr:nth-child(4n+1) td {border-top:1.3pt solid #7899a4}
.matrix tr:nth-child(8n+5) td,.matrix tr:nth-child(8n+6) td,
.matrix tr:nth-child(8n+7) td,.matrix tr:nth-child(8n+8) td {background:#f2f6f7}
code {font:8.5pt monospace}
"""


def page(index, title, body, notes):
    return f"""<header><span>ČESKÉ RADIOKOMUNIKACE &nbsp; / &nbsp; LLM A AI</span>
    <span>{escape(notes['author'])} &nbsp; · &nbsp; {escape(notes['date'])}</span></header>
    <h1>{title}</h1>{body}
    <footer><span>TLP CRA: AMBER &nbsp; · &nbsp; Qwen3.6-35B-A3B &nbsp; / &nbsp; NVIDIA L40S</span>
    <span>{index} / 3</span></footer>"""


def slowest(row, expected):
    rates = row["session_decode_tps"]
    return min(rates.values()) if len(rates) == expected else None


def deployment(run, evidence, info, notes):
    mem = info["memory"]
    kv = mem["attention_gib_at_16400"]
    capacity = info["capacity"]["highest_passing"]
    decision = (f"V profilu B služba zvládne bez újmy M = {capacity} souběžných relací. "
                "U nejméně 95 % požadavků přišel první token do 2 s. Každá relace dosáhla alespoň 15 tok/s."
                if capacity else "Žádná z testovaných úrovní zátěže nesplnila oba cíle profilu B.")
    if notes.get("tuning"):
        steady = notes["tuning"]["steady"]
        decision += (f" Po optimalizaci se při trvalé zátěži 20 relací podařilo splnit cíl pro latenci "
                     f"(p95 {number(steady['p95_s'])} s), ale medián rychlosti byl jen {number(steady['median_tps'])} tok/s.")
    chat = []
    summaries = [evidence["performance"][f"profile-a-{k}"] for k in ("single", "paired", "prose", "200")]
    capped = sum(row["statuses"].get("length", 0) for row in summaries[:-1])
    rejected = sum(row["statuses"].get("rejected", 0) for row in summaries)
    gpu = max(row["peak_gpu_pct"] for row in summaries)
    peak_kv = max(row["peak_kv"] for row in summaries)
    driver = {p["name"]: p["version"] for p in read(run / "driver-packages.json")}
    for key, name in (("prose", "Volný text"), ("single", "Výpočty"), ("paired", "Dvojice"),
                      ("200", "Dvojice, fixně 200")):
        task = f"profile-a-{key}"
        row = evidence["performance"][task]
        rows = lines(run / task / "requests.jsonl")
        lengths = [r["output_tokens"] for r in rows]
        inputs = [r["prompt_tokens"] for r in rows]
        chat.append([name, row["n"], f"{min(inputs)}–{max(inputs)}", f"{min(lengths)}–{max(lengths)}",
                     number(1000 * row["ttft_median"], 1), number(1000 * row["ttft_p95"], 1),
                     number(slowest(row, 1), 1), number(row["aggregate_output_tps"], 1),
                     row["statuses"].get("length", 0)])
    selection = "" if notes.get("tuning") else escape(notes["decision"])
    body = f"""<aside>{decision} {selection}</aside>
    <h2>Proč Qwen3.6-35B-A3B se 4bitovou kvantizací AWQ</h2>
    <p>{escape(notes['model_choice'])}</p>
    <p>vLLM {escape(driver['vllm'])} používá FlashInfer pro attention a Marlin pro váhy AWQ. Aktivace a KV cache jsou v BF16,
    <code>thinking</code> je vypnutý. Na API kompatibilním s OpenAI jsem ověřil volání <code>get_ticket_status</code> pro TEST-101.
    Po simulované odpovědi nástroje model vrátil JSON se třemi požadovanými poli a stavem „In Review“.</p>
    <p>{escape(notes['weight_fit'])}</p>
    <small>Parametry spuštění a postup reprodukce najdete v README.md v archivu v části „Nové měření na GPU“.</small>
    <h2>Využití VRAM při zapnuté funkci prefix caching</h2>"""
    body += table(["VRAM", "Váhy", "KV cache a stav SSM", "Režie", "Max. využití", "Volná VRAM"],
                  [["GiB", *[number(mem[k]) for k in ("weights_gib", "cache_gib",
                             "residual_at_peak_gib", "peak_gib", "free_at_peak_gib")]]])
    body += f"""<p>KV cache pro <b>full attention</b> vyžaduje {count(mem['attention_bytes_per_token'])} B na token
    ({notes['n_full']} vrstev × {notes['n_kv']} KV heads × 2 vektory (K a V) × {notes['head_dim']} čísel × 2 B).
    Pro 16 000 vstupních a 400 výstupních tokenů je to {number(kv['1'])} GiB na relaci a {number(kv['20'])} GiB pro 20 relací.
    Stav vrstev s <b>linear attention</b> (SSM) zabere nejméně {notes['states']} GiB
    ({notes['recurrent']} vrstev × 20 relací × {notes['page']} B) plus mezistavy a zarovnání bloků.</p>
    <p>{escape(notes['vram'])}</p>
    <small>Z {number(mem['total_gib'])} GiB zabraly současné starty až {number(mem['sweep_peak_gib'])} GiB, trvalá zátěž {number(mem['full_load_peak_gib'])} GiB.
    Od maxima jsem odečetl váhy a rezervaci pro KV cache a stav SSM. Vzorkování nvidia-smi po 1 s může minout krátké špičky.</small>
    <h2>Profil A · jeden uživatel v chatu (prefix caching)</h2>"""
    body += table(["České dotazy", "Počet", "Vstup", "Výstup", "p50 ms", "p95 ms", "Decode", "Celkem", "Limit"], chat)
    body += f"""<small>Délky jsou v tokenech. TTFT (time to first token) měřím od odeslání požadavku do prvního tokenu. Uvádím medián (p50) a 95. percentil (p95).
    Decode je rychlost generování, Celkem je propustnost včetně čekání na první token. Obojí v tok/s.
    Samostatná sada pro chat chyběla, proto jsem použil dotazy z české sady. Každý požadavek začínal s prázdnou historií.
    Na limit 400 tokenů narazilo {capped} odpovědí. Poslední test měl pevnou délku 200 tokenů.
    Počet odmítnutí byl {rejected}. Využití GPU dosáhlo {gpu:g} %, využití KV cache {number(peak_kv*100,3)} %.</small>"""
    return page(1, "Kolik relací zvládne jedna L40S?", body, notes)


def tuning_table(t):
    steady = t["steady"]
    rows = []
    for label, state, r in (
        ("Všech 20 najednou", "FP32", t["batch"]),
        ("Najednou, 3 měření", "FP16", t["medians"]),
        ("Odstup 350 ms", "FP32", t["paced"]),
        ("Trvalá zátěž", "FP16", steady),
    ):
        rows.append([label, state, number(r["p95_s"]), number(r["min_tps"]),
                     number(r.get("quality_pct"))])
    return ("<div class=matrix><h2>20 relací · prefix caching a 4 096 tokenů na batch</h2>"
            + table(["Příchod požadavků", "SSM state", "TTFT p95 (s)", "Min. tok/s", "Skóre %"], rows)
            + f"""<small>SSM state je stav vrstev s linear attention. U tří měření uvádím mediány. Kvalitu jsem měřil zvlášť.
            Kdyby odstup 350 ms vynutila gateway, p95 včetně fronty by byl {number(t['paced']['queued_p95_s'])} s.
            Při trvalé zátěži každou relaci hned nahradila další. Za 10 minut začalo i skončilo {steady['sessions']} relací.
            Všechny vrátily správný kód. Nejrychlejší dosáhla {number(steady['max_tps'])} tok/s.</small></div>""")


def performance_page(evidence, info, notes):
    perf = evidence["performance"]
    rows = []
    for profile in PROFILES:
        for n in (1, 5, 10, 20):
            row = perf[f"{profile}-agent-{n}"]
            status = row["statuses"]
            errors = row["n"] - status.get("stop", 0) - status.get("length", 0)
            rows.append([profile if n == 1 else "", n, number(row["ttft_median"]),
                         number(row["ttft_p95"]), number(slowest(row, n)),
                         number(row["aggregate_output_tps"], 1), number(row["peak_gpu_pct"], 0),
                         number(row["peak_kv"] * 100, 1), f"{row['recall_pass']}/{n}",
                         f"{status.get('length', 0)}/{errors}"])
    body = """<p>Agenti začínají současně se stejným system promptem a popisem nástrojů. Generátor sám vloží pět výstupů
    nástroje s logy CRA. V šestém kroku agent vrací kód z druhého kroku. Volbu nástroje proto ověřuji zvlášť
    na ticketu TEST-101 a v sadě BFCL.</p>
    <p>Všechny varianty používají KV cache. <b>baseline</b> má limit 88 % VRAM, kontext 32 768 tokenů,
    32 sekvencí a chunked prefill (8 192 tokenů na batch). Měním vždy jednu volbu. Jen <b>prefix</b> zapíná
    prefix caching pro opětovné využití KV cache při shodném začátku požadavků.
    <b>slots8</b> povoluje 8 sekvencí a <b>prefill2k</b> omezuje batch na 2 048 tokenů.</p>
    <div class="matrix">"""
    body += table(["Varianta", "Relací", "p50 s", "p95 s", "Min. tok/s", "Σ tok/s", "GPU %", "KV cache %", "Kód", "Limit/chyby"], rows)
    body += f"""</div><small>p50 a p95 udávají TTFT včetně fronty. Min. je rychlost nejpomalejší relace, Σ je celková propustnost.
    U GPU a KV cache uvádím maximální využití. Kód udává podíl správných odpovědí v šestém kroku. Limit/chyby uvádí počet zkrácení při 400 tokenech a počet chyb včetně odmítnutí.
    Pro M vyžaduji správné kódy, žádné chyby ani zkrácení.</small>
    <p>{escape(notes['bottleneck'])}</p>"""
    if notes.get("tuning"):
        body += tuning_table(notes["tuning"])
    else:
        body += f"<p>{escape(notes['tradeoffs'])}</p><aside>{escape(notes['path_to_20'])}</aside>"
    return page(2, "Profil B · šest kroků s rostoucím kontextem", body, notes)


def quality_page(run, evidence, info, notes):
    refs = evidence["references"]
    baseline = mean(mean(r.values()) for r in refs)
    rows = []
    for i, ref in enumerate(refs, 1):
        rows.append([f"baseline {i}", *[number(ref[k]) for k in SIZES], number(mean(ref.values())), "—"])
    for key in (*PROFILES[1:], "loaded20"):
        q = evidence["quality"][key]
        rows.append([key if key != "loaded20" else "prefix + 20", *[number(q["scores"][k]) for k in SIZES],
                     number(q["mean"]), number(q["mean_delta"])])
    overlap = evidence["overlap"]["seconds_by_active_sessions"]
    coverage = 100 * overlap.get(20, 0) / sum(overlap.values())
    errors = sum(s["errors"] for f in (run / "quality").glob("*.json") for s in read(f)["sets"].values())
    body = f"""<p>Skript CRA vyhodnotil vždy stejných 320 úloh ve stejném pořadí, po jedné
    (temperature 0, seed 42). Průměr tří měření baseline byl {number(baseline)} %.
    Oproti baseline smí celkové skóre klesnout nejvýše o 4 procentní body a skóre každé sady nejvýše o 10 bodů.</p>"""
    body += "<h2>Jak se mění kvalita odpovědí při zátěži</h2>"
    body += table(["Varianta", "GSM8K", "IFEval", "BFCL", "Kontext", "Čeština", "Průměr", "Δ p. b."], rows)
    body += f"""<small>Skóre v %. Sady mají stejnou váhu. IFEval měří podíl splněných instrukcí. Δ je rozdíl proti průměru baseline.
    Počet chyb API v sedmi testech byl {errors}. V řádku „prefix + 20“ běželo souběžně s testem kvality
    všech 20 agentních relací po {number(coverage)} % času.</small>
    <p>{escape(notes['quality'])}</p><aside>{escape(notes['sustained'])}</aside>
    <h2>Návrh pro 20 a 100 souběžných relací</h2><p>{escape(notes['scale'])}</p>
    <h2>Zabezpečení API přes LiteLLM Gateway · bonus</h2>
    <p>{escape(notes.get('gateway_summary', notes['gateway']))}</p>
    <p>{escape(notes['protection'])}</p>
    <p>{escape(notes.get('extraction', notes['overhead']))}</p>
    <small>{escape(notes['limits'])}</small>"""
    return page(3, "Kvalita odpovědí a provozní omezení", body, notes)


def report(run, evidence, info, notes):
    if info["reference"] or not (info["tool_ok"] and info["final_ok"]):
        raise ValueError("A completed deployment and successful ticket check are required")
    if info["revision"] != notes["revision"] or info["profile"] != notes["profile"]:
        raise ValueError("Review notes refer to a different launch")
    css = CSS
    capacity = info["capacity"]["highest_passing"]
    if capacity:
        index = 4 * PROFILES.index(info["profile"]) + (1, 5, 10, 20).index(capacity) + 1
        css += (f".matrix tr:nth-child({index}) td "
                "{background:#d7eee8; font-weight:bold; color:#10463e}")
    return [deployment(run, evidence, info, notes), performance_page(evidence, info, notes),
            quality_page(run, evidence, info, notes)], css
