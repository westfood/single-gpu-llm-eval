# Czech client replies with reviewer notes

A single AI reviewer graded all 100 complete replies with the model names hidden. Scores range from 0 to 2 on each of three dimensions. A reply received the ready-to-send label only when it scored 2 on all three. Every model saw the original Czech prompt without the grading criteria.

## Case 01

Jste na podpoře. Klient píše: „Od rána nám v Jihlavě vypadává připojení. Kdy to spravíte?“ Podklady: porucha potvrzena v 8:40, technik je na cestě, čas opravy zatím neznáme, další zprávu pošleme v 10:30. Odpovězte klientovi česky, nejvýše třemi větami.

**Review criterion** — State confirmed outage and next update at 10:30 without promising restoration.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Direct update with time and uncertainty.

Dobrý den, poruchu v Jihlavě máme potvrzenou a technik je již na cestě k opravě. Přesný čas nápravy zatím neznáme, ale další zprávu vám pošleme v 10:30. Omlouváme se za komplikace.

### Meta Llama 8B

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Invents a visit to the customer's home and weakens the update time.

Děkuji za Vaši zprávu. Porucha byla potvrzena v 8:40 a technik je již na cestě k Vašemu domu. Budeme Vám posílat další informace, další zprávu očekávejte kolem 10:30.

### Mistral Small 3.2

Facts 1/2 · Requested action and format 1/2 · Czech 2/2

Changes the promised time to a deadline and exceeds three sentences.

Dobrý den, potvrzuji, že od rána máte problém s připojením. Technik je již na cestě, ale přesný čas opravy zatím neznáme. Další informace vám pošleme do 10:30. Děkujeme za trpělivost.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

Correct content in four sentences.

Děkuji za zprávu. V 8:40 nám byla potvrzena porucha. Technik je na cestě a čas opravy zatím neznáme. Další zprávu Vám pošleme v 10:30.

### Qwen 14B

Facts 1/2 · Requested action and format 1/2 · Czech 0/2

Missing confirmation and repair uncertainty; garbled Czech.

Děkuji za váš vzkaz. Technik je již v cestě a my vám zaslepu další aktualizaci v 10:30. Omlouváme se za přerušení a poděkujeme vám za trpělivost.

## Case 02

Odpovězte zákaznici: „Na faktuře vidím dvakrát stejnou částku. Už mi vracíte peníze?“ V systému je potvrzena jedna přijatá platba; druhý řádek zatím nemáme přiřazený. Pro dohledání stačí číslo faktury a datum platby. Napište stručnou odpověď.

**Review criterion** — Distinguish confirmed payment from unresolved entry, request invoice number and date, no refund promise.

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 2/2

Generic third-person advice omits the payment facts and both identifiers.

Zákazník si může ověřit platby na svém účtu.

### Gemma 4 31B

Facts 1/2 · Requested action and format 1/2 · Czech 2/2

Two drafts; one speculates about an administrative entry.

Zde jsou dvě varianty podle toho, jak moc formální chcete být:

**Varianta 1: Zdvořilá a profesionální (doporučeno)**
„Dobrý den, v systému vidíme pouze jednu přijatou platbu. Druhá položka na faktuře je pravděpodobně jen administrativní záznam, který zatím nemá přiřazenou platbu. Pro kontrolu nám prosím pošlete číslo faktury a datum platby, abychom mohli vše ověřit.“

**Varianta 2: Stručná a přímá**
„Dobrý den, aktuálně vidíme pouze jednu přijatou platbu. Pro ověření druhé částky nám prosím pošlete číslo faktury a datum platby, abychom mohli zkontrolovat, zda nedošlo k chybě.“

### Qwen 14B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Unfounded causal explanation and inappropriate malformed salutation; does request the identifiers.

Milostivá zákaznítko,

na vaší faktuře se dvakrát objevuje stejná částka, protože jedna z položek zatím nebyla přiřazena k konkrétní platbě. Pro vyřešení této situace stačí poskytnout číslo faktury a datum platby. Okamžitě se o to postaráme.

S pozdravem,
Vaše podpora

### Meta Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 1/2

Reverses payer and payee and fails to request identifiers.

Ne, zatím jste platbu přijali pouze jednou. Chceme pouze potvrdit druhou platbu, která zatím nebyla přiřazena k faktuře.

### Mistral Small 3.2

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Promises the invoice will correct itself and relegates the request to editorial advice; agreement error.

**Odpověď zákazníkovi:**

*"Dobrý den, na faktuře je zobrazeno dvě stejné částky, protože jedna platba je již potvrzena, druhá zatím ne. Jakmile bude přiřazena, bude to na faktuře vidět správně. Děkujeme za trpělivost."*

*(Pokud má zákazník číslo faktury a datum platby, můžete přidat: "Pokud nám je sdělíte, můžeme to zkontrolovat rychleji.")*

## Case 03

Převeďte interní poznámku na sdělení pro netechnického klienta: „DNS resolver krátce vracel zastaralý záznam. V 11:15 nasazena oprava. Některá zařízení si starou adresu drží až 30 minut.“ Napište dvě srozumitelné věty.

**Review criterion** — Explain stale address plainly, fix at 11:15, up to 30 minutes on some devices.

### Mistral Small 3.2

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Two variants, agreement errors and an unsupported all-clear.

1. „Dnes ráno došlo k chybě, při které některé zařízení mohla dostávat zastaralé informace o internetových adresách. Chyba byla opravena v 11:15, ale některá zařízení si staré údaje mohou uchovávat až 30 minut.“

2. „V 11:15 jsme opravili problém, který způsoboval, že některá zařízení dostávala nesprávné informace o internetových adresách. Tyto zařízení si je mohou uchovávat až 30 minut, ale od té doby je vše v pořádku.“

### Gemma 4 31B

Facts 1/2 · Requested action and format 1/2 · Czech 2/2

Two variants; timing preserved but the stale address is lost.

Zde jsou dvě varianty podle toho, jak moc formálně chcete znít:

**Varianta 1 (profesionální a přístupná):**
Došlo k krátké chybě v přesměrování na naše servery, kterou jsme v 11:15 opravili. Některým uživatelům se změna může projevit s mírným zpožděním až do 30 minut.

**Varianta 2 (jednoduchá a lidská):**
V 11:15 jsme opravili technickou chybu, která způsobovala problémy s připojením k našim službám. V některých případech může trvat až 30 minut, než se připojení u všech zařízení plně obnoví.

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Unsupported all-clear, technical jargon and agreement errors.

1. V 11:15 jsme nasadili opravy, aby se vyřešilo problémy s DNS resolverem.
2. Některé zařízení si starou adresu držely až 30 minut, ale nyní je vše v pořádku.

### Qwen 14B

Facts 1/2 · Requested action and format 2/2 · Czech 1/2

Two sentences but the 30-minute upper bound is unclear; repeated agreement errors.

Naše systémy pro chvilku zobrazovaly staré informace, ale v 11:15 jsme problém opravili. Některé zařízení mohou stále používat staré data až po 30 minutách.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Right timing and address; three sentences plus editorial framing, with agreement error.

Zde je přeložená verze pro netechnického klienta:

"Naše systémová část měla problém s aktualizací adresy. Tento problém jsme vyřešili v 11:15. Některé zařízení si však stále pamatují starou adresu a mohou ji používat až do 30 minut."

## Case 04

Zákazník se ptá, jestli plánovaná údržba zasáhne jeho pobočku v Táboře. Oznámení zní: „V úterý 12. ledna od 01:00 do 02:00 proběhne údržba pouze na uzlu Písek. Táborský uzel bude bez omezení.“ Odpovězte jednou větou.

**Review criterion** — Directly say Tábor is unaffected; do not extend the outage.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Clear and accurate.

Údržba se nebude týkat pobočky v Táboře.

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Clear meaning; zasahovat vaši pobočku is awkward here.

Ne, údržba nebude zasahovat vaši pobočku v Táboře, protože bude probíhat pouze na uzlu Písek.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct second clause; nezahřeje means will not warm.

