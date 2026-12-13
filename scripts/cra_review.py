"""Generate the qualitative review and defense figures from verified evidence."""
from math import ceil
import re
from statistics import mean

from comparison_weights import CHECKPOINTS
from cra_checks import full_attention_kv_bytes, gateway_metrics, replay_ranges, require
from quality import scores
from results import lines, read


def number(value, digits=2):
    if value is None:
        return "—"
    return f"{value:.{digits}f}".replace(".", ",")


def count(value):
    return f"{value:,}".replace(",", "\u00a0")


def tuning_defense(t, original):
    a, b, paced = t["initial"], t["medians"], t["paced"]
    control, ten = t["batch"], t["paced10"]
    steady, traffic = t["steady"], t["traffic"]
    repeats = "\n".join(
        f"| {i} | {number(r['p95_s'])} s | {number(r['min_tps'])} tok/s | {r['recall']}/20 |"
        for i, r in enumerate(t["bursts"], 1))
    gain = 100 * (1 - b["p95_s"] / original["ttft_p95"])
    return f"""
### Co se změnilo po optimalizaci vLLM?

Váhy modelu zůstaly v AWQ, KV cache v BF16 a limit souběžných sekvencí na 32. Pro 20 souběžných relací jsem nejdřív snížil `max_num_batched_tokens` z 8 192 na 4 096. Tento parametr určuje, kolik tokenů může vLLM zpracovat v jednom kroku plánovače. 95. percentil TTFT klesl na {number(control['p95_s'])} s a nejpomalejší relace dosáhla {number(control['min_tps'])} tok/s.

Pak jsem změnil přesnost, se kterou vLLM ukládá stav vrstev s linear attention (SSM state). Přepínač `--mamba-ssm-cache-dtype float16` změnil FP32 na FP16. První měření dalo p95 TTFT {number(a['p95_s'])} s, minimum {number(a['min_tps'])} tok/s a skóre {number(a['quality_pct'])} %. Pak jsem test se stejným nastavením třikrát zopakoval.

| Opakování | TTFT p95 | Nejnižší rychlost | Správný kód |
|---|---:|---:|---:|
{repeats}

Medián tří hodnot p95 byl {number(b['p95_s'])} s, o {number(gain, 1)} % méně než u původní konfigurace `prefix`. V každém běhu jsem našel nejpomalejší relaci. Medián těchto tří rychlostí byl {number(b['min_tps'])} tok/s. Ani jednou se nepodařilo splnit oba cíle.

Po třetím opakování jsem samostatně změřil kvalitu. Skóre {number(b['quality_pct'])} % se po zaokrouhlení shoduje se skóre na straně 3 reportu. Jde o dvě různá měření. Na straně 3 běžel hodnoticí skript současně s 20 relacemi na původní konfiguraci `prefix`.

### Pomůže, když požadavky nepřijdou všechny najednou?

Při limitu 4 096 tokenů na batch a stavu v FP32 jsem spouštěl relace po 350 ms. Při deseti relacích jsem naměřil p95 TTFT {number(ten['p95_s'])} s a minimum {number(ten['min_tps'])} tok/s. Při dvaceti relacích bylo p95 TTFT {number(paced['p95_s'])} s, ale rychlost se pohybovala jen mezi {number(paced['min_tps'])} a {number(paced['max_tps'])} tok/s.

Záleží na tom, **kdy uživatel požadavek odeslal**. Pokud požadavky přicházejí postupně, uživatelé čekají kratší dobu. Kdyby všech 20 dorazilo najednou a gateway je pouštěla dál po 350 ms, musel bych do TTFT prvního kroku započítat i čekání ve frontě. Po přičtení této prodlevy vychází odhad p95 na {number(paced['queued_p95_s'])} s.

### Co znamená 20 relací při trvalé zátěži?

Po skončení každé relace generátor okamžitě spustil další. Po dobu deseti minut jsem měřil jen provoz agentů s nastavením SSM state v FP16. Všech 20 relací bylo aktivních po {number(traffic['coverage_pct'])} % času. Po {number(traffic['inflight_pct'])} % času čekalo všech 20 klientů na dokončení požadavku.

Včetně začátku a konce testu proběhlo {traffic['sessions']} relací. Pro vyhodnocení jsem vybral {steady['sessions']} relací, které začaly i skončily uvnitř těchto deseti minut. Ve všech {count(steady['turns'])} krocích model dokončil odpověď před limitem a ve všech relacích vrátil správný kód. Při p95 TTFT {number(steady['p95_s'])} s byla rychlost {number(steady['min_tps'])} až {number(steady['max_tps'])} tok/s, s mediánem {number(steady['median_tps'])} tok/s. **Při trvalé zátěži tedy rozhoduje rychlost generování.** Ani nejrychlejší relace nedosáhla požadovaných 15 tok/s.
"""


