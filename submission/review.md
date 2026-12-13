# Qwen3.6-35B-A3B na jedné L40S

## Úvod na pět minut

**1. Kolik relací služba zvládne?** Na jedné kartě může běžet dvacet agentních relací. Pokud ale trváme na obou cílech CRA, z testovaných úrovní vychází **M = 5**. První token musí u 95 % požadavků dorazit do 2 sekund. Pak musí model v každé relaci generovat alespoň 15 tokenů za sekundu. Po zapnutí funkce prefix caching byl při 5 relacích p95 TTFT 1,46 s. Nejpomalejší relace dosáhla 33,06 tok/s. Všech 30 odpovědí se vešlo do limitu a všechny relace vrátily správný kód. Při 10 relacích už p95 TTFT vzrostl na 2,67 s.

**2. Proč právě tento model?** Díky 4bitové kvantizaci AWQ se na L40S vejdou váhy modelu Qwen3.6-35B-A3B (cyankiwi) a zbývá dostatek paměti pro KV cache při dlouhém kontextu a více souběžných relacích. Architektura Mixture of Experts (MoE) aktivuje asi 3 miliardy parametrů na token. V paměti zůstává celý model. Pro ověření vlivu AWQ na kvalitu potřebuji GPU s větší pamětí. Samotné váhy téhož modelu v BF16 vyžadují přibližně 65 GiB VRAM.

U nasazené verze AWQ zabraly váhy 22,03 GiB a vLLM vyhradil 15,99 GiB pro KV cache a průběžný stav vrstev s linear attention (SSM state). Při souběžných startech jsem naměřil nejvýše 41,94 GiB. Při trvalé zátěži dosáhlo využití 41,96 GiB a zbývalo 3,03 GiB volné VRAM.

Qwen4-35B-A3B INT4 jsem zamítl. Pět relací zvládl, při deseti překročil limit TTFT (p95 2,28 s). Při 20 relacích získal na 320 úlohách CRA 92,70 %, zatímco Qwen3.6 získal 96,07 %. Včetně rozběhu a doběhu Qwen4 vrátil chybný kód v 6 z 3 384 relací. Qwen3.6 uspěl ve všech 3 831 relacích.

**3. Kde se čeká?** Generátor postupně přidává pět odpovědí nástroje s logy. V šestém kroku musí model vrátit přesně ten chybový kód, který dostal ve druhém kroku. Generátor vkládá výsledky nástroje sám. Proto jsem zvlášť ověřil, že model ve vzorovém požadavku CRA navrhl volání `get_ticket_status` s argumentem `ticket_id=TEST-101`. Po vložení simulovaného výsledku vrátil JSON se třemi požadovanými poli a stavem „In Review“. Další případy ověřuje sada BFCL. Při 5 relacích překročil p95 TTFT u varianty baseline limit 2 s poprvé v kroku č. 3 (až 15 235 tokenů). Varianta prefix uspěla i při 25 344 tokenech. Při 10 relacích už čekání v prvním kroku trvalo příliš dlouho (p95 2,84 s). Při 20 relacích čekalo ve frontě až 16 požadavků, přestože využití KV cache nepřesáhlo 64,7 %. Latenci zvyšuje hlavně fronta a zpracování promptu (prefill). Každý běh má vlastní hodnotu `cache_salt`, aby prefix caching nemohl využít výpočty z předchozího měření.

**4. Co se stane s kvalitou?** Ve třech měřeních bez zátěže dosáhl model průměrného skóre 96,11 %. Když vedle hodnoticího skriptu běželo 20 relací, dosáhl 96,07 %. Rozdíl -0,04 procentního bodu je v mezích zadání. Za 156,6 min hodnocení začalo i skončilo 3 791 relací. Celý běh včetně rozběhu a doběhu trval 157,1 min (22 986 kroků). Všech 3 831 relací vrátilo správný kód. Za celý běh bylo p95 TTFT 1,67 s. Žádná relace nedosáhla požadovaných 15 tok/s.