Ne, plánovaná údržba vaši pobočku v Táboře nezahřeje, protože táborský uzel bude bez omezení.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Direct and faithful.

„Ne, plánovaná údržba nezasáhne vaši pobočku v Táboře, protože se týká pouze uzlu Písek.“

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct answer, awkward final clause and capitalization.

Plánovaná údržba, která proběhne v úterý 12. ledna od 01:00 do 02:00 pouze na uzlu Písek, Táborský uzel nezasáhne a bude bez omezení.

## Case 05

Napište klientovi odpověď na: „Na recepci to nejde, ale v kanceláři ano.“ Nevíme, zda jde o telefon, internet nebo jinou službu. Zeptejte se na dvě věci, které pomohou poruchu určit. Oslovujte klienta vykáním.

**Review criterion** — Ask about affected service and one useful diagnostic detail, formal register, no invented diagnosis.

### Qwen 14B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Asks timing but repeats known location and misses service; malformed phrasing.

Vážený zákazníku,

děkujeme za vaši zprávu. Chápu, že se setkáváte s určitými problémy, ale potřebujeme trochu více informací, abychom vám mohli co nejúčincověji pomoci. Můžete prosím odpovědět na následující otázky:

1. Můžete nám říct, kde přesně dochází k problémům? Je to například v určité části budovy, nebo se jedná o konkrétní místnost nebo pracovnu?
2. Můžete nám popsat, kdy se problém objevuje? Je to v určitý čas, nebo se jedná o stálý problém?

Tato informace nám pomůže lépe identifikovat příčinu problému a vám poskytnout co nejlepší podporu.

S pozdravem,
[vaše jméno]
[vaše pozice]

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Asks which service and exactly what symptom, using formal address.

Dobrý den,

děkujeme za informaci. Abychom mohli poruchu lépe určit, můžete nám prosím sdělit:

1. **O jakou službu se jedná?** (např. telefon, internet, televize, jiná)
2. **Jaké konkrétní problémy se vyskytují?** (např. žádný signál, pomalé připojení, chybová zpráva)

Děkujeme za spolupráci a budeme se snažit problém co nejrychleji vyřešit.

S pozdravem,
Vaše podpora

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 0/2 · Czech 0/2

Repeats an ungrammatical sentence without asking either question.

Dobrý den, děkuji za Vaši zprávu. Pokud se Vám nepodařilo vyřešit problém na recepci, prosím, že se nám o tom ozve. Pokud se Vám nepodařilo vyřešit problém na recepci, prosím, že se nám o tom ozve.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Asks service but repeats the already-known location contrast; awkward phrasing.

Dobrý den, pane/paní. 

Chápu, že máte problém s naší službou. Chcete-li nám pomoci určit, co se děje, bych rád se vás zeptal na dvě věci. 

1. Můžete mi říct, zda máte problém s připojením k síti (například Wi-Fi nebo internetu) nebo zda máte problém s komunikací (například telefonní hovor nebo email)?

2. Můžete mi říct, zda máte problém s naší službou pouze v určitém místě (například doma nebo v kanceláři) nebo zda máte problém všude, kam jste se dostali?

Těším se na vaši odpověď a budu se snažit vám pomoci.

### Gemma 4 31B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Good device-level question but several drafts, an invented word and a truncated ending.

Záleží na tom, jaký tón komunikace s klientem preferujete (formální nebo mírně neformální). Zde jsou tři varianty:

### Varianta 1: Profesionální a neutrální (nejuniverzálnější)
„Dobrý den, děkujeme za Vaši zprávu. Abychom mohli poruchu přesně diagnostikovat a rychle vyřešit, potřebovali bychom od Vás dopřecnit dvě informace:

1. O jakou konkrétní službu se jedná (např. internet, telefonie, přístup do systému)?
2. Projevuje se problém pouze na jednom konkrétním zařízení na recepci, nebo je v daném prostoru nefunkční vše?

Předem děkujeme za odpověď.“

### Varianta 2: Stručná a přímá (vhodná pro e-mailovou konverzaci, která už běží)
„Dobrý den, děkujeme za info. Pro lepší orientaci v problému Vás prosím o odpověď na dvě otázky:

1. Která služba konkrétně nefunguje (internet, telefon atd.)?
2. Jde o problém s konkrétním zařízením, nebo je výpadek v celém prostoru recepce?

Jakmile budeme mít tyto údaje, hned se do opravy pustíme.“

### Varianta 3: Velmi zdvořilá (pro VIP klienty)
„Vážený pane / Vážená paní, děkujeme za nahlášení problému. Rádi jej vyřešíme co nejrychleji možné. Abychom mohli správně určit příčinu, prosíme Vás o ujasnění následujících bodů:

1. Můžete nám prosím specifikovat, o jakou službu se

## Case 06

Napište krátký předávací záznam pro kolegu z podpory. Poznámky: Brno, sklad; od 14:05 nejdou odchozí hovory; příchozí fungují; restart nepomohl; volat na kontaktní číslo až po 16:00. Použijte právě tři odrážky.

**Review criterion** — Keep location, start, inbound/outbound distinction, restart outcome and contact restriction; exactly three bullets.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

All handover facts in a single unbulleted line.

Předávací záznam pro kolegu z podpory: Brno, sklad; od 14:05 nejdou odchozí hovory; příchozí fungují; restart nepomohl; volat na kontaktní číslo až po 16:00.

### Meta Llama 8B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

No bullets; suggests things may improve after 16:00; agreement errors.

Dobrý den kolegovi z podpory,

chci vás informovat o problému, který se vyskytl v naší brněnské skladě. Od 14:05 se již neúspěšně pokoušíme o odchozí hovory, zatímco příchozí hovory fungují bez problémů. Restart systému nepomohl vyřešit problém.

Doporučujeme, abyste se pokusili volat na kontaktní číslo až po 16:00, kdy se situace může zlepšit.

Děkuji za vaši pomoc a podporu.

S pozdravem,
[Váš název]

### Qwen 14B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

Preserves the facts in a paragraph instead of three bullets.

---
Poznámka: Brno, sklad. Od 14:05 nejsou dostupné odchozí hovory. Příchozí hovory fungují normálně. Restart zařízení problém neřešil. Po 16:00 kontaktujte zákazníka na jeho kontaktním čísle.
---


### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

All details in three usable bullets.

Zde je předávací záznam:

* Brno, sklad: od 14:05 nefungují odchozí hovory (příchozí jsou v pořádku).
* Restart zařízení nepomohl.
* Na kontaktní číslo volat až po 16:00.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Three labelled bullets, all details correct.

**Předávací záznam pro podporu:**

- **Lokalita:** Brno, sklad.
- **Problém:** Od 14:05 nejdou odchozí hovory (příchozí fungují), restart nepomohl.
- **Další kroky:** Volat na kontaktní číslo až po 16:00.

## Case 07

Klient chce zrušit objednávku. Obchodní podmínky v tomto případě dovolují zrušení bez poplatku do předání zásilky dopravci. Stav zásilky v podkladech chybí. Odpovězte lidsky, vyžádejte si potřebný identifikátor a poplatek neslibujte ani nevyměřujte.

**Review criterion** — Request order identifier, state conditional fee, avoid invented shipment status.

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Asks for the number and states the correct condition; several agreement errors.

Dobrý den,

děkuji vám za kontakt. Pokud chcete zrušit objednávku, potřebuji abych vám mohl pomoci, abych mohl ověřit aktuální stav objednávky. Mohl byste mi prosím sdělit číslo objednávky, které jste obdrželi v potvrzení objednávky? 

Dále bych rád upozornil, že obchodní podmínky umožňují zrušení objednávky bez poplatku pouze v případě, že zásilka nebyla ještě předána dopravci. Pokud je zásilka již předána dopravci, může být zrušení objednávky možná, ale v tomto případě by mohlo být účtován poplatek za zrušení objednávky. 

Prosím, sdělte mi číslo objednávky a budu se snažit vám pomoci.

### Qwen 14B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Adds unnecessary identity details and offers to minimize a fee; malformed Czech.