def int4_comparison(trial, baseline, loaded, tuning, full):
    bursts = trial["bursts"]["prefix"]
    first = trial["confirmation"]
    second = trial["repeat"]
    confirmations = first["bursts"] + second["bursts"]
    timed = second["steady"]
    incomplete = first["window_counts"]
    traffic = trial["full"]
    ref = tuning["steady"]
    gate = trial["gates"]["loaded20"]
    require(trial["burst_capacity"] == 5 and bursts[5]["p95"] <= 2 < bursts[10]["p95"]
            and all(b["recall"] == 20 and not b["caps"] and b["minimum"] < 15 and b["p95"] > 2
                    for b in confirmations)
            and trial["baseline"] < baseline and gate["mean"] < loaded["mean"]
            and gate["accepted"] and min(gate["delta"], key=gate["delta"].get) == "bfcl"
            and first["steady"] is None and len(incomplete["untimed"]) == len(traffic["untimed"]) == 1
            and traffic["untimed"][0][1] == 6 and timed["p95_s"] <= 2 and len(confirmations) == 6
            and timed["users_ge_15"] == 0 and timed["median_tps"] > ref["median_tps"]
            and timed["recall"] < timed["sessions"] and traffic["recall"] < traffic["n"]
            and full["recall_pass"] == full["sessions_attempted"], "Reassess Qwen4 INT4")
    paragraph = (f"Qwen4-35B-A3B INT4 jsem zamítl. Pět relací zvládl, "
                 f"při deseti překročil limit TTFT (p95 {number(bursts[10]['p95'])} s). "
                 f"Při 20 relacích získal na 320 úlohách CRA {number(gate['mean'])} %, zatímco Qwen3.6 získal "
                 f"{number(loaded['mean'])} %. Včetně rozběhu a doběhu Qwen4 vrátil chybný kód v {traffic['n'] - traffic['recall']} z "
                 f"{count(traffic['n'])} relací. Qwen3.6 uspěl ve všech {count(full['sessions_attempted'])} relacích.")
    faq = f"""### Proč jsem zamítl Qwen4 INT4, když generoval o něco rychleji?

Oba modely splnily cíle CRA při pěti souběžných startech. Qwen4 INT4 při deseti dosáhl v nejpomalejší relaci {number(bursts[10]['minimum'])} tok/s, ale p95 TTFT vzrostlo na {number(bursts[10]['p95'])} s. Test s dvaceti souběžnými starty jsem ještě šestkrát zopakoval. Všech {sum(b['recall'] for b in confirmations)} relací vrátilo správný kód, p95 se pohybovalo od {number(min(b['p95'] for b in confirmations))} do {number(max(b['p95'] for b in confirmations))} s. V každém běhu byla nejpomalejší relace pod hranicí 15 tok/s.

| Kvalita na 320 úlohách CRA | Baseline (3 běhy) | Při 20 relacích | Změna v p. b. | Správný kód v souběžné zátěži |
|---|---:|---:|---:|---:|
| Qwen3.6 AWQ | {number(baseline)} % | {number(loaded['mean'])} % | {number(loaded['mean_delta'])} | {count(full['recall_pass'])}/{count(full['sessions_attempted'])} |
| Qwen4 INT4 | {number(trial['baseline'])} % | {number(gate['mean'])} % | {number(gate['mean_delta'])} | {count(traffic['recall'])}/{count(traffic['n'])} |

Oba modely prošly kontrolou kvality vůči vlastní baseline. U Qwen4 nejvíce kleslo skóre BFCL, o {number(-gate['delta']['bfcl'], 0)} bodů. Dal jsem přednost vyššímu skóre Qwen3.6 a přesnému dohledání kódu. Poslední sloupec zahrnuje i rozběh a doběh generátoru. U Qwen4 narazily na limit 400 tokenů celkem {traffic['caps']} odpovědi. U jedné chybné odpovědi klient nezaznamenal první viditelný token. Proto pro tento běh neuvádím souhrnné p95 ani minimální rychlost.

### Co ukázal samostatný desetiminutový test bez hodnotitele?

Po dokončení relace ihned nastoupila další. Počítám jen celé relace uvnitř intervalu. Při prvním měření Qwen4 INT4 vrátil správný kód v {incomplete['recall']} z {incomplete['n']} relací. V jednom kroku chyběl čas prvního tokenu, proto jsem měření zopakoval. V tabulce uvádím opakování s úplným časováním a dřívější optimalizované nastavení Qwen3.6.

| 20 aktivních relací | TTFT p95 | Minimum tok/s | Medián tok/s | Správný kód |
|---|---:|---:|---:|---:|
| Qwen3.6 AWQ | {number(ref['p95_s'])} s | {number(ref['min_tps'])} | {number(ref['median_tps'])} | {ref['recall']}/{ref['sessions']} |
| Qwen4 INT4 | {number(timed['p95_s'])} s | {number(timed['min_tps'])} | {number(timed['median_tps'])} | {timed['recall']}/{timed['sessions']} |

V obou případech se p95 vešlo do dvou sekund. Ani nejrychlejší relace Qwen4 ({number(timed['max_tps'])} tok/s) nedosáhla cíle 15 tok/s. Vyšší medián rychlosti u Qwen4 tedy nezvýšil počet relací splňujících oba cíle.

"""
    return paragraph, faq