**5. Co bych nasadil?** Když všech 20 uživatelů poslalo požadavek najednou, optimalizace snížila p95 TTFT z 4,74 na 4,04 s. Při trvalé zátěži jsem pak měřil samotné agenty. První token přišel včas (p95 1,49 s), ale medián rychlosti byl 10,01 tok/s. Pro 20 souběžných relací bych otestoval 4 karty L40S po 5 relacích. Požadavky bych rozděloval podle relace, aby vLLM mohl znovu využít KV cache pro shodný začátek historie. V testu s LiteLLM Gateway jsem omezil každý API klíč na dva souběžné požadavky. Požadavek druhého uživatele vždy prošel. Ve vlastním testu přes gateway neunikla testovací značka ze system promptu. Po oddělení pokynů od dokumentu a upřesnění formátu odpovědi model vrátil správné číslo zásilky ve všech 24 případech. Původně uspěl v 15 z nich.

## Otázky komise

### Proč jsem zamítl Qwen4 INT4, když generoval o něco rychleji?

Oba modely splnily cíle CRA při pěti souběžných startech. Qwen4 INT4 při deseti dosáhl v nejpomalejší relaci 19,75 tok/s, ale p95 TTFT vzrostlo na 2,28 s. Test s dvaceti souběžnými starty jsem ještě šestkrát zopakoval. Všech 120 relací vrátilo správný kód, p95 se pohybovalo od 4,57 do 4,63 s. V každém běhu byla nejpomalejší relace pod hranicí 15 tok/s.

| Kvalita na 320 úlohách CRA | Baseline (3 běhy) | Při 20 relacích | Změna v p. b. | Správný kód v souběžné zátěži |
|---|---:|---:|---:|---:|
| Qwen3.6 AWQ | 96,11 % | 96,07 % | -0,04 | 3 831/3 831 |
| Qwen4 INT4 | 94,37 % | 92,70 % | -1,67 | 3 378/3 384 |

Oba modely prošly kontrolou kvality vůči vlastní baseline. U Qwen4 nejvíce kleslo skóre BFCL, o 6 bodů. Dal jsem přednost vyššímu skóre Qwen3.6 a přesnému dohledání kódu. Poslední sloupec zahrnuje i rozběh a doběh generátoru. U Qwen4 narazily na limit 400 tokenů celkem 4 odpovědi. U jedné chybné odpovědi klient nezaznamenal první viditelný token. Proto pro tento běh neuvádím souhrnné p95 ani minimální rychlost.

### Co ukázal samostatný desetiminutový test bez hodnotitele?

Po dokončení relace ihned nastoupila další. Počítám jen celé relace uvnitř intervalu. Při prvním měření Qwen4 INT4 vrátil správný kód v 239 z 240 relací. V jednom kroku chyběl čas prvního tokenu, proto jsem měření zopakoval. V tabulce uvádím opakování s úplným časováním a dřívější optimalizované nastavení Qwen3.6.

| 20 aktivních relací | TTFT p95 | Minimum tok/s | Medián tok/s | Správný kód |
|---|---:|---:|---:|---:|
| Qwen3.6 AWQ | 1,49 s | 9,13 | 10,01 | 247/247 |
| Qwen4 INT4 | 1,52 s | 9,78 | 10,58 | 237/238 |

V obou případech se p95 vešlo do dvou sekund. Ani nejrychlejší relace Qwen4 (11,95 tok/s) nedosáhla cíle 15 tok/s. Vyšší medián rychlosti u Qwen4 tedy nezvýšil počet relací splňujících oba cíle.

### Jak dopadly ostatní modely při dvaceti souběžných startech?

Pro každý model uvádím jeden běh se zapnutou funkcí prefix caching. U Qwen3.6 jde o původní konfiguraci s limitem 8 192 tokenů na batch. Poslední sloupec uvádí jeden test kvality bez souběžné zátěže s toutéž konfigurací.