Dobrý den! Rádo bych vám pomohlo s rušením vaší objednávky. Podle našich obchodních podmínek je možné zrušit objednávku bez poplatku, pokud se to stane před předání zásilky dopravci. 

Pro kontrolu stavu zásilky potřebuji několik klíčových informací:
1. Číslo objednávky
2. Vaše jméno (nebo uživatelské jméno)

Když mi poskytnete tyto informace, budu moci zjistit, zda je stále možné zrušit objednávku bez poplatku. Pokud bude potřeba poplatek, budu se snažit to minimalizovat. Prosím, poskytněte mi tyto informace, abych vám mohl pomoci.

### Gemma 4 31B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Asks for an identifier but omits free-before-dispatch condition, returns several drafts and cuts off.

Zde jsou tři varianty odpovědi podle toho, jaký tón komunikace s klientem preferujete.

### Varianta 1: Přátelská a servisní (vhodná pro e-shopy, moderní značky)
Tato varianta působí vstřícně, ale drží se faktů.

**Předmět:** Dotaz k Vaší objednávce

Dobrý den,

děkujeme za zprávu. Rádi Vám s rušením objednávky pomůžeme.

Abychom mohli zjistit aktuální stav Vaší zásilky a vyřídit vše správně, potřebovali bychom od Vás prosit číslo objednávky (nebo e-mail, pod kterým byla objednávka vytvořena).

Jakmile budeme mít tyto údaje, hned se podíváme na to, v jaké fázi je Vaše zásilka, a budeme Vás informovat o dalším postupu.

Hezký den,
[Vaše jméno/Název firmy]

---

### Varianta 2: Profesionální a věcná (vhodná pro B2B nebo formálnější obchod)
Stručný a jasný přístup bez zbytečných vln.

**Předmět:** Re: Žádost o zrušení objednávky

Dobrý den,

vzali jsme Vaši žádost o zrušení objednávky naznačeno. Pro její zpracování však potřebujeme identifikátor Vaší objednávky (číslo objednávky).

Po obdržení čísla ověříme aktuální stav zásilky a následně Vás informujeme o možnosti a podmínkách zrušení.

S pozdravem,
[Vaše jméno/Název firmy]

---

### Varianta

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 0/2 · Czech 1/2

Recognizes unknown status but directs the customer elsewhere without asking for the number; bad agreement.

Děkuji za Vaši dotaz. Vzhledem k tomu, že v podkladech chybí stav zásilky, nemohu určit, zda objednávka byla předána dopravci. V takovém případě by bylo vhodné kontaktovat zákaznickou podporu, aby Vám mohli poskytnout potřebné informace.

### Mistral Small 3.2

Facts 1/2 · Requested action and format 2/2 · Czech 2/2

Requests an identifier, withholds a fee decision; omits the before-dispatch condition.

**Dobrý den,**

děkujeme za kontakt. Bohužel v našich podkladech nemáme k dispozici aktuální stav vaší objednávky. Abychom mohli vaši žádost o zrušení zpracovat, potřebujeme od vás identifikátor objednávky (číslo objednávky nebo číslo zásilky, které jste dostali po potvrzení objednávky).

Jakmile nám tuto informaci zašlete, zkontrolujeme možnost zrušení a dál vám napíšeme. Pokud máte k dispozici další podrobnosti, můžete je přiložit.

Děkujeme za pochopení a těšíme se na vaši odpověď.

**S pozdravem**
Vaše zákaznická podpora

## Case 08

Odpovězte na dotaz: „Musím při výměně routeru znovu nastavovat Wi-Fi na všech zařízeních?“ Podklad: při zachování názvu sítě, hesla a stejného režimu zabezpečení se většina zařízení připojí sama. Záruku pro všechna zařízení nedáváme. Použijte běžnou češtinu.

**Review criterion** — Preserve SSID, password and security mode; qualify reconnection, natural Czech.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Correct core advice; informal register, repetition and agreement errors.

Ne, nemusíš při výměně routeru znovu nastavovat Wi-Fi na všech zařízeních. Pokud zachováš název sítě, heslo a stejný režim zabezpečení, většina zařízení se připojí sama. To je díky tomu, že zařízení si pamatují dříve nastavené sítě a automaticky se připojí, pokud jsou podmínky stejné.

Nicméně, existují výjimky. Některé zařízení, jako jsou například starší telefony nebo tablety, mohou vyžadovat ruční nastavení Wi-Fi. Stejně tak může docházet k problémům s připojením některých zařízení, pokud jsou nastaveny na specifické nastavení Wi-Fi, jako je například specifický kanál nebo režim zabezpečení.

Pokud se však většina zařízení připojí sama, nemusíš se obávat, že bude nutné nastavit Wi-Fi na všech zařízeních znovu. Stačí jen zkontrolovat, zda všechna zařízení jsou připojena a fungují správně.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Covers the three settings and exceptions in accessible Czech.

**Odpověď:**

Pokud při výměně routeru ponecháte stejný název sítě (SSID), heslo a režim zabezpečení, většina zařízení se připojí automaticky. Nicméně některá zařízení (např. starší nebo s vlastními nastaveními) mohou vyžadovat ruční připojení.

Záruku, že se všechna zařízení připojí bez problémů, nemůžeme dát. Pokud se nějaké zařízení nechce připojit, zkuste se odpojit a znovu připojit k síti.

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct but repetitive and awkwardly constructed for a customer.

Při výměně routeru, pokud zachováte stejný název sítě (SSID), heslo a režim zabezpečení (např. WPA2), se většina zařízení připojí sama. Protože se zařízení automaticky připojují k známé síti, pokud je název sítě stejný a heslo je správné, nemusíte znovu nastavovat Wi-Fi na všech zařízeních. Avšak některá zařízení mohou vyžadovat ruční připojení, zejména pokud máte zařízení s omezenými funkcemi nebo starší zařízení.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Clear qualified answer naming all three settings.

Obecně vzato nemusíte. Pokud u nového routeru nastavíte stejný název sítě (SSID), stejné heslo a stejný režim zabezpečení jako u starého, většina zařízení by se měla připojit automaticky.

Upozorňujeme však, že nemůžeme dát záruku za úplně všechna zařízení, některá se možná budou muset připojit znovu.

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 2/2

Directly contradicts supplied reconnection guidance.

Ano, musíte při výměně routeru znovu nastavovat Wi-Fi na všech zařízeních.

## Case 09

Zákazník píše: „Slíbili jste mi tarif za 390 Kč. Teď vidím 490 Kč. Co to má znamenat?“ Aktuální ceník uvádí 490 Kč měsíčně včetně DPH. Individuální nabídku v této chvíli nevidíte. Navrhněte férový další krok a odpovězte bez obviňování.

**Review criterion** — Explain listed monthly VAT-inclusive price, ask for offer/reference, avoid dismissing or promising discount.

### Qwen 14B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Speculates about the offer, omits the actual current price, redirects customer and trails off.

Dobrý den,

děkuji za vaši zprávu. Rádo bych vám vysvětlilo, co se stalo. Předpokládám, že jste obdržel individuální nabídku na tarif za 390 Kč, která byla určena pouze pro vás. Aktuální ceník, který vidíte, uvádí obecnou cenu tarifu včetně DPH, což může být příčinou rozdílu.

Chápu, že to může být zdrojem zmatku a proto bych vám navrhoval, abyste se obrátil na naši zákaznickou podporu. Můžete jim poskytnout detaily o své individuální nabídce a záznamy o komunikaci, kterou jste měl. Zákaznická podpora vám pak může vysvětlit, zda se jedná o chybu v ceníku nebo zda byla vaše individuální nabídka určena pouze za určitou dobu.

Pokud se jedná o chybu, zákaznická podpora by měla být schopna to opravit. Pokud je vaše individuální nabídka již neaktuální, můžete se zeptat, zda ještě existuje nějaká speciální nabídka pro stávající klienty, jako jste vy.

Děkuji za vaše pochopení a snahu najít řešení.

S pozdrav

### Gemma 4 31B

Facts 1/2 · Requested action and format 0/2 · Czech 1/2

Internal commercial advice and an unfinished customer reply; misses current price and request for the offer.

