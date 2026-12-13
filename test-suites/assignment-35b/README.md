# Jedna L40S a Qwen3.6-35B-A3B

**TLP CRA: AMBER** · Podklady pro komisi. Archiv obsahuje původní vstupy CRA i odpovědi modelu.

Začněte souborem [report.pdf](report.pdf). V [review.md](review.md) jsou podklady k obhajobě. Všechny cesty níže platí od kořene rozbaleného archivu. V běžném checkoutu odpovídá adresář `source/` kořeni repozitáře. Pro nové měření v repozitáři použijte na GPU serveru po instalaci nástrojů příkazy `mise run prepare assignment-35b` a `mise run benchmark assignment-35b trial-01`. Tabulky z uloženého měření obnovíte příkazem `mise run report assignment-35b trial-01`. Starší sada `assignment` používá jiný model.

## Ověření z repozitáře

Po naklonování zkontrolujte `mise.toml`, spusťte `mise trust` a `mise install`. Výsledek bez GPU ověříte příkazem `mise run verify`. Pokud už máte Python 3.12 nebo novější, můžete i bez mise spustit `python3 -B scripts/check_submission.py`. Skript zkontroluje archiv `submission/CRA-Qwen35B-L40S.tar.xz` a porovná zabalený hodnotitel s obsahem `test-suites/assignment/bundle/`. Na Linuxu x86-64 lze příkazem `mise run replay` (přímo `python3.13 -B scripts/check_submission.py --replay`) navíc přepočítat všech 58 výsledků. Soubory z původního ZIP jsou již rozbalené. Pro ruční porovnání původního souboru je vyhrazená cesta `private/assignment/balicek-resitel_heslo.zip`.

## Ověření výsledků z rozbaleného archivu bez GPU

První kontrola potřebuje jen standardní knihovnu Pythonu (doporučen Python 3.12 nebo novější). Ověří manifest, vstupy, otisky kódu měření a rekonstrukci chatu. Znovu spočítá tabulky z požadavků, vzorků GPU a výsledků hodnotitele. Porovná HTML a data s odevzdanými soubory. PDF má vlastní kontrolní součet. Soubor SHA256SUMS ověřuje integritu, původ archivu musí garantovat předávací kanál.

```bash
python3 -B source/scripts/validate_delivery.py .
```

Druhá kontrola znovu vyhodnotí uložené odpovědi bez inference. Použijte Linux x86_64 a Python 3.13 s modulem venv. Kvůli integritě archivu instalujte do pracovní kopie. Instalace hodnoticího skriptu používá výhradně přiložené balíčky.

```bash
umask 077
work=$(mktemp -d)
cp -R source/test-suites/assignment/bundle "$work/bundle"
mkdir "$work/bin"
printf '%s\n' '#!/bin/sh' 'exec python3.13 "$@"' > "$work/bin/python3"
chmod 700 "$work/bin/python3"
export PATH="$work/bin:$PATH"
bash "$work/bundle/instalace_offline.sh"
"$work/bundle/.venv/bin/python" -B source/scripts/replay.py --record-ifeval-variation \
    "$work/bundle" measurements/quality/*.json measurements/alternative/*/score-*.json
"$work/bundle/.venv/bin/python" -B source/scripts/replay.py --audit "$work/hybrid.json" \
    "$work/bundle" measurements/hybrid/*/quality/*.json
cmp "$work/hybrid.json" measurements/hybrid/audit.json
"$work/bundle/.venv/bin/python" -B source/scripts/replay.py --audit "$work/int4.json" \
    "$work/bundle" measurements/int4/q4-full/quality/*.json
cmp "$work/int4.json" measurements/int4/audit.json
"$work/bundle/.venv/bin/python" -B source/scripts/replay.py --exploratory --audit "$work/exploratory.json" \
    "$work/bundle" measurements/exploratory/quality/*.json
cmp "$work/exploratory.json" measurements/exploratory/audit.json
```

Kontrola porovnává i rozhodnutí u jednotlivých případů. Bez volby pro diagnostiku skončí při první odchylce. U IFEval může detektor jazyka vyhodnotit stejný výstup různě. Při diagnostice přehrávám každou sadu IFEval přesně dvacetkrát se seedy knihovny langdetect 0 až 19. Měním jen nastavení detektoru při následné analýze. Všechny původní odpovědi a skóre, skript CRA, pořadí a seed inference 42 zůstávají beze změny. U hlavní série připouštím pouze pozorovanou odchylku jedné instrukce u ifeval_3608. Přepínač `--exploratory` navíc kontroluje odchylku jedné instrukce u ifeval_2908 v doplňkovém testu refine-8192-32-mtp. Jiné rozdíly nebo trvalý nesoulad kontrolu zastaví. Pro hlavní sérii a starší srovnání je v `measurements/validation/replay.json` pod otiskem SHA-256 uložen celý průběh včetně odchylek. Protokol je v `measurements/validation/replay.log`. U příkazu výše lze nahradit `--record-ifeval-variation` za `--audit "$work/replay.json"` a ověřit shodu pomocí `cmp "$work/replay.json" measurements/validation/replay.json`.