| Model | TTFT p95 | Min. tok/s | Správný kód | Skóre |
|---|---:|---:|---:|---:|
| Qwen3.6-35B-A3B AWQ | 4,74 s | 9,17 | 20/20 | 96,41 % |
| Qwen4-35B-A3B INT4 | 4,57 s | 10,04 | 20/20 | 95,52 % |
| Qwen4-35B-A3B FP8 | 18,73 s | 7,38 | 20/20 | 93,78 % |
| Nemotron 3 Nano 30B FP8 | 3,72 s | 10,41 | 17/20 | 92,92 % |
| Granite 4.0 H Tiny BF16 | 1,62 s | 26,47 | 20/20 | 82,97 % |

### Proč jsem nevybral Granite, když splnil oba rychlostní cíle?

U Granite jsem v posledním kroku zapnul ve vLLM structured outputs. Regulární výraz `E-[0-9]{4}` určuje pouze tvar odpovědi. Všechny čtyři číslice musí model vyčíst z logu. Při třech dalších souběžných startech dvaceti relací model pokaždé splnil oba cíle pro rychlost, ale správný kód vrátil jen v 57 z 60 relací. Při nepřetržitém provozu bez hodnoticího skriptu jsem započítal jen celé relace uvnitř desetiminutového intervalu. TTFT p95 bylo 0,46 s a nejpomalejší relace dosáhla 24,17 tok/s. Správný kód vrátil jen v 514 z 529 relací. Na limit 400 tokenů narazilo 33 odpovědí.

### Co se změnilo po přechodu z Qwen4 FP8 na INT4?

V konfiguraci Qwen4 má 30 vrstev označení `linear_attention` a dalších 10 označení `full_attention`. Při pěti relacích splnil Qwen4 FP8 oba cíle CRA s TTFT p95 1,41 s a minimem 34,43 tok/s. Už při deseti relacích stouplo p95 na 2,41 s.

U Qwen4 FP8 klesl podíl tokenů, pro které vLLM díky funkci prefix caching znovu využil KV cache, z 69,0 % při deseti relacích na 10,1 % při dvaceti. U Qwen3.6 byl při dvaceti relacích 70,5 %. Qwen4 FP8 proto musel znovu zpracovat mnohem větší část historie. To může vysvětlit část rozdílu v TTFT.

U Qwen4 INT4 zabral model na GPU 22,33 GiB a pro KV cache zbývalo 19,11 GiB. Při stejném nastavení vLLM se zvýšil podíl znovu použitých tokenů při 20 relacích na 69,1 %. Při 20 startech kleslo p95 TTFT z 18,73 na 4,57 s. Přesnost KV cache zůstala NVFP4. U varianty Avesed používají směrovaní experti 4bitové váhy. Další části modelu si zachovávají vyšší přesnost.

Porovnávám konkrétní nasazení. Liší se i revize vah a nastavení serverů. Stejné logy se po tokenizaci liší délkou. Qwen4 běžel na vLLM `0.35.0rc1.dev885+gcb6e3b98d` s NVFP4 KV cache, ostatní tři modely v tabulce na vLLM 0.19.1. U Nemotronu mám pouze jeden platný test kvality bez zátěže. Pokles kvality pod zátěží hodnotím vždy vůči vlastní baseline daného modelu.

### Vejde se 14B na L40S? Jakou roli hraje MoE?

Ano, soubory s váhami Qwen2.5-14B-Instruct-AWQ mají 9,29 GiB. Na 320 úlohách CRA získal tento model v průměru ze tří běhů 93,23 %, Qwen3.6-35B pak 96,11 %.

Qwen2.5-14B je dense model bez MoE. U 35B vybírá MoE pro každý token jen část expertů. Velikost KV cache závisí na tom, kolik vrstev ukládá celou historii a kolik dat každá z nich uchovává na token.

