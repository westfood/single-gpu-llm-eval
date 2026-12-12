"""Generate the qualitative review and defense figures from verified evidence."""
from math import ceil
import re
from statistics import mean

from cra_checks import gateway_metrics, replay_ranges, require
from quality import scores
from results import read


def number(value, digits=2):
    if value is None:
        return "—"
    return f"{value:.{digits}f}".replace(".", ",")


def count(value):
    return f"{value:,}".replace(",", "\u00a0")


def review(run, evidence, info):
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
    m = info["memory"]
    gib = 2**30
    small = read(run / "alternative/bf16/inventory.json")
    kv_small = small["kv_bytes_per_token"] * 16400 * 20 / gib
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
    variation = (f"Při {audit['passes']} opakováních se lišilo hodnocení jazyka v úloze ifeval_3608 "
                 f"({changes}), nejvýše o {number(audit['spread'])} bodu v IFEval. Původní skóre jsem ponechal. "
                 if changes else f"V {audit['passes']} přehráních každého běhu se skóre nezměnilo. ")
    selection = (f"Se sdílením prefixu dosáhlo {n} relací p95 {ttft} s a nejpomalejší uživatel "
                 f"{slow} tok/s. Při {higher} relacích p95 vzrostlo na {late} s.")
    bottleneck = (f"Bez sdílení prefixu překročilo {n} relací dvě sekundy poprvé v kroku {first} "
                  f"(až {count(base['by_step'][first]['max_input_tokens'])} tokenů). S cache zvládly až "
                  f"{count(selected['max_input_tokens'])}. Při {higher} relacích překročil cíl už první krok "
                  f"({count(burst['by_step'][1]['max_input_tokens'])} tokenů, p95 "
                  f"{number(burst['by_step'][1]['ttft_p95'])} s). Při 20 čekalo až "
                  f"{int(many['peak_waiting'])} požadavků při špičce KV {number(100*many['peak_kv'],1)} %. "
                  "Zdržuje zejména zpracování vstupu a fronta.")
    tradeoffs = (f"Při 20 relacích pokryla cache {number(hit,1)} % dotazovaných tokenů včetně vlastní historie. "
                 f"Propustnost se změnila z {number(perf['baseline-agent-20']['aggregate_output_tps'],1)} "
                 f"na {number(many['aggregate_output_tps'],1)} tok/s. Pro slots8 a prefill2k vyšlo p95 "
                 f"{number(perf['slots8-agent-20']['ttft_p95'])} a {number(perf['prefill2k-agent-20']['ttft_p95'])} s. "
                 "Každou kombinaci jsem měřil jednou.")
    path_to_20 = (f"Pro 20 souběžných startů bych ověřil {ceil(20/n)} karty L40S po {n} relacích. "
                  "Na jedné kartě bych starty dávkoval a čekání měřil už od přijetí.")
    sustained = (f"Za {duration} min proběhlo {count(full['n'])} tahů, správný kód vrátilo "
                 f"{count(full['recall_pass'])} z {runs} relací. Při průběžné obnově bylo p95 "
                 f"{number(full['ttft_p95'])} s, ale {count(below)} z {runs} relací bylo pod "
                 f"{cap['min_per_user_tps']:g} tok/s.")
    quality_note = (f"Všechny změny prošly. Pod zátěží činil rozdíl {number(loaded['mean_delta'])} bodu. "
                    + variation + f"Nejhorší kombinace znamená pokles až o "
                    f"{number(max(0,-min(v['mean'] for v in worst)))} bodu v průměru a "
                    f"{number(max(0,-min(v['suite'] for v in worst)),0)} body v sadě.")
    gateway = (f"LiteLLM i vLLM v pilotu přijímají jen místní spojení. Bez klíče vracejí 401. "
               f"Na klíč povoluji dva současné požadavky, 90 za minutu, vstup 1 MiB a výstup 400 tokenů. "
               f"Ve všech vlnách ({gw['waves']}) prošly uživateli A dva požadavky z 20, zbylých 18 dostalo HTTP 429. "
               "B uspěl vždy. Nový klíč fungoval, odvolaný dostal 401. Klíče bych uložil ve Vaultu.")
    overhead = (f"U {gw['pairs']} českých dotazů byl medián rozdílu času do celé odpovědi přes bránu "
                f"oproti přímému API {number(gw['median_ms'],1)} ms, p95 {number(gw['p95_ms'],1)} ms. "
                f"Text se shodoval u {gw['same']} párů. Rozdíl zahrnuje i změny v generování.")
    model = (f"Volím Qwen3.6-35B-A3B (cyankiwi, 4bitová AWQ). Na token se aktivují asi 3 miliardy "
             f"parametrů, v paměti zůstávají všichni experti. Váhy 35B v BF16 by zabraly asi "
             f"{number(35e9*2/gib,1)} GiB. U Qwen2.5‑1.5B se po přechodu z BF16 na AWQ změnila čeština "
             f"z {bf['cs']:g} na {aw['cs']:g} %, BFCL z {bf['bfcl']:g} na {aw['bfcl']:g} % a průměr "
             f"z {number(mean(bf.values()))} na {number(mean(aw.values()))} %. Tři opakování každé "
             "varianty se shodovala. Dopad AWQ u samotného 35B bez reference BF16 neznám.")
    return dict(decision=selection, model_choice=model, bottleneck=bottleneck,
                tradeoffs=tradeoffs, path_to_20=path_to_20, quality=quality_note,
                gateway=gateway, overhead=overhead, sustained=sustained,
                n_full=cfg["layer_types"].count("full_attention"), n_kv=cfg["num_key_value_heads"],
                head_dim=cfg["head_dim"], recurrent=recurrent, page=count(page), states=number(states),
                vram=(f"Čisté 4 bity by pro 35B daly {number(35e9/2/gib,1)} GiB. Rozdíl tvoří mimo jiné "
                      f"nekomprimované vrstvy a škály. Při stejném fondu, režii a rezervě zbývá na váhy "
                      f"{number(available-m['cache_gib'])} GiB, tedy asi {number((available-m['cache_gib'])*gib/2e9,1)} "
                      "miliardy parametrů BF16. Fond je předem alokovaný i při jedné relaci."),
                weight_fit=(f"U 1,5B v BF16 zabírají váhy {number(small['weight_bytes']/gib)} GiB. "
                            f"KV při {count(small['kv_bytes_per_token'])} B/token potřebuje pro 20 × 16 400 "
                            f"tokenů {number(kv_small)} GiB. Při režii a rezervě 35B by na váhy zbývalo "
                            f"{number(available-kv_small,1)} GiB. U 14B v FP8 i 30B ve 4 bitech je třeba "
                            "přepočítat KV podle architektury."),
                scale=(f"Pro 100 relací bych ověřil {ceil(100/n)} replik po {n} relacích a přidal rezervu pro výpadek. "
                       "Relace zůstane na stejné kartě. Krátký chat dostane přednost, agenti vlastní omezenou "
                       "frontu s férovým střídáním. Dělení modelu mezi GPU přidá komunikaci. Oddělené "
                       "zpracování vstupu a generování bych otestoval včetně ceny přenosu KV."),
                defense=f"""# Obhajoba · jedna L40S a Qwen3.6-35B-A3B

## Pětiminutový úvod

**0–1 minuta · rozhodnutí.** Při p95 do {cap['limit_ttft_seconds']:g} s a rychlosti alespoň {cap['min_per_user_tps']:g} tok/s pro každého uživatele vychází M = {n}. {selection} Všech {selected['n']} odpovědí skončilo před limitem a všechny kódy souhlasily.

**1–2 minuty · model.** {model} Naměřil jsem {number(m['weights_gib'])} GiB vah, {number(m['cache_gib'])} GiB fondu cache a špičku {number(m['peak_gib'])} GiB. Zůstalo {number(m['free_at_peak_gib'])} GiB.

**2–3 minuty · zátěž.** Volbu nástroje, argument a následný JSON ověřuje samostatný test ticketu. V zátěži řídím volání sám a vkládám pět odpovědí nástroje. V šestém tahu vyžaduji přesnou shodu kódu z druhého kroku. {bottleneck}

**3–4 minuty · kvalita.** Tři základní běhy měly průměr {number(baseline)} %, při 20 relacích vyšlo {number(loaded['mean'])} %. {quality_note} {sustained}

**4–5 minut · provoz.** {path_to_20} {gateway} Oficiální scénáře útoků ani systémovou instrukci s návnadou jsem v předaných souborech nenašel.

## Zbývajících patnáct minut · otázky komise

**Jak počítám rychlost a proč se čísla změnila?** p95 je prvek na pozici zaokrouhlené nahoru z 0,95 × počet tahů ve vzestupném pořadí od jedné. Čas do prvního obsahu zahrnuje frontu. Pro relaci sčítám tokeny API po prvním obsahu a dělím je součtem časů od prvního obsahu do konce streamu. Dřívější časovač končil u posledního viditelného textu, ač počitadlo zahrnovalo i ukončení. Jedna část streamu může nést více tokenů. Celková propustnost zahrnuje všechny výstupní tokeny i čekání od prvního odeslání do posledního ukončení. Limit odpovědi, chybějící měření i jediný chybný kód vylučují danou úroveň z M.

**Proč neprojde dvacet relací?** Při společném startu vyšlo p95 {p95_20} s a minimum {slow_20} tok/s. {tradeoffs} Při průběžném doplňování a souběžném hodnotiteli bylo rozpětí {number(min(rates))} až {number(max(rates))} tok/s. Všech 20 relací bylo aktivních {session_pct} % času a současně bylo rozpracováno 20 požadavků po {request_pct} % času. Rozdíl vzniká při přechodu mezi kroky. Přesná hranice mezi {n} a {higher} zůstává nezměřená.

**Jak spolehlivá je kvalita?** Každý běh zahrnuje 320 úloh v pěti stejně vážených sadách. Původní hodnocení zůstává beze změny. U uložených odpovědí měním pouze seed detektoru jazyka od 0 do {audit['passes']-1}. Eviduji všechny výsledky včetně odchylek. Rozpětí pro celkový průměr jednoho běhu činí nejvýše {number(audit['spread']/5,3)} bodu. Nejhorší kombinace porovnává nejnižší zjištěný výsledek varianty s nejvyšším průměrem tří referencí. Prahy jsou 4 body v průměru a 10 bodů na sadu.

**Co při dvojnásobném kontextu?** Pro 20 × 32 400 tokenů vychází {number(double)} GiB plné pozornosti a nejméně {number(states)} GiB stavů. Cache používá bloky po {count(int(cache['block_size']))} tokenech. Zarovnání a uložené stavy mohou nároky zvýšit. Celá zpráva včetně šablony i odpovědi se musí vejít do 32 768 tokenů. Dvojnásobek skutečné špičky {count(selected['max_input_tokens'])} by vyžadoval vyšší limit. Při této délce bych bez měření nesliboval ani jednu relaci ve stanovené latenci. Zopakoval bych společný start pro jednu a potom {n} relací.

**Co při dvojnásobné VRAM?** Při {number(m['total_gib']*2)} GiB bych zkusil stejný 35B model v BF16. S původním fondem a režií zbývá odhadem {number(m['total_gib']*2-35e9*2/gib-m['cache_gib']-m['residual_at_peak_gib'])} GiB. Zopakoval bych kvalitu a porovnal latenci se dvěma nezávislými replikami na L40S.

**Co změnit pro nepřetržitý provoz?** Počítal bych s výpadkem repliky, omezenou frontou, maximálním čekáním, příslušností relace k replice a sdílenými kvótami. Měřil bych latenci od vstupu do brány, délku fronty, zamítnutí, chyby a využití cache. Nové verze bych nasazoval postupně s možností návratu.

**Kde končí ochrana brány?** {overhead} B dostal celou odpověď za {number(min(gw['b_times']))} až {number(max(gw['b_times']))} s. To je jiná metrika než čas do prvního tokenu. Pilot chrání chat bez streamování. Přesný filtr může minout parafráze, kódování i instrukci v dokumentu. Aplikace sama skládá důvěryhodnou historii a nástroj ověřuje práva při každém volání. Místo hodnoty tajemství dostane odkaz do Vaultu. K auditu stačí pseudonym, čas, stav a spotřeba. Omezený obsah ztěžuje diagnostiku a snižuje riziko úniku.
""")
