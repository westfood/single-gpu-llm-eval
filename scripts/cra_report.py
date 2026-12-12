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
.matrix td,.matrix th {padding:1mm 1.1mm}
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
    decision = (f"Při cílech p95 latence prvního tokenu ≤ 2 s a alespoň 15 tokenů/s "
                f"na uživatele zvládne služba v profilu B bez újmy M = {capacity} relací."
                if capacity else "Žádná testovaná souběžnost nesplnila všechna kritéria profilu B.")
    chat = []
    summaries = [evidence["performance"][f"profile-a-{k}"] for k in ("single", "paired", "prose", "200")]
    capped = sum(row["statuses"].get("length", 0) for row in summaries[:-1])
    rejected = sum(row["statuses"].get("rejected", 0) for row in summaries)
    gpu = max(row["peak_gpu_pct"] for row in summaries)
    peak_kv = max(row["peak_kv"] for row in summaries)
    driver = {p["name"]: p["version"] for p in read(run / "driver-packages.json")}
    url = read(run / "quality/baseline-1.json")["url_host"]
    for key, name in (("prose", "Souvislý text"), ("single", "Výpočty"), ("paired", "Dvojice"),
                      ("200", "Dvojice, pevná délka")):
        task = f"profile-a-{key}"
        row = evidence["performance"][task]
        rows = lines(run / task / "requests.jsonl")
        lengths = [r["output_tokens"] for r in rows]
        inputs = [r["prompt_tokens"] for r in rows]
        chat.append([name, row["n"], f"{min(inputs)}–{max(inputs)}", f"{min(lengths)}–{max(lengths)}",
                     number(1000 * row["ttft_median"], 1), number(1000 * row["ttft_p95"], 1),
                     number(slowest(row, 1), 1), number(row["aggregate_output_tps"], 1),
                     row["statuses"].get("length", 0)])
    body = f"""<aside>{decision} {escape(notes['decision'])}</aside>
    <h2>Volba modelu a provoz</h2>
    <p>{escape(notes['model_choice'])}</p>
    <p>Server používá vLLM {escape(driver['vllm'])} a FlashInfer. Uvažování je vypnuté, aktivace a KV cache jsou v BF16.
    API kompatibilní s OpenAI běží na {escape(url)}/v1. Ověřil jsem volání
    <code>get_ticket_status</code> pro TEST-101 i výsledný JSON se třemi klíči a stavem
    „In Review“ po vložení odpovědi nástroje. Pro druhý tah jsem zapnul režim JSON.</p>
    <h2>Rozpočet paměti vybrané konfigurace</h2>"""
    body += table(["Paměť GPU", "Váhy", "Fond cache", "Režie", "Špička", "Rezerva"],
                  [["GiB", *[number(mem[k]) for k in ("weights_gib", "cache_gib",
                             "residual_at_peak_gib", "peak_gib", "free_at_peak_gib")]]])
    body += f"""<p>Plná pozornost potřebuje {notes['n_full']} vrstev × 2 (K, V) × {notes['n_kv']} hlavy × {notes['head_dim']} × 2 B
    = {count(mem['attention_bytes_per_token'])} B/token. Pro 16 000 vstupních a 400 výstupních tokenů vychází {number(kv['1'])} GiB
    na relaci a {number(kv['20'])} GiB na dvacet. Rekurentní vrstvy přidají přibližně
    {notes['states']} GiB pro jeden stav každé z 20 relací ({notes['recurrent']} × 20 × {notes['page']} B). Obě složky čerpají
    z fondu, který zahrnuje i zarovnání bloků a další uložené stavy.</p>
    <p>{escape(notes['vram'])}</p><p>{escape(notes['weight_fit'])}</p>
    <small>Celkem {number(mem['total_gib'])} GiB. Váhy a fond uvádí vLLM. Špička je maximum z měření
    nvidia-smi po sekundě v samostatných bězích B. Režie je zbytek po odečtení vah a fondu.
    Krátké špičky mohou vzorkování uniknout.</small>
    <h2>Profil A · jeden uživatel se zapnutou cache prefixů</h2>"""
    body += table(["České dotazy", "Počet", "Vstup", "Výstup", "p50 ms", "p95 ms", "tok/s", "Celkem", "Limit"], chat)
    body += f"""<small>Rozsahy jsou v tokenech. Časy měří první výstup, rychlosti generování a celý běh jsou v tok/s.
    Samostatné chatové vstupy chyběly, proto jsem použil dotazy z české sady v nových konverzacích.
    Na limitu 400 tokenů skončilo {capped} odpovědí. Poslední řádek vynucuje 200 tokenů.
    Odmítnutí {rejected}, špička GPU {gpu:g} %, špička KV {number(peak_kv*100,3)} %.</small>"""
    return page(1, "Kolik relací zvládne jedna L40S?", body, notes)