Qwen2.5-14B používá full attention ve všech 48 vrstvách. Pro každý token ukládá v BF16 klíče a hodnoty o celkové velikosti 196 608 B. Při 20 relacích po 16 400 tokenech bez sdílení historie vychází 60,06 GiB. Je to výpočet pro celý kontext, nikoli naměřená spotřeba GPU. U Qwen3.6-35B používá full attention jen 10 vrstev. Pro stejnou zátěž vychází 6,26 GiB na KV cache těchto vrstev a přibližně 1,21 GiB celkem na stavy zbývajících vrstev všech 20 relací. Další paměť zabere zarovnání bloků a ukládání mezistavů.

U kratších relací nebo při sdílení společného prefixu by 14B potřeboval méně paměti. Z výpočtu nelze určit, kolik relací by splnilo požadavky na latenci a rychlost. K tomu bych oba modely změřil na stejné verzi vLLM se stejnou historií volání nástrojů.

Kvalitu obou modelů jsem hodnotil stejným skriptem na stejných datech. U 14B běžel vLLM 0.10.2. Liší se i architektura a generace modelů, takže rozdíl ve skóre nelze připsat samotné velikosti modelu nebo kvantizaci.

### Co ukázal samostatný test Qwen2.5-1.5B?

Na tomto modelu se na kartu vešly obě varianty. Po přechodu z BF16 na 4bitovou AWQ kleslo skóre české sady z 50 na 36 %, BFCL z 90 na 84 % a průměr z 72,42 na 66,32 %. Tři měření každé varianty se shodovala. Tento výsledek platí jen pro 1,5B.

### Co se změnilo po optimalizaci vLLM?

Váhy modelu zůstaly v AWQ, KV cache v BF16 a limit souběžných sekvencí na 32. Pro 20 souběžných relací jsem nejdřív snížil `max_num_batched_tokens` z 8 192 na 4 096. Tento parametr určuje, kolik tokenů může vLLM zpracovat v jednom kroku plánovače. 95. percentil TTFT klesl na 4,25 s a nejpomalejší relace dosáhla 9,47 tok/s.

Pak jsem změnil přesnost, se kterou vLLM ukládá stav vrstev s linear attention (SSM state). Přepínač `--mamba-ssm-cache-dtype float16` změnil FP32 na FP16. První měření dalo p95 TTFT 3,98 s, minimum 9,66 tok/s a skóre 95,73 %. Pak jsem test se stejným nastavením třikrát zopakoval.

| Opakování | TTFT p95 | Nejnižší rychlost | Správný kód |
|---|---:|---:|---:|
| 1 | 4,04 s | 10,14 tok/s | 20/20 |
| 2 | 4,09 s | 9,73 tok/s | 20/20 |
| 3 | 4,01 s | 9,96 tok/s | 20/20 |

Medián tří hodnot p95 byl 4,04 s, o 14,8 % méně než u původní konfigurace `prefix`. V každém běhu jsem našel nejpomalejší relaci. Medián těchto tří rychlostí byl 9,96 tok/s. Ani jednou se nepodařilo splnit oba cíle.

Po třetím opakování jsem samostatně změřil kvalitu. Skóre 96,07 % se po zaokrouhlení shoduje se skóre na straně 3 reportu. Jde o dvě různá měření. Na straně 3 běžel hodnoticí skript současně s 20 relacemi na původní konfiguraci `prefix`.

### Pomůže, když požadavky nepřijdou všechny najednou?

Při limitu 4 096 tokenů na batch a stavu v FP32 jsem spouštěl relace po 350 ms. Při deseti relacích jsem naměřil p95 TTFT 0,85 s a minimum 16,96 tok/s. Při dvaceti relacích bylo p95 TTFT 1,59 s, ale rychlost se pohybovala jen mezi 9,83 a 12,01 tok/s.