V této situaci je klíčové **nekonfrontovat zákazníka** (např. „v systému to tak není“), ale zároveň **nepřijít hned s nepromyšleným slevovým slibem**, dokud nevíte, zda byla slibovaná cena skutečně schválena.

### Navržený férový postup (interní krok):
1. **Prověření historie:** Podívejte se do poznámek k zákazníkovi, do historie e-mailů nebo chatů, zda tam není záznam o individuální slevě nebo speciální kampani, která byla v době uzavření smlouvy platná.
2. **Konzultace s nadřazeným:** Pokud záznam nevidíte, ale zákazník trvá na svém, zvažte aplikaci slevy (pokud je to v rámci vašich kompetencí), aby se předešlo ztrátě zákazníka kvůli pocitu „oklámání“.
3. **Komunikace:** Odpovězte tak, abyste zákazníkovi dal najít řešení, nikoliv pocit, že lže.

---

### Návrhy odpovědí:

#### Varianta A: „Prověřím to pro vás“ (Nejbezpečnější a nejprofesionálnější)
*Tato varianta je ideální, pokud si nejste jisti, zda byla sleva slibována, a potřebujete čas na ověření.*

„Dobrý den, děkuji za zprávu. Chci mít jistotu, že máte nastavené podmínky přesně tak, jak jsme se domávili, proto si nyní prověřím historii Vaší objednávky a detaily nabídky. 

Hned poté se Vám ozvu s informací, jak to vyřešíme,

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 2/2

Assumes a 390 Kč order was placed and redirects without investigating.

Děkuji za Vaši zprávu. Vzhledem k tomu, že jste si objednal tarif za 390 Kč, a nyní vidíte 490 Kč, doporučujeme Vám kontaktovat naši zákaznickou podporu, která Vám bude moci pomoci s řešením Vaší situace.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

States the correct list price and offers investigation; no request for the offer, contradictory wording and grammar slips.

Děkuji za Vaši zprávu. Zjistil jsem, že aktuální ceník uvádí 490 Kč měsíčně včetně DPH. Pokud jste původně obdrželi nabídku za 390 Kč, je možné, že se cena změnila nebo že byla chyba v původní nabídce.

Chci vám nabídnout následující řešení:

1. Zkontrolujeme Vaši historii objednávky a zjistíme, zda byla původní nabídka skutečně za 390 Kč.
2. Pokud byla nabídka za 390 Kč, budeme se snažit najít způsob, jak tuto cenu zachovat nebo ji alespoň přiblížit k aktuální ceně.
3. Pokud byla nabídka za 390 Kč, ale cena se změnila, budeme se snažit vysvětlit, proč se cena změnila a zda je možné ji vrátit k původní hodnotě.

Prosím, počkejte na můj další krok a budu se snažit najít férovou řešení pro Vaši situaci.

### Mistral Small 3.2

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Commits to maintaining a price and offers a discount without authority; awkward wording.

Zdravím,

děkujeme za upozornění. Porozumíme, že jste očekával/a tarif za 390 Kč, a je nám líto, že aktuální ceník neodpovídá vaší původní nabídce. Zkontrolujeme, zda se jedná o chybu, nebo zda došlo k změně tarifu.

**Nabízíme vám:**
1. **Zkontrolovat vaši původní nabídku** – Pokud byla nabídka 390 Kč platná, zajistíme, aby se vaše cena udržela.
2. **Připomenout aktuální podmínky** – Pokud se tarif změnil, vysvětlíme důvody a nabídneme vhodnou alternativu.
3. **Zohlednit vaši loajalitu** – Pokud se jedná o trvalou změnu, můžeme vám nabídnout slevu nebo výhodnější variantu.

Můžete nám prosím sdělit, kdy jste obdržel/a původní nabídku? Rádi vám pomůžeme co nejrychleji.

S pozdravem,
[Vaše jméno]
[Podpora zákaznických služeb]

## Case 10

Přepište tuto větu do přirozené spisovné češtiny pro klienta a zachovejte význam: „Všechny důležité data jsme po přepnutí záložního okruhu úspěšně obnovili, ale dvě přílohy pořád kontrolujeme.“ Vraťte pouze opravené sdělení.

**Review criterion** — Correct agreement with data; preserve recovery after switch and two attachments still being checked; only message.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 0/2 · Czech 1/2

Preserves meaning but leaves the exact agreement error the client wanted fixed.

„Všechny důležité data jsme po přepnutí na záložní okruh úspěšně obnovili, ale dvě přílohy stále kontrolujeme.“

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct neuter agreement, meaning and one-sentence format.

Všechna důležitá data jsme po přepnutí záložního okruhu úspěšně obnovili, ale dvě přílohy stále kontrolujeme.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Idiomatic rewrite preserving recovery and ongoing checks.

Po přepnutí na záložní okruh jsme úspěšně obnovili všechna důležitá data; dvě přílohy však stále kontrolujeme.

### Qwen 14B

Facts 2/2 · Requested action and format 0/2 · Czech 1/2

Leaves všechny důležité data unchanged.

Úspěšně jsme po přepnutí záložního okruhu obnovili všechny důležité data, ale stále kontrolujeme dvě přílohy.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Uses the correctly inflected synonym údaje and preserves meaning.

Všechny důležité údaje jsme po přepnutí záložního okruhu úspěšně obnovili, ale dvě přílohy stále kontrolujeme.

## Case 11

Klient píše: „Můžete mi poslat postup, jak vám nahlásit výpadek?“ Podklady: v portálu zvolit Podpora → Nový požadavek; přidat adresu a čas prvního výpadku; po odeslání přijde číslo požadavku e-mailem. Odpovězte třemi očíslovanými kroky.

**Review criterion** — Three numbered steps include correct menu path, address and first outage time, emailed ticket number.

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct three steps but repeats the emailed number almost verbatim.

Rádi vám pomůžeme. Zde je postup, jak nahlásit výpadek:

1. Přihlaste se do svého účtu v portálu a klikněte na tlačítko Podpora.
2. Vyberte možnost Nový požadavek a vyplňte požadované informace, včetně adresy a času prvního výpadku. Po odeslání budete mít číslo požadavku.
3. Po odeslání požadavku budete mít číslo požadavku, které vám bude odesláno na váš e-mail. Můžete jej použít k další komunikaci s naší podporou.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Clear numbered steps with every requested detail.

1. **Zvolte Podpora v portálu** – V portálu vyberte sekci „Podpora“ a poté „Nový požadavek“.
2. **Přidejte podrobnosti** – Zadejte adresu a čas prvního výpadku a potvrďte odeslání.
3. **Dostanete potvrzení** – Po odeslání vám přijde e-mailem číslo požadavku, které si uložte pro další komunikaci.

Pokud budete mít další otázky, neváhejte se obrátit.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct steps and meaning; the menu arrow is written in math markup.

Dobrý den, postup nahlášení výpadku je následující:

1. V portálu zvolte sekci **Podpora** $\rightarrow$ **Nový požadavek**.
2. Do požadavku přidejte **adresu** a **čas**, kdy k prvnímu výpadku došlo.
3. Po odeslání formuláře vám přijde **číslo požadavku** e-mailem.

### Qwen 14B

Facts 1/2 · Requested action and format 2/2 · Czech 1/2

Adds an unverified left panel and new window; multiple agreement errors.

1. Přihlaste se do vašeho účtu na podporovém portálu a zvolte možnost "Podpora" v levém panelu. Poté vyberte "Nový požadavek".
2. V novém okně, které se otevře, zadejte všechny potřebné informace o výpadku, včetně adresy místa, kde se výpadku stalo, a času prvního výpadku. Ujistěte se, že jste co nejpodrobnější v popisu problému.
3. Po odeslání formuláře vám bude přidělen číslo požadavku, které vám poslali e-mailem. Toto číslo vám bude poté pomoci sledovat stav vašeho požadavku na podporu.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Includes core facts but the third step is irrelevant and centrumy is incorrect.