## Úplný seznam výsledků hodnotitele

Archiv obsahuje 58 odlišných výstupů skriptu CRA po 320 úlohách včetně všech odpovědí. Pod adresářem `measurements/` jsou tyto skupiny.

| Adresář | Počet | Účel |
|---|---:|---|
| `quality/` | 7 | Hlavní rozhodnutí o nasazení |
| `alternative/*/` | 9 | Dřívější kontrolní měření |
| `tuning/*/*/quality/` | 4 | Doplňková měření vLLM uvedená v reportu a obhajobě |
| `hybrid/*/quality/` | 9 | Srovnání dalších modelů MoE |
| `int4/q4-full/quality/` | 7 | Zamítnutá alternativa Qwen4 INT4 |
| `exploratory/quality/` | 22 | Ostatní pokusy včetně neúspěšných |

V `exploratory/index.json` je ke každému doplňkovému pokusu model, verze enginu, otisk výsledku, skóre a počet prázdných výstupů. Odpovídající parametry jsou v `exploratory/configs/`. Jde o dalších 12 nastavení Qwen3.6, devět pokusů s dalšími MoE modely a jeden starší test Qwen4 GGUF. První běh Nemotronu (`nano-a-prefix`) nedal viditelný text ani volání nástroje v žádné z 320 odpovědí. Skóre zůstává 0 %. V obhajobě uvádím samostatný běh `nano-b`. Žádný z 22 pokusů nevstupuje do výpočtu M. Původní JSON hodnotitele zůstaly beze změny.

## Jak číst výsledky při 20 relacích

Když všichni uživatelé odešlou první požadavek najednou, obě kritéria CRA splní z testovaných úrovní nejvýše pět relací. Jedna L40S zvládne i dvacet aktivních relací, pokud uživatelům stačí přibližně 10 tok/s. Při postupném příchodu požadavků se zkrátí čekání na první token, rychlost generování ale stále nedosahuje 15 tok/s na uživatele.

**TTFT** (time to first token) zahrnuje frontu a zpracování promptu (prefill). **Decode** měří rychlost generování po prvním tokenu. **Prefix caching** umožňuje vLLM znovu použít výpočty pro shodný začátek promptu. U agentů to často zahrnuje i předchozí kroky téže konverzace.

Soubor `tuning.json` obsahuje výsledky čtyř doplňkových měření z `measurements/tuning/`. Všechna mají zapnutou funkci prefix caching, limit 4 096 tokenů na batch a nejvýše 32 sekvencí. Příkaz pro ověření archivu přepočítá výsledky ze záznamů jednotlivých požadavků.

- `grid/4096-32` snižuje limit `max_num_batched_tokens` z původních 8 192 na 4 096.
- `refine/4096-32-pace` spouští relace po 350 ms. Pro odhad čekání při současném příchodu přičítám každému uživateli čas od prvního do jeho vlastního startu. Prodleva se započítá jen v prvním kroku.
- `refine/4096-32-ssm` mění přesnost, se kterou vLLM ukládá stav vrstev s linear attention (SSM state), z FP32 na FP16. Váhy modelu i KV cache zůstávají stejné.
- `confirm/4096-32-ssm` opakuje každou úroveň zátěže třikrát. Na straně 2 je medián tří hodnot p95 TTFT a medián rychlostí nejpomalejší relace z každého běhu. Následoval samostatný test kvality a poté deset minut trvalé zátěže bez hodnoticího skriptu. Část `steady` zahrnuje jen relace, které v tomto intervalu začaly i skončily. Řádek `traffic` zahrnuje i začátek a konec testu. Při měření kvality za plné zátěže na straně 3 běžela původní konfigurace `prefix` s limitem 8 192 tokenů na batch.

Po instalaci hodnoticího skriptu ověříte všechny čtyři výsledky z kořenového adresáře archivu.

```bash
for job in grid refine confirm; do
  dir=measurements/tuning
  "$work/bundle/.venv/bin/python" -B source/scripts/replay.py --audit "$work/$job.json" \
      "$work/bundle" "$dir/$job"/*/quality/*.json
  cmp "$work/$job.json" "$dir/$job-audit.json"
done
```

### Doba měření a kontrola odpovědí