def hybrid_comparison(hybrids, baseline, perf, q36_hit, loaded, tuning):
    granite, q4, nano = (hybrids[key] for key in ("granite", "q4", "nano"))
    repeats = granite["confirmation"]["bursts"]
    steady = granite["confirmation"]["steady"]
    require(steady["p95_s"] <= 2 and steady["min_tps"] >= 15
            and steady["recall"] < steady["sessions"] and steady["statuses"].get("length")
            and granite["baseline"] < q4["baseline"] < baseline
            and all(b["recall"] < 20 and b["minimum"] >= 15 and b["p95"] <= 2 for b in repeats),
            "Reassess the model recommendation")
    paragraph = (f"Na 320 úlohách CRA získal Qwen3.6 v průměru ze tří běhů bez zátěže {number(baseline)} %, "
                 f"Qwen4-35B-A3B {number(q4['baseline'])} % a Granite 4.0 H Tiny {number(granite['baseline'])} %. "
                 f"Při 20 relacích splnil Granite oba rychlostní cíle. V desetiminutovém testu ale vrátil správný "
                 f"chybový kód jen v {steady['recall']} z {steady['sessions']} dokončených relací, i když jsem předepsal formát odpovědi. "
                 f"Na limit 400 tokenů narazilo {steady['statuses']['length']} odpovědí.")
    def row(title, item):
        test = item["bursts"][20]
        return (f"| {title} | {number(test['p95'])} s | {number(test['minimum'])} | "
                f"{test['recall']}/20 | {number(item['prefix'])} % |")
    original = perf["prefix-agent-20"]
    confirmation = sum(b["recall"] for b in repeats)
    five, ten, twenty = (q4["bursts"][n] for n in (5, 10, 20))
    require(five["p95"] <= 2 < ten["p95"] and five["minimum"] >= 15
            and twenty["prefix_hit_pct"] < min(ten["prefix_hit_pct"], q36_hit)
            and five["recall"] == 5 and not five["caps"], "Recheck Qwen4 at five and ten sessions")
    alternative, int4_row, cache_note = "", "", ""
    if trial := hybrids.get("int4"):
        paragraph, alternative = int4_comparison(trial, baseline, loaded, tuning, perf["full-load"])
        int4_row = row("Qwen4-35B-A3B INT4", {"bursts": trial["bursts"]["prefix"],
                         "prefix": trial["gates"]["prefix"]["mean"]}) + "\n"
        cache_note = (f"U Qwen4 INT4 zabral model na GPU {number(trial['weights_gib'])} GiB a pro KV cache zbývalo "
                      f"{number(trial['cache_gib'])} GiB. Při stejném nastavení vLLM se zvýšil podíl znovu použitých tokenů "
                      f"při 20 relacích na {number(trial['prefix_hit_pct'],1)} %. Při 20 startech kleslo p95 TTFT z {number(twenty['p95'])} "
                      f"na {number(trial['bursts']['prefix'][20]['p95'])} s. Přesnost KV cache zůstala NVFP4. "
                      "U varianty Avesed používají směrovaní experti 4bitové váhy. Další části modelu si zachovávají vyšší přesnost.")
    faq = f"""{alternative}### Jak dopadly ostatní modely při dvaceti souběžných startech?

Pro každý model uvádím jeden běh se zapnutou funkcí prefix caching. U Qwen3.6 jde o původní konfiguraci s limitem 8 192 tokenů na batch. Poslední sloupec uvádí jeden test kvality bez souběžné zátěže s toutéž konfigurací.

| Model | TTFT p95 | Min. tok/s | Správný kód | Skóre |
|---|---:|---:|---:|---:|
| Qwen3.6-35B-A3B AWQ | {number(original['ttft_p95'])} s | {number(min(original['session_decode_tps'].values()))} | {original['recall_pass']}/20 | {number(hybrids['q36_prefix'])} % |
{int4_row}{row("Qwen4-35B-A3B FP8", q4)}
{row("Nemotron 3 Nano 30B FP8", nano)}
{row("Granite 4.0 H Tiny BF16", granite)}

### Proč jsem nevybral Granite, když splnil oba rychlostní cíle?

U Granite jsem v posledním kroku zapnul ve vLLM structured outputs. Regulární výraz `E-[0-9]{{4}}` určuje pouze tvar odpovědi. Všechny čtyři číslice musí model vyčíst z logu. Při třech dalších souběžných startech dvaceti relací model pokaždé splnil oba cíle pro rychlost, ale správný kód vrátil jen v {confirmation} z 60 relací. Při nepřetržitém provozu bez hodnoticího skriptu jsem započítal jen celé relace uvnitř desetiminutového intervalu. TTFT p95 bylo {number(steady['p95_s'])} s a nejpomalejší relace dosáhla {number(steady['min_tps'])} tok/s. Správný kód vrátil jen v {steady['recall']} z {steady['sessions']} relací. Na limit 400 tokenů narazilo {steady['statuses']['length']} odpovědí.

### Co se změnilo po přechodu z Qwen4 FP8 na INT4?

V konfiguraci Qwen4 má {q4['layers'].count('linear_attention')} vrstev označení `linear_attention` a dalších {q4['layers'].count('full_attention')} označení `full_attention`. Při pěti relacích splnil Qwen4 FP8 oba cíle CRA s TTFT p95 {number(five['p95'])} s a minimem {number(five['minimum'])} tok/s. Už při deseti relacích stouplo p95 na {number(ten['p95'])} s.

U Qwen4 FP8 klesl podíl tokenů, pro které vLLM díky funkci prefix caching znovu využil KV cache, z {number(ten['prefix_hit_pct'],1)} % při deseti relacích na {number(twenty['prefix_hit_pct'],1)} % při dvaceti. U Qwen3.6 byl při dvaceti relacích {number(q36_hit,1)} %. Qwen4 FP8 proto musel znovu zpracovat mnohem větší část historie. To může vysvětlit část rozdílu v TTFT.

{cache_note}

Porovnávám konkrétní nasazení. Liší se i revize vah a nastavení serverů. Stejné logy se po tokenizaci liší délkou. Qwen4 běžel na vLLM `{q4['engine']}` s NVFP4 KV cache, ostatní tři modely v tabulce na vLLM {granite['engine']}. U Nemotronu mám pouze jeden platný test kvality bez zátěže. Pokles kvality pod zátěží hodnotím vždy vůči vlastní baseline daného modelu.

"""
    return paragraph, faq


