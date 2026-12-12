# Jedna L40S a Qwen3.6-35B-A3B

**TLP CRA: AMBER** · Podklady pro komisi. Archiv obsahuje i původní vstupy CRA a odpovědi hodnotitele. Uchovávejte ho neveřejně.

Začněte souborem [report.pdf](report.pdf). V [review.md](review.md) jsou podklady k obhajobě. Všechny cesty níže platí od kořene rozbaleného archivu. V běžném checkoutu odpovídá adresář `source/` kořeni repozitáře. Pro novou sadu v repozitáři použijte `./eval verify assignment-35b`, `./eval prepare assignment-35b` a `./eval run assignment-35b trial-01`. Starší sada `assignment` používá jiný model.

## Ověření výsledků bez GPU

První kontrola potřebuje jen standardní knihovnu Pythonu (doporučen Python 3.12 nebo novější). Ověří manifest, vstupy, otisky kódu měření a rekonstrukci chatu. Znovu spočítá tabulky z požadavků, vzorků GPU a výsledků hodnotitele. Porovná HTML a data s odevzdanými soubory. PDF má vlastní kontrolní součet. Soubor SHA256SUMS ověřuje integritu, původ archivu musí garantovat předávací kanál.

```bash
python3 -B source/scripts/validate_delivery.py .
```

Druhá kontrola znovu vyhodnotí uložené odpovědi bez inference. Použijte Linux x86_64 a Python 3.13 s modulem venv. Kvůli integritě archivu instalujte do pracovní kopie. Instalace hodnotitele používá výhradně přiložené balíčky.

```bash
umask 077
work=$(mktemp -d)
cp -R source/test-suites/assignment/bundle "$work/bundle"
mkdir "$work/bin"
ln -s "$(command -v python3.13)" "$work/bin/python3"
export PATH="$work/bin:$PATH"
bash "$work/bundle/instalace_offline.sh"
"$work/bundle/.venv/bin/python" -B source/scripts/replay.py --record-ifeval-variation \
    "$work/bundle" measurements/quality/*.json measurements/alternative/*/score-*.json
```

Kontrola porovnává i rozhodnutí u jednotlivých případů. Bez volby pro diagnostiku skončí při první odchylce. U IFEval může detektor jazyka vyhodnotit stejný výstup různě. Při diagnostice přehrávám každou sadu IFEval přesně dvacetkrát se seedy knihovny langdetect 0 až 19. Měním jen nastavení detektoru při následné analýze. Všechny původní odpovědi a skóre, skript CRA, pořadí a seed inference 42 zůstávají beze změny. Do kontrolní analýzy zahrnuji výhradně pozorovanou odchylku jedné instrukce u ifeval_3608. Jiné rozdíly nebo trvalý nesoulad kontrolu zastaví. Pro každý výsledek je v `measurements/validation/replay.json` pod otiskem SHA-256 uložen celý průběh včetně odchylek. Protokol je v `measurements/validation/replay.log`. U příkazu výše lze nahradit `--record-ifeval-variation` za `--audit "$work/replay.json"` a ověřit shodu pomocí `cmp "$work/replay.json" measurements/validation/replay.json`.

## Přepočet po kontrole kódu

V `measurements/measured-source/` je osm původních souborů svázaných otisky s konfigurací GPU. Ve složce `source/` je opravený kód pro vyhodnocení a další běhy. Zůstaly zachovány také původní `summary.json` z doby měření. Směrodatné jsou přepočtené údaje v `recomputed.json` a `deployment.json`. Výběr konfigurace i kapacita při přepočtu zůstaly stejné.

Původní rychlost zahrnovala ukončovací token, ale čas končil posledním viditelným textem. Nyní počítám v každé relaci podíl součtu `output_tokens - first_tokens` a součtu `duration - ttft`. Obě veličiny pokrývají interval po prvním obsahu až po dokončení streamu. Počet částí streamu nemusí odpovídat počtu tokenů. Celková propustnost zůstává podílem všech výstupních tokenů a trvání celého běhu. Při výpočtu M vyžaduji vedle obou cílů také přirozené dokončení všech šesti odpovědí, přesnou shodu kódu a přijatelnou kvalitu.

Kontrola páruje každou relaci se slotem, všemi šesti tahy i koncem. Zvlášť sleduje dobu, kdy běží 20 relací, a dobu, kdy současně probíhá 20 požadavků zátěže. Pro oba ukazatele používám vlastní kontrolní hranici 99 % doby měření kvality. Krátké mezery vznikají při navázání dalšího kroku a při obnově relací. Hodnotitele do dvacítky nezapočítávám.

## Nové měření na GPU

Na vyhrazeném stroji s volnou L40S, Ubuntu 24.04, ovladačem 570.211.01 a CUDA v /usr/local/cuda použijte čistý uživatelský účet nebo nový pracovní adresář. Potřebujete Python 3, bash, curl, tar, sha256sum a nvidia-smi. Příprava stáhne uv, Python, uzamčené knihovny a váhy. Vlastní inference a hodnocení používají pouze místní soubory a API. Nepotřebujete Docker ani správce systému. Rezervujte desítky GiB na disku a několik hodin výhradního přístupu ke kartě. Nastavení spouštějte v čistém shellu bez dalších proměnných EVAL_*.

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

Spouštěč kontroluje revizi vah a manifest CRA. Používá lokální API na portu 8142 v izolovaném měřicím prostředí. Po měření službu ukončí. Pro opakování od nuly zvolte nový EVAL_RUN. V témže adresáři lze po přerušení se stejnou konfigurací navázat na dokončené části. Přesné příkazy sestavuje `scripts/serve.sh`, scénáře `scripts/load.py` a běhy koordinuje `scripts/qwen_finalist.py`. Přepočet nových dat vytvoří pracovní tabulky. Závěry pro nové výsledky je nutné posoudit znovu.