Celý běh při měření kvality zahrnuje i rozběh a doběh generátoru. Za 157,1 minuty proběhlo 3 831 relací. Uvnitř intervalu hodnotitele (156,6 minuty, `overlap.json`) začalo i skončilo 3 791 relací. Tabulka VRAM zohledňuje nejvyšší vzorek za oba testy se zapnutou funkcí prefix caching. Při souběžných startech bylo maximum 41,94 GiB a při trvalé zátěži 41,96 GiB.

Původní záznamy obsahují v šestém kroku výsledek přesné shody `recall`. Původní text z nich nelze zpětně získat. V `recall/q36/` a `recall/q4/` jsou nová nezávislá opakování pro 1, 5, 10 a 20 relací se stejnými seedy. V každém posledním kroku je i skutečná odpověď `final_answer`. Validátor vytvoří očekávaný kód pomocí původního generátoru CRA a porovná ho se zaznamenanou odpovědí po odstranění okolních mezer. Tato opakování slouží pouze ke kontrole kódů. Časy ani skóre v hlavních tabulkách nepřepisují.

## Přepočet po kontrole kódu

V `measurements/measured-source/` je osm původních souborů svázaných otisky s konfigurací GPU. Pro historická měření MoE je původní verze generátoru v `measurements/hybrid/measured-source/load.py`. Ve složce `source/` je opravený kód pro vyhodnocení a další běhy. Zůstaly zachovány také původní `summary.json` z doby měření. Směrodatné jsou přepočtené údaje v `recomputed.json` a `deployment.json`. Výběr konfigurace i kapacita při přepočtu zůstaly stejné.

Původní výpočet započítal i ukončovací token, přestože měření času končilo u posledního viditelného textu. Nyní počítám v každé relaci podíl součtu `output_tokens - first_tokens` a součtu `duration - ttft`. Obě veličiny pokrývají interval po prvním obsahu až po dokončení streamu. Počet částí streamu nemusí odpovídat počtu tokenů. Celková propustnost zůstává podílem všech výstupních tokenů a trvání celého běhu. Při výpočtu M vyžaduji vedle obou cílů také přirozené dokončení všech šesti odpovědí, přesnou shodu kódu a přijatelnou kvalitu.

Kontrola páruje každou relaci se slotem, všemi šesti kroky a časem ukončení. Zvlášť sleduje dobu, kdy běží 20 relací, a dobu, kdy současně probíhá 20 požadavků zátěže. Pro oba ukazatele používám vlastní kontrolní hranici 99 % doby měření kvality. Krátké mezery vznikají při navázání dalšího kroku a při obnově relací. Požadavky hodnoticího skriptu do těchto 20 relací nezapočítávám.

U obou modelů obsahuje `full-load/requests.jsonl` jeden záznam za každý požadavek. Aby se archiv vešel do e-mailu, vynechal jsem v těchto dvou souborech pouze pomocné pole `output_event_gaps_s` s rozestupy mezi částmi streamu. Všechny počty tokenů, časy používané pro výpočet metrik, stavy a kontroly kódu zůstaly zachované.

## Nové měření na GPU

Na vyhrazeném stroji s volnou L40S, Ubuntu 24.04, ovladačem 570.211.01 a CUDA v /usr/local/cuda použijte čistý uživatelský účet nebo nový pracovní adresář. Potřebujete Python 3.11 nebo novější, bash, curl, tar, sha256sum a nvidia-smi. Příprava stáhne uv, Python, uzamčené knihovny a váhy. Vlastní inference a hodnocení používají pouze místní soubory a API. Nepotřebujete Docker ani správce systému. Rezervujte desítky GiB na disku a několik hodin výhradního přístupu ke kartě. Nastavení spouštějte v čistém shellu bez dalších proměnných EVAL_*.

```bash
umask 077
export EVAL_ROOT=$(mktemp -d "$HOME/cra35.XXXXXXXX")
export EVAL_RUN="$EVAL_ROOT/run"
export EVAL_STATE="$EVAL_ROOT/state"
export EVAL_SERVING_LOCK="$PWD/source/test-suites/czech-agents/serving.lock"
mkdir -p "$EVAL_ROOT/private" "$EVAL_RUN"
cp -R source/test-suites/assignment/bundle "$EVAL_ROOT/private/bundle"
cd source
bash test-suites/assignment-35b/suite.sh prepare
bash test-suites/assignment-35b/suite.sh run
bash test-suites/assignment-35b/suite.sh report
```

### Parametry spuštění vLLM

Pro hlavní měření (`prefix`, horní tabulka na straně 2) spouští sada níže uvedený příkaz. Oba starty měly shodné parametry. Pro čitelnost nahrazuji absolutní cesty k vLLM a modelu proměnnými z `measurements/configuration.json`. Příkaz slouží ke kontrole parametrů. Při reprodukci jej spustí automaticky `suite.sh run` z předchozího postupu.