Záleží na tom, **kdy uživatel požadavek odeslal**. Pokud požadavky přicházejí postupně, uživatelé čekají kratší dobu. Kdyby všech 20 dorazilo najednou a gateway je pouštěla dál po 350 ms, musel bych do TTFT prvního kroku započítat i čekání ve frontě. Po přičtení této prodlevy vychází odhad p95 na 5,01 s.

### Co znamená 20 relací při trvalé zátěži?

Po skončení každé relace generátor okamžitě spustil další. Po dobu deseti minut jsem měřil jen provoz agentů s nastavením SSM state v FP16. Všech 20 relací bylo aktivních po 99,85 % času. Po 99,58 % času čekalo všech 20 klientů na dokončení požadavku.

Včetně začátku a konce testu proběhlo 287 relací. Pro vyhodnocení jsem vybral 247 relací, které začaly i skončily uvnitř těchto deseti minut. Ve všech 1 482 krocích model dokončil odpověď před limitem a ve všech relacích vrátil správný kód. Při p95 TTFT 1,49 s byla rychlost 9,13 až 10,70 tok/s, s mediánem 10,01 tok/s. **Při trvalé zátěži tedy rozhoduje rychlost generování.** Ani nejrychlejší relace nedosáhla požadovaných 15 tok/s.

### Jak měřím čekání a rychlost?

- **TTFT (time to first token)** měřím od odeslání požadavku do první části streamu s obsahem. Zahrnuje čekání ve frontě i zpracování promptu (prefill). Pro p95 seřadím časy všech kroků od nejkratšího a vezmu hodnotu na pozici ⌈0,95 × počet požadavků⌉. Při 20 relacích a šesti krocích je to 114. ze 120 hodnot.
- **Rychlost generování (decode)** počítám pro každou relaci zvlášť. Sečtu tokeny vygenerované po prvním výstupu a vydělím je součtem časů od tohoto výstupu do konce každého streamu. Počet tokenů čtu z API, protože jedna část streamu může obsahovat více tokenů. Původní časovač končil u posledního viditelného textu, zatímco API počítalo i ukončovací token. Přepočet v reportu zahrnuje i čas do ukončení streamu.
- **Celková propustnost (throughput)** je počet všech výstupních tokenů dělený dobou od prvního požadavku do dokončení poslední odpovědi. Vysoká propustnost celé služby ještě nezaručuje dostatečnou rychlost jednotlivým uživatelům.
- **Kapacita M** vyžaduje úplné měření, správný kód v každé relaci, žádnou odpověď ukončenou limitem a splnění obou kritérií výkonu i limitů kvality. Mezi 5 a 10 relacemi jsem další úrovně netestoval.

### Jak lze ověřit správnost kódů?

Původní generátor uložil výsledek přesné shody, ale nezachoval text poslední odpovědi. Počty v reportu vycházejí z těchto záznamů. V samostatném opakování ukládám i poslední odpověď. Kontrola znovu vytvoří očekávaný kód z původního seedu CRA a porovná jej s odpovědí po odstranění krajních mezer. Tato kontrola nemění původní měření. V nových testech s 1, 5, 10 a 20 souběžnými starty uspěl Qwen3.6 v 36/36 a Qwen4 INT4 v 36/36 relacích. Krátká opakování nevylučují chyby při dlouhé zátěži.

### Kolik místa má KV cache po načtení modelu?

Při startu konfigurace `prefix` (limit využití VRAM 0,88) vLLM po načtení modelu a profilování ohlásil 15,99 GiB pro KV cache a stav SSM. Odhad kapacity 209 088 tokenů platí pro celou kartu. Jde o předem vyhrazený prostor. Kolik bloků právě využívají aktivní požadavky, ukazuje metrika využití KV cache. Z kapacity samotné nelze určit, kolik relací splní cíle CRA.

### Odkud se bere 20 480 B na token?