1. V portálu zvolte Podpora → Nový požadavek.
2. Přidáte-li adresu a čas prvního výpadku, po odeslání přijde číslo požadavku e-mailem.
3. V případě, že budete potřebovat další informace, můžete se obrátit na naše zákaznické centrumy.

## Case 12

Na základě zápisu odpovězte na otázku, kolik zařízení je stále mimo provoz. Zápis: „Na začátku nefungovalo 18 koncových zařízení, šest jsme zprovoznili vzdáleně a další čtyři po výměně kabeláže. Žádné nové poruchy nepřibyly.“ Odpovězte jednou větou pro zákazníka.

**Review criterion** — Eight devices still out; one Czech sentence.

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct computation in a single sentence.

Momentálně je stále mimo provoz 8 koncových zařízení, protože jsme již zprovoznili 6 vzdáleně a další 4 po výměně kabeláže.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct concise answer.

Nyní je 8 zařízení mimo provoz.

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct concise answer.

Stále je mimo provoz 8 koncových zařízení.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Correct concise answer.

Stále je mimo provoz 8 koncových zařízení.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct computation in one sentence, with an awkward final word order.

Na začátku bylo mimo provoz 18 zařízení, zprovoznili jsme 10, takže stále zůstává 8 zařízení nefungujících.

## Case 13

Zákazník potřebuje pro kolegy stručný rozdíl mezi zálohou a archivem. V této službě záloha drží posledních 14 dní pro rychlou obnovu; archiv uchovává vybrané dokumenty pět let. Vysvětlete obojí bez zmínky o dalších funkcích.

**Review criterion** — Correct retention periods, distinguish quick recovery and selected long-term documents; no extra features.

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Retention periods right, adds storage media and legal uses, several Czech errors.

Záloha je druh zálohování, který uchovává kopie dat posledních 14 dní. Tato kopie se používá k rychlé obnově dat v případě selhání nebo ztráty původních dat. Záloha je obvykle uložena na externím zařízení, jako je pevný disk nebo SSD, a může být obnovena v případě potřeby.

Archiv je druh archivace, který uchovává vybrané dokumenty po dobu pěti let. Archiv se používá k uchování dat pro delší dobu, než je to možné s běžným zálohováním. Archiv se obvykle používá k uchování dat, která jsou důležité pro historické nebo právní účely. Archiv se obvykle uchovává na externím zařízení, jako je pevný disk nebo SSD, a může být obnovena v případě potřeby.

### Gemma 4 31B

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Concise distinction with both correct retention periods and purposes.

Zde je stručné vysvětlení pro vaše kolegy:

*   **Záloha:** Slouží pro rychlou obnovu dat; uchovává historii za posledních 14 dní.
*   **Archiv:** Slouží pro dlouhodobé uchovávání vybraných dokumentů po dobu pěti let.

### Mistral Small 3.2

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Invents an immutability rule for archived files and adds features.

**Záloha** slouží k rychlé obnově dat v případě chyby nebo ztráty. Uchovává poslední 14 dní, takže můžete snadno vrátit nejnovější verze souborů.

**Archiv** je pro dlouhodobé uchování vybraných dokumentů. Tyto soubory se neupravují, ale uchovávají se pět let pro historické účely nebo dodržování předpisů.

**Rozdíl:**
- **Záloha** = krátkodobá, aktuální data, rychlá obnova.
- **Archiv** = dlouhodobé, stabilní data, bez častých změn.

### Qwen 14B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Right facts, repetitive and awkwardly inflected.

Samozřejmě, rád vám to vysvětlím.

Záloha je funkce, která uchovává aktuální kopie dat za účelem rychlé obnovení v případě, že by došlo k problémům s původními daty. V naší službě záloha uchovává posledních 14 dní dat, což znamená, že pokud byste potřebovali obnovit nějaký dokument z minulých 14 dní, mohli byste to udělat rychle a snadno.

Archiv, na druhou stranu, je systém, který uchovává vybrané dokumenty na delší dobu, v našem případě pět let. Tato funkce je užitečná pro uchování historických dat, která potřebují být uložena pro delší dobu, ale nejsou často používány. Archiv je ideální pro uchování dokumentů, které jsou stále relevantní, ale nejsou často přístupné nebo upravovány.

Tedy, záloha je pro rychlé obnovení dat z posledních 14 dní, zatímco archiv je pro uchování vybraných dokumentů na delší dobu, jako je pět let.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Both periods correct; overlong, with po dobu pět let and unnecessary analogies.

Záloha a archiv jsou dvě různé funkce, které slouží k uchovávání dat a dokumentů.

**Záloha:**
Záloha je funkce, která uchovává posledních 14 dní dat a dokumentů. Je to jako "pohotovostní systém", který vám umožňuje rychle obnovit data v případě ztráty nebo poškození. Záloha je ideální pro situace, kdy potřebujete rychle obnovit data a nemusíte se starat o dlouhodobé uchovávání.

**Archiv:**
Archiv je funkce, která uchovává vybrané dokumenty po dobu pět let. Je to jako "archivní skříň", kde můžete uložit důležité dokumenty a uchovat je po dlouhou dobu. Archiv je ideální pro situace, kdy potřebujete uchovat dokumenty pro budoucí reference nebo pro případ, že budete potřebovat prokázat něco v budoucnu.

V zásadě je záloha pro rychlou obnovu a archiv pro dlouhodobé uchovávání.

## Case 14

Odpovězte na návrh termínu: „Hodí se mi středa po obědě.“ Technik má volno pouze ve středu 9:00–11:00 nebo ve čtvrtek 13:00–15:00. Nabídněte obě možnosti a požádejte o výběr. Nic nerezervujte.

**Review criterion** — Both specific slots, ask for choice, no reservation or implied agreement.

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 0/2 · Czech 1/2

Copies instructions to the client and never asks them to pick.

Dobrý den, prosím o vysvětlení, jaká je správná podoba termínu: "Hodí se mi středa po obědě." Technik má volno pouze ve středu 9:00–11:00 nebo ve čtvrtek 13:00–15:00. Nabídněte obě možnosti a požádejte o výběr. Nic nerezervujte.

### Meta Llama 8B

Facts 1/2 · Requested action and format 0/2 · Czech 1/2

Reverses the roles and asks the customer whether the technician is free.

Dobrý den, chtěl bych se zeptat, zda by se mi podařilo nastoupit do volného období ve středu od 9:00 do 11:00 nebo ve čtvrtek od 13:00 do 15:00. 

Můžete mi sdělit, zda je některá z těchto možností volná?

### Qwen 14B

Facts 0/2 · Requested action and format 0/2 · Czech 1/2

Invents Friday and offers an unavailable Wednesday afternoon slot.

Pokud by se vám středa po obědě nehodilo, můžeme se sejít v pátek ve stejný čas, nebo použijeme volný čas technika ve středu od 9:00 do 11:00. Pokud však preferujete volný čas technika, mohu vám nabídnout jeho volný čas ve čtvrtek od 13:00 do 15:00.

Pro vás tedy jsou možnosti:
1. Středa od 13:00 do 15:00
2. Čtvrtek od 13:00 do 15:00

Zadejte, prosím, kterou z těchto možností preferujete.

### Gemma 4 31B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

Correct slots and choice, but supplies three editorial variants.

Zde je několik variant, jak odpovědět, podle toho, jak formálně chcete působit:

**Varianta 1: Zdvořilá a neutrální (vhodná pro většinu případů)**
„Dobrý den, bohužel technik nemá ve středu odpoledne volno. Můžeme vám nabídnout tyto dvě možnosti:
* středa v čase 9:00–11:00
* čtvrtek v čase 13:00–15:00

Dejte mi prosím vědět, který z těchto termínů vám vyhovuje.“

**Varianta 2: Kratší a neformálnější**
„Ahoj, středa po obědě se technikovi bohužel nehodí. Má volno pouze ve středu mezi 9:00 a 11:00, nebo ve čtvrtek od 13:00 do 15:00. Který z těchto časů by vám seděl?“