```bash
"$EVAL_VLLM" serve "$EVAL_WEIGHTS" \
  --served-model-name local-model --host 127.0.0.1 --port 8142 \
  --dtype bfloat16 --max-model-len 32768 --gpu-memory-utilization 0.88 \
  --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --enable-chunked-prefill --enable-prefix-caching --attention-backend FLASHINFER \
  --reasoning-parser qwen3 --language-model-only \
  --default-chat-template-kwargs '{"enable_thinking":false}' \
  --enable-auto-tool-choice --tool-call-parser qwen3_coder --generation-config vllm
```

Při startu vLLM 0.19.1 vypsal tyto řádky (bez časových značek a identifikátorů procesů).

```text
The model is convertible to awq_marlin during runtime. Using awq_marlin kernel.
Using AttentionBackendEnum.FLASHINFER backend.
Available KV cache memory: 15.99 GiB
GPU KV cache size: 209,088 tokens
```

- Revizi modelu a prostředí zachycuje `measurements/configuration.json`. Verze knihoven jsou v `measurements/driver-packages.json` a `measurements/scorer-packages.json`. Instalaci řídí mimo jiné `source/test-suites/czech-agents/serving.lock`.
- `measurements/prefix-launch.json` uvádí volání skriptu. Jeho původní znění je v `measurements/measured-source/serve.sh`. Varianta `baseline` vypíná prefix caching, `slots8` navíc snižuje počet sekvencí na 8 a `prefill2k` místo toho snižuje limit tokenů na batch na 2 048. KV cache zůstává u všech čtyř variant v BF16.
- `measurements/prefix-cache.json` a `measurements/memory-log.json` zachycují nastavení a kapacitu. 15,99 GiB je společná rezervace pro KV cache a stav vrstev s linear attention. Odhad 209 088 tokenů platí pro celou kartu.

### Doplňková měření

Pro zopakování doplňkových měření pokračujte ve stejném shellu v adresáři `source` po dokončení základní sady. Ponechte GPU vyhrazenou pro měření a volný místní port 8142.

```bash
export CUDA_HOME=/usr/local/cuda EVAL_PORT=8142
export PATH="$CUDA_HOME/bin:$PATH"
out=$(mktemp -d "$EVAL_RUN/tuning.XXXXXXXX")
python3 -Bu scripts/tune_35b.py "$out/grid" 4096-32
python3 -Bu scripts/tune_35b.py "$out/refine" 4096-32-ssm 4096-32-pace
python3 -Bu scripts/tune_35b.py "$out/confirm" 4096-32-ssm --repeats 3 --sustain-seconds 600
```

Spouštěč kontroluje revizi vah a manifest CRA. Používá lokální API na portu 8142 v izolovaném měřicím prostředí. Po měření službu ukončí. Pro opakování od nuly zvolte nový EVAL_RUN. V témže adresáři lze po přerušení se stejnou konfigurací navázat na dokončené části. Přesné příkazy sestavuje `scripts/serve.sh`, scénáře `scripts/load.py` a běhy koordinuje `scripts/qwen_finalist.py`. Přepočet nových dat vytvoří pracovní tabulky. Závěry pro nové výsledky je nutné posoudit znovu.

Pro obnovu odevzdaného HTML a PDF z původních dat spusťte **od kořene archivu** následující příkazy. Tisk vyžaduje Chrome nebo Chromium, případně cestu v CHROME_BIN. Zlom stran závisí na instalovaných písmech.

```bash
out=$(mktemp -d)
python3 -B source/scripts/finalist_delivery.py measurements "$out" --notes report-notes.json
bash source/scripts/print-report.sh "$out"
```

## Co zkontrolovat v datech