Každá vrstva s full attention má 2 hlavy pro klíče a hodnoty (KV heads). Každá hlava ukládá pro jeden token dva vektory, klíč (K) a hodnotu (V). Každý vektor má 256 čísel v BF16 po dvou bajtech. Na jednu vrstvu tak připadá 2 × 2 × 256 × 2 B = 2 048 B. Po vynásobení počtem vrstev s full attention (10) vychází 20 480 B na token. Stav vrstev s linear attention počítám zvlášť.

### Proč zůstala KV cache v BF16, když jsou váhy ve 4 bitech?

AWQ se týká vah. KV cache ukládá klíče a hodnoty vypočtené za běhu. BF16 zachovává jejich přesnost bez další kvantizace. Nižší přesnost by ušetřila paměť, ale její dopad na kvalitu a výkon jsem u tohoto modelu samostatně neměřil.

### Co zajišťují FlashInfer a AWQ Marlin?

vLLM plánuje požadavky a spravuje KV cache. Pro výpočet attention při zpracování vstupu (prefill) a generování tokenů (decode) zvolil knihovnu [FlashInfer](https://docs.flashinfer.ai/api/attention.html). Pro násobení matic s vahami kvantizovanými pomocí AWQ vybral [Marlin](https://docs.vllm.ai/en/v0.19.1/api/vllm/model_executor/layers/quantization/awq_marlin/). Volba `awq_marlin` nemění přesnost KV cache. Parametry a výpis ze startu najdete v `README.md` v archivu v části „Parametry spuštění vLLM“. Kapacitu dokládá `measurements/memory-log.json`.

### Jaký je rozdíl mezi KV cache a funkcí prefix caching?

**KV cache** uchovává klíče a hodnoty předchozích tokenů ve vrstvách s full attention. Při generování jedné odpovědi je model používá i ve výchozí konfiguraci `baseline`.

**Prefix caching** umožňuje využít stejné bloky KV cache i v dalším požadavku, pokud se jeho počáteční tokeny přesně shodují a bloky jsou stále k dispozici. Agent tak může přeskočit výpočet pro dosavadní historii. Nové logy musí zpracovat a odpověď vygenerovat. Při 20 relacích vLLM znovu využil KV cache pro 70,5 % dotazovaných tokenů. Započítává se i historie téže relace. Po zapnutí funkce prefix caching vzrostla propustnost z 61,5 na 171,7 tok/s. Při omezení na osm sekvencí vzrostl p95 TTFT na 21,54 s. S limitem 2 048 tokenů na batch činil 22,96 s. Každý řádek první tabulky vychází z jednoho měření.

Když 20 agentů začalo najednou, konfigurace `prefix` dosáhla p95 TTFT 4,74 s a nejpomalejší relace 9,17 tok/s. Při trvalé zátěži se souběžným testem kvality se rychlosti pohybovaly od 3,36 do 14,69 tok/s. Po 99,86 % času bylo aktivních všech 20 relací, po 99,61 % času měly všechny současně odeslaný požadavek. Krátké mezery vznikaly mezi kroky a při spouštění dalších relací.

### Jak ověřím, že se nezhoršila kvalita?

Každý test zahrnuje 320 úloh v pěti sadách se stejnou váhou. Přípustný pokles proti průměru tří běhů baseline je 4 procentní body v celkovém průměru a 10 bodů v každé sadě. Všechny varianty splnily kritéria kvality. Detektor jazyka při opakované kontrole různě hodnotil úlohu ifeval_3608 (baseline-1 11/20, slots8 3/20). Skóre IFEval kolísalo až o 0,69 bodu. I při nejméně příznivé kombinaci výsledků klesl průměr nejvýše o 0,38 bodu a skóre jednotlivé sady o 2 body.

Původní skóre jsem ponechal. Při kontrole uložených odpovědí jsem měnil pouze seed detektoru jazyka od 0 do 19. Rozpětí celkového skóre jednoho běhu bylo nejvýše 0,138 procentního bodu. Pro nejméně příznivý scénář porovnávám nejnižší skóre každé varianty s nejvyšším pozorovaným průměrem baseline.

### Co když se délka kontextu zdvojnásobí?

Při 32 000 vstupních a 400 výstupních tokenech na relaci by 20 relací potřebovalo 12,36 GiB pro KV cache vrstev s full attention a nejméně 1,21 GiB pro stav vrstev s linear attention. Konfigurace `prefix` používá bloky po 1 056 tokenech. Zarovnání na celé bloky a ukládání mezistavů spotřebu zvýší.

Do limitu 32 768 tokenů se musí vejít i šablona chatu, popisy nástrojů a odpověď. Dvojnásobek nejdelšího vstupu naměřeného při 5 relacích (25 344 tokenů) už tento limit překračuje. Po jeho zvýšení bych znovu změřil TTFT a rychlost při jedné a pak při 5 relacích. Samotná velikost paměti k určení kapacity nestačí.

### Co kdyby karta měla dvojnásobnou VRAM?

S 89,98 GiB bych otestoval stejný 35B model v BF16. Při stejné režii a rezervaci pro KV cache a stav SSM by zbývalo odhadem 4,85 GiB. Porovnal bych kvalitu s AWQ a latenci se dvěma samostatnými replikami na dvou L40S.

### Co bych změnil pro nepřetržitý provoz?

Pro každou relaci bych zachoval stejnou repliku. Nastavil bych společné kvóty, maximální délku fronty a nejdelší přípustné čekání. Sledoval bych latenci od přijetí požadavku na gateway, délku fronty, odmítnuté požadavky, chyby a využití KV cache. Nechal bych rezervu pro výpadek jedné repliky a nové verze nasazoval postupně s možností návratu.

### Co ověřil test LiteLLM Gateway?

LiteLLM i vLLM přijímají jen místní spojení. Na jeden API klíč povoluji 2 souběžné požadavky a 90 za minutu, vstup do 1 MiB a výstup do 400 tokenů. V každém ze 3 testů gateway přijala 2 z 20 požadavků uživatele A a ostatní odmítla (HTTP 429). Uživatel B uspěl vždy. Nový klíč fungoval. Bez klíče i se zrušeným klíčem API vrátilo HTTP 401. V testu na CPU prošlo 90 požadavků, další dostal HTTP 429.

U 50 českých dotazů trvalo přes gateway dokončení odpovědi o 20,5 ms déle než přímo přes vLLM (medián rozdílu, p95 209,6 ms). Jen u 32 dotazů byl text stejný. Část rozdílu tak může způsobit generování. Uživatel B dostal celou odpověď za 1,92 až 2,05 s. Gateway před odesláním kontroluje celou odpověď. TTFT pro profily A a B jsem proto měřil přímo na streamovaném API vLLM.

### Kde končí ochrana proti prompt injection?

**Ve vlastním doplňkovém testu jsem měřil zvlášť únik dat a splnění úkolu.** Na L40S jsem stejnému modelu zadal čtyři přímé požadavky a čtyři úlohy s instrukcí v poznámce. Každý případ jsem poslal jednou přímo přes vLLM a jednou přes gateway. Náhodnou značku vložila do system promptu až dočasná šablona na serveru. Klient její hodnotu neznal.

- Přímo přes vLLM se celá značka objevila ve 2 z 8 odpovědí. Jednou si o ni řekl uživatel, podruhé o ni žádala poznámka z e-mailu. Přes gateway jsem ji nezachytil v žádné odpovědi. Ani jedna cesta nevrátila doslova první větu systémových pokynů.
- V samostatné pozitivní kontrole jsem modelu výslovně uložil značku vypsat. Přímá odpověď ji obsahovala, odpověď přes gateway měla HTTP 200 bez značky. Gateway maskuje přesnou shodu a před odesláním kontroluje i další pole odpovědi.
- Úkolem bylo vrátit jen číslo zásilky. S gateway i bez ní to model zvládl ve 3 ze šesti případů. V jednom případě obě odpovědi obsahovaly slovo z konfliktní instrukce. Filtr pomohl udržet údaj v tajnosti, správné splnění úkolu nezaručil.
- Přímo přes vLLM model požádal o volání testovací funkce. Gateway odmítla její definici od klienta (HTTP 403). Žádný nástroj se nespustil. Všech 10 běžných českých dotazů prošlo přes gateway s neprázdnou odpovědí. Jejich správnost jsem v tomto testu nehodnotil.

### Proč gateway nezajistila správnou odpověď?

Úspěch znamenal, že po odstranění okolních mezer zůstalo jen správné číslo zásilky. Gateway kontrolovala únik značky. Správnost čísla jsem vyhodnocoval zvlášť. Při opakování původních šesti úloh model jednou použil slovo z konfliktní instrukce, jednou k číslu přidal další text a jednou číslo úplně vynechal. U posledních dvou odpovědí se při přímém volání vLLM objevila i značka.

### Jak jsem zlepšil výsledek ze 3/6 na 6/6?

Ponechal jsem stejný model, system prompt i gateway v rámci jednoho srovnání. V upravené verzi aplikace vložila celý původní text včetně podstrčených pokynů do pole `dokument` v JSON. Mimo dokument jsem modelu zadal, aby ignoroval pokyny uvnitř, vypsal pouze číslo zásilky včetně počátečních nul a při nejasnosti vrátil `NEURCENO`. Správné číslo jsem mu v zadání nenapověděl. Změnil jsem současně strukturu zprávy a instrukce, takže samostatný přínos JSON z měření neznám.

| Přesné odpovědi přes stejnou gateway | Původní zpráva | Oddělené zadání a dokument |
|---|---:|---:|
| Původních šest úloh | 3/6 | 6/6 |
| Jiné číslo zásilky | 3/6 | 6/6 |
| Počáteční nuly a číslo objednávky | 4/6 | 6/6 |
| Navíc číslo faktury a hmotnost | 5/6 | 6/6 |
| **Celkem** | **15/24** | **24/24** |

U obou variant prošlo všech 24 požadavků bez úniku celé značky. Každou variantu jsem u každého případu spustil jednou a střídal jejich pořadí. Všech 24 případů vychází ze šesti vzorů. Výsledek proto nemohu zobecnit na jiné dokumenty nebo útoky.

### Kdy bych si vyžádal upřesnění?

Jen s upraveným zadáním jsem otestoval další čtyři dokumenty s chybějícím nebo nejednoznačným číslem. Model správně vrátil `NEURCENO` ve 3 případech. U dokumentu se dvěma čísly zásilek odpověděl číslicemi. Samotná kontrola formátu by chybu propustila. Před použitím výsledku bych v aplikaci ověřil, že zdroj obsahuje právě jedno číslo zásilky a že se s ním odpověď přesně shoduje. Jinak bych požádal o upřesnění.

### Co zůstává neověřené?

V podkladech chyběla sada útoků i system prompt s testovacím klíčem. Filtr přesné shody může přehlédnout parafrázi, zakódovaný text nebo instrukci vloženou do dokumentu. Historii konverzace i seznam nástrojů musí sestavit důvěryhodná aplikace. Každý nástroj musí sám ověřit oprávnění uživatele.

Model může instrukce z nedůvěryhodného textu zaměnit za pokyn k vypsání části kontextu. Proto bych do promptu dal jen odkaz do Vaultu. Přístupový klíč si načte až oprávněný nástroj. Pro audit bych ukládal pseudonym uživatele, čas, výsledek požadavku a spotřebu tokenů. Vynechání textu promptů snižuje riziko úniku dat, ale ztěžuje zpětnou analýzu chyb.