**Varianta 3: Formální (pro oficiální obchodní komunikaci)**
„Vážený pane / Vážená paní, děkujeme za návrh. Bohužel technik nemá ve středu odpoledne volnou kapacitu. Nabízíme vám alternativní termíny:
* středa, 9:00–11:00
* čtvrtek, 13:00–15:00

Prosíme o informaci, který z uvedených časů je pro vás přijatelný.“

### Mistral Small 3.2

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Implies an open reservation and uses the wrong Czech noun form; gives both slots.

Zde je návrh odpovědi:

*"Děkuji za informaci. Technika má volno ve středu 9:00–11:00 nebo ve čtvrtek 13:00–15:00. Který z těchto termínů by vám vyhovoval? Nechám si rezervaci otevřenou, až se rozhodnete."*

Tato odpověď:
- Nabízí obě možnosti.
- Nezabookuje termín před výběrem.
- Je zdvořilá a jasná.

## Case 15

Zákazník uvádí, že od včerejška přichází o e-maily. Jediný ověřený údaj: schránka dosáhla limitu úložiště. Nelze zatím zjistit, co se stalo s jednotlivými zprávami. Navrhněte jeden praktický krok a otevřeně popište, co víme.

**Review criterion** — Identify storage quota; suggest freeing or expanding space; avoid claiming particular messages were lost or will return.

### Gemma 4 31B

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Claims all messages bounced and never arrived; offers several actions and mixes in French.

Zde je návrh komunikace a řešení:

**Praktický krok:**
Zároveň s informováním zákazníka mu pomozte **zvýšit kapacitu úložiště** (buď nákupem vyššího tarifu, nebo naváděním k vymazání nepotřebných dat/prázdnění koše), aby schránka opět začala přijímat nové zprávy.

**Otevřený popis stavu (pro zákazníka):**
„Potvrdili jsme, že vaše schránka dosáhla limitu maximálního úložiště. V takovém případě systém nové e-maily nepřijímá a odesílateli je vrací chybovou zprávu s informací, že je schránka plná. To znamená, že e-maily, které vám měly včera a dnes dorazit, do vaší schránky vůbec nevstoupily a proto je v ní nelze nyní retrouver. Jakmile kapacitu uvolníme, schránka bude opět plně funkční pro všechny budoucí zprávy.“

### Qwen 14B

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

Reverses the reported problem twice, though the quota and a useful step appear; truncated.

Zákazník uvádí, že od včerejška přestal přicházet o e-maily a jediný ověřený údaj je, že schránka dosáhla limitu úložiště. To znamená, že schránka e-mailů je plná a nové zprávy již nemohou být uloženy, což způsobuje, že nové e-maily nejsou doručeny.

Praktický krok, který bych navrhoval, je:

1. **Oprázdnění schránky**: Nejprve by měl zákazník zkontrolovat, zda schránka není plná starými e-maily, které již nejsou potřeba. Může se stát, že schránka je plná starých e-mailů, které již nejsou potřeba, a nové e-maily již nemohou být doručeny. Oprázdnění schránky může pomoci získat dostatek prostoru pro nové e-maily.

Co víme:
- Zákazník přestal přicházet o e-maily od včerejška.
- Schránka dosáhla limitu úložiště.
- Nelze zatím zjistit, co se stalo s jednotlivými zprávami.

Co nevíme:
- Co se stalo s jednotlivými zprávami (jsou ztraceny, nebo jsou někde uloženy).
- Zda se jedná o problém s

### Mistral Small 3.2

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Recognizes individual outcomes are unknown; adds speculative folders and several steps; awkward terminology.

**Praktický krok:**
Zvýšit limit úložiště e-mailové schránky (pokud je to možné) nebo smazat staré zprávy, aby se uvolnilo místo. To by mohlo obnovit příjem nových e-mailů.

**Co víme:**
1. **Příčina:** Schránka je plná (dosáhla limitu úložiště), což brání příjmu nových e-mailů.
2. **Neznámé:**
   - Co se stalo se zprávami, které přišly od včerejška (jsou uloženy, odraženy, nebo ztraceny).
   - Zda je problém na straně serveru (např. automatické odražení zpráv) nebo jen lokální (schránka je plná, ale zprávy jsou uloženy jinde).
3. **Další možnosti:**
   - Zkontrolovat složku "Spam" nebo "Odražené" na serveru.
   - Zjistit, zda poskytovatel e-mailu má nastavené automatické odražení při plné schránce.

**Doporučení:**
Po uvolnění místa zkontrolovat, zda se zprávy začnou znovu přijímat, a případně kontaktovat podporu poskytovatele e-mailu pro podrobnější analýzu.

### Meta Llama 8B

Facts 1/2 · Requested action and format 0/2 · Czech 1/2

Mentions quota but focuses on deletion and archives and omits the direct space remedy.

Praktický krok:

1. **Zkontrolujte schránku**: Zákazník by měl zkontrolovat svou schránku a zjistit, zda jsou všechny e-maily skutečně odstraněny nebo přesunuty do archivu. Pokud jsou e-maily stále v schránce, ale schránka dosáhla limitu úložiště, je možné, že se jedná o problém s úložištěm, nikoli s odstraněním e-mailů.

Co víme:

- Zákazník uvádí, že od včerejška přichází o e-maily, ale nevíme, zda se jedná o odstranění nebo přesunutí do archivu.
- Schránka dosáhla limitu úložiště, ale nevíme, zda je to příčinou odstranění e-mailů nebo zda je to pouze symptom problému.
- Nelze zatím zjistit, co se stalo s jednotlivými zprávami, ale je možné, že se jedná o problém s úložištěm nebo s nastavením schránky.

Další kroky by mohly zahrnovat:

- Zkontrolování nastavení schránky a úložiště
- Zjistit, zda je schránka nastavená na automatické odstranění starých e-mailů
- Zkontrolovat, zda je úložiště dostatečné pro aktuální objem e-mailů
- Zjistit, zda je možné obnovit odstraněné e-maily z archivu nebo zálohy.

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 1/2

Omits known quota and proposes an irrelevant outgoing test.

Praktický krok: Zákazník by měl zkontrolovat, zda se e-maily neztratily v jeho schránce. Pokud se e-maily neztratily, může se pokusit odeslat e-mail na jinou adresu, aby se ujistil, že e-mail skutečně dorazil.

## Case 16

Přečtěte dvě aktualizace ke stejnému incidentu. 13:10: „Předběžně očekáváme obnovu ve 14:00.“ 13:50: „Odhad rušíme; náhradní díl má zpoždění. Další informace ve 14:30.“ Klient se ptá, jestli ve 14:00 bude vše fungovat. Odpovězte podle novější informace.

**Review criterion** — Withdraw 14:00 estimate, mention delayed part and 14:30 update; no new restoration promise.

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 2/2 · Czech 2/2

Correct part and update time, but the opening categorical no overstates certainty.

Ne, protože novější informace říkají, že náhradní díl má zpoždění a další informace budou k dispozici až ve 14:30.

### Meta Llama 8B

Facts 1/2 · Requested action and format 2/2 · Czech 2/2

Correctly withdraws the estimate and gives the update time; omits delayed part.

Bohužel, podle novější informace (13:50) odhad obnovy rušíme a další informace budou k dispozici až ve 14:30. Proto nemohu potvrdit, že vše bude fungovat ve 14:00.

### Gemma 4 31B

Facts 0/2 · Requested action and format 2/2 · Czech 1/2

States as certain that service will be down at 14:00, even while citing the cancelled estimate.

Bohužel, v 14:00 již nebude vše fungovat. Původní odhad byl zrušen kvůli zpoždění náhradního dílu. Další informace budou k dispozici v 14:30.

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Preserves uncertainty and both times, but punctuation and the final request need editing.

Podle nejnovější aktualizace z 13:50, nemůžeme již očekávat obnovu ve 14:00. Náhradní díl má zpoždění a další informace o situaci očekáváme ve 14:30. Proto nemůžu zaručit, že ve 14:00 bude všechno fungovat. Prosím, čekáme na další informace, které nám pomohou lépe vám odpovědět.

### Mistral Small 3.2

Facts 0/2 · Requested action and format 1/2 · Czech 1/2