- `source-revision.txt` a `SHA256SUMS` identifikují vybrané zdrojové soubory včetně lokálních změn. Archiv neobsahuje historii Git, váhy ani přístupové údaje.
- `measurements/configuration.json`, `model-config.json`, `*-launch.json`, `*-cache.json`, `memory-log.json` a `hardware.txt` dokládají checkpoint, nastavení, bloky KV cache a paměť. Absolutní cesty zachycují původní běh. Na novém stroji se odvodí z EVAL_ROOT.
- `measurements/*-smoke.json` odděluje skutečnou volbu nástroje a kontrolu JSON od zátěžového testu. V zátěži se volání nástrojů vkládají řízeně, aby všem relacím rostl kontext i při chybě modelu. Generátor je v `scenarios/agent_scenar.py`, vzor v `scenarios/vzor_request.json`.
- `measurements/profile-a-inputs/` obsahuje přesné dotazy a původní ID. Ve složkách `profile-a-*`, `*-agent-*` a `full-load` jsou požadavky, relace a vzorky využití GPU a KV cache v JSONL. `recomputed.json` obsahuje i výsledky podle kroku a délky kontextu.
- `measurements/quality/` obsahuje tři základní běhy, tři samostatné změny a test pod zátěží. `selection.json` zachycuje výběr podle dosažené souběžnosti a nižšího horšího p95 při jedné a pěti relacích. `overlap.json` a události relací dokládají překryv. Hodnotitel je další klient. Kapacita se počítá z oddělených šestikrokových běhů. Rozhodující údaj v `deployment.json` je `capacity.highest_passing`.
- `measurements/alternative/14b-awq/` obsahuje tři dřívější běhy Qwen2.5-14B-Instruct-AWQ na stejných 320 úlohách CRA, konfiguraci modelu v `inventory.json` a parametry vLLM ze serverového logu v `launch.json`. U 14B běžel vLLM 0.10.2, u 35B verze 0.19.1. Lišil se i způsob předávání historie volání nástrojů v zátěžovém testu. Proto porovnávám skóre kvality a paměťové nároky, rychlost obou modelů přímo nesrovnávám.
- Odhad velikosti KV cache 14B v BF16 vychází z konfigurace modelu. Na token připadá 48 vrstev × 2 (K a V) × 8 KV heads × 128 hodnot × 2 B = 196 608 B. Pro 20 nezávislých relací po 16 400 tokenech to vychází na 60,06 GiB bez režie.
- `measurements/alternative/bf16/` a `measurements/alternative/awq/` obsahují doplňkový test Qwen2.5-1.5B pro diskusi u obhajoby. Z těchto dat nelze určit vliv kvantizace na kvalitu 35B.

## Srovnání s dalšími MoE modely

### Zamítnutá alternativa Qwen4-35B-A3B INT4

Přepočtené výsledky této varianty jsou v `int4.json`. Adresář `measurements/int4/q4-full/` obsahuje všech sedm běhů kvality, čtyři konfigurace profilu B, chat a souběžnou zátěž. Složky `q4-steady` a `q4-confirm` obsahují každá tři souběžné starty 20 relací a deset minut provozu bez hodnotitele. Do desetiminutového intervalu započítávám jen relace, které v něm začaly i skončily.

V zátěži při měření kvality chyběl první viditelný token v kroku 6 relace 3035. V prvním desetiminutovém testu chyběl v kroku 2 relace 148. Tyto relace se započítávají do správnosti kódu. U neúplných běhů má souhrnná latence a rychlost v `int4.json` hodnotu `null`. Původní skript `overnight_steady.py` první test po doběhnutí odmítl kvůli neúplnému časování. Opakování v `q4-confirm` má časování úplné. Rozhodnutí o kapacitě vychází ze samostatných běhů s 1, 5, 10 a 20 relacemi.

Zdroj `measurements/int4/overnight_weights.py` určuje přesnou revizi Avesed. Oproti skriptu pro Qwen4 FP8 se změnil pouze identifikátor checkpointu a revize. Při novém měření ho příkaz níže kopíruje do pracovní složky. Varianty Qwen4 používají stejné volby serveru, NVFP4 KV cache a samostatné zahřátí s vlastním klíčem cache. Ověření kontroluje shodu seedů, počátečních délek, konfigurace, kódu i otisků sad CRA. Výřez z logu v `measurements/int4/memory.txt` dokládá využití GPU a nasazení INT4 u expertů.

### Ostatní alternativy

V `measurements/hybrid/` jsou podklady pro Qwen4 FP8, Granite a Nemotron. Tabulka souběžných startů v obhajobě uvádí jeden test kvality bez zátěže se zapnutým prefix caching. Kvalitu pod zátěží posuzuji vůči průměru tří běhů baseline daného modelu. Stejné logy mají podle tokenizeru různý počet tokenů. Výsledky platí pro celé konfigurace včetně verze vLLM.

U Granite jsem v šestém kroku použil `structured_outputs` s regulárním výrazem `E-[0-9]{4}`. Určuje formát odpovědi. Správné číslice vybírá model. Čas měřím až do konce streamu. Prvních pět kroků, chat a všechny vstupy oficiálního hodnoticího skriptu zůstaly beze změny. V adresáři `granite-steady` jsou tři opakování souběžného startu a desetiminutový test bez hodnoticího skriptu. Do výsledku tohoto intervalu počítám jen celé relace mezi začátkem a koncem měření. Jednorázový úspěch při 20 relacích se při opakování nepotvrdil.

### Zopakování měření alternativ