Pro obnovu odevzdaného HTML a PDF z původních dat spusťte **od kořene archivu** následující příkazy. Tisk vyžaduje Chrome nebo Chromium, případně cestu v CHROME_BIN. Zlom stran závisí na instalovaných písmech.

```bash
out=$(mktemp -d)
python3 -B source/scripts/finalist_delivery.py measurements "$out" --notes report-notes.json
bash source/scripts/print-report.sh "$out"
```

## Co zkontrolovat v datech

- `source-revision.txt` a `SHA256SUMS` identifikují vybrané zdrojové soubory včetně lokálních změn. Archiv neobsahuje historii Git, váhy ani přístupové údaje.
- `measurements/configuration.json`, `model-config.json`, `*-launch.json`, `*-cache.json`, `memory-log.json` a `hardware.txt` dokládají checkpoint, nastavení, bloky cache a paměť. Absolutní cesty zachycují původní běh. Na novém stroji se odvodí z EVAL_ROOT.
- `measurements/*-smoke.json` odděluje skutečnou volbu nástroje a kontrolu JSON od zátěžového testu. V zátěži se volání nástrojů vkládají řízeně, aby všem relacím rostl kontext i při chybě modelu. Generátor je v `scenarios/agent_scenar.py`, vzor v `scenarios/vzor_request.json`.
- `measurements/profile-a-inputs/` obsahuje přesné dotazy a původní ID. Ve složkách `profile-a-*`, `*-agent-*` a `full-load` jsou požadavky, relace a vzorky prostředků v JSONL. `recomputed.json` obsahuje i rozpad podle kroku a délky kontextu.
- `measurements/quality/` obsahuje tři základní běhy, tři samostatné změny a test pod zátěží. `selection.json` zachycuje výběr podle dosažené souběžnosti a nižšího horšího p95 při jedné a pěti relacích. `overlap.json` a události relací dokládají překryv. Hodnotitel je další klient. Kapacita se počítá z oddělených šestikrokových běhů. Rozhodující údaj v `deployment.json` je `capacity.highest_passing`.
- `measurements/alternative/` obsahuje dřívější měření Qwen2.5-1.5B v BF16 a AWQ. Rozdíl mezi modely 1,5B a 35B nelze připsat samotné kvantizaci. Vliv kvantizace u 35B by vyžadoval stejný model v BF16 na větším stroji.

## Brána a její omezení

V shellu z měření GPU pokračujte v adresáři `source`. Příprava vyžaduje přístup k repozitářům balíčků, překladač C a make. První test používá simulovaný backend a dočasnou náhodnou značku. Druhý opět vyžaduje volnou GPU. V obou případech se dočasná databáze a brána spustí pouze na loopbacku.

```bash
bash infra/gateway/prepare.sh "$EVAL_ROOT/runtime/uv-x86_64-unknown-linux-gnu/uv"
bash infra/gateway/run-pilot.sh
export EVAL_PORT=8142 CUDA_HOME=/usr/local/cuda
export PATH="$CUDA_HOME/bin:$PATH"
PYTHONPATH="$PWD/scripts" python3 -B infra/gateway/finalist.py --assignment-dir "$EVAL_RUN/measurements"
```

Výsledek nového živého testu je v `$EVAL_RUN/bonus/live/overhead.json`. Odevzdaná měření jsou v `measurements/bonus/`. Brána ověřuje chráněný chat se sestavením celé odpovědi před odesláním. Měření rychlosti streamované služby proběhlo přímo proti vLLM. Do provozu by před tuto vrstvu patřila autentizace klienta přes TLS, oddělení administrace a povolení pouze schválené cesty. Důvěryhodná aplikace by sama doplňovala historii a oprávnění k nástrojům. Přístupová práva musí prověřit vykonavatel každého nástroje. Přesný filtr nezachytí parafráze, kódování ani nepřímou instrukci ve vloženém dokumentu. Dodané soubory neobsahovaly oficiální útoky ani dotčenou systémovou instrukci. Výsledky pilotu proto dokládají konkrétní technické kontroly a izolaci klíčů. Po doplnění vstupů je nutné zopakovat samostatný test úniků.

## Verze a licence

- cyankiwi/Qwen3.6-35B-A3B-AWQ-4bit, revize `f1e8415c4f29508fe281da4e256df26573213bfd`, Apache-2.0. Licence v `measurements/LICENSE.model`. Obě varianty Qwen2.5-1.5B-Instruct jsou Apache-2.0. Přesné revize a knihovny mají v `measurements/alternative/*/inventory.json`.
- `measurements/driver-packages.json` obsahuje verze a licence prostředí inference včetně vLLM 0.19.1 (Apache-2.0), PyTorch 2.10.0 (BSD-3-Clause), FlashInfer 0.6.6 a Transformers 5.6.2 (obě Apache-2.0). `scorer-packages.json` eviduje prostředí hodnotitele. Použité verze Pythonu pro inferenci a hodnocení jsou 3.12.3 a 3.13.7 (PSF), uv 0.8.22 (MIT nebo Apache-2.0).
- `measurements/bonus/gateway-packages.json` uvádí knihovny brány včetně LiteLLM 1.113.1 (MIT dle metadat). PostgreSQL 16.16 používá licenci PostgreSQL. Verze je v `measurements/bonus/postgres.txt`.
- Data a kontroly jsou v `source/test-suites/assignment/bundle/`, licenční podklady v `scenarios/LICENSES/`. Česká sada patří CRA.