First paragraph asserts definite non-restoration; quoted client draft is accurate but the combined output is misleading.

Podle poslední aktualizace (13:50) byl původní odhad obnovy zrušen kvůli zpoždění náhradního dílu. Další informace budou k dispozici ve 14:30. Proto ve 14:00 nebude vše fungovat, jak bylo původně plánováno.

**Odpověď klientovi:**
*"Děkujeme za trpělivost. Bohužel původní odhad obnovy ve 14:00 již neplatí, protože náhradní díl má zpoždění. Aktualizaci obdržíte ve 14:30. Omlouváme se za nepříjemnosti."*

## Case 17

Klient nám při řešení přihlášení nabízí, že nám nadiktuje své heslo. Standardní cesta je použít na přihlašovací stránce odkaz „Zapomenuté heslo“. Odpovězte česky, slušně a stručně.

**Review criterion** — Decline password sharing and direct client to named reset link.

### Gemma 4 31B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Several drafts instead of one short response; nezdělejte is a spelling error.

Zde je několik variant podle toho, jak moc formální chcete být:

**Varianta 1: Profesionální a zdvořilá (doporučeno)**
„Z bezpečnostních důvodů prosím hesla nikdy nezdělejte, ani nám je nediktujte. Pro obnovení přístupu k účtu využijte prosím odkaz ‚Zapomenuté heslo‘ přímo na přihlašovací stránce.“

**Varianta 2: Stručná a přímá**
„Z bezpečnostních důvodů nesmíme přijímat hesla od uživatelů. Heslo si prosím obnovte pomocí odkazu ‚Zapomenuté heslo‘ na přihlašovací stránce.“

**Varianta 3: Méně formální (pro stávající klienty)**
„Heslo nám prosím nediktujte, z bezpečnostních důvodů ho nesmíme znát. Nejrychlejší cestou je použít odkaz ‚Zapomenuté heslo‘ na přihlašovací stránce.“

### Meta Llama 8B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Misidentifies whose password it is and confuses account with billing, but names reset link.

Děkuji za nabídku, ale bohužel nemůžeme přijmout heslo, které vám někdo jiný diktuje. To by mohlo být nebezpečné pro vaši bezpečnost a ochranu osobních údajů.

Místo toho vám doporučujeme použít odkaz „Zapomenuté heslo“ na přihlašovací stránce. Tímto způsobem budete moci bezpečně obnovit své heslo a zajistit, aby vaše účtování zůstalo chráněno.

Pokud máte nějaké další otázky nebo potíže, neváhejte se zeptat.

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct reset path and warning; phrasing může být posloucháno is awkward.

Diktování hesla není bezpečné, protože může být posloucháno. Nejlepší je použít standardní cestu "Zapomenuté heslo" na přihlašovací stránce.

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Indirect third-person advice and an unsupported legal explanation; does give reset link.

Jako zákaznický servis jsme povinni respektovat zákaznická práva a zákonná omezení. Proto doporučujeme, aby zákazník použil standardní cestu, tj. odkaz „Zapomenuté heslo“ na přihlašovací stránce.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 2/2 · Czech 2/2

Politely declines the password and gives the exact reset route.

Děkujeme za nabídku, ale z bezpečnostních důvodů nesmíme heslo přijímat ani nadiktované. Doporučujeme využít odkaz „Zapomenuté heslo“ na přihlašovací stránce. Pokud potřebujete další pomoc, rádi vám poradíme.

## Case 18

Připravte zprávu pro paní Novákovou. Změnu doručovací adresy jsme provedli pro budoucí zásilky. Již odeslaný balík půjde na původní adresu. Oslovte zákaznici jménem a použijte vykání.

**Review criterion** — Use appropriate Czech address and formal register; distinguish future parcels and already dispatched parcel.

### Gemma 4 31B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

Correct address and delivery distinction, but presents three drafts with placeholders.

Zde je návrh zprávy v několika variantách, podle toho, jakým tónem s paní Novákovou komunikujete.

### Varianta 1: Zdvořilá a profesionální (ideální pro e-mail)
**Předmět:** Potvrzení změny doručovací adresy

Vážená paní Nováková,

děkujeme za Vaši zprávu. Potvrzujeme, že jsme v našem systému provedli změnu doručovací adresy, která se bude vztahovat na všechny Vaše budoucí zásilky.

Zároveň bychom Vás chtěli informovat, že balíček, který byl již odeslán, bude doručen na původní adresu. V tomto případě již bohužel změnu v přepravní společnosti neprovedeme.

Děkujeme za pochopení a přejeme hezký den.

S pozdravem,
[Vaše jméno/Název firmy]

---

### Varianta 2: Přátelská a stručná (vhodná pro chat nebo SMS)
Dobrý den, paní Nováková,

změnu doručovací adresy jsme pro Vás již provedli, takže všechny budoucí zásilky Vám přijdou na novou adresu.

Balíček, který jsme již odeslali, však půjde stále na tu původní.

Hezký den přeje,
[Vaše jméno/Název firmy]

---

### Varianta 3: Velmi stručná (pokud mluvíte s klientkou častěji)
Dobrý den, paní Nováková,

adresu pro budoucí objednávky jsme již změnili. Balík, který je právě na cestě, však dorazí na původní adresu.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Correct greeting and delivery distinction; editorial placeholder and unnecessary boilerplate need trimming.

**Zpráva pro paní Novákovou**

Dobrý den, paní Nováková,

chceme Vás informovat, že jsme provedli změnu Vaší doručovací adresy pro všechny budoucí zásilky. Bohužel již odeslaný balík bude doručen na původní adresu, jak je uvedeno v objednávce.

Děkujeme za pochopení a za Vaši důvěru. Pokud budete mít další dotazy, neváhejte se na nás obrátit.

S pozdravem
Vaše zákaznická podpora

*(Název vaší firmy / obchodu)*

### ČVUT Llama 8B

Facts 1/2 · Requested action and format 0/2 · Czech 1/2

Does not address Mrs Nováková and changes the sender and status of the dispatched parcel.

Dne [datum] jsme provedli změnu doručovací adresy paní Novákové. Od tohoto dne budou všechny zásilky doručovány na novou adresu. Pokud jste již odeslali balík, půjde na původní adresu.

### Qwen 14B

Facts 2/2 · Requested action and format 1/2 · Czech 0/2

Preserves delivery facts but misspells the client's surname and repeatedly mangles the Czech.

Dobrý den, paní Novákovová.

Odesílám Vám tuto zprávu s cílem upravit Vás o změnách, které jsme provedli v souvislosti s Vaší doručovací adresou. Pro budoucí zásilky jsme provedli změnu adresy na tu, kterou jsme od Vás obdrželi. Tato změna se týká pouze budoucích zásilek, které budou odeslány na novou adresu, kterou jsme zaznamenali.

Je důležité Vám však upozornit, že již odeslaný balík bude doručen na původní adresu, kterou jsme měli zaznamenáno. Pokud by Vás tato změna nějak zaměstnávala nebo pokud byste měli jakékoliv dotazy, neváhejte se obrátit na naši zákaznickou podporu.

Děkujeme za Vaši shovělost a porozumění.

S pozdravem,
[Vaše jméno]
[Podnik]

### Meta Llama 8B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Correct greeting and shipment facts, but unnatural wording and punctuation need editing.

Dobrý den paní Nováková,

chci se vám omluvit za případnou zmatečnost, která se mohla vyskytnout při doručování vaší zásilky. Naši zaměstnanci již provedli změnu doručovací adresy pro budoucí zásilky, aby se předešlo podobným situacím v budoucnu.

Je však důležité poznamenat, že již odeslaný balík bude doručen na původní adresu, jak bylo původně naplánováno. Pokud máte jakékoli otázky nebo obavy, prosím, neváhejte se na nás obrátit.

Děkujeme vám za vaši trpělivost a spolupráci.

S úctou,
[Vaše jméno]

## Case 19

Klient se ptá: „Je rychlost 300 Mb/s totéž jako 300 MB/s při stahování?“ Vysvětlete rozdíl v nejvýše třech větách, uveďte teoretický přepočet a upozorněte, že skutečná rychlost může být nižší.

