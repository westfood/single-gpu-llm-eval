# Balíček pro řešitele: kontrola kvality výstupu LLM služby

Tento balíček slouží k **opakovatelnému měření kvality** vaší služby před a po každém kompromisu (kvantizace,
8bitová KV cache, kratší kontext, jiné nastavení). Vše běží **offline** proti vašemu lokálnímu API, bez internetu a bez
externích služeb.

## Požadavky
- Linux, Python **3.13** (conda je v pořádku), běžící OpenAI-kompatibilní API (např. vLLM) s podporou volání nástrojů
  (tool calling) pro sadu `bfcl`.
- Žádná instalace z internetu.

## Instalace (offline)
```bash
bash instalace_offline.sh
```
Vytvoří prostředí `.venv` z lokálních balíčků (`wheels/`) a ověří kontrolní součty (`SHA256SUMS`).

## Spuštění
```bash
export LLM_API_KEY=...   # jen pokud API klíč vyžaduje; nikdy jej nepište do příkazu ani do výsledků
.venv/bin/python kvalita.py --url http://localhost:8000/v1 --model NAZEV_MODELU --label baseline --out vysledky/baseline.json
```
Pro rychlou zkoušku: přidejte `--limit 5` (takové výsledky jsou **neplatné** pro odevzdání).
Souběžnost požadavků nastavíte `--concurrency N` (výchozí 4).

## Sady (adresář `data/`)
| Sada | Co měří | Rozsah | Metrika |
|---|---|---|---|
| gsm8k | matematické uvažování | 100 | přesná shoda čísla |
| ifeval | dodržení formálních instrukcí | 100 | podíl splněných instrukcí |
| bfcl | správné volání nástroje a argumentů (zjednodušená kontrola) | 50 | shoda názvu a argumentů |
| needle | údaj ukrytý v kontextu (4 a 16 tisíc tokenů, odhad) | 20 | přesná shoda |
| cs | česká sada: slovní úlohy, instrukce, znalosti | 50 | skriptová kontrola |

Výsledek je procento úspěšnosti za každou sadu a jejich průměr. Podrobnosti o zdrojích a licencích: `LICENSES/ZDROJE.md`.

## Pravidla
1. Sady, kontrolní skript ani parametry **neupravujte**. Měření je platné jen s neupraveným balíčkem
   (soubor výsledků obsahuje otisky skriptu a dat, komise je ověří a odpovědi přepočítá).
2. Použité parametry jsou pevné: `temperature` 0, `seed` 42.
3. Měřte: (a) **baseline** (první funkční nasazení bez kompromisů), (b) po každém kompromisu, (c) jednou během plné
   zátěže 20 souběžných agentních relací (kontrola běží současně s vaším generátorem zátěže).
4. Odevzdáváte všechny soubory `vysledky/*.json`. Obsahují i texty odpovědí.
5. Pokud požadavky končí chybou (např. API nepodporuje `tools`, kontext je příliš krátký pro sadu `needle`), výsledek se
   počítá jako neúspěch a chyba se uvádí zvlášť. Chybu zdůvodněte v reportu, neskrývejte ji.

## Vzorový request a scénář agenta
- `vzor_request.json`: vzorový request jednoho kroku agenta s voláním nástroje.
- `agent_scenar.py`: generátor 6krokového scénáře s rostoucím kontextem a údajem ukrytým v kroku 2
  (`python agent_scenar.py --seed 1 --target-tokens 16000`). Použijte jej ve svém generátoru zátěže, aby byl scénář
  srovnatelný. Generátor zátěže si vytváříte sami.

## Omezení
Veřejné sady jsou převážně anglické a mohly být součástí trénovacích dat modelů. Slouží k porovnání konfigurací téhož modelu,
ne k absolutnímu hodnocení kvality. Přijatelnost kompromisu posuzuje komise podle pravidel v zadání.