def performance_page(evidence, info, notes):
    perf = evidence["performance"]
    rows = []
    for profile in PROFILES:
        for n in (1, 5, 10, 20):
            row = perf[f"{profile}-agent-{n}"]
            status = row["statuses"]
            errors = row["n"] - status.get("stop", 0) - status.get("length", 0)
            rows.append([profile if n == 1 else "", n, number(row["ttft_median"]),
                         number(row["ttft_p95"]), number(slowest(row, n), 1),
                         number(row["aggregate_output_tps"], 1), number(row["peak_gpu_pct"], 0),
                         number(row["peak_kv"] * 100, 1), f"{row['recall_pass']}/{n}",
                         f"{status.get('length', 0)}/{errors}"])
    body = """<p>Všechny relace začínají společně se stejnou systémovou instrukcí a popisem nástroje.
    V pěti krocích vkládám logy generátoru CRA jako výsledky řízených volání nástroje.
    Šestá odpověď musí přesně zopakovat kód z druhého kroku. Samostatnou volbu nástroje ověřují test ticketu a BFCL.</p>
    <p>Výchozí <b>baseline</b> má limit 32 768 tokenů, 32 sekvencí, dávku 8 192 tokenů, dělené
    zpracování vstupu a 88 % paměti pro vLLM. Každá změna je samostatná.
    <b>prefix</b> zapíná sdílení prefixu, <b>slots8</b> omezuje počet sekvencí na osm
    a <b>prefill2k</b> zmenšuje dávku na 2 048 tokenů. Každý běh má vlastní klíč cache.</p>
    <div class="matrix">"""
    body += table(["Nastavení", "Rel.", "p50 s", "p95 s", "Min.", "Celkem", "GPU %", "KV %", "Kód", "Limit/ch."], rows)
    body += f"""</div><small>p50 a p95 měří čas do prvního obsahu včetně fronty ze všech tahů daného běhu
    (p95 podle nejbližšího vyššího pořadí). Min. je rychlost nejpomalejší relace (tokeny API po prvním obsahu dělené součtem časů od něj do konce streamu),
    celkem je propustnost za celý běh, obojí v tok/s. GPU a KV uvádějí maxima. Poslední sloupec
    udává počet odpovědí na limitu 400 tokenů a počet chyb včetně odmítnutí. Pro M musí každý tah skončit přirozeně a všechny kódy souhlasit.</small>
    <h2>Kdy uživatel čeká déle než dvě sekundy</h2><p>{escape(notes['bottleneck'])}</p>
    <p>{escape(notes['tradeoffs'])}</p>
    <aside>{escape(notes['path_to_20'])}</aside>"""
    return page(2, "Profil B · šest kroků s rostoucím kontextem", body, notes)


def quality_page(run, evidence, info, notes):
    refs = evidence["references"]
    baseline = mean(mean(r.values()) for r in refs)
    rows = []
    for i, ref in enumerate(refs, 1):
        rows.append([f"Základ {i}", *[number(ref[k]) for k in SIZES], number(mean(ref.values())), "—"])
    for key in (*PROFILES[1:], "loaded20"):
        q = evidence["quality"][key]
        rows.append([key if key != "loaded20" else "Zátěž 20", *[number(q["scores"][k]) for k in SIZES],
                     number(q["mean"]), number(q["mean_delta"])])
    overlap = evidence["overlap"]["seconds_by_active_sessions"]
    coverage = 100 * overlap.get(20, 0) / sum(overlap.values())
    errors = sum(s["errors"] for f in (run / "quality").glob("*.json") for s in read(f)["sets"].values())
    body = f"""<p>V každém běhu vyhodnotil původní offline skript 320 případů ve stejném pořadí.
    Teplota 0, seed 42, jeden požadavek hodnotitele současně. Referencí je průměr tří běhů
    stejného 35B modelu bez zátěže ({number(baseline)} %). Přípustný pokles je nejvýše
    4 procentní body v průměru a 10 bodů v každé sadě.</p>"""
    body += table(["Běh", "GSM8K", "IFEval", "BFCL", "Kontext", "Čeština", "Průměr", "Δ p. b."], rows)
    body += f"""<small>Úspěšnost v %. IFEval počítá splněné instrukce. Každá sada má v průměru stejnou váhu.
    Počet chyb API v sedmi bězích činil {errors}. Během posledního měření bylo všech 20 relací
    aktivních po {number(coverage)} % času hodnotitele.</small>
    <p>{escape(notes['quality'])}</p><aside>{escape(notes['sustained'])}</aside>
    <h2>Provoz pro 100 uživatelů</h2><p>{escape(notes['scale'])}</p>
    <h2>Bezpečnost brány · bonus</h2>
    <p>{escape(notes['gateway'])}</p><p>{escape(notes['overhead'])}</p>
    <p>{escape(notes['protection'])}</p>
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