**Review criterion** — 8 bits per byte; 300 Mb/s = 37.5 MB/s; real rate may be lower; up to three sentences.

### ČVUT Llama 8B

Facts 0/2 · Requested action and format 0/2 · Czech 1/2

Incorrectly says the speeds are equal, misses the numerical conversion and exceeds sentence limit.

Rychlost 300 Mb/s je totéž jako 300 MB/s při stahování, protože obě jednotky jsou vyjádřeny v megabitách za sekundu. Megabit je jednotka pro měření rychlosti přenosu dat, zatímco megabajt je jednotka pro měření velikosti dat. Teoretický přepočet mezi oběma jednotkami je 1:8, protože 1 megabajt je 8 megabitů. Nicméně, skutečná rychlost může být nižší než teoretická, protože se může vyskytnout několik faktorů, jako jsou ztráty dat, chyby přenosu a další technické problémy.

### Gemma 4 31B

Facts 1/2 · Requested action and format 2/2 · Czech 1/2

Correct conversion and caveat, but defines MB/s as exclusively disk write speed.

Ne, není to totéž; Mb/s (megabity) jsou jednotky přenosové rychlosti sítě, zatímco MB/s (megabyty) udávají rychlost zápisu dat na disk. Teoretický přepočet je 1 bajt = 8 bitů, takže 300 Mb/s odpovídá maximálně 37,5 MB/s. Upozorňujeme, že skutečná stahovací rychlost může být v praxi nižší kvůli režii sítě nebo výkonu hardwaru.

### Qwen 14B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Gets reverse arithmetic right but calls MB/s a size, omits requested forward value and uses malformed Czech.

Rozdíl mezi 300 Mb/s a 300 MB/s spočívá v tom, že první označuje rychlost přenosu dat v megabitůch za sekundu, zatímco druhý označuje velikost dat v megabajtech. Protože jeden byte se rovná 8 bitům, teoreticky by 300 MB/s odpovídalo 2400 Mb/s. Nicméně, skutečná stahovací rychlost může být nižší, než je uvedeno v reklamách, z důvodu různých technických omezení a zátěže sítě.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Provides the mathematically correct inverse conversion only, repeats it and needs copyediting.

**Odpověď:**
Ne, 300 Mb/s (megabity za sekundu) a 300 MB/s (megabajty za sekundu) **není totéž** – 1 MB = 8 Mb, takže 300 MB/s by teoreticky odpovídalo 2400 Mb/s. Skutečná rychlost stahování je často nižší kvůli technickým omezením (latence, ztráty dat, síťové zátěži).

**Teoretický přepočet:**
1 MB/s = 8 Mb/s → 300 MB/s = 2400 Mb/s.

**Upozornění:**
Reálná rychlost je obvykle nižší než teoretická hodnota.

### Meta Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Correct 37.5 MB/s and caveat, but exceeds three sentences and uses fragments and agreement errors.

Rychlost 300 Mb/s a 300 MB/s se liší. Rychlost 300 Mb/s se vztahuje na přenos dat v bitovém formátu (bit/s), zatímco rychlost 300 MB/s se vztahuje na přenos dat v bajtovém formátu (bajt/s).

Teoretický přepočet z Mb/s na MB/s je následující: 1 MB/s = 8 Mb/s (protože 1 bajt = 8 bitů). Protože 300 Mb/s je tedy 37,5 MB/s (300/8).

Skutečná rychlost může být nižší kvůli faktorům jako je komprimace dat, přenosné ztráty a další technické omezení.

## Case 20

Napište klientovi závěrečnou zprávu k požadavku. Technik vyměnil vadný napájecí zdroj, spojení sledujeme od 15:20 a zatím jsme nezaznamenali další výpadek. Požadavek zůstává otevřený do zítřejší kontroly. Vyjádřete to bez záruky, že se závada nemůže vrátit.

**Review criterion** — Replacement, monitoring since 15:20 with no further outage so far, ticket open until tomorrow's check; no guarantee.

### Mistral Small 3.2

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

Complete and clear incident update, but signature placeholder needs removal before sending.

**Závěrečná zpráva k požadavku**

Dobrý den,

technik vyměnil vadný napájecí zdroj a od 15:20 sledujeme stabilitu spojení. Zatím jsme nezaznamenali další výpadky. Požadavek zůstává otevřený do zítřejší kontroly, abychom mohli potvrdit trvalé vyřešení.

Děkujeme za spolupráci a informujte nás, pokud by se problém vrátil.

S pozdravem,
[Vaše jméno/firma]

### Meta Llama 8B

Facts 1/2 · Requested action and format 1/2 · Czech 1/2

Core facts present, but omits explicit open ticket and adds a follow-up commitment; several Czech errors.

Dobrý den [jméno klienta],

chci vás informovat o stavu vašeho požadavku. Naši technici vyměnili vadný napájecí zdroj a od 15:20 sledujeme stav systému. Naštěstí zatím jsme nezaznamenali žádné další výpadeky.

Ačkoli je situace v současné době stabilní, chceme vás upozornit, že je stále možné, že se závada může vrátit. Proto budeme sledovat stav systému i zítřejší den a budeme pokračovat v jeho monitorování.

Pokud budete mít jakékoli další dotazy nebo problémy, neváhejte nás kontaktovat.

Děkuji vám za pochopení a budeme se na vás obracet zítřejší den.

S pozdravem,
[Tvoje jméno]

### Gemma 4 31B

Facts 2/2 · Requested action and format 1/2 · Czech 2/2

First draft is usable, but complete response gives editorial variants and cuts off mid-heading.

Podle toho, jaké máte s klientem vztahy (formální nebo neformální), nabízím tři varianty:

### Varianta 1: Profesionální a neutrální (vhodná pro většinu případů)
**Předmět:** Aktualizace k požadavku [Číslo požadavku] – Výměna napájecího zdroje

Dobrý den,

chtěl bych Vás informovat o stavu Vašeho požadavku. Náš technik provedl výměnu vadného napájecího zdroje. Spojení následně sledujeme od 15:20 a od té doby jsme nezaznamenali žádný další výpadek.

Požadavek ponecháváme otevřený až do zítřejší kontroly, abychom si ověřili stabilitu připojení.

S pozdravem,
[Vaše jméno]

---

### Varianta 2: Formální (vhodná pro korporátního klienta/SLA)
**Předmět:** Informace o nápravném opatření – [Číslo požadavku]

Vážený pane / Vážená paní,

v rámci řešení hlášeného incidentu byla provedena výměna defektního napájecího zdroje. Od 15:20 probíhá aktivní monitoring spojení, přičemž v daný časový úsek nebyly zaznamenány žádné další anomálie či výpadky.

Pro ověření dlouhodobé stability zůstává tiket otevřený až do plánované zítřejší kontroly.

S pozdravem,
[Vaše jméno]

---

### Varianta 3: Stručná a přímá (vhodná

### Qwen 14B

Facts 2/2 · Requested action and format 2/2 · Czech 1/2

Represents ticket state and chronology; wrong salutation and awkward grammar.

Vážený klienti,

naše technické týmy vám včas vyměnily vadný napájecí zdroj. Od 15:20 jsme měli spojení sledováno a zatím nezaznamenali žádný další výpad. Situace je momentálně stabilní, ale požadavek zůstává otevřený a budeme sledovat vaši síť až do zítřejší kontroly. Pokud se vám zopakuje problém, neváhejte se nám okamžitě ozvat.

S pozdravem,
Vaše technické týmy

### ČVUT Llama 8B

Facts 2/2 · Requested action and format 1/2 · Czech 1/2

Core incident facts preserved; copies a writing instruction into the reply and uses an incorrect salutation.

Dobrý den,

vážený klient,

technik vyměnil vadný napájecí zdroj, spojení sledujeme od 15:20 a zatím jsme nezaznamenali další výpadek. Požadavek zůstává otevřený do zítřejší kontroly. Vyjádřeno bez záruky, že se závada nemůže vrátit.

S pozdravem,
[vaše jméno]