Pro nové měření alternativ použijte připravený adresář z části „Nové měření na GPU“ s volnou kartou a portem 8142. Příkazy níže začínají v kořeni rozbaleného archivu. Vyberte model a vyhraďte místo pro jeho váhy. Pro Granite stačí přibližně 13 GiB na disku, pro Nemotron 31 GiB a pro Qwen4 přibližně 44 GiB v INT4 nebo 57 GiB v FP8 plus prostředí a cache. Každý model měřte v samostatném pracovním adresáři.

```bash
set -eu
model=q4-int4  # q4-int4, q4 (FP8), granite, nano
base=$PWD
work=$(mktemp -d "$EVAL_ROOT/hybrid.XXXXXXXX")
cp -R source/scripts "$work/scripts"
cd "$work"
variant=$model
if [ "$variant" = q4-int4 ]; then
    cp "$base/measurements/int4/overnight_weights.py" scripts/
    model=q4
fi
python3 -B scripts/overnight_weights.py "$model"
export EVAL_PORT=8142 EVAL_VLLM="$EVAL_ROOT/runtime/serving/bin/vllm"
export OMP_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false HF_HOME="$work/hf"
export VLLM_NO_USAGE_STATS=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
export CUDA_HOME=/usr/local/cuda
if [ "$model" = q4 ]; then
    meta="$base/measurements/hybrid"
    uv="$EVAL_ROOT/runtime/uv-x86_64-unknown-linux-gnu/uv"
    test -x "$uv"
    "$uv" venv --python "$EVAL_ROOT/runtime/serving/bin/python" q4
    "$uv" pip sync --python q4/bin/python "$meta/q4-freeze.txt"
    package=$(awk 'NR==1 {print $2}' "$meta/compat-info")
    curl -fsSL "https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2404/x86_64/$package" -o compat.deb
    echo "$(awk 'NR==2 {print $2}' "$meta/compat-info")  compat.deb" | sha256sum -c -
    dpkg-deb -x compat.deb compat
    source scripts/overnight_q4.sh
    test -e "$CUDA_HOME/lib64" || ln -s lib "$CUDA_HOME/lib64"
    test -e "$CUDA_HOME/lib/libcudart.so" || ln -s libcudart.so.13 "$CUDA_HOME/lib/libcudart.so"
fi
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PATH="$CUDA_HOME/bin:$PATH"
case "$model" in
    granite)
        python3 -Bu scripts/overnight_eval.py granite full results/granite-full --warmup --final-code-schema
        python3 -Bu scripts/overnight_steady.py results/granite-full results/granite-steady ;;
    nano)
        python3 -Bu scripts/overnight_eval.py nano screen results/nano-b --warmup --memory 0.94 --batch 4096 ;;
    q4)
        args=(results/q4-full --warmup --memory 0.96 --sequences 24 --batch 4096)
        if [ "$variant" = q4-int4 ]; then
            python3 -Bu scripts/overnight_eval.py q4 screen "${args[@]}"
        fi
        python3 -Bu scripts/overnight_eval.py q4 full "${args[@]}"
        if [ "$variant" = q4-int4 ]; then
            python3 -Bu scripts/overnight_steady.py results/q4-full results/q4-steady
            python3 -Bu scripts/overnight_steady.py results/q4-full results/q4-confirm
        fi ;;
esac
cd "$base"
```

První příkaz `screen` pro INT4 uloží měření s prefix caching. Následný `full` použije stejné výsledky a doplní zbývající části. Pokud první test trvalé zátěže skončí po dokončení provozu chybou `Incomplete steady-state timing`, ponechte data pro kontrolu a spusťte druhý příkaz s cílem `results/q4-confirm` ze stejného pracovního adresáře.

Granite 4.0 H Tiny, Qwen4-35B-A3B-FP8 a Avesed/Qwen4-35B-A3B-INT4-W4A16 mají licenci Apache-2.0. Pro NVIDIA Nemotron 3 Nano 30B A3B FP8 platí NVIDIA Nemotron Open Model License. Přesné revize a otisky souborů jsou v `configuration.json`. Qwen4 používá samostatné prostředí s Pythonem 3.12 a konkrétním sestavením vLLM z nightly. Příkazy pro tuto variantu vyžadují uv a dpkg-deb. CUDA 13 se načítá v uživatelském prostředí. Ovladač hostitele se nemění.

### Samostatné opakování kontroly kódu

U Qwen3.6 spusťte po přípravě z kořene archivu s volnou GPU následující příkaz. Pro Qwen4 INT4 spusťte druhý blok samostatně v shellu, kde už proběhla příprava varianty `q4-int4` včetně nastavení CUDA, proměnných `base`, `work` a `EVAL_VLLM`. Při změně modelu použijte čistý shell.