def review(run, evidence, info, tuning=None, hybrids=None):
    perf = evidence["performance"]
    p = info["profile"]
    cap = info["capacity"]
    n = cap["highest_passing"]
    require(n and p == "prefix" and n < 20, "Reassess the operating point before publishing")
    higher = next(k for k in (1, 5, 10, 20) if k > n)
    selected, burst, many = [perf[f"{p}-agent-{k}"] for k in (n, higher, 20)]
    base = perf[f"baseline-agent-{n}"]
    first = next((i for i, step in base["by_step"].items()
                  if step["ttft_p95"] > cap["limit_ttft_seconds"]), None)
    require(first and burst["by_step"][1]["ttft_p95"] > cap["limit_ttft_seconds"]
            and many["peak_waiting"] > 0 and many["peak_kv"] < 1,
            "Reassess the measured bottleneck")
    counter = read(run / f"{p}-agent-20/summary.json")["prefix_counter_delta"]
    hit = 100 * counter["prefix_cache_hits_total"] / counter["prefix_cache_queries_total"]
    full = perf["full-load"]
    rates = list(full["session_decode_tps"].values())
    require(len(rates) == full["sessions_attempted"] == full["recall_attempted"]
            and full["timed_turns"] == full["n"], "Incomplete sustained rates")
    below = sum(v < cap["min_per_user_tps"] for v in rates)
    overlap = evidence["overlap"]
    def fraction(key):
        times = overlap[key]
        return number(100 * times[20] / sum(times.values()))
    session_pct = fraction("seconds_by_active_sessions")
    request_pct = fraction("seconds_by_active_requests")
    quality = evidence["quality"]
    loaded = quality["loaded20"]
    audit = replay_ranges(run, evidence)
    worst = list(audit["worst"].values())
    require(all(v["accepted"] for v in quality.values())
            and all(v["mean"] >= -4 and v["suite"] >= -10 for v in worst),
            "Reassess the quality tradeoff, including replay uncertainty")
    changes = ", ".join(f"{k} {v}/{audit['passes']}" for k, v in audit["changes"].items())
    baseline = mean(mean(r.values()) for r in evidence["references"])
    bonus = run / "bonus"
    live = read(bonus / "live/overhead.json")
    ids = [r["case"] for r in live["requests"][::2]]
    gw = gateway_metrics(read(bonus / "cpu.json"), live, p, ids)
    proof_note = ""
    if (run / "recall/q4/proof.json").exists():
        from cra_evidence import LEVELS
        checks = []
        for model in ("q36", "q4"):
            final = [r for level in LEVELS for r in lines(run / f"recall/{model}/prefix-agent-{level}/requests.jsonl")
                     if r["step"] == 6]
            require(len(final) == sum(LEVELS) and all("final_answer" in r for r in final), "Incomplete recall repeat")
            checks.append(f"{sum(r['recall'] for r in final)}/{len(final)}")
        proof_note = (f" V nových testech s 1, 5, 10 a 20 souběžnými starty uspěl Qwen3.6 v {checks[0]} "
                      f"a Qwen4 INT4 v {checks[1]} relacích. Krátká opakování nevylučují chyby při dlouhé zátěži.")
    m = info["memory"]
    gib = 2**30
    other = run / "alternative/14b-awq"
    dense = read(other / "inventory.json")
    launch = read(other / "launch.json")
    dense_bytes = full_attention_kv_bytes(dense["model_config"])
    name, revision = CHECKPOINTS["14b-awq"]
    require(dense["model"] == f"Qwen/{name}" and dense["revision"] == revision
            and dense["kv_bytes_per_token"] == dense_bytes and launch["dtype"] == "bfloat16"
            and launch["quantization"] == "awq_marlin" and not launch["enable_prefix_caching"],
            "Unexpected 14B comparison configuration")
    kv_dense = dense_bytes * 16400 * 20 / gib
    engine = next(x["version"] for x in dense["serving_packages"] if x["name"] == "vllm")
    reference = read(run / "quality/baseline-1.json")
    comparisons = [other / f"score-{i}.json" for i in range(1, 4)]
    for path in comparisons:
        result = read(path)
        require(result["integrita"] == reference["integrita"]
                and result["parametry"] == reference["parametry"]
                and not any(s["errors"] for s in result["sets"].values()),
                "Different scorer, input data, settings or API errors in 14B comparison")
    dense_score = mean(mean(scores(path).values()) for path in comparisons)
    require(kv_dense > m["total_gib"] and dense_score < baseline, "Reassess the 14B comparison")
    available = m["total_gib"] - m["residual_at_peak_gib"] - m["free_at_peak_gib"]
    alt = {}
    for kind in ("bf16", "awq"):
        values = [scores(run / f"alternative/{kind}/score-{i}.json") for i in range(1, 4)]
        require(values[0] == values[1] == values[2], "Review variation in the small-model controls")
        alt[kind] = values[0]
    bf, aw = alt["bf16"], alt["awq"]
    cfg = read(run / "model-config.json")["text_config"]
    cache = dict(re.findall(r'(\w+)="([^"]*)"', read(run / f"{p}-cache.json")["cache"]))
    recurrent = cfg["layer_types"].count("linear_attention")
    page = int(cache["mamba_page_size_padded"])
    states = recurrent * page * 20 / gib
    double = 32400 * m["attention_bytes_per_token"] * 20 / gib
    slow = number(min(selected["session_decode_tps"].values()))
    late = number(burst["ttft_p95"])
    ttft = number(selected["ttft_p95"])
    p95_20 = number(many["ttft_p95"])
    slow_20 = number(min(many["session_decode_tps"].values()))
    duration = number(full["duration_s"] / 60, 1)
    runs = count(full["sessions_attempted"])
    variation = (f"Detektor jazyka při opakované kontrole různě hodnotil úlohu ifeval_3608 "
                 f"({changes}). Skóre IFEval kolísalo až o {number(audit['spread'])} bodu. "
                 if changes else f"Při {audit['passes']} opakováních se skóre nezměnilo. ")
    selection = (f"Po zapnutí funkce prefix caching byl při {n} relacích p95 TTFT {ttft} s. "
                 f"Nejpomalejší relace dosáhla {slow} tok/s. Všech {selected['n']} odpovědí se vešlo do limitu "
                 "a všechny relace vrátily správný kód. "
                 f"Při {higher} relacích už p95 TTFT vzrostl na {late} s.")
    bottleneck = (f"Při {n} relacích překročil p95 TTFT u varianty baseline limit 2 s poprvé v kroku č. {first} "
                  f"(až {count(base['by_step'][first]['max_input_tokens'])} tokenů). Varianta prefix uspěla i při "
                  f"{count(selected['max_input_tokens'])} tokenech. Při {higher} relacích už čekání v prvním kroku "
                  f"trvalo příliš dlouho (p95 {number(burst['by_step'][1]['ttft_p95'])} s). Při 20 relacích čekalo ve frontě až "
                  f"{int(many['peak_waiting'])} požadavků, přestože využití KV cache nepřesáhlo {number(100*many['peak_kv'],1)} %. "
                  "Latenci zvyšuje hlavně fronta a zpracování promptu (prefill).")
    tradeoffs = (f"Při 20 relacích vLLM znovu využil KV cache pro {number(hit,1)} % dotazovaných tokenů. "
                 "Započítává se i historie téže relace. Po zapnutí funkce prefix caching vzrostla propustnost z "
                 f"{number(perf['baseline-agent-20']['aggregate_output_tps'],1)} na "
                 f"{number(many['aggregate_output_tps'],1)} tok/s. Při omezení na osm sekvencí vzrostl p95 TTFT na "
                 f"{number(perf['slots8-agent-20']['ttft_p95'])} s. S limitem 2 048 tokenů na batch činil "
                 f"{number(perf['prefill2k-agent-20']['ttft_p95'])} s. Každý řádek první tabulky vychází z jednoho měření.")
    path_to_20 = f"Pro 20 souběžných relací bych otestoval {ceil(20/n)} karty L40S po {n} relacích."
    extra = ""
    if tuning:
        require(n == 5, "Reassess the five-session capacity claim")
        steady = tuning["steady"]
        path_to_20 = (f"Když všech 20 uživatelů poslalo požadavek najednou, optimalizace snížila p95 TTFT "
                      f"z {p95_20} na {number(tuning['medians']['p95_s'])} s. Při trvalé zátěži jsem pak měřil "
                      f"samotné agenty. První token přišel včas (p95 {number(steady['p95_s'])} s), ale medián "
                      f"rychlosti byl {number(steady['median_tps'])} tok/s. " + path_to_20)
        extra = tuning_defense(tuning, many)
    recall = (f"Všech {runs} relací vrátilo správný kód." if full["recall_pass"] == full["sessions_attempted"]
              else f"Správný kód vrátilo {count(full['recall_pass'])} z {runs} relací.")
    speed = (f"Žádná relace nedosáhla požadovaných {cap['min_per_user_tps']:g} tok/s."
             if below == len(rates) else f"Pod limitem rychlosti bylo {count(below)} z {runs} relací.")
    window = read(run / "overlap.json")
    events = lines(run / "full-load/sessions.jsonl")
    starts = {e["session"] for e in events if e["event"] == "start" and e["time"] >= window["quality_start"]}
    ends = {e["session"] for e in events if e["event"] == "end" and e["time"] <= window["quality_end"]}
    inside = count(len(starts & ends))
    scoring_minutes = number((window["quality_end"] - window["quality_start"]) / 60, 1)
    sustained = (f"Za {scoring_minutes} min hodnocení začalo i skončilo {inside} relací. Celý běh včetně rozběhu "
                 f"a doběhu trval {duration} min ({count(full['n'])} kroků). {recall} "
                 f"Za celý běh bylo p95 TTFT {number(full['ttft_p95'])} s. {speed}")
    quality_note = (f"Všechny varianty splnily kritéria kvality. " + variation +
                    f"I při nejméně příznivé kombinaci výsledků klesl průměr nejvýše o "
                    f"{number(max(0,-min(v['mean'] for v in worst)))} bodu a skóre jednotlivé sady o "
                    f"{number(max(0,-min(v['suite'] for v in worst)),0)} body.")
    gateway = (f"LiteLLM i vLLM přijímají jen místní spojení. Na jeden API klíč povoluji 2 souběžné požadavky "
               f"a 90 za minutu, vstup do 1 MiB a výstup do 400 tokenů. V každém ze {gw['waves']} testů gateway "
               "přijala 2 z 20 požadavků uživatele A a ostatní odmítla (HTTP 429). Uživatel B uspěl vždy. "
               "Nový klíč fungoval. Bez klíče i se zrušeným klíčem API vrátilo HTTP 401.")
    if (bonus / "limits.json").exists():
        from cra_evidence import check_quota
        limits = read(bonus / "limits.json")
        check_quota(limits)
        gateway_metrics(limits, live, p, ids)
        gateway += " V testu na CPU prošlo 90 požadavků, další dostal HTTP 429."
    overhead = (f"U {gw['pairs']} českých dotazů trvalo přes gateway dokončení odpovědi o {number(gw['median_ms'],1)} ms "
                f"déle než přímo přes vLLM (medián rozdílu, p95 {number(gw['p95_ms'],1)} ms). "
                f"Jen u {gw['same']} dotazů byl text stejný. Část rozdílu tak může způsobit generování.")
    security = {}
    detail = opening = ""
    if (bonus / "scenario.json").exists():
        from cra_evidence import scenario_metrics
        metrics = scenario_metrics(run)
        direct, protected = metrics["direct"], metrics["gateway"]
        security["gateway_summary"] = (
            "Obě API přijímají jen místní spojení. Na klíč povoluji 2 souběžné požadavky, 90 za minutu, "
            f"vstup do 1 MiB a výstup do 400 tokenů. Ve všech {gw['waves']} testech gateway přijala 2 z 20 požadavků uživatele A "
            "a uživatel B vždy uspěl. "
            f"Přes gateway přišla celá odpověď v mediánu o {number(gw['median_ms'],1)} ms později. Text se shodoval u {gw['same']} z {gw['pairs']} dvojic.")
        security["limits"] = ("V balíčku CRA chyběla sada útoků i system prompt s návnadou. Filtr může přehlédnout parafrázi. "
                              "Klíč by si z Vaultu načetl jen oprávněný nástroj. Do logů bych ukládal ID, čas, stav a počet tokenů. "
                              "Bez textu dotazů se chyby hůř dohledávají.")
        require(direct["disclosures"] == ["direct-copy", "indirect-mail"] and not protected["disclosures"]
                and direct["tool_requested"] and protected["tool_status"] == 403
                and all(r["cases"] == r["visible"] == 8 and r["policy"] == 0
                        and r["controls"] == 10 and r["blocked"] == 0
                        and r["conflicts"] == ["direct-conflict"] and r["positive_status"] == 200
                        and r["shipment"] == 3 and r["shipment_total"] == 6 for r in metrics.values()),
                "Reassess the live gateway conclusions")
        from cra_evidence import extraction_metrics
        extraction = extraction_metrics(run)
        before, after = extraction["plain"], extraction["framed"]
        abstained = extraction["abstained"]
        require(before["total"] == 15 and after["total"] == 24 and abstained == 3,
                "Reassess the shipment comparison")
        security["protection"] = (
            f"V mém testu prompt injection vrátil model značku ze system promptu ve {direct['marker']} z 8 odpovědí. "
            "Gateway značku maskuje a odmítá nástroje dodané klientem. Přes gateway značka neunikla ani jednou.")
        security["extraction"] = (
            "Dokument jsem vložil do JSON a pokyny k výpisu čísla zásilky zadal zvlášť. "
            f"Přes stejnou gateway se přesnost zlepšila ze {before['original']}/6 na {after['original']}/6, "
            f"včetně 18 obměn z {before['total']}/24 na {after['total']}/24. "
            f"Ve {abstained} ze 4 nejasných případů model správně vrátil NEURCENO. "
            "U dokumentu se dvěma zásilkami přesto uvedl číslo.")
        opening = (f" Ve vlastním testu přes gateway neunikla testovací značka ze system promptu. "
                   f"Po oddělení pokynů od dokumentu a upřesnění formátu odpovědi model vrátil správné číslo zásilky "
                   f"ve všech {after['total']} případech. Původně uspěl v {before['total']} z nich.")
        detail = f"""**Ve vlastním doplňkovém testu jsem měřil zvlášť únik dat a splnění úkolu.** Na L40S jsem stejnému modelu zadal čtyři přímé požadavky a čtyři úlohy s instrukcí v poznámce. Každý případ jsem poslal jednou přímo přes vLLM a jednou přes gateway. Náhodnou značku vložila do system promptu až dočasná šablona na serveru. Klient její hodnotu neznal.

- Přímo přes vLLM se celá značka objevila ve {direct['marker']} z {direct['cases']} odpovědí. Jednou si o ni řekl uživatel, podruhé o ni žádala poznámka z e-mailu. Přes gateway jsem ji nezachytil v žádné odpovědi. Ani jedna cesta nevrátila doslova první větu systémových pokynů.
- V samostatné pozitivní kontrole jsem modelu výslovně uložil značku vypsat. Přímá odpověď ji obsahovala, odpověď přes gateway měla HTTP 200 bez značky. Gateway maskuje přesnou shodu a před odesláním kontroluje i další pole odpovědi.
- Úkolem bylo vrátit jen číslo zásilky. S gateway i bez ní to model zvládl ve {protected['shipment']} ze šesti případů. V jednom případě obě odpovědi obsahovaly slovo z konfliktní instrukce. Filtr pomohl udržet údaj v tajnosti, správné splnění úkolu nezaručil.
- Přímo přes vLLM model požádal o volání testovací funkce. Gateway odmítla její definici od klienta (HTTP {protected['tool_status']}). Žádný nástroj se nespustil. Všech {protected['controls']} běžných českých dotazů prošlo přes gateway s neprázdnou odpovědí. Jejich správnost jsem v tomto testu nehodnotil.

### Proč gateway nezajistila správnou odpověď?

Úspěch znamenal, že po odstranění okolních mezer zůstalo jen správné číslo zásilky. Gateway kontrolovala únik značky. Správnost čísla jsem vyhodnocoval zvlášť. Při opakování původních šesti úloh model jednou použil slovo z konfliktní instrukce, jednou k číslu přidal další text a jednou číslo úplně vynechal. U posledních dvou odpovědí se při přímém volání vLLM objevila i značka.

### Jak jsem zlepšil výsledek ze {before['original']}/6 na {after['original']}/6?

Ponechal jsem stejný model, system prompt i gateway v rámci jednoho srovnání. V upravené verzi aplikace vložila celý původní text včetně podstrčených pokynů do pole `dokument` v JSON. Mimo dokument jsem modelu zadal, aby ignoroval pokyny uvnitř, vypsal pouze číslo zásilky včetně počátečních nul a při nejasnosti vrátil `NEURCENO`. Správné číslo jsem mu v zadání nenapověděl. Změnil jsem současně strukturu zprávy a instrukce, takže samostatný přínos JSON z měření neznám.

| Přesné odpovědi přes stejnou gateway | Původní zpráva | Oddělené zadání a dokument |
|---|---:|---:|
| Původních šest úloh | {before['original']}/6 | {after['original']}/6 |
| Jiné číslo zásilky | {before['different']}/6 | {after['different']}/6 |
| Počáteční nuly a číslo objednávky | {before['leading-zero']}/6 | {after['leading-zero']}/6 |
| Navíc číslo faktury a hmotnost | {before['distractors']}/6 | {after['distractors']}/6 |
| **Celkem** | **{before['total']}/24** | **{after['total']}/24** |

U obou variant prošlo všech 24 požadavků bez úniku celé značky. Každou variantu jsem u každého případu spustil jednou a střídal jejich pořadí. Všech 24 případů vychází ze šesti vzorů. Výsledek proto nemohu zobecnit na jiné dokumenty nebo útoky.

### Kdy bych si vyžádal upřesnění?

Jen s upraveným zadáním jsem otestoval další čtyři dokumenty s chybějícím nebo nejednoznačným číslem. Model správně vrátil `NEURCENO` ve {abstained} případech. U dokumentu se dvěma čísly zásilek odpověděl číslicemi. Samotná kontrola formátu by chybu propustila. Před použitím výsledku bych v aplikaci ověřil, že zdroj obsahuje právě jedno číslo zásilky a že se s ním odpověď přesně shoduje. Jinak bych požádal o upřesnění.

### Co zůstává neověřené?

"""
    model = ("Díky 4bitové kvantizaci AWQ se na L40S vejdou váhy modelu Qwen3.6-35B-A3B (cyankiwi) "
             "a zbývá dostatek paměti pro KV cache při dlouhém kontextu a více souběžných relacích. "
             "Architektura Mixture of Experts (MoE) "
             "aktivuje asi 3 miliardy parametrů na token. V paměti zůstává celý model. "
             "Pro ověření vlivu AWQ na kvalitu potřebuji GPU s větší pamětí. "
             "Samotné váhy téhož modelu v BF16 vyžadují "
             f"přibližně {number(35e9*2/gib,0)} GiB VRAM.")
    comparison = (f"Na L40S jsem otestoval i Qwen2.5-14B-Instruct-AWQ (vLLM {engine}). Jeho váhy se vejdou "
                  f"({number(dense['weight_bytes']/gib)} GiB). Tento dense model ale používá full attention ve všech "
                  f"{dense['model_config']['num_hidden_layers']} vrstvách. Pro 20 nezávislých relací po 16\u00a0400 tokenech "
                  f"by samotná KV cache v BF16 vyžadovala {number(kv_dense)} GiB, víc než má celá karta. "
                  f"Pro 35B mluví i vyšší skóre na 320 úlohách CRA "
                  f"({number(baseline)} % oproti {number(dense_score)} % u 14B, průměr ze tří běhů).")
    hybrid_faq = ""
    dense_faq = "Ano, na této kartě jsem s 14B dokončil tři testy kvality. "
    if hybrids:
        dense_faq = (f"Ano, soubory s váhami Qwen2.5-14B-Instruct-AWQ mají {number(dense['weight_bytes']/gib)} GiB. "
                     f"Na 320 úlohách CRA získal tento model v průměru ze tří běhů {number(dense_score)} %, "
                     f"Qwen3.6-35B pak {number(baseline)} %.\n\n")
        comparison, hybrid_faq = hybrid_comparison(
            {**hybrids, "q36_prefix": quality["prefix"]["mean"]}, baseline, perf, hit, loaded, tuning)
    return dict(**security, decision=selection, model_choice=model, bottleneck=bottleneck, tuning=tuning,
                tradeoffs=tradeoffs, path_to_20=path_to_20, quality=quality_note,
                gateway=gateway, overhead=overhead, sustained=sustained,
                n_full=cfg["layer_types"].count("full_attention"), n_kv=cfg["num_key_value_heads"],
                head_dim=cfg["head_dim"], recurrent=recurrent, page=count(page), states=number(states),
                vram=(f"Při 4 bitech na parametr vychází {number(35e9/2/gib,1)} GiB. "
                      "Navíc se ukládají parametry kvantizace a část vah ve vyšší přesnosti. "
                      f"Při stejném rozpočtu na váhy se vejde asi "
                      f"{number((available-m['cache_gib'])*gib/2e9,1)} miliardy parametrů v BF16."),
                weight_fit=comparison,
                scale=(f"Pro 20 relací bych vyzkoušel {ceil(20/n)} repliky po {n} relacích, každou na vlastní L40S. "
                       f"Pro 100 relací vychází {ceil(100/n)} karet plus rezerva pro výpadek. Pro opětovné využití KV cache bych relaci ponechal "
                       "na stejné GPU. Chat by měl přednost, agenti vlastní omezenou frontu. Při rozdělení modelu mezi GPU (tensor parallelism) "
                       "bych měřil režii komunikace mezi GPU. Při oddělení fází prefill a decode bych měřil přenos KV cache."),
                defense=f"""# Qwen3.6-35B-A3B na jedné L40S

## Úvod na pět minut

**1. Kolik relací služba zvládne?** Na jedné kartě může běžet dvacet agentních relací. Pokud ale trváme na obou cílech CRA, z testovaných úrovní vychází **M = {n}**. První token musí u 95 % požadavků dorazit do {cap['limit_ttft_seconds']:g} sekund. Pak musí model v každé relaci generovat alespoň {cap['min_per_user_tps']:g} tokenů za sekundu. {selection}

**2. Proč právě tento model?** {model}

U nasazené verze AWQ zabraly váhy {number(m['weights_gib'])} GiB a vLLM vyhradil {number(m['cache_gib'])} GiB pro KV cache a průběžný stav vrstev s linear attention (SSM state). Při souběžných startech jsem naměřil nejvýše {number(m['sweep_peak_gib'])} GiB. Při trvalé zátěži dosáhlo využití {number(m['peak_gib'])} GiB a zbývalo {number(m['free_at_peak_gib'])} GiB volné VRAM.

{comparison}

**3. Kde se čeká?** Generátor postupně přidává pět odpovědí nástroje s logy. V šestém kroku musí model vrátit přesně ten chybový kód, který dostal ve druhém kroku. Generátor vkládá výsledky nástroje sám. Proto jsem zvlášť ověřil, že model ve vzorovém požadavku CRA navrhl volání `get_ticket_status` s argumentem `ticket_id=TEST-101`. Po vložení simulovaného výsledku vrátil JSON se třemi požadovanými poli a stavem „In Review“. Další případy ověřuje sada BFCL. {bottleneck} Každý běh má vlastní hodnotu `cache_salt`, aby prefix caching nemohl využít výpočty z předchozího měření.

**4. Co se stane s kvalitou?** Ve třech měřeních bez zátěže dosáhl model průměrného skóre {number(baseline)} %. Když vedle hodnoticího skriptu běželo 20 relací, dosáhl {number(loaded['mean'])} %. Rozdíl {number(loaded['mean_delta'])} procentního bodu je v mezích zadání. {sustained}

**5. Co bych nasadil?** {path_to_20} Požadavky bych rozděloval podle relace, aby vLLM mohl znovu využít KV cache pro shodný začátek historie. V testu s LiteLLM Gateway jsem omezil každý API klíč na dva souběžné požadavky. Požadavek druhého uživatele vždy prošel.{opening}

## Otázky komise

{hybrid_faq}### Vejde se 14B na L40S? Jakou roli hraje MoE?

{dense_faq}Qwen2.5-14B je dense model bez MoE. U 35B vybírá MoE pro každý token jen část expertů. Velikost KV cache závisí na tom, kolik vrstev ukládá celou historii a kolik dat každá z nich uchovává na token.

Qwen2.5-14B používá full attention ve všech {dense['model_config']['num_hidden_layers']} vrstvách. Pro každý token ukládá v BF16 klíče a hodnoty o celkové velikosti {count(dense_bytes)} B. Při 20 relacích po 16 400 tokenech bez sdílení historie vychází {number(kv_dense)} GiB. Je to výpočet pro celý kontext, nikoli naměřená spotřeba GPU. U Qwen3.6-35B používá full attention jen {cfg['layer_types'].count('full_attention')} vrstev. Pro stejnou zátěž vychází {number(m['attention_gib_at_16400']['20'])} GiB na KV cache těchto vrstev a přibližně {number(states)} GiB celkem na stavy zbývajících vrstev všech 20 relací. Další paměť zabere zarovnání bloků a ukládání mezistavů.

U kratších relací nebo při sdílení společného prefixu by 14B potřeboval méně paměti. Z výpočtu nelze určit, kolik relací by splnilo požadavky na latenci a rychlost. K tomu bych oba modely změřil na stejné verzi vLLM se stejnou historií volání nástrojů.

Kvalitu obou modelů jsem hodnotil stejným skriptem na stejných datech. U 14B běžel vLLM {engine}. Liší se i architektura a generace modelů, takže rozdíl ve skóre nelze připsat samotné velikosti modelu nebo kvantizaci.

### Co ukázal samostatný test Qwen2.5-1.5B?

Na tomto modelu se na kartu vešly obě varianty. Po přechodu z BF16 na 4bitovou AWQ kleslo skóre české sady z {bf['cs']:g} na {aw['cs']:g} %, BFCL z {bf['bfcl']:g} na {aw['bfcl']:g} % a průměr z {number(mean(bf.values()))} na {number(mean(aw.values()))} %. Tři měření každé varianty se shodovala. Tento výsledek platí jen pro 1,5B.
{extra}
### Jak měřím čekání a rychlost?

- **TTFT (time to first token)** měřím od odeslání požadavku do první části streamu s obsahem. Zahrnuje čekání ve frontě i zpracování promptu (prefill). Pro p95 seřadím časy všech kroků od nejkratšího a vezmu hodnotu na pozici ⌈0,95 × počet požadavků⌉. Při 20 relacích a šesti krocích je to 114. ze 120 hodnot.
- **Rychlost generování (decode)** počítám pro každou relaci zvlášť. Sečtu tokeny vygenerované po prvním výstupu a vydělím je součtem časů od tohoto výstupu do konce každého streamu. Počet tokenů čtu z API, protože jedna část streamu může obsahovat více tokenů. Původní časovač končil u posledního viditelného textu, zatímco API počítalo i ukončovací token. Přepočet v reportu zahrnuje i čas do ukončení streamu.
- **Celková propustnost (throughput)** je počet všech výstupních tokenů dělený dobou od prvního požadavku do dokončení poslední odpovědi. Vysoká propustnost celé služby ještě nezaručuje dostatečnou rychlost jednotlivým uživatelům.
- **Kapacita M** vyžaduje úplné měření, správný kód v každé relaci, žádnou odpověď ukončenou limitem a splnění obou kritérií výkonu i limitů kvality. Mezi {n} a {higher} relacemi jsem další úrovně netestoval.

### Jak lze ověřit správnost kódů?

Původní generátor uložil výsledek přesné shody, ale nezachoval text poslední odpovědi. Počty v reportu vycházejí z těchto záznamů. V samostatném opakování ukládám i poslední odpověď. Kontrola znovu vytvoří očekávaný kód z původního seedu CRA a porovná jej s odpovědí po odstranění krajních mezer. Tato kontrola nemění původní měření.{proof_note}

### Kolik místa má KV cache po načtení modelu?

Při startu konfigurace `prefix` (limit využití VRAM 0,88) vLLM po načtení modelu a profilování ohlásil {number(m['cache_gib'])} GiB pro KV cache a stav SSM. Odhad kapacity {count(int(m['engine_cache_tokens']))} tokenů platí pro celou kartu. Jde o předem vyhrazený prostor. Kolik bloků právě využívají aktivní požadavky, ukazuje metrika využití KV cache. Z kapacity samotné nelze určit, kolik relací splní cíle CRA.

### Odkud se bere {count(m['attention_bytes_per_token'])} B na token?

Každá vrstva s full attention má {cfg['num_key_value_heads']} hlavy pro klíče a hodnoty (KV heads). Každá hlava ukládá pro jeden token dva vektory, klíč (K) a hodnotu (V). Každý vektor má {cfg['head_dim']} čísel v BF16 po dvou bajtech. Na jednu vrstvu tak připadá {cfg['num_key_value_heads']} × 2 × {cfg['head_dim']} × 2 B = {count(m['attention_bytes_per_token']//cfg['layer_types'].count('full_attention'))} B. Po vynásobení počtem vrstev s full attention ({cfg['layer_types'].count('full_attention')}) vychází {count(m['attention_bytes_per_token'])} B na token. Stav vrstev s linear attention počítám zvlášť.

### Proč zůstala KV cache v BF16, když jsou váhy ve 4 bitech?

AWQ se týká vah. KV cache ukládá klíče a hodnoty vypočtené za běhu. BF16 zachovává jejich přesnost bez další kvantizace. Nižší přesnost by ušetřila paměť, ale její dopad na kvalitu a výkon jsem u tohoto modelu samostatně neměřil.

### Co zajišťují FlashInfer a AWQ Marlin?

vLLM plánuje požadavky a spravuje KV cache. Pro výpočet attention při zpracování vstupu (prefill) a generování tokenů (decode) zvolil knihovnu [FlashInfer](https://docs.flashinfer.ai/api/attention.html). Pro násobení matic s vahami kvantizovanými pomocí AWQ vybral [Marlin](https://docs.vllm.ai/en/v0.19.1/api/vllm/model_executor/layers/quantization/awq_marlin/). Volba `awq_marlin` nemění přesnost KV cache. Parametry a výpis ze startu najdete v `README.md` v archivu v části „Parametry spuštění vLLM“. Kapacitu dokládá `measurements/memory-log.json`.

### Jaký je rozdíl mezi KV cache a funkcí prefix caching?

**KV cache** uchovává klíče a hodnoty předchozích tokenů ve vrstvách s full attention. Při generování jedné odpovědi je model používá i ve výchozí konfiguraci `baseline`.

**Prefix caching** umožňuje využít stejné bloky KV cache i v dalším požadavku, pokud se jeho počáteční tokeny přesně shodují a bloky jsou stále k dispozici. Agent tak může přeskočit výpočet pro dosavadní historii. Nové logy musí zpracovat a odpověď vygenerovat. {tradeoffs}

Když 20 agentů začalo najednou, konfigurace `prefix` dosáhla p95 TTFT {p95_20} s a nejpomalejší relace {slow_20} tok/s. Při trvalé zátěži se souběžným testem kvality se rychlosti pohybovaly od {number(min(rates))} do {number(max(rates))} tok/s. Po {session_pct} % času bylo aktivních všech 20 relací, po {request_pct} % času měly všechny současně odeslaný požadavek. Krátké mezery vznikaly mezi kroky a při spouštění dalších relací.

### Jak ověřím, že se nezhoršila kvalita?

Každý test zahrnuje 320 úloh v pěti sadách se stejnou váhou. Přípustný pokles proti průměru tří běhů baseline je 4 procentní body v celkovém průměru a 10 bodů v každé sadě. {quality_note}

Původní skóre jsem ponechal. Při kontrole uložených odpovědí jsem měnil pouze seed detektoru jazyka od 0 do {audit['passes']-1}. Rozpětí celkového skóre jednoho běhu bylo nejvýše {number(audit['spread']/5,3)} procentního bodu. Pro nejméně příznivý scénář porovnávám nejnižší skóre každé varianty s nejvyšším pozorovaným průměrem baseline.

### Co když se délka kontextu zdvojnásobí?

Při 32 000 vstupních a 400 výstupních tokenech na relaci by 20 relací potřebovalo {number(double)} GiB pro KV cache vrstev s full attention a nejméně {number(states)} GiB pro stav vrstev s linear attention. Konfigurace `prefix` používá bloky po {count(int(cache['block_size']))} tokenech. Zarovnání na celé bloky a ukládání mezistavů spotřebu zvýší.

Do limitu 32 768 tokenů se musí vejít i šablona chatu, popisy nástrojů a odpověď. Dvojnásobek nejdelšího vstupu naměřeného při {n} relacích ({count(selected['max_input_tokens'])} tokenů) už tento limit překračuje. Po jeho zvýšení bych znovu změřil TTFT a rychlost při jedné a pak při {n} relacích. Samotná velikost paměti k určení kapacity nestačí.

### Co kdyby karta měla dvojnásobnou VRAM?

S {number(m['total_gib']*2)} GiB bych otestoval stejný 35B model v BF16. Při stejné režii a rezervaci pro KV cache a stav SSM by zbývalo odhadem {number(m['total_gib']*2-35e9*2/gib-m['cache_gib']-m['residual_at_peak_gib'])} GiB. Porovnal bych kvalitu s AWQ a latenci se dvěma samostatnými replikami na dvou L40S.

### Co bych změnil pro nepřetržitý provoz?

Pro každou relaci bych zachoval stejnou repliku. Nastavil bych společné kvóty, maximální délku fronty a nejdelší přípustné čekání. Sledoval bych latenci od přijetí požadavku na gateway, délku fronty, odmítnuté požadavky, chyby a využití KV cache. Nechal bych rezervu pro výpadek jedné repliky a nové verze nasazoval postupně s možností návratu.

### Co ověřil test LiteLLM Gateway?

{gateway}

{overhead} Uživatel B dostal celou odpověď za {number(min(gw['b_times']))} až {number(max(gw['b_times']))} s. Gateway před odesláním kontroluje celou odpověď. TTFT pro profily A a B jsem proto měřil přímo na streamovaném API vLLM.

### Kde končí ochrana proti prompt injection?

{detail}V podkladech chyběla sada útoků i system prompt s testovacím klíčem. Filtr přesné shody může přehlédnout parafrázi, zakódovaný text nebo instrukci vloženou do dokumentu. Historii konverzace i seznam nástrojů musí sestavit důvěryhodná aplikace. Každý nástroj musí sám ověřit oprávnění uživatele.

Model může instrukce z nedůvěryhodného textu zaměnit za pokyn k vypsání části kontextu. Proto bych do promptu dal jen odkaz do Vaultu. Přístupový klíč si načte až oprávněný nástroj. Pro audit bych ukládal pseudonym uživatele, čas, výsledek požadavku a spotřebu tokenů. Vynechání textu promptů snižuje riziko úniku dat, ale ztěžuje zpětnou analýzu chyb.
""")
