# Web Cafe Moya

Zdroj webu www.cafemoya.cz. Stránky se generují skriptem `build.py` a po každé změně v tomto
repozitáři je Cloudflare sám sestaví a zveřejní.

## Nastavení projektu v Cloudflare (Workers)

V projektu otevřete Settings → Build a nastavte:

| Položka | Hodnota |
|---|---|
| Build command | `python3 build.py` |
| Deploy command | `npx wrangler deploy` |
| Proměnná prostředí (volitelně) | `WEB3FORMS_KEY` = klíč z web3forms.com |

Soubor `wrangler.jsonc` říká Cloudflaru, že hotový web je ve složce `dist`. Jméno v něm (`cafemoya`)
musí odpovídat názvu projektu v Cloudflare. Soubor index.html a ostatní stránky v repozitáři nehledejte,
vznikají až při sestavení.

## Co kde je

- `build.py` – texty všech stránek, ceny mís a kanapek, kontakty, titulky a popisy pro vyhledávače
- `*.xlsx` – týdenní jídelní lístky, ze kterých se skládá polední menu, a tabulka s opravami textů (viz níže)
- `texty_export.py` – vytvoří tabulku se všemi texty webu k opravě
- `src/styles.css` – vzhled webu
- `src/site.js` – mobilní menu, zobrazení dnešního menu, odesílání formulářů
- `src/assets/` – písma, ikony a obrázek pro sdílení na sociálních sítích
- `src/preview.js` – jen pro náhled celého webu v jednom souboru

## Polední menu

Týdenní tabulku s menu (xlsx) stačí nahrát na hlavní stránku repozitáře: Add file → Upload files.
Web si z ní při sestavení přečte týden, dny, jídla, alergeny i ceny. Na názvu souboru nezáleží.

- Tabulka má stejný tvar jako pro Facebook: v hlavičce „47. týden 16.-20.11.2026“, ve sloupci B den,
  v C pořadí jídla, v D název, v E alergeny a v F cena. Polévka je na řádku s názvem dne.
- Den bez vaření stačí označit textem u dne, například „Státní svátek - nevaříme“.
- Menu na další týden můžete nahrát dopředu. Web ho ukáže, až skončí to současné.
- Opravenou tabulku nahrajte se stejným názvem, GitHub ji přepíše. Staré tabulky mazat nemusíte.
- Když nové menu chybí, úvodní stránka i stránka s menu napíšou, že ho připravujeme.

## Texty webu

Všechny texty webu (stránky, časté dotazy, formuláře, popisy fotek, titulky a popisy pro Google
a hlášky) jdou opravit v Excelu:

1. Tabulku vytvoří `python3 texty_export.py` (potřebuje knihovnu openpyxl), vznikne `texty-webu.xlsx`.
2. Opravují se jen buňky ve žlutém sloupci „Text na webu“. Podle sloupce „Původní text“ web pozná,
   který text se změnil.
3. Opravenou tabulku stačí nahrát na hlavní stránku repozitáře (Add file → Upload files).
   Na názvu nezáleží. Při další úpravě ji nahrajte se stejným názvem, ať je v repozitáři jen jedna.

Části ve {složených závorkách} doplňuje web sám (ceny, telefon, obce…). Oprava, ve které chybí,
se nepoužije a v záznamu sestavení na Cloudflaru je varování. Původní znění zůstává v `build.py`,
takže když tabulku smažete, web se vrátí k původním textům.

## Formuláře

Poptávka dortu, objednávka mís a kanapek, poptávka cateringu na míru a rezervace stolu se odesílají
přes Web3Forms na info@cafemoya.cz,
jakmile je vyplněný klíč `WEB3FORMS_KEY` (v Cloudflare v nastavení proměnných, nebo přímo v `build.py`).
Bez klíče formulář jen otevře e-mail s vyplněnými údaji.

## Náhled na vlastním počítači

```
python3 build.py --nahled
```

Vznikne složka `dist` s hotovým webem a soubor `preview.html`, který stačí otevřít v prohlížeči.