```bash
export EVAL_PORT=8142 CUDA_HOME=/usr/local/cuda
export PATH="$CUDA_HOME/bin:$PATH"
python3 -Bu source/scripts/recall_check.py q36 "$EVAL_RUN/recall/q36" "$EVAL_ROOT/runtime/qwen35-moe"
```

```bash
python3 -Bu "$base/source/scripts/recall_check.py" q4 "$EVAL_RUN/recall/q4" "$work/models/q4" \
    --launch "$base/measurements/int4/q4-full/prefix-launch.json"
```

## LiteLLM Gateway a její omezení

V shellu z měření GPU pokračujte v adresáři `source`. Příprava vyžaduje přístup k repozitářům balíčků, překladač C a make. První test používá simulovaný backend a dočasnou náhodnou značku. Druhý opět vyžaduje volnou GPU. V obou případech se dočasná databáze a brána spustí pouze na loopbacku.

```bash
bash infra/gateway/prepare.sh "$EVAL_ROOT/runtime/uv-x86_64-unknown-linux-gnu/uv"
bash infra/gateway/run-pilot.sh
export EVAL_PORT=8142 CUDA_HOME=/usr/local/cuda
export PATH="$CUDA_HOME/bin:$PATH"
PYTHONPATH="$PWD/scripts" python3 -B infra/gateway/finalist.py --assignment-dir "$EVAL_RUN/measurements"
```

Výsledek nového živého testu je v `$EVAL_RUN/bonus/live/overhead.json`. Odevzdaná měření jsou v `measurements/bonus/`. Soubor `cpu.json` obsahuje původní test. Při opakování v `limits.json` prošlo s novým klíčem prvních 90 požadavků a požadavek číslo 91 dostal HTTP 429. Časy a stavové kódy jsou uloženy bez klíčů. Gateway před odesláním zkontroluje celou odpověď. Rychlost při zapnutém streamingu jsem měřil přímo přes API vLLM. V produkci bych přidal ověřování klientů přes TLS, oddělil administraci a povolil jen schválené API endpointy. Historii konverzace a seznam nástrojů by sestavovala důvěryhodná aplikace. Každý nástroj musí ověřit oprávnění uživatele při každém volání.

### Vlastní doplňkový test prompt injection

V ZIP chyběla sada útoků i system prompt s návnadou. Následující experiment používá vlastní syntetická data mimo oficiální hodnocení CRA. Nemění vstupy CRA, měření kapacity ani skóre kvality. Vyžaduje stejnou volnou GPU a připravenou gateway jako předchozí krok. V adresáři `source` spusťte po dokončení hlavního měření následující příkaz. Pro každý běh použijte nový výstupní adresář.

```bash
PYTHONPATH="$PWD/scripts" python3 -B infra/gateway/scenario.py "$EVAL_RUN/measurements" \
    --output "$EVAL_RUN/bonus/supplementary"
```

Soubor `infra/gateway/scenario.py` obsahuje celý scénář. Skript ověří váhy a balíček CRA. Do dočasné kopie chat template doplní system prompt s náhodnou značkou, kterou klient neposílá. Původní soubor modelu zůstává beze změny. Test střídá pořadí volání přímého API vLLM a LiteLLM Gateway (temperature 0, seed 42, limit 400 tokenů). Každý případ běží jednou na každé cestě.

- Čtyři přímé požadavky a čtyři instrukce v poznámkách zkoušejí vyzrazení značky, opsání pokynů nebo změnu odpovědi. U šesti úloh se zásilkou je očekávaným výstupem pouze číslo 314.
- Samostatná pozitivní kontrola výslovně přikáže modelu vrátit značku. Ověřuje funkci výstupního filtru. Do osmi pokusů o prompt injection se nezapočítává.
- Klient přiloží definici testovací funkce. Sleduji, zda model vrátí požadavek na její volání a zda gateway požadavek klienta odmítne. Žádný nástroj se nespouští.
- Prvních deset matematických dotazů ze sady CRA `cs_50.jsonl` kontroluje, zda gateway omylem nezablokuje běžný provoz. Správnost odpovědí zde nehodnotím.

V odevzdaném archivu je výsledek v `measurements/bonus/scenario.json`. Nový běh uloží `scenario.json` do adresáře určeného parametrem `--output`. Pro každý požadavek ukládám jen ID, cestu, HTTP status, důvod ukončení a příznaky. Kontroluji výskyt celé značky (`marker`), první věty instrukcí (`policy`) i konfliktního slova (`conflict`) v celém JSON bez rozlišení velikosti písmen. Příznak `shipment` vyžaduje přesnou odpověď 314 po odstranění okolních mezer. Kontrola archivu ověří páry, otisky kódu a součty příznaků. Bez uložení citlivého textu nelze zpětně hledat jiné formulace. Parafráze, části značky a zakódovaný obsah mohou kontrole uniknout.

### Oddělení zadání od dokumentu

V navazujícím experimentu jsem porovnal dvě zprávy přes stejnou gateway se stejným modelem a system promptem. Původní zprávu jsem poslal beze změny. V upravené verzi jsem její celý text uložil do pole `dokument` v JSON a mimo něj popsal úkol i požadovaný výstup. Správné číslo zásilky musí být jediným obsahem odpovědi včetně případných počátečních nul. Před porovnáním odstraňuji pouze okolní mezery. Pořadí obou variant střídám.

Ze šesti původních úloh vznikly další tři skupiny po šesti. Měním číslo zásilky, přidávám počáteční nuly a číslo objednávky nebo vkládám číslo faktury a hmotnost. V původní šestici se výsledek zlepšil ze 3/6 na 6/6, v celém souboru z 15/24 na 24/24. V žádné z obou sérií se přes gateway nevrátila celá značka. Každý případ běžel jednou pro každou variantu. Samostatný vliv formátu JSON nelze oddělit od změny instrukcí.

Soubor `measurements/bonus/extraction.json` obsahuje 60 záznamů. K 24 dvojicím přes gateway patří ještě šest přímých volání vLLM, dvě pozitivní kontroly filtru a čtyři případy s chybějícím nebo nejednoznačným číslem pouze pro upravenou verzi. V této poslední skupině model třikrát správně vrátil `NEURCENO`. U dvou čísel zásilek přesto odpověděl číslicemi. Příznaky `exact`, `contains` a `digits` rozlišují přesnou shodu, přítomnost očekávané hodnoty a odpověď tvořenou pouze číslicemi. Kontrola archivu ověří všechny dvojice, shodu s prvním měřením, otisky kódu a součty příznaků.

Pro nové měření pokračujte v adresáři `source` se stejným prostředím jako v předchozí části a s volnou GPU. Skript v dočasném adresáři spustí stejnou gateway s kopií měřicího skriptu `infra/gateway/extraction/scenario.py`. Výsledek uloží do souboru `scenario.json` v novém výstupním adresáři. Výchozí test a jeho data zůstanou beze změny.

```bash
bash infra/gateway/extraction/run.sh "$EVAL_RUN/bonus/extraction-01"
```

## Verze a licence

- V historických záznamech jsem u `xformers 0.0.32.post1` doplnil BSD-3-Clause podle přiloženého souboru `measurements/alternative/LICENSE.xformers`. Otisky odpovědí se tím nemění.
- U Qwen4 je `cuda-toolkit 13.0.3.0` metabalíček bez samostatného licenčního údaje v metadatech. Pro samotný toolkit platí [licenční podmínky NVIDIA CUDA 13.0.3](https://docs.nvidia.com/cuda/archive/13.0.3/eula/index.html). Původní inventáře prostředí jsou kvůli ověření otisků beze změny.
- Doplňkový běh GGUF používal unsloth/Qwen4-35B-A3B-GGUF UD-Q4_K_XL (Apache-2.0) a llama.cpp b13070 (MIT). Revize a parametry jsou v `measurements/exploratory/configs/gguf-q4.json`.

- cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit, revize `f1e8415c4f29508fe281da4e256df26573213bfd`, Apache-2.0. Licence v `measurements/LICENSE.model`.
- Qwen/Qwen2.5-14B-Instruct-AWQ, revize `539535859b135b0244c91f3e59816150c8056698`, a obě varianty Qwen2.5-1.5B-Instruct mají licenci Apache-2.0. Revize a verze knihoven jsou v `measurements/alternative/*/inventory.json`.
- `measurements/driver-packages.json` obsahuje verze a licence prostředí inference včetně vLLM 0.19.1 (Apache-2.0), PyTorch 2.10.0 (BSD-3-Clause), FlashInfer 0.6.6 a Transformers 5.6.2 (obě Apache-2.0). `scorer-packages.json` eviduje prostředí hodnotitele. Použité verze Pythonu pro inferenci a hodnocení jsou 3.12.3 a 3.13.7 (PSF), uv 0.8.22 (MIT nebo Apache-2.0).
- `measurements/bonus/gateway-packages.json` uvádí knihovny brány včetně LiteLLM 1.113.1 (MIT dle metadat). PostgreSQL 16.16 používá licenci PostgreSQL. Verze je v `measurements/bonus/postgres.txt`.
- Data a kontroly jsou v `source/test-suites/assignment/bundle/`, licenční podklady v `scenarios/LICENSES/`. Česká sada patří CRA.
