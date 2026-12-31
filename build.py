#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cafe Moya – generátor webu (směr B: černá a zlatá)

Použití:   python3 build.py            sestaví web do složky dist/ (to dělá i Cloudflare)
           python3 build.py --nahled   navíc vytvoří preview.html (celý web v jednom souboru)

Polední menu se načítá z týdenní tabulky xlsx – stačí ji nahrát na GitHub do hlavní složky.
Opravy textů webu: tabulka z texty_export.py, po opravě se také jen nahraje na GitHub (viz README).
"""
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
DIST = ROOT / "dist"

# ---------------------------------------------------------------- údaje podniku
SITE = "https://www.cafemoya.cz"
ORDER = "https://cafe-moya.order.app.hd.digital/menus"
TEL, TEL_H = "+420605226781", "605 226 781"
TEL2, TEL2_H = "+420702360519", "702 360 519"
EMAIL = "info@cafemoya.cz"
# Provozovatel. Na webu s.r.o. musí být firma, sídlo, IČO a zápis v obchodním rejstříku (§ 435 občanského zákoníku).
OPERATOR = "Pinkava s.r.o."
OPERATOR_SEAT = "Olšany, 683 01 Olšany"
OPERATOR_ICO = "08975248"
OPERATOR_DIC = "CZ08975248"
OPERATOR_REG = ""      # zápis v obchodním rejstříku, např. „C 123456 vedená u Krajského soudu v Brně“
FACEBOOK = "https://www.facebook.com/cafemoyarousinov/"
FIRMY = "https://www.firmy.cz/detail/13414793-cafe-moya-rousinov.html"
INSTAGRAM = "https://www.instagram.com/cafe.moya/"
# E-jídelníček: samostatná facebooková stránka jen s poledním menu (týdenní jídelníček a denní fotky jídel)
EJIDELNICEK = "https://www.facebook.com/CafeMoyaVari"
# Měření návštěvnosti: Google Analytics se spustí jen se souhlasem návštěvníka (lišta dole na stránce).
# Cloudflare Web Analytics nepoužívá cookies a souhlas nepotřebuje; prázdný token = vypnuto.
GA_ID = "G-WXX363Q7VB"
CF_BEACON_TOKEN = "56b40246acc84b3d97a21ff46422f6b8"
EJIDELNICEK_PLUGIN = ("https://www.facebook.com/plugins/page.php?href=https%3A%2F%2Fwww.facebook.com%2FCafeMoyaVari"
                      "&tabs=timeline&width=500&height=640&small_header=true&adapt_container_width=true"
                      "&hide_cover=false&show_facepile=false&locale=cs_CZ")
MAPY = "https://mapy.com/cs/zakladni?source=firm&id=13414793&x=16.882403&y=49.203344&z=17"
GMAPS = ("https://www.google.com/maps/search/?api=1&query="
         + quote("Cafe Moya, Sušilovo náměstí 61, Rousínov"))
# Klíč z web3forms.com: poptávky z formulářů chodí na e-mail, na který byl klíč založen.
# Klíč není tajný (je vidět i v kódu stránky). Proměnná WEB3FORMS_KEY v Cloudflare má přednost.
# Prázdný klíč = formulář jen otevře e-mail s vyplněnými údaji.
WEB3FORMS_KEY = os.environ.get("WEB3FORMS_KEY", "81fe616f-e0e1-460a-86fe-abcde3f4949f")
LUNCH_END = "14:00"         # po této hodině ukáže úvodní stránka menu na další den, kdy vaříme
TODAY = datetime.date.today()
UPDATED = TODAY.isoformat()
NB = "\u00a0"
WJ = "\u2060"          # neviditelný spoj: zakáže zalomení řádku (např. za pomlčkou v „21.–25. prosince“)

VILLAGES = ["Viničné Šumice", "Kovalovice", "Pozořice", "Holubice", "Velešovice", "Slavíkovice", "Rousínovec",
            "Vítovice", "Královopolské Vážany", "Kroužek", "Čechyně", "Komořany", "Habrovany", "Olšany", "Tučapy",
            "Nemojany", "Luleč", "Drnovice", "Vyškov"]

# ---------------------------------------------------------------- polední menu z tabulky xlsx
# Týdenní jídelní lístek stačí nahrát na GitHub (nejlépe do hlavní složky, ale najde se kdekoli).
# Čte se stejná tabulka, ze které vznikají příspěvky na Facebook: sloupec B = den, C = pořadí
# jídla, D = název, E = alergeny, F = cena; v hlavičce „47. týden 16.-20.11.2026“.
# Na webu jsou týdny, které ještě neskončily (při nahrání menu na další týden v pátek tedy oba);
# pokud žádný takový není, zůstane poslední známý týden a web upozorní, že nové menu připravujeme.
DAY_NAMES = ["Pondělí", "Úterý", "Středa", "Čtvrtek", "Pátek"]
DAY_IDS = {"Pondělí": ("pondeli", "Po"), "Úterý": ("utery", "Út"), "Středa": ("streda", "St"),
           "Čtvrtek": ("ctvrtek", "Čt"), "Pátek": ("patek", "Pá")}
MONTHS_GEN = ["ledna", "února", "března", "dubna", "května", "června", "července", "srpna", "září",
              "října", "listopadu", "prosince"]
LUNCH_PRICE_DEFAULT = (155, 229)    # jen pro texty, kdyby na GitHubu nebyla žádná tabulka s menu
XLSX_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
XLSX_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
WEEK_RANGE = re.compile(r"(\d{1,2})\.\s*(?:(\d{1,2})\.\s*)?(?:(\d{4})\s*)?[-–—]\s*"
                        r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})")
CLOSED_WORDS = ("nevar", "zavren", "svatek", "dovolen", "nevydav")


def ascii_key(text):
    """Text bez diakritiky malými písmeny: „Středa:“ → „streda:“."""
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()


def xlsx_rows(path):
    """List sešitu jako {řádek: {sloupec: hodnota}}: list s texty webu, jinak první list.
    Jen se standardní knihovnou Pythonu (na Cloudflaru není openpyxl)."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(XLSX_NS + "si"):
                t = si.find(XLSX_NS + "t")
                runs = [t] if t is not None else si.findall(f"{XLSX_NS}r/{XLSX_NS}t")
                shared.append("".join(x.text or "" for x in runs))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        sheets = []
        for sheet in ET.fromstring(z.read("xl/workbook.xml")).iter(XLSX_NS + "sheet"):
            target = rels[sheet.get(XLSX_REL)]
            target = target.lstrip("/") if target.startswith("/") else "xl/" + target
            rows = sheet_rows(ET.fromstring(z.read(target)), shared)
            if is_texts_table(rows):
                return rows
            sheets.append(rows)
    return sheets[0]


def sheet_rows(data, shared):
    rows = {}
    for c in data.iter(XLSX_NS + "c"):
        m = re.fullmatch(r"([A-Z]+)(\d+)", c.get("r") or "")
        if not m:
            continue
        kind, v = c.get("t"), c.find(XLSX_NS + "v")
        if kind == "s" and v is not None:
            value = shared[int(v.text)]
        elif kind == "inlineStr":
            value = "".join(x.text or "" for x in c.iter(XLSX_NS + "t"))
        elif v is not None and v.text is not None:
            value = v.text
            if kind not in ("str", "b", "e"):
                try:
                    value = float(value)
                except ValueError:
                    pass
        else:
            continue
        col = 0
        for ch in m.group(1):
            col = col * 26 + ord(ch) - 64
        rows.setdefault(int(m.group(2)), {})[col] = value
    return rows


def cell_text(v):
    if v is None:
        return ""
    if isinstance(v, float):
        v = f"{v:g}"
    text = re.sub(r"\s+", " ", str(v)).strip()
    return re.sub(r" - ", " – ", text)          # pomlčka mezi slovy podle české typografie


def allergens(v):
    """Alergeny jako „1, 3, 7“. Excel z „1,3“ někdy udělá číslo 1.3 a ze „7,10“ číslo 7.1."""
    if isinstance(v, float):
        whole, _, frac = f"{v:.6f}".rstrip("0").rstrip(".").partition(".")
        if frac and int(frac) <= int(whole):
            frac += "0"
        return ", ".join(x for x in (whole, frac) if x)
    return ", ".join(re.findall(r"\d+", cell_text(v)))


def price(v):
    if isinstance(v, float):
        return int(round(v))
    m = re.search(r"\d+", cell_text(v).replace(" ", ""))
    return int(m.group()) if m else None


def dish_number(v):
    m = re.fullmatch(r"(\d{1,2})\s*\.?", cell_text(v))
    return int(m.group(1)) if m else None


def day_index(v):
    if not isinstance(v, str):
        return None
    key = re.sub(r"[^a-z]", "", ascii_key(v))
    keys = [k for k, _ in DAY_IDS.values()]
    return keys.index(key) if key in keys else None


def split_dish(text):
    """„Kuřecí steak, restované špecle, omáčka“ → („Kuřecí steak“, „restované špecle, omáčka“)."""
    depth = 0
    for i, ch in enumerate(text):
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            return text[:i].strip(), text[i + 1:].strip()
    return text, ""


def week_dates(texts, filename):
    """Pondělí, první a poslední den a číslo týdne z hlavičky, případně z názvu souboru."""
    numbers = [int(m.group(1)) for t in texts + [filename]
               for m in [re.search(r"\b(\d{1,2}) ?t ?y?den\b", re.sub(r"[^a-z0-9]+", " ", ascii_key(t)))] if m]
    for t in texts:
        m = WEEK_RANGE.search(t)
        if not m:
            continue
        d1, m1, y1, d2, m2, y2 = m.groups()
        end = datetime.date(int(y2), int(m2), int(d2))
        m1 = int(m1) if m1 else end.month
        start = datetime.date(int(y1) if y1 else end.year - (m1 > end.month), m1, int(d1))
        monday = start - datetime.timedelta(days=start.weekday())
        if numbers and numbers[0] != monday.isocalendar()[1]:
            print(f"VAROVÁNÍ: {filename}: v hlavičce je {numbers[0]}. týden, ale datum {start:%d. %m. %Y} "
                  f"patří do {monday.isocalendar()[1]}. týdne. Použito datum.")
        return monday, start, end
    if numbers:     # bez data: číslo týdne v roce, který je nejblíž dnešku
        options = []
        for year in (TODAY.year - 1, TODAY.year, TODAY.year + 1):
            try:
                options.append(datetime.date.fromisocalendar(year, numbers[0], 1))
            except ValueError:
                pass
        if options:
            monday = min(options, key=lambda d: abs((d - TODAY).days))
            return monday, monday, monday + datetime.timedelta(days=4)
    raise ValueError("v tabulce chybí datum týdne (např. „47. týden 16.-20.11.2026“)")


def week_label(start, end):
    if (start.year, start.month) == (end.year, end.month):
        return f"{start.day}.–{end.day}.{NB}{MONTHS_GEN[end.month - 1]} {end.year}"
    first = f"{start.day}.{NB}{MONTHS_GEN[start.month - 1]}" + (f" {start.year}" if start.year != end.year else "")
    return f"{first} – {end.day}.{NB}{MONTHS_GEN[end.month - 1]} {end.year}"


def read_week(path, rows):
    texts = [cell_text(v) for r in sorted(rows) for v in rows[r].values() if isinstance(v, str)]
    monday, start, end = week_dates(texts, path.name)
    found, day, base = {}, None, 2
    for r in sorted(rows):
        row = rows[r]
        day_col = next((c for c in sorted(row) if day_index(row[c]) is not None), None)
        if day_col is not None:
            base = day_col
            idx = day_index(row[day_col])
            if idx in found:
                print(f"VAROVÁNÍ: {path.name}: den {DAY_NAMES[idx]} je v tabulce dvakrát, beru první výskyt.")
                day = {"texts": [], "dishes": []}
            else:
                day = found[idx] = {"texts": [], "dishes": []}
        elif day is None:
            continue
        text = cell_text(row.get(base + 2))
        if not text:
            continue
        num = None if day_col is not None else dish_number(row.get(base + 1))
        if num is None:
            if not day["dishes"]:       # polévka nebo „nevaříme“; poznámky pod jídly se nezobrazují
                day["texts"].append((text, allergens(row.get(base + 3))))
        else:
            name, garnish = split_dish(text)
            day["dishes"].append((name, garnish, allergens(row.get(base + 3)), price(row.get(base + 4))))
    days = []
    for idx in sorted(found):
        f = found[idx]
        closed = None
        if not f["dishes"] and f["texts"] and any(w in ascii_key(f["texts"][0][0]) for w in CLOSED_WORDS):
            closed = f["texts"][0][0]
        days.append({"date": (monday + datetime.timedelta(days=idx)).isoformat(), "name": DAY_NAMES[idx],
                     "week": monday.isocalendar()[1], "closed": closed,
                     "soup": None if closed or not f["texts"] else f["texts"][0],
                     "dishes": f["dishes"], "complete": bool(closed or f["dishes"])})
    if not days:
        raise ValueError("v tabulce nejsou žádné dny (sloupec B: Pondělí, Úterý…)")
    return {"week": monday.isocalendar()[1], "monday": monday.isoformat(),
            "end": (monday + datetime.timedelta(days=4)).isoformat(),
            "label": week_label(start, end), "days": days, "source": path.name}


def xlsx_modified(path):
    """Kdy byla tabulka naposledy uložena (Excel to zapisuje do vlastností souboru)."""
    try:
        with zipfile.ZipFile(path) as z:
            core = z.read("docProps/core.xml").decode("utf-8", "ignore")
        m = re.search(r"<dcterms:modified[^>]*>([^<]+)<", core)
        return m.group(1).strip() if m else ""
    except (KeyError, OSError, zipfile.BadZipFile):
        return ""


def git_time(path):
    """Kdy byl soubor naposledy nahrán na GitHub (0, když to nejde zjistit)."""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(path)], cwd=ROOT,
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return int(out or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


def xlsx_files():
    """Všechny tabulky v repozitáři jako (cesta, řádky); vadný soubor se jen přeskočí."""
    out = []
    for path in sorted(ROOT.rglob("*.xlsx")):
        rel = path.relative_to(ROOT)
        if rel.parts[0] in ("dist", ".git", "node_modules") or path.name.startswith("~$"):
            continue
        try:
            out.append((path, xlsx_rows(path)))
        except Exception as e:      # vadný soubor nesmí shodit celý web
            print(f"VAROVÁNÍ: tabulku {rel} se nepodařilo otevřít: {e}")
    return out


def is_texts_table(rows):
    return any(v == TEXTS_HEADER for r in sorted(rows)[:6] for v in rows[r].values())


def load_weeks(files):
    found = {}
    for path, rows in files:
        if is_texts_table(rows):
            continue
        try:
            week = read_week(path, rows)
        except Exception as e:      # vadný soubor nesmí shodit celý web, jen se přeskočí
            print(f"VAROVÁNÍ: menu ze souboru {path.relative_to(ROOT)} se nepodařilo načíst: {e}")
            continue
        found.setdefault(week["monday"], []).append((path, week))
    weeks = []
    for monday in sorted(found):
        files = found[monday]
        if len(files) > 1:      # stejný týden víckrát: platí naposledy nahraný / uložený, jinak „opravený“
            files.sort(key=lambda x: (git_time(x[0]), xlsx_modified(x[0]), "oprav" in ascii_key(x[0].name),
                                      x[0].name))
        weeks.append(files[-1][1])
    current = [w for w in weeks if w["end"] >= TODAY.isoformat()]
    return current or weeks[-1:]


# ---------------------------------------------------------------- texty webu a jejich opravy
# Každý text, který návštěvník čte (i titulky a popisy pro vyhledávače), prochází funkcí t().
# Původní znění zůstává tady v kódu. Opravy si web vezme z tabulky, kterou vytvoří texty_export.py:
# stačí ji opravit a nahrát na GitHub (pozná se podle sloupce „Původní text“, na názvu nezáleží).
# V textech funguje [odkaz](adresa) a **tučně**; {název} doplní web sám (cena, telefon…).
TEXTS_EDIT, TEXTS_HEADER = "Text na webu", "Původní text"
PLACEHOLDER = re.compile(r"\{(\w+)\}")
MD_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
MD_BOLD = re.compile(r"\*\*(.+?)\*\*")
REGISTRY = {}       # původní text → {"text", "values"} v pořadí, v jakém je web použije


def norm_text(s):
    # bez nedělitelných mezer a neviditelného WORD JOINER z vlnky (e-jídelníček), aby texty šly spárovat
    return re.sub(r"\s+", " ", str(s).replace(NB, " ").replace("\u2060", "")).strip()


def load_corrections(files):
    tables = [(path, rows) for path, rows in files if is_texts_table(rows)]
    if not tables:
        return {}, ""
    if len(tables) > 1:         # víc tabulek s texty: platí naposledy nahraná, jinak naposledy uložená
        tables.sort(key=lambda x: (git_time(x[0]), xlsx_modified(x[0]), x[0].name))
        print(f"VAROVÁNÍ: tabulek s texty je víc, používám {tables[-1][0].name}.")
    path, rows = tables[-1]
    head = next(r for r in sorted(rows) if TEXTS_HEADER in rows[r].values())
    cols = {v: c for c, v in rows[head].items() if isinstance(v, str)}
    if TEXTS_EDIT not in cols:
        print(f"VAROVÁNÍ: v tabulce {path.name} chybí sloupec „{TEXTS_EDIT}“, opravy se nepoužijí.")
        return {}, ""
    fixes = {}
    for r in sorted(rows):
        orig, new = rows[r].get(cols[TEXTS_HEADER]), rows[r].get(cols[TEXTS_EDIT])
        if r <= head or not isinstance(orig, str) or not orig.strip() or new is None:
            continue
        new = re.sub(r"\s*\n\s*", " ", f"{new:g}" if isinstance(new, float) else str(new)).strip()
        if not new or norm_text(new) == norm_text(orig):
            continue
        wrong = set(PLACEHOLDER.findall(orig)) ^ set(PLACEHOLDER.findall(new))
        if wrong:
            print(f"VAROVÁNÍ: {path.name}, řádek {r}: v opravě chybí nebo přebývá "
                  f"{', '.join('{' + w + '}' for w in sorted(wrong))}, platí původní text.")
            continue
        fixes[norm_text(orig)] = new
    return fixes, path.name


def t(text, **values):
    """Text webu: oprava z tabulky, nebo původní znění; {název} nahradí hodnotou."""
    key = norm_text(text)
    REGISTRY.setdefault(key, {"text": text, "values": values})
    out = CORRECTIONS.get(key, text)
    return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), out)


def tel_links(text):
    text = text.replace(TEL2_H, f'<a href="tel:{TEL2}">{TEL2_H}</a>')
    text = text.replace(TEL_H, f'<a href="tel:{TEL}">{TEL_H}</a>')
    return text.replace(EMAIL, f'<a href="mailto:{EMAIL}">{EMAIL}</a>')


def links_html(text):
    """Odkazy zapsané jako [text](adresa) převede na HTML odkazy."""
    return MD_LINK.sub(lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', text)


def plain(text):
    """Text bez odkazů, tučného písma a pevných mezer, pro strukturovaná data a llms.txt."""
    return MD_BOLD.sub(r"\1", MD_LINK.sub(lambda m: m.group(1), text)).replace(NB, " ")


def md_html(text):
    """Text do odstavce: **tučně**, [odkaz](adresa) a proklikávací telefony a e-mail."""
    return tel_links(links_html(MD_BOLD.sub(r"<b>\1</b>", html.escape(text, quote=False))))


def th(text, **values):         # odstavec, odpověď, poznámka
    return md_html(t(text, **values))


def tx(text, **values):         # nadpis, tlačítko, popisek (bez odkazů)
    return html.escape(t(text, **values), quote=False)


def ta(text, **values):         # hodnota atributu (popis fotky, nápověda v poli)
    return html.escape(t(text, **values), quote=True)


def t_seo(text, **values):      # jen pro vyhledávače a AI (strukturovaná data, llms.txt)
    out = t(text, **values)
    REGISTRY[norm_text(text)]["seo"] = True
    return out


XLSX_FILES = xlsx_files()
CORRECTIONS, TEXTS_SOURCE = load_corrections(XLSX_FILES)
WEEKS = load_weeks(XLSX_FILES)

PLATTERS = [(t("Salámová mísa"), [("1 kg", 739), ("1,5 kg", 1109), ("2 kg", 1478)]),
            (t("Sýrová mísa"), [("1 kg", 769), ("1,5 kg", 1154), ("2 kg", 1538)]),
            (t("Mix mísa"), [("1 kg", 749), ("1,5 kg", 1124), ("2 kg", 1498)])]

# Kanapky v krabičkách: (počet kusů, cena v Kč, pro kolik osob, příležitost).
# Velikosti a ceny potvrdil majitel 7. 12. 2026; skladbu druhů si 15. 12. přál na webu neuvádět.
CANAPE_BOXES = [(15, 450, "4–5", t("Ochutnávkový box na menší návštěvu")),
                (30, 870, "8–10", t("Firemní porada nebo rodinná oslava")),
                (40, 1140, "12–15", t("Větší oslava, narozeniny nebo firemní školení")),
                (50, 1390, "15–20", t("Event, svatební raut nebo celodenní konference"))]
CANAPE_NAME = t("Krabička kanapek")
# Všechno, co jde objednat ve formuláři na stránce Catering: mísy a krabičky kanapek
ORDER_ITEMS = PLATTERS + [(CANAPE_NAME, [(f"{n}{NB}ks", price) for n, price, *_ in CANAPE_BOXES])]

K_MENU = [(t("Domácí limonáda 0,5 l"), "35 Kč"), (t("Točená limonáda 0,3 / 0,5 l"), "19 / 25 Kč"),
          (t("Čepovaná Plzeň 0,4 l"), "49 Kč")]

ALLERGENS = [t(a) for a in (
    "Obiloviny obsahující lepek", "Korýši", "Vejce", "Ryby", "Arašídy", "Sójové boby", "Mléko",
    "Skořápkové plody", "Celer", "Hořčice", "Sezamová semena", "Oxid siřičitý a siřičitany",
    "Vlčí bob (lupina)", "Měkkýši")]

# Jak a do kdy objednat oběd s rozvozem – stejné znění na stránce Rozvoz, Polední menu i v častých dotazech
ORDER_DEADLINE = t("Objednávat můžete předem, ale nejpozději do 9\u00a0hod. daného dne. Pro oblast Vyškova "
                   "do 10:30\u00a0hod. V případě pozdějšího objednání volejte na tel.\u00a0702 360 519.")
ORDER_INFO = t("Objednání můžete provést online přes [objednávkový systém]({objednavky}). Objednávat můžete "
               "předem, ale nejpozději do 9\u00a0hod. daného dne. Pro oblast Vyškova do 10:30\u00a0hod. "
               "V případě pozdějšího objednání volejte na tel.\u00a0702 360 519.", objednavky=ORDER)

# Balení obědů – bod 3 na stránce Rozvoz a časté dotazy
PACKAGING = t("Obědy balíme do našich menu boxů za 15\u00a0Kč/ks, nebo do vašich vlastních jídlonosičů.")

FAQ_ROZVOZ = [
    (t("Kolik stojí rozvoz?"),
     t("Rozvoz poledního menu je zdarma. Platíte jídlo (polévka je v ceně menu) a menu box za 15\u00a0Kč/ks, "
       "pokud nemáte vlastní jídlonosič.")),
    (t("Do čeho obědy balíte?"), PACKAGING),
    (t("Do kdy musím oběd objednat?"), ORDER_DEADLINE),
    (t("Kdy oběd přivezete?"),
     t("Rozvážíme ve dvou trasách. Na trasu směr Pozořice vyjíždíme od 10:00, na trasu Rousínov – Vyškov od 11:00. "
       "Do Vyškova obvykle dorazíme mezi 12:00 a 12:30. Před příjezdem vám kurýr pošle SMS.")),
    (t("Můžu si oběd vyzvednout osobně?"),
     t("Ano. Objednávky s osobním odběrem vydáváme v kavárně na Sušilově náměstí od 11:00 do 14:00.")),
    (t("Objednáváte pro celou kancelář nebo na celý týden?"),
     t("Zavolejte nám na 605 226 781 nebo napište na info@cafemoya.cz a domluvíme hromadnou objednávku.")),
]

# ---------------------------------------------------------------- ikony
CAMERA = ('<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
          'stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/>'
          '<circle cx="12" cy="13" r="3.5"/></svg>')
PIN = ('<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
       'stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/>'
       '<circle cx="12" cy="9.5" r="2.5"/></svg>')
PLUS = ('<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        'stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>')
BURGER = ('<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
          'stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg>')

# ---------------------------------------------------------------- pomocníci
def esc(s):
    return html.escape(s, quote=True)


def kc(n):
    return f"{n:,}".replace(",", NB) + NB + "Kč"


def dm(iso):
    _, m, d = iso.split("-")
    return f"{int(d)}.{NB}{int(m)}."


def ph(label):
    return f'<figure class="ph">{CAMERA}<figcaption>Foto: {label}</figcaption></figure>'


# Česká typografie: jednopísmenné předložky a spojky nenechat na konci řádku
# a pomlčku s mezerami nenechat na začátku řádku (drží se předchozího slova)
VLNKA = re.compile(r"(?<!\w)([AaIiKkOoSsUuVvZz])\s+(?=\S|$)")
DASH = re.compile(r"[ \t\r\n]+–(?=[ \t\r\n])")
# „e-jídelníček“ se nemá rozdělit za „e-“ (neviditelný znak WORD JOINER zakáže zalomení)
EPREFIX = re.compile(r"(?<!\w)([eE])-(?=jídelníč)")


def vlnka(markup):
    out, skip = [], False
    for part in re.split(r"(<[^>]+>)", markup):
        if part.startswith("<"):
            low = part.lower()
            if low.startswith(("<script", "<style")):
                skip = True
            elif low.startswith(("</script", "</style")):
                skip = False
            out.append(part)
        else:
            out.append(part if skip else EPREFIX.sub(lambda m: m.group(1) + "-\u2060",
                                                     DASH.sub(NB + "–", VLNKA.sub(lambda m: m.group(1) + NB, part))))
    return "".join(out)


LOGO = '<img src="/assets/logo-cafe-moya.svg" alt="" width="72" height="72">'
FOOTER_LOGO = ('<img class="footer-logo" src="/assets/logo-cafe-moya.svg" alt="Cafe Moya" '
               'width="84" height="84" loading="lazy">')


def shot(name, caption, alt, tall=False):
    """Fotka do galerie s popiskem: na šířku 4:3, nebo s tall=True na výšku 3:4."""
    files = ", ".join(f"/assets/foto/{name}-{w}.webp {w}w" for w in (400, 800))
    height, cls = (1067, "shot shot--tall") if tall else (600, "shot")
    return (f'<figure class="{cls}"><img src="/assets/foto/{name}-800.webp" srcset="{files}" '
            f'sizes="(max-width: 860px) calc(100vw - 40px), 390px" width="800" height="{height}" '
            f'alt="{alt}" loading="lazy" decoding="async"><figcaption>{caption}</figcaption></figure>')


def photo(name, alt):
    """Fotka na výšku ve třech velikostech (480, 720 a 960 px široká)."""
    files = ", ".join(f"/assets/foto/{name}-{w}.webp {w}w" for w in (480, 720, 960))
    return (f'<img class="photo" src="/assets/foto/{name}-960.webp" srcset="{files}" '
            'sizes="(max-width: 960px) calc(100vw - 40px), 480px" width="960" height="1286" '
            f'alt="{alt}" loading="lazy" decoding="async">')


def wide(name, alt, sizes="(max-width: 960px) calc(100vw - 40px), 564px"):
    """Fotka na šířku 4:3 přes celý sloupec dvousloupcového bloku (600, 900 a 1200 px)."""
    files = ", ".join(f"/assets/foto/{name}-{w}.webp {w}w" for w in (600, 900, 1200))
    return (f'<img class="photo-wide" src="/assets/foto/{name}-1200.webp" srcset="{files}" '
            f'sizes="{sizes}" width="1200" height="900" '
            f'alt="{alt}" loading="lazy" decoding="async">')


# Dvě fotky pod sebou (na tabletu vedle sebe), třeba u Cateringu na míru
PHOTO_STACK_SIZES = "(max-width: 560px) calc(100vw - 40px), (max-width: 991px) calc(50vw - 46px), 564px"


ADDRESS ='<address class="addr">Cafe Moya<br>Sušilovo náměstí 61/39<br>683 01 Rousínov</address>'
HOURS_ROWS = [(tx("Pondělí–pátek"), "8:00–19:00"), (tx("Sobota a neděle"), "9:00–19:00"),
              (tx("Polední menu"), "Po–Pá 11:00–14:00")]


def hours(extra=()):
    rows = "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in list(HOURS_ROWS) + list(extra))
    return f'<dl class="hours">{rows}</dl>{svatky_box()}'


# ---------------------------------------------------------------- otevírací doba o svátcích
# Zlatý pruh nahoře na úvodní stránce (na Obědovém menu a Rozvozu s větou o vaření), rámeček „O svátcích“
# pod otevírací dobou (úvod + kontakt) a údaje pro Google a AI. Vše je vidět od SVATKY_OD do posledního
# dne v SVATKY. Potom to site.js samo skryje podle českého data a další sestavení webu to už nevloží.
# Na další svátky stačí přepsat tyto řádky; prázdný seznam = nic se neukazuje.
SVATKY_OD = datetime.date(2026, 12, 14)
SVATKY = [  # (od, do, otevřeno od, otevřeno do); None = zavřeno
    (datetime.date(2026, 12, 23), datetime.date(2026, 12, 23), "8:00", "19:00"),
    (datetime.date(2026, 12, 24), datetime.date(2026, 12, 27), None, None),
    (datetime.date(2026, 12, 28), datetime.date(2026, 12, 30), "8:00", "19:00"),
    (datetime.date(2026, 12, 31), datetime.date(2026, 12, 31), "8:00", "16:00"),
    (datetime.date(2027, 1, 1), datetime.date(2027, 1, 1), None, None),
]
SVATKY_PAK = "Od soboty 2.\u00a01.\u00a02027 máme opět běžnou otevírací dobu."     # \u00a0 = data se nezalomí
SVATKY_OBEDY = ("vaříme a rozvážíme do středy 23.\u00a012., potom od pondělí 28. do čtvrtka 31.\u00a012. "
                "a od pondělí 4.\u00a01.\u00a02027 opět každý všední den.")
SVATKY_DO = SVATKY[-1][1] if SVATKY else None
SVATKY_ZDE = bool(SVATKY) and TODAY <= SVATKY_DO      # svátky ještě neskončily: vložit do webu
DNY = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]


def bezne_hodiny(day):
    """Běžná otevírací doba daného dne, stejně jako v HOURS_ROWS."""
    return ("8:00", "19:00") if day.weekday() < 5 else ("9:00", "19:00")


def svatky_jinak(od, do, otevreno, zavreno):
    """Liší se den (nebo některý den rozsahu) od běžné otevírací doby?"""
    dny = [od + datetime.timedelta(days=i) for i in range((do - od).days + 1)]
    return otevreno is None or any(bezne_hodiny(d) != (otevreno, zavreno) for d in dny)


def svatky_den(d, rok=False):
    return f"{d.day}.{NB}{d.month}." + (f"{NB}{d.year}" if rok else "")


def svatky_popis(od, do):
    """Popisek řádku v rámečku, např. „Čtvrtek 24. – neděle 27. 12.“."""
    rok = od.year != SVATKY[0][0].year
    if od == do:
        return f"{DNY[od.weekday()].capitalize()} {svatky_den(od, rok)}"
    if (od.month, od.year) == (do.month, do.year):
        return f"{DNY[od.weekday()].capitalize()} {od.day}. – {DNY[do.weekday()]} {svatky_den(do, rok)}"
    return f"{DNY[od.weekday()].capitalize()} {svatky_den(od, rok)} – {DNY[do.weekday()]} {svatky_den(do, do.year != od.year)}"


def svatky_kratce(od, do):
    if od == do:
        return svatky_den(od)
    if (od.month, od.year) == (do.month, do.year):
        return f"{od.day}.–{do.day}.{NB}{do.month}."
    return f"{svatky_den(od)} – {svatky_den(do)}"


def svatky_souhrn():
    """Jedna věta jen s tím, co je jinak než běžně: „24.–27. 12. a 1. 1. zavřeno, 31. 12. otevřeno 8–16 h.“"""
    hod = lambda x: x[:-3] if x.endswith(":00") else x
    zavreno = [svatky_kratce(a, b) for a, b, o, z in SVATKY if o is None]
    jinak = [f"{svatky_kratce(a, b)} otevřeno {hod(o)}–{hod(z)}{NB}h"
             for a, b, o, z in SVATKY if o is not None and svatky_jinak(a, b, o, z)]
    spojit = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " a " + xs[-1]
    casti = ([spojit(zavreno) + " zavřeno"] if zavreno else []) + jinak
    return ", ".join(casti) + "."


def svatky_attrs():
    """site.js ukáže prvek jen od data-show-from do data-show-until (český čas)."""
    skryt = "" if SVATKY_OD <= TODAY <= SVATKY_DO else " hidden"
    return f' data-show-from="{SVATKY_OD.isoformat()}" data-show-until="{SVATKY_DO.isoformat()}"{skryt}'


def svatky_pruh(obedy=False):
    """Zlatý pruh nad úvodem stránky. obedy=True: věta o vaření (Obědové menu, Rozvoz obědů)."""
    if not SVATKY_ZDE:
        return ""
    if obedy:
        text = (f'<b>{tx("Polední menu o svátcích:")}</b> {th(SVATKY_OBEDY)} '
                f'<a href="/kontakt/#svatky">{tx("Otevírací doba o svátcích")}</a>')
    else:
        text = (f'<b>{tx("Otevírací doba o svátcích:")}</b> {html.escape(svatky_souhrn(), quote=False)} '
                f'<a href="/kontakt/#svatky">{tx("Celá otevírací doba")}</a>')
    return (f'<aside class="svatky-pruh" aria-label="{ta("Otevírací doba o svátcích")}"{svatky_attrs()}>'
            f'<div class="wrap"><p>{text}</p></div></aside>\n')


def svatky_box():
    """Rámeček pod běžnou otevírací dobou (úvodní stránka a Kontakt)."""
    if not SVATKY_ZDE:
        return ""
    rows = ""
    for a, b, o, z in SVATKY:
        cas = tx("zavřeno") if o is None else f"{o}–{z}"
        rows += f"<div><dt>{html.escape(svatky_popis(a, b), quote=False)}</dt><dd>{cas}</dd></div>"
    return (f'<div class="svatky" id="svatky"{svatky_attrs()}><h3>{tx("Otevírací doba o svátcích")}</h3>'
            f'<dl class="hours">{rows}</dl>'
            f'<p class="small">{th(SVATKY_PAK)}<br><b>{tx("Polední menu:")}</b> {th(SVATKY_OBEDY)}</p></div>')


def svatky_jsonld():
    """Pro Google jen dny, kdy je otevřeno jinak než běžně; zavřeno celý den = opens i closes 00:00."""
    if not SVATKY_ZDE:
        return []
    return [{"@type": "OpeningHoursSpecification",
             "opens": "00:00" if o is None else o.zfill(5), "closes": "00:00" if z is None else z.zfill(5),
             "validFrom": a.isoformat(), "validThrough": b.isoformat()}
            for a, b, o, z in SVATKY if svatky_jinak(a, b, o, z)]


def svatky_llms():
    if not SVATKY_ZDE:
        return []
    return [f"- Otevírací doba o svátcích: {plain(svatky_souhrn())} {SVATKY_PAK} "
            f"Polední menu o svátcích: {plain(SVATKY_OBEDY)}"]


# Mapa OpenStreetMap: nesleduje návštěvníky, a proto nepotřebuje souhlas s cookies
OSM_EMBED = ("https://www.openstreetmap.org/export/embed.html"
             "?bbox=16.8789%2C49.2017%2C16.8859%2C49.2050&amp;layer=mapnik&amp;marker=49.203344%2C16.882403")
MAP = ('<figure class="map">'
       f'<iframe src="{OSM_EMBED}" title="Mapa: Cafe Moya, Sušilovo náměstí 61/39, Rousínov" '
       'loading="lazy" referrerpolicy="no-referrer"></iframe>'
       f'<figcaption class="map-links"><a href="{MAPY}">{tx("Otevřít v Mapy.com")}</a>'
       f'<a href="{GMAPS}">{tx("Otevřít v Google Maps")}</a></figcaption></figure>')

COLS = ('<div class="cols">'
        f'<div class="col"><h3>{tx("Káva")}</h3>'
        f'<p>{th("Na mlýnku máme vyladěnou kávovou směs i výběrovou kávu a připravujeme také filtrovanou kávu. "
                 "Espresso, doppio, cappuccino i další speciality vám rádi uděláme i z alternativních druhů mléka.")}</p></div>'
        f'<div class="col"><h3>{tx("Ledové kávy a nealko")}</h3>'
        f'<p>{th("Ledové kávy, domácí limonády, čaj a horká čokoláda")}</p></div>'
        f'<div class="col"><h3>{tx("Víno a koktejly")}</h3>'
        f'<p>{th("Víno, koktejly, gin & tonic, čepovaná Plzeň a destiláty")}</p></div>'
        f'<div class="col"><h3>{tx("Snídaně a sladké")}</h3>'
        f'<p>{th("Snídaně, panini, domácí zákusky (včetně bezlepkových), palačinky a zmrzlinové poháry.")}</p></div>'
        '</div>')

# ---------------------------------------------------------------- polední menu
INCOMPLETE = f'<p class="menu-note">{th("Další jídla doplníme z týdenního jídelního lístku.")}</p>'
MENU_EMPTY = th("Menu na tento týden právě připravujeme. Rádi vám ho řekneme na 605 226 781.")


def text_html(s):
    return html.escape(s, quote=False)


def gluten_free(alg):
    """Bez lepku = alergeny jsou vyplněné a není mezi nimi 1 (obiloviny obsahující lepek).
    Když alergeny vyplněné nejsou, ikonku nedáváme: nevíme, jestli jídlo lepek opravdu neobsahuje."""
    return bool(alg) and "1" not in [x.strip() for x in alg.split(",")]


GF_ICON = f'<span class="gf" role="img" aria-label="{ta("bez lepku")}" title="{ta("Bez lepku")}"></span>'
GF_LEGEND = (f'<p class="gf-legend">{GF_ICON}'
             f'<span>{th("Bez lepku – v jídle není alergen 1 (obiloviny obsahující lepek).")}</span></p>')


def day_has_gf(day):
    if day["closed"]:
        return False
    algs = ([day["soup"][1]] if day["soup"] else []) + [x[2] for x in day["dishes"]]
    return any(gluten_free(a) for a in algs)


def soup_li(soup):
    name, alg = soup
    gf = GF_ICON if gluten_free(alg) else ""
    alg = f' <span class="alg">({alg}){gf}</span>' if alg else ""
    if "polévk" in name.lower():        # „Dršťková polévka“ – bez další předpony „Polévka:“
        soup = text_html(name)
    else:
        soup = tx("Polévka: {nazev}", nazev=name[0].lower() + name[1:])
    return (f'<li><span class="dish"><b>{soup}</b>{alg}</span>'
            f'<span class="price price--incl">{tx("v ceně menu")}</span></li>')


def dish_li(i, dish):
    name, garnish, alg, price = dish
    gf = GF_ICON if gluten_free(alg) else ""
    g = f' <span class="garnish">{text_html(garnish)}</span>' if garnish else ""
    alg = f' <span class="alg">({alg}){gf}</span>' if alg else ""
    cena = kc(price) if price else ""
    return (f'<li><span class="dish"><span class="num">{i}.</span><b>{text_html(name)}</b>{g}{alg}</span>'
            f'<span class="price">{cena}</span></li>')


def day_items(day):
    soup = soup_li(day["soup"]) if day["soup"] else ""
    return soup + "".join(dish_li(i, x) for i, x in enumerate(day["dishes"], 1))


def day_body(day):
    if day["closed"]:
        return f'<p class="menu-note">{text_html(day["closed"])}</p>'
    return f'<ul class="menu-list">{day_items(day)}</ul>' + ("" if day["complete"] else INCOMPLETE)


def cooking_days():
    return [d for w in WEEKS for d in w["days"] if not d["closed"] and (d["soup"] or d["dishes"])]


def today_panel():
    """Úvodní stránka: bloky všech dnů, kdy vaříme; site.js podle českého času ukáže ten pravý."""
    days = cooking_days()
    ready = [d for d in days if d["complete"]] or days
    first = next((d for d in ready if d["date"] >= UPDATED), ready[0] if ready else None)
    out = []
    for d in days:
        attrs = f' data-day-block data-date="{d["date"]}"' + ("" if d is first else " hidden")
        out.append(f'<div class="menu-day"{attrs}><div class="menu-day-head"><h3>{d["name"]} {dm(d["date"])}</h3>'
                   f'<p data-when>{tx("Polední menu, {tyden}. týden", tyden=d["week"])}</p></div>{day_body(d)}'
                   f'{GF_LEGEND if day_has_gf(d) else ""}</div>')
    # Zavřené dny (svátky, dovolená): když už v týdnu nevaříme, úvodní stránka ukáže text z menu (např. ZAVŘENO)
    # místo věty, že menu připravujeme
    for d in (x for w in WEEKS for x in w["days"] if x["closed"]):
        out.append(f'<div class="menu-day" data-day-closed data-date="{d["date"]}" hidden><div class="menu-day-head">'
                   f'<h3>{d["name"]} {dm(d["date"])}</h3><p data-when></p></div>{day_body(d)}</div>')
    hidden = " hidden" if first else ""
    out.append(f'<div class="menu-day" data-day-fallback{hidden}><div class="menu-day-head"><h3>{tx("Polední menu")}</h3>'
               f'</div><p class="menu-note">{th("Menu na další dny právě připravujeme. Rádi vám ho řekneme na 605 226 781.")}'
               '</p></div>')
    return "\n".join(out)


def week_menu(week, suffix=""):
    out = []
    for d in week["days"]:
        sid = DAY_IDS[d["name"]][0] + suffix
        out.append(f'<section class="menu-day" id="{sid}" data-menu-date="{d["date"]}" aria-labelledby="h-{sid}">'
                   f'<div class="menu-day-head"><h3 id="h-{sid}">{d["name"]} {dm(d["date"])}</h3>'
                   f'<span class="today-badge" hidden>{tx("Dnes")}</span></div>{day_body(d)}</section>')
    return '<div class="week">\n' + "\n".join(out) + '\n</div>'


def day_links(week, suffix=""):
    # Čtečka obrazovky přečte zkratku i celý den („Po, pondělí 21. 12.“); viditelný text musí být v názvu odkazu
    return "".join(f'<a href="#{DAY_IDS[d["name"]][0]}{suffix}" '
                   f'aria-label="{DAY_IDS[d["name"]][1]}, {d["name"].lower()} {dm(d["date"])}">{DAY_IDS[d["name"]][1]}</a>'
                   for d in week["days"])


def weeks_html():
    """Stránka Polední menu: každý týden ve vlastní sekci; site.js skryje týdny, které už skončily."""
    if not WEEKS:
        return ('<section class="sec sec--paper" aria-label="Polední menu">\n<div class="wrap">\n'
                f'<p class="menu-note">{MENU_EMPTY}</p>\n</div>\n</section>')
    out = []
    for i, w in enumerate(WEEKS):
        suffix = "" if i == 0 else f"-{w['week']}"
        old = ""
        if i == len(WEEKS) - 1:
            note = th("Menu na další týden právě připravujeme. Níže je menu, které platilo do {datum} "
                      "Rádi vám nové menu řekneme na 605 226 781.", datum=dm(w["end"]))
            old = f'\n<p class="menu-note" data-menu-old hidden>{note}</p>'
        out.append(f'''<section class="sec sec--paper" aria-labelledby="h-tyden{suffix}" data-week-end="{w["end"]}">
<div class="wrap">
<div class="week-head">
<h2 id="h-tyden{suffix}">{w["week"]}. týden, {w["label"].replace("–", "–" + WJ, 1)}</h2>
<nav class="day-jump" aria-label="Dny {w["week"]}. týdne">{day_links(w, suffix)}</nav>{GF_LEGEND if any(day_has_gf(d) for d in w["days"]) else ""}{old}
</div>
{week_menu(w, suffix)}
{ORDER_BAR}
</div>
</section>''')
    return "\n".join(out)


def k_menu():
    return "".join(f"<li><span>{html.escape(a, quote=False)}</span><span>{b.replace(' Kč', NB + 'Kč')}</span></li>"
                   for a, b in K_MENU)


def platters():
    cards = []
    for name, sizes in PLATTERS:
        rows = "".join(f"<div><dt>{w}</dt><dd>{kc(p)}</dd></div>" for w, p in sizes)
        cards.append(f'<div class="platter"><h3>{html.escape(name, quote=False)}</h3><dl>{rows}</dl></div>')
    return '<div class="platters">' + "".join(cards) + "</div>"


def canape_boxes():
    """Karty krabiček s kanapkami: velikost, pro kolik osob, příležitost a cena.
    Třída box-mix dává popisu menší písmo a mezeru nad cenou."""
    cards = []
    for n, price, people, occasion in CANAPE_BOXES:
        cards.append(
            f'<div class="box"><h3>{tx("{pocet} kanapek", pocet=n)}</h3>'
            f'<p class="box-people">{tx("pro {osoby} osob", osoby=people)}</p>'
            f'<p class="box-mix">{html.escape(occasion, quote=False)}</p>'
            f'<p class="box-price">{kc(price)}</p></div>')
    return '<div class="boxes">' + "".join(cards) + "</div>"


def kind_card(href, name, text, facts, link):
    """Karta jednoho druhu cateringu v rozcestníku na začátku stránky Catering."""
    items = f'<ul class="perks">{"".join(f"<li>{f}</li>" for f in facts)}</ul>' if facts else ""
    return (f'<div class="kind"><h3>{name}</h3><p>{text}</p>{items}'
            f'<a class="btn btn-line" href="{href}">{link}</a></div>')


def villages():
    return '<ul class="villages">' + "".join(f"<li>{v}</li>" for v in VILLAGES) + "</ul>"


def faq_html(items):
    """Časté dotazy: všechny otázky jsou na začátku zavřené, odpověď se rozbalí kliknutím."""
    out = []
    for q, a in items:
        q = html.escape(q, quote=False)
        out.append(f"<details><summary>{q}{PLUS}</summary><p>{md_html(a)}</p></details>")
    return '<div class="faq">' + "".join(out) + "</div>"


def faq_section(sid, items):
    return (f'<section class="sec sec--paper sec--tight" aria-labelledby="{sid}">\n<div class="wrap">\n'
            f'<h2 id="{sid}">{tx("Časté dotazy")}</h2>\n{faq_html(items)}\n</div>\n</section>')


# ---------------------------------------------------------------- texty pro vyhledávače a AI
# Jedna věta, která přesně říká, kdo jsme, co děláme a kde. Stejné údaje jsou na stránkách,
# ve strukturovaných datech i v llms.txt, aby vyhledávače i AI asistenti dostávali všude totéž.
BUSINESS_DESC = t_seo("Cafe Moya je rodinná kavárna a cukrárna na Sušilově náměstí 61/39 v Rousínově "
                      "(okres Vyškov). Pečeme dorty na objednávku a zákusky, připravujeme obložené mísy, "
                      "kanapky a catering na míru a ve všední dny vaříme polední menu s rozvozem zdarma "
                      "do Rousínova, Vyškova a okolních obcí.")

LUNCH_PRICES = [x[3] for d in cooking_days() for x in d["dishes"] if x[3]] or LUNCH_PRICE_DEFAULT
LUNCH_MIN, LUNCH_MAX = min(LUNCH_PRICES), max(LUNCH_PRICES)
PLATTER_MIN = min(p for _, sizes in PLATTERS for w, p in sizes if w == "1 kg")
CANAPE_MIN = min(p for _, p, *_ in CANAPE_BOXES)


def villages_text():
    names = [v for v in VILLAGES if v != "Vyškov"]
    return ", ".join(names[:-1]) + " a " + names[-1]


def lunch_price_text():
    if LUNCH_MIN == LUNCH_MAX:
        return f"stojí hlavní jídla {kc(LUNCH_MIN)}"
    return f"stojí hlavní jídla od {kc(LUNCH_MIN)} do {kc(LUNCH_MAX)}"


def platter_sentence():
    out = []
    for name, sizes in PLATTERS:
        parts = [f"{kc(p)} za {w}" for w, p in sizes]
        out.append(f"{name} stojí " + ", ".join(parts[:-1]) + " a " + parts[-1] + ".")
    return " ".join(out)


def canape_sentence():
    parts = [f"{kc(p)} za {n} kanapek (pro {people} osob)" for n, p, people, *_ in CANAPE_BOXES]
    return f"{CANAPE_NAME} stojí " + ", ".join(parts[:-1]) + " a " + parts[-1] + "."


# Vybavení a služby kavárny (potvrzené majitelem). Používá se ve výpisu „Dobré vědět“,
# v častých dotazech, ve strukturovaných datech i v llms.txt.
PAYMENT_TEXT = t("Platit můžete kartou, elektronickými stravenkami Pluxee (dříve Sodexo) a papírovými stravenkami "
                 "Ticket Restaurant a Chèque Déjeuner.")
PARKING_TEXT = t("Parkovat můžete přímo před kavárnou na Sušilově náměstí, hodina parkování je zdarma.")
GLUTEN_TEXT = t("Vaříme i bezlepková jídla a některá další jídla můžeme připravit bez lepku změnou přílohy.")
AMENITIES = [t("**Možnost platit i kartou**, elektronickými stravenkami Pluxee a papírovými stravenkami "
               "Ticket Restaurant a Chèque Déjeuner"), t("**Wi-Fi** pro hosty"),
             t("**Bezbariérový přístup**"), t("**Pejsci vítáni**"),
             t("**Parkování přímo před kavárnou**, hodina zdarma"),
             t("**Bezlepkové zákusky, bezlepková jídla** a úprava dalších jídel bez lepku změnou přílohy")]
AMENITY_FEATURES = [t_seo(a) for a in ("Platba kartou", "Wi-Fi", "Bezbariérový přístup", "Psi vítáni",
                                       "Parkování před kavárnou, hodina zdarma", "Venkovní zahrádka",
                                       "Bezlepkové zákusky", "Bezlepková jídla")]


def perks():
    items = "".join(f"<li>{md_html(x)}</li>" for x in AMENITIES)
    return f'<ul class="perks">{items}</ul>'


FAQ_HOME = [
    (t("Kde Cafe Moya najdu?"),
     t("Na Sušilově náměstí 61/39 v centru Rousínova (okres Vyškov), mezi Brnem a Vyškovem. "
       "Mapu a navigaci najdete na stránce [Kontakt](/kontakt/).")),
    (t("Kde u vás zaparkuji?"),
     t("Přímo před kavárnou na Sušilově náměstí, hodina parkování je zdarma. "
       "Do kavárny vede bezbariérový přístup.")),
    (t("Jakou máte otevírací dobu?"),
     t("Kavárna je otevřená v pondělí až pátek od 8 do 19 hodin a v sobotu a neděli od 9 do 19 hodin. "
       "Polední menu vydáváme ve všední dny od 11 do 14 hodin.")),
    (t("Vaříte polední menu s rozvozem?"),
     t("Ano. Ve všední dny vaříme polévku a pět hlavních jídel, v aktuálním menu {ceny} "
       "a polévka je v ceně. Rozvoz je zdarma po Rousínově, do Vyškova a okolních obcí. "
       "Podrobnosti najdete na stránce [Rozvoz obědů](/rozvoz-obedu/).", ceny=lunch_price_text())),
    (t("Upečete dort na objednávku?"),
     t("Ano. Dorty pečeme na narozeniny, výročí, křtiny i firemní akce podle vašeho přání. Poptávku pošlete "
       "přes stránku [Dorty a zákusky](/dorty-na-objednavku/) nebo zavolejte na 605 226 781.")),
    (t("Připravujete obložené mísy a catering?"),
     t("Ano. Kilogramová mísa stojí od {cena}, vybrat si můžete salámovou, sýrovou nebo mix mísu "
       "a kilogram obvykle stačí pro 5–6 osob. Kanapky v krabičkách po 15 až 50 kusech stojí od {cena_kanapky} "
       "a na akce připravíme i catering na míru s teplým i studeným rautem. Mísy i kanapky objednávejte "
       "nejméně dva pracovní dny předem. Celou nabídku najdete na stránce [Catering](/catering/).",
       cena=kc(PLATTER_MIN), cena_kanapky=kc(CANAPE_MIN))),
    (t("Můžu platit kartou nebo stravenkami?"),
     "Ano. " + PAYMENT_TEXT),
]

FAQ_MENU = [
    (t("Kolik stojí polední menu?"),
     t("V aktuálním menu {ceny}. Polévka je v ceně menu.", ceny=lunch_price_text())),
    (t("Kdy polední menu vydáváte?"),
     t("Ve všední dny od 11:00 do 14:00 v kavárně na Sušilově náměstí v Rousínově. "
       "O víkendu polední menu nevaříme.")),
    (t("Jak si oběd objednám s rozvozem?"), t("Rozvoz je zdarma.") + " " + ORDER_INFO),
    (t("Máte bezlepková jídla?"),
     "Ano. " + GLUTEN_TEXT + " " + t("Zeptejte se nás při objednávce.")),
    (t("Kde najdu alergeny?"),
     t("Čísla v závorkách u každého jídla označují alergeny. Jejich seznam najdete pod menu.")),
]

FAQ_ROZVOZ = [(t("Kam obědy rozvážíte?"),
               t("Po Rousínově, do Vyškova a do obcí {obce}. Nevíte, jestli vozíme i k vám? "
                 "Zavolejte na 605 226 781.", obce=villages_text()))] + FAQ_ROZVOZ

FAQ_DORTY = [
    (t("Jak si u vás objednám dort?"),
     t("Vyplňte poptávku níže na této stránce nebo zavolejte na 605 226 781. Napište, kdy dort potřebujete, "
       "pro kolik osob má být a jakou příchuť a zdobení si přejete. Ozveme se vám a potvrdíme cenu i termín.")),
    (t("Na jaké příležitosti dorty pečete?"),
     t("Na narozeniny, výročí, křtiny, firemní akce i další oslavy. Každý dort pečeme podle domluvy s vámi.")),
    (t("Připravujete sweet bar na oslavu nebo svatbu?"),
     t("Ano, a moc rádi! Sweet bar vám sestavíme z dortů a zákusků z naší cukrářské výroby – třeba "
       "z minizákusků, větrníků nebo cheesecaků, na přání i bezlepkových. Napište nám do poptávky níže termín, "
       "počet hostů a svou představu, nebo zavolejte na 605 226 781. Společně připravíme sladký stůl, ze kterého "
       "budou mít radost všichni hosté.")),
    (t("Prodáváte zákusky i bez objednávky?"),
     t("Ano. Ve vitríně v kavárně najdete zákusky a dezerty z naší výroby. Dáte si je u nás ke kávě, "
       "nebo si je odnesete domů.")),
    (t("Vyrábíte i bezlepkové zákusky?"),
     t("Ano. Všechny bezlepkové zákusky ve vitríně máme označené zelenou kartičkou, takže je snadno poznáte.")),
]

FAQ_CATERING = [
    (t("Kolik stojí obložené mísy?"), platter_sentence()),
    (t("Pro kolik lidí stačí jedna mísa?"), t("Kilogram mísy obvykle stačí pro 5–6 osob.")),
    (t("Kolik stojí kanapky a pro kolik lidí stačí?"), canape_sentence()),
    (t("Jak dlouho předem musím objednávat?"),
     t("Mísy i kanapky nejméně dva pracovní dny předem, a to i na víkend. "
       "Všechno připravujeme z čerstvých surovin.")),
    (t("Jak objednávka probíhá?"),
     t("Vyberte mísy nebo kanapky a termín ve formuláři níže, nebo zavolejte na 605 226 781. Po objednání vám "
       "zavoláme, objednávku zkontrolujeme a doptáme se na podrobnosti.")),
    (t("Připravíte catering na míru i s teplým jídlem nebo jen menší pohoštění na poradu?"),
     t("Ano. Sestavíme občerstvení na menší firemní poradu i velkou rodinnou oslavu. Kromě studeného cateringu "
       "(chlebíčky, obložené croissanty, kanapky, obložené mísy) a zákusků připravujeme také teplý catering – například smažené "
       "řízečky, mini smažené sýry, pečená žebra nebo grilované maso s přílohami a lehkými saláty. Na přání vám "
       "zapůjčíme vyhřívané gastronádoby, aby jídlo zůstalo teplé. Poptávku pošlete přes formulář níže, nebo "
       "zavolejte na 605 226 781.")),
]

FAQ_KAVARNA = [
    (t("Co si u vás můžu dát?"),
     t("Kávu a kávové speciality, ledové kávy, domácí limonády, čaj, horkou čokoládu, víno, koktejly a čepovanou "
       "Plzeň. K jídlu snídaně, panini, palačinky, zmrzlinové poháry a zákusky z naší cukrárny.")),
    (t("Jakou kávu u vás připravujete?"),
     t("Na mlýnku máme jak klasickou vyladěnou směsnou kávu pro milovníky plné chuti, tak výběrovou kávu. "
       "Nechybí ani čerstvě připravená filtrovaná káva. Jakýkoli kávový nápoj vám navíc rádi připravíme "
       "i s alternativním druhem mléka.")),
    (t("Máte venkovní zahrádku?"),
     t("Ano. Za hezkého počasí můžete sedět venku na zahrádce pod slunečníky.")),
    (t("Můžu k vám přijít se psem?"),
     t("Ano, pejsci jsou u nás vítáni.")),
    (t("Je kavárna bezbariérová?"),
     t("Ano, do kavárny vede bezbariérový přístup.")),
    (t("Máte Wi-Fi?"),
     t("Ano, pro hosty máme Wi-Fi.")),
    (t("Můžu si rezervovat stůl?"),
     t("Ano, přes formulář níže nebo telefonicky na 605 226 781. Rezervaci vám potvrdíme telefonicky.")),
]

# ---------------------------------------------------------------- formuláře
def field(fid, label, kind="text", required=False, attrs="", options=None):
    name = fid.split("-", 1)[1]
    star = " *" if required else ""
    req = " required" if required else ""
    if kind == "select":
        opts = "".join(f"<option>{o}</option>" for o in options)
        control = f'<select id="{fid}" name="{name}"{req}{attrs}>{opts}</select>'
    elif kind == "textarea":
        control = f'<textarea id="{fid}" name="{name}"{req}{attrs}></textarea>'
    else:
        control = f'<input id="{fid}" name="{name}" type="{kind}"{req}{attrs}>'
    return f'<div class="field"><label for="{fid}">{label}{star}</label>{control}</div>'


def row(*fields):
    return '<div class="form-row">' + "".join(fields) + "</div>"


def form(subject, parts, submit):
    if WEB3FORMS_KEY:
        endpoint = "https://api.web3forms.com/submit"
        head = (f'<form class="form" data-form data-subject="{esc(subject)}" data-endpoint="{endpoint}" '
                f'action="{endpoint}" method="post">'
                f'<input type="hidden" name="access_key" value="{esc(WEB3FORMS_KEY)}">'
                f'<input type="hidden" name="subject" value="{esc(subject)}">'
                '<input type="hidden" name="from_name" value="Web Cafe Moya">'
                '<input type="checkbox" name="botcheck" tabindex="-1" hidden>')
    else:
        head = (f'<form class="form" data-form data-subject="{esc(subject)}" '
                f'action="mailto:{EMAIL}" method="post" enctype="text/plain">')
    return (head + "".join(parts) +
            f'<p class="form-note">{FORM_NOTE}</p>'
            f'<div><button class="btn btn-ink" type="submit">{submit}</button></div>'
            '<p class="form-msg" role="status"></p></form>')


FORM_NOTE = th("Položky označené * jsou povinné. Údaje použijeme jen k vyřízení vaší žádosti, "
               "více v [zásadách ochrany osobních údajů](/ochrana-osobnich-udaju/).")
NAME = ' autocomplete="name"'
PHONE = ' autocomplete="tel"'
MAIL = ' autocomplete="email"'

CAKE_FORM = form(t("Poptávka dortu z webu"), [
    row(field("d-jmeno", tx("Jméno a příjmení"), required=True, attrs=NAME),
        field("d-telefon", tx("Telefon"), "tel", True, PHONE)),
    row(field("d-email", tx("E-mail"), "email", attrs=MAIL),
        field("d-datum", tx("Kdy dort potřebujete"), "date", True)),
    row(field("d-porce", tx("Počet porcí"), "number", attrs=' min="1" inputmode="numeric"'),
        field("d-prilezitost", tx("Příležitost"), "select",
              options=[tx(o) for o in ("Narozeniny", "Výročí", "Křtiny", "Firemní akce", "Jiná příležitost")])),
    field("d-predstava", tx("Vaše představa"), "textarea",
          attrs=f' placeholder="{ta("Příchuť, zdobení, nápis, alergie…")}"'),
], tx("Odeslat poptávku"))

def platter_picker():
    """Výběr mís a krabiček kanapek do objednávky: každý druh v každé velikosti má svůj počet
    kusů, takže jde objednat víc věcí najednou (třeba salámovou mísu i krabičku kanapek).
    Tlačítka −/+, souhrn a cenu celkem doplní site.js; bez JavaScriptu jdou počty napsat rovnou do políček."""
    cards = []
    for name, sizes in ORDER_ITEMS:
        slug = re.sub(r"[^a-z0-9]+", "-", ascii_key(name)).strip("-")
        rows = []
        for w, price in sizes:
            fid = "m-" + slug + "-" + re.sub(r"[^a-z0-9]+", "-", ascii_key(w)).strip("-")
            item = esc(f"{name} {w}")
            rows.append(
                f'<div class="picker-row"><label for="{fid}">{w}<span class="picker-price">{kc(price)}</span></label>'
                f'<div class="stepper"><button type="button" data-step="-1" aria-label="Ubrat: {item}" hidden>−</button>'
                f'<input id="{fid}" name="{fid[2:]}" type="number" min="0" max="50" step="1" value="0" '
                f'inputmode="numeric" data-price="{price}" data-name="{item}" aria-label="{item}, počet kusů">'
                f'<button type="button" data-step="1" aria-label="Přidat: {item}" hidden>+</button></div></div>')
        cards.append(f'<div class="picker-type"><p class="picker-name">{html.escape(name, quote=False)}</p>'
                     + "".join(rows) + "</div>")
    return (f'<fieldset class="picker" data-platter-picker data-label="{ta("Objednané mísy a kanapky")}" '
            f'data-total="{ta("Celkem")}" data-required="{ta("Vyberte prosím aspoň jednu mísu nebo krabičku kanapek.")}">'
            f'<legend>{tx("Mísy, kanapky a počet kusů")} *</legend>'
            f'<div class="picker-grid">{"".join(cards)}</div>'
            f'<p class="picker-sum" data-picker-sum aria-live="polite">{tx("Zatím nemáte nic vybráno.")}</p>'
            '</fieldset>')


PLATTER_FORM = form(t("Objednávka mís a kanapek z webu"), [
    row(field("m-jmeno", tx("Jméno a příjmení"), required=True, attrs=NAME),
        field("m-telefon", tx("Telefon"), "tel", True, PHONE)),
    platter_picker(),
    row(field("m-datum", tx("Na kdy objednávku potřebujete"), "date", True),
        field("m-cas", tx("V kolik hodin"), "time")),
    field("m-email", tx("E-mail"), "email", attrs=MAIL),
    field("m-poznamka", tx("Poznámka"), "textarea"),
], tx("Odeslat objednávku"))

CATERING_FORM = form(t("Poptávka cateringu na míru z webu"), [
    row(field("c-jmeno", tx("Jméno a příjmení"), required=True, attrs=NAME),
        field("c-telefon", tx("Telefon"), "tel", True, PHONE)),
    row(field("c-email", tx("E-mail"), "email", attrs=MAIL),
        field("c-datum", tx("Datum akce"), "date", True)),
    row(field("c-hoste", tx("Počet hostů"), "number", attrs=' min="1" inputmode="numeric"'),
        field("c-misto", tx("Místo konání"), attrs=f' placeholder="{ta("Obec nebo adresa")}"')),
    field("c-akce", tx("Druh akce"), "select",
          options=[tx(o) for o in ("Rodinná oslava", "Firemní akce", "Firemní porada / školení", "Svatba",
                                   "Jiná akce")]),
    field("c-predstava", tx("Vaše představa"), "textarea",
          attrs=f' placeholder="{ta("Studené pohoštění, teplá jídla, zapůjčení gastronádob, alergie…")}"'),
], tx("Odeslat poptávku"))

TABLE_FORM = form(t("Rezervace stolu z webu"), [
    row(field("r-jmeno", tx("Jméno a příjmení"), required=True, attrs=NAME),
        field("r-telefon", tx("Telefon"), "tel", True, PHONE)),
    row(field("r-datum", tx("Datum"), "date", True), field("r-cas", tx("Čas"), "time", True),
        field("r-osob", tx("Počet osob"), "number", True, ' min="1" inputmode="numeric"')),
    field("r-poznamka", tx("Poznámka"), "textarea",
          attrs=f' placeholder="{ta("Například oslava nebo místo na zahrádce")}"'),
], tx("Odeslat rezervaci"))

# ---------------------------------------------------------------- hlavička a patička
NAV = [("/kavarna/", tx("Kavárna")), ("/dorty-na-objednavku/", tx("Dorty a zákusky")),
       ("/catering/", tx("Catering")), ("/obedove-menu/", tx("Polední menu")), ("/rozvoz-obedu/", tx("Rozvoz")),
       ("/kontakt/", tx("Kontakt"))]


def header(active):
    items = []
    for path, label in NAV:
        cur = ' aria-current="page"' if path == active else ""
        items.append(f'<li><a href="{path}"{cur}>{label}</a></li>')
    return (f'<a class="skip" href="#obsah">{tx("Přeskočit na obsah")}</a>\n'
            '<header class="site-header"><div class="wrap header-in">'
            f'<a class="logo" href="/" aria-label="Cafe Moya, úvodní stránka">{LOGO}</a>'
            f'<a class="btn btn-gold header-order" href="{ORDER}">{tx("Objednat oběd")}</a>'
            '<button class="nav-toggle" type="button" aria-expanded="false" aria-controls="hlavni-menu">'
            f'{BURGER}<span>{tx("Menu")}</span></button>'
            '<nav class="nav" id="hlavni-menu" aria-label="Hlavní menu"><ul>' + "".join(items) + '</ul>'
            f'<a class="btn btn-gold-line" href="{ORDER}">{tx("Objednat oběd")}</a></nav>'
            '</div></header>')


def footer():
    services = [("/kavarna/", tx("Kavárna Rousínov")), ("/dorty-na-objednavku/", tx("Dorty na objednávku")),
                ("/catering/", tx("Obložené mísy a catering")), ("/obedove-menu/", tx("Obědové menu Rousínov")),
                ("/rozvoz-obedu/", tx("Rozvoz obědů Vyškov a okolí")),
                ("/kontakt/", tx("Kontakt a otevírací doba"))]
    links = "".join(f'<li><a href="{p}">{t}</a></li>' for p, t in services)
    return ('<footer class="site-footer"><div class="wrap"><div class="footer-grid">'
            f'<div class="footer-brand">{FOOTER_LOGO}<p>'
            f'{th("Rodinná kavárna s vlastní cukrářskou výrobou na Sušilově náměstí v Rousínově. Catering na oslavy a obědy s rozvozem zdarma.")}'
            '</p></div>'
            f'<nav aria-label="Služby"><h2>{tx("Služby")}</h2><ul>{links}</ul></nav>'
            f'<div><h2>{tx("Kontakt")}</h2><p>Sušilovo náměstí 61/39<br>683 01 Rousínov<br>'
            f'<a href="tel:{TEL}">{TEL_H}</a><br><a href="mailto:{EMAIL}">{EMAIL}</a></p></div>'
            f'<div><h2>{tx("Otevírací doba")}</h2><p>Po–Pá 8:00–19:00<br>So–Ne 9:00–19:00</p>'
            f'<h2>{tx("Sledujte nás")}</h2><ul><li><a href="{FACEBOOK}">Facebook</a></li>'
            f'<li><a href="{INSTAGRAM}">Instagram</a></li>'
            f'<li><a href="{EJIDELNICEK}">{tx("E-jídelníček na Facebooku")}</a></li></ul></div>'
            f'</div><div class="footer-bottom"><p>© {TODAY.year} Cafe Moya<br>{tx("Provozovatel")}: {operator_html()}</p>'
            f'<ul><li><a href="/ochrana-osobnich-udaju/">{tx("Ochrana osobních údajů")}</a></li>'
            f'<li><button type="button" class="link-btn" data-consent-open>{tx("Nastavení cookies")}</button></li></ul>'
            '</div></div></footer>')


# Velikost fotky ve zlatém kruhu podstránky (90 % kruhu), aby si prohlížeč vybral správný soubor
RING_SIZES = "(max-width: 720px) 252px, (max-width: 1480px) 25vw, 360px"


def ring_photo(name, alt):
    """Fotka ve zlatém kruhu v úvodu podstránky: čtverec 400 a 800 px (soubory {name}-400.webp a {name}-800.webp)."""
    files = ", ".join(f"/assets/foto/{name}-{w}.webp {w}w" for w in (400, 800))
    return (f'<div class="page-ring"><img src="/assets/foto/{name}-800.webp" srcset="{files}" '
            f'sizes="{RING_SIZES}" width="800" height="800" alt="{alt}" fetchpriority="high" decoding="async"></div>')


def operator_parts():
    name = OPERATOR.replace(" ", NB)
    seat = OPERATOR_SEAT.replace("683 01", "683" + NB + "01")
    reg = f", zapsaná v obchodním rejstříku pod spisovou značkou {OPERATOR_REG}" if OPERATOR_REG else ""
    return name, seat, reg


def operator_full():
    """Pro zásady ochrany osobních údajů: Pinkava s.r.o., se sídlem …, IČO …"""
    name, seat, reg = operator_parts()
    return f"{name}, se sídlem {seat}, IČO{NB}{OPERATOR_ICO}{reg}"


def operator_html(lines=False):
    """Patička a Kontakt: firma, sídlo, IČO, DIČ (a zápis v rejstříku, až bude doplněný)."""
    name, seat, reg = operator_parts()
    ids = f"IČO{NB}{OPERATOR_ICO}, DIČ{NB}{OPERATOR_DIC}"
    if lines:
        return f"{name}<br>{seat}<br>{ids}" + (f"<br>{html.escape(reg[2].upper() + reg[3:])}" if reg else "")
    return f"{name}, {seat}, {ids}{html.escape(reg)}"


def page_hero(crumb, title, lead, buttons="", facts="", ring=""):
    """Úvod podstránky. ring = ring_photo(...) vloží fotku do zlatého kruhu, jinak zůstane kruh prázdný."""
    btns = f'<div class="btns">{buttons}</div>' if buttons else ""
    cls = "page-hero page-hero--photo" if ring else "page-hero"
    return (f'<section class="{cls}"><div class="wrap">'
            f'<nav class="crumbs" aria-label="Drobečková navigace"><ol><li><a href="/">{tx("Úvod")}</a></li>'
            f'<li><span aria-current="page">{crumb}</span></li></ol></nav>'
            f'<h1>{title}</h1><p class="lead">{lead}</p>{facts}{btns}{ring}</div></section>')


def hero_facts(items):
    """Drobné štítky pod úvodním textem stránky: (popisek, údaj)."""
    cells = "".join(f"<div><dt>{label}</dt><dd>{value}</dd></div>" for label, value in items)
    return f'<dl class="facts">{cells}</dl>'

# ---------------------------------------------------------------- stránky
HOME = f'''{svatky_pruh()}<section class="hero sec--night">
<div class="wrap hero-in">
<div class="hero-text">
<h1>{tx("Kavárna a cukrárna na Sušilově náměstí v Rousínově")}</h1>
<p class="lead">{th("Rodinná kavárna a cukrárna v centru Rousínova u Vyškova. Pečeme dorty a zákusky, připravujeme obložené mísy a ve všední dny vaříme polední menu s rozvozem zdarma.")}</p>
<div class="btns"><a class="btn btn-gold" href="/dorty-na-objednavku/">{tx("Dort na objednávku")}</a><a class="btn btn-line" href="/obedove-menu/">{tx("Polední menu")}</a></div>
<p class="hero-note">{th("Otevřeno Po–Pá 8–19 h, So–Ne 9–19 h")}</p>
</div>
<div class="hero-media"><div class="ring" data-pernicek="{ta("Krásné a veselé Vánoce!")}"><img src="/assets/foto/uvod-kava-1000.webp" srcset="/assets/foto/uvod-kava-600.webp 600w, /assets/foto/uvod-kava-1000.webp 1000w" sizes="(max-width: 720px) 270px, 470px" width="1000" height="1000" alt="{ta("Cappuccino s latte art na dřevěném baru kavárny")}" fetchpriority="high"></div></div>
</div>
</section>
<section class="sec sec--paper" aria-labelledby="home-poledne" data-lunch-section="weekday" data-lunch-end="{LUNCH_END}">
<div class="wrap lunch">
<div class="lunch-text">
<h2 id="home-poledne">{tx("Polední menu s rozvozem zdarma")}</h2>
<p class="muted">{th("Ve všední dny od 11 do 14 h vaříme polévku a pět jídel. Polévka je v ceně menu. Rozvážíme po Rousínově, do Vyškova a [dalších obcí v okolí](/rozvoz-obedu/).")}</p>
<div class="btns"><a class="btn btn-ink" href="{ORDER}">{tx("Objednat oběd")}</a><a class="btn btn-line" href="/obedove-menu/">{tx("Menu na celý týden")}</a></div>
<p class="small muted">{th("Jak dnešní jídla vypadají? Fotky najdete v našem [e-jídelníčku na Facebooku]({ejidelnicek}).", ejidelnicek=EJIDELNICEK)}</p>
<p class="small muted">{md_html(PAYMENT_TEXT)}</p>
</div>
<div class="lunch-menu" data-menu-slot>
{today_panel()}
</div>
</div>
</section>
<section class="sec sec--paper" aria-labelledby="home-vikend" data-lunch-section="weekend" hidden>
<div class="wrap lunch">
<div class="lunch-text">
<h2 id="home-vikend">{tx("V sobotu a neděli to u nás voní kávou a čerstvými dorty")}</h2>
<p class="muted">{th("O víkendu máme otevřeno od 9 do 19 h – stavte se zpomalit u šálku kávy a zákusku z naší cukrárny. Polední menu pro vás zase začneme vařit v pondělí.")}</p>
<div class="btns"><a class="btn btn-ink" href="/dorty-na-objednavku/">{tx("Dort na objednávku")}</a><a class="btn btn-line" href="/catering/">{tx("Nabídka mís")}</a></div>
<p class="small muted">{th("Obložené mísy na oslavu objednávejte nejméně dva pracovní dny předem, i na víkend.")}</p>
</div>
<div class="lunch-menu" data-menu-slot>
<img class="weekend-photo" data-weekend-photo src="/assets/foto/dorty-960.webp" srcset="/assets/foto/dorty-480.webp 480w, /assets/foto/dorty-720.webp 720w, /assets/foto/dorty-960.webp 960w" sizes="(max-width: 960px) calc(100vw - 40px), 700px" width="960" height="1286" alt="{ta("Dort a zákusky z naší cukrárny")}" loading="lazy" decoding="async">
</div>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="home-dorty">
<div class="wrap split">
{photo("dorty", ta("Čokoládový dort se zdobením a další zákusky na stole"))}
<div class="prose">
<h2 id="home-dorty">{tx("Dorty a zákusky z naší cukrárny")}</h2>
<p>{th("Zákusky a dezerty vyrábíme sami. Na objednávku upečeme dort na narozeniny, výročí nebo firemní oslavu podle vašeho přání a počtu hostů.")}</p>
<p class="muted">{th("Objednávky přijímáme telefonicky, e-mailem nebo přímo v kavárně.")}</p>
<div class="btns"><a class="btn btn-ink" href="/dorty-na-objednavku/">{tx("Poptat dort")}</a></div>
</div>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="home-catering">
<div class="wrap split split--rev">
<div class="prose">
<h2 id="home-catering">{tx("Obložené mísy, kanapky a catering na míru")}</h2>
<p>{th("Pohoštění na poradu, rodinnou oslavu i svatbu připravíme z čerstvých surovin a po domluvě ho dovezeme i do Vyškova a okolí.")}</p>
<ul class="perks"><li>{th("**Obložené mísy** – salámová, sýrová nebo mix, od {cena} za kilogram", cena=kc(PLATTER_MIN))}</li><li>{th("**Kanapky v krabičkách** – po 15 až 50 kusech, od {cena} za krabičku", cena=kc(CANAPE_MIN))}</li><li>{th("**Catering na míru** – teplý i studený raut, od řízečků a pečených žeber po obložené chlebíčky a croissanty")}</li></ul>
<p class="muted">{th("Mísy i kanapky objednávejte nejméně dva pracovní dny předem.")}</p>
<div class="btns"><a class="btn btn-ink" href="/catering/">{tx("Nabídka cateringu")}</a><a class="btn btn-line" href="/catering/#poptavka-cateringu">{tx("Poptat catering na míru")}</a></div>
</div>
{photo("misy", ta("Tři obložené mísy se salámy, sýry a zeleninou"))}
</div>
</section>
<section class="sec sec--night" aria-labelledby="home-kavarna">
<div class="wrap">
<div class="sec-head">
<h2 id="home-kavarna">{tx("Kavárna otevřená každý den")}</h2>
<p class="muted">{th("Místo, kde se v Rousínově budete cítit jako doma. Ráno vám připravíme poctivou snídani, přes den výběrovou, směsnou i filtrovanou kávu se zákuskem z naší vlastní cukrářské výroby, pečeným nejen s láskou, ale i z poctivých a kvalitních surovin. Večer pak rádi nalijeme sklenku dobrého vína. Jsme tu pro vás každý den.")}</p>
</div>
{COLS}
<div class="btns sec-foot"><a class="btn btn-gold-line" href="/kavarna/">{tx("O kavárně")}</a></div>
</div>
</section>
{faq_section("home-faq", FAQ_HOME)}
<section class="sec sec--paper" aria-labelledby="home-kontakt">
<div class="wrap contact">
<div class="contact-info prose">
<h2 id="home-kontakt">{tx("Přijďte k nám")}</h2>
{ADDRESS}
{hours()}
<p class="muted">{md_html(PARKING_TEXT)} {th("Do kavárny vede bezbariérový přístup.")}</p>
<p><a href="tel:{TEL}"><b>+420 {TEL_H}</b></a><br><a href="mailto:{EMAIL}"><b>{EMAIL}</b></a></p>
<div class="btns"><a class="btn btn-ink" href="{MAPY}">{tx("Navigovat k nám")}</a></div>
</div>
{MAP}
</div>
</section>'''

# Lišta pod menu na stránce Polední menu: při procházení týdne drží u spodního okraje obrazovky,
# aby šlo oběd objednat hned, jak si ho zákazník vybere.
ORDER_BAR = (f'<div class="order-bar"><p><strong>{tx("Máte vybráno?")}</strong>'
             f'<span>{th("Objednávky na daný den přijímáme do 9:00, pro oblast Vyškova do 10:30. Později volejte 702 360 519.")}</span></p>'
             f'<a class="btn btn-gold" href="{ORDER}">{tx("Objednat oběd online")}</a></div>')

# Blok s e-jídelníčkem pod menu týdne. Facebook se načte, až když na tlačítko návštěvník klikne
# (do té doby se z Facebooku nic nestahuje a nic se neukládá); obstarává to site.js.
EJIDELNICEK_SECTION = f'''<section class="sec sec--paper sec--tight" aria-labelledby="h-ejidelnicek">
<div class="wrap split">
<div class="prose">
<h2 id="h-ejidelnicek">{tx("Jak dnešní jídla vypadají?")}</h2>
<p>{th("V našem e-jídelníčku na Facebooku najdete menu na celý týden a každý den fotky jídel, která právě vaříme.")}</p>
<div class="btns"><a class="btn btn-ink" href="{EJIDELNICEK}">{tx("Sledovat e-jídelníček")}</a></div>
</div>
<div class="fb-box" data-fb-embed data-src="{html.escape(EJIDELNICEK_PLUGIN)}" data-title="{ta("Poslední příspěvky z e-jídelníčku Cafe Moya na Facebooku")}">
<p class="fb-box-title">{tx("Poslední příspěvky z e-jídelníčku")}</p>
<p class="small muted">{th("Po kliknutí se načte obsah z Facebooku. Facebook při tom může ukládat cookies a zpracovávat údaje o vaší návštěvě.")}</p>
<button class="btn btn-gold" type="button" data-fb-load>{tx("Zobrazit příspěvky z Facebooku")}</button>
<p class="small muted fb-fallback" hidden>{th("Příspěvky se nezobrazily? Otevřete si [e-jídelníček přímo na Facebooku]({ejidelnicek}).", ejidelnicek=EJIDELNICEK)}</p>
</div>
</div>
</section>'''

MENU_PAGE = svatky_pruh(obedy=True) + page_hero(
    tx("Polední menu"), tx("Obědové menu v Rousínově"),
    th("Od pondělí do pátku pro vás vaříme pět čerstvých hlavních jídel a poctivou polévku. Pochutnejte si "
       "v klidu u nás na Sušilově náměstí, vezměte si oběd s sebou, nebo si ho nechte dovézt až ke dveřím."),
    f'<a class="btn btn-gold" href="{ORDER}">{tx("Objednat oběd online")}</a><a class="btn btn-line" href="/rozvoz-obedu/">{tx("Jak funguje rozvoz")}</a>',
    hero_facts([(tx("Výdej"), tx("Po–Pá 11:00–14:00")), (tx("Výhoda"), tx("Polévka vždy v ceně menu")),
                (tx("Doprava"), tx("Rozvoz obědů zdarma"))]),
    ring=ring_photo("poledni-menu-pecene-maso", ta("Plátky pečeného masa s opečenými bramborami, omáčkou a rukolou s klíčky"))
) + f'''
{weeks_html()}
{EJIDELNICEK_SECTION}
<section class="sec sec--paper sec--tight" aria-label="Nápoje, stravenky a objednávky">
<div class="wrap info-row">
<div><h3>{tx("K menu")}</h3><ul class="price-list">{k_menu()}</ul></div>
<div><h3>{tx("Platba")}</h3><p class="muted">{md_html(PAYMENT_TEXT)}</p></div>
<div><h3>{tx("Bez lepku")}</h3><p class="muted">{md_html(GLUTEN_TEXT)}</p></div>
<div><h3>{tx("Objednávky na rozvoz")}</h3><p class="muted">{md_html(ORDER_INFO)}</p></div>
</div>
</section>
<section class="sec sec--paper sec--tight" id="alergeny" aria-labelledby="h-alergeny">
<div class="wrap">
<h2 class="h3" id="h-alergeny">{tx("Seznam alergenů")}</h2>
<p class="muted">{th("Čísla v závorkách u jídel označují alergeny.")}</p>
<ol class="allergens">{"".join(f"<li>{html.escape(a, quote=False)}</li>" for a in ALLERGENS)}</ol>
</div>
</section>
{faq_section("h-faq-menu", FAQ_MENU)}'''

# Sekce „Jak to máme s dopravou a obaly?“ na stránce Rozvoz (nadpis a text každého bloku)
DELIVERY_FREE = (tx("Doprava zdarma díky rozvozu po trasách"),
                 th("Nejezdíme s každým obědem zvlášť jako běžní kurýři, ale rozvážíme hromadně po předem "
                    "naplánovaných trasách. Díky tomu máte dopravu úplně ZDARMA."))
PACKAGING_WHY = (tx("Vlastní jídlonosič zdarma, nebo menu box za 15\u00a0Kč"),
                 th("Kvalitní zatavovací krabičky něco stojí a nechceme jejich cenu rozpouštět do ceny samotného "
                    "jídla pro hosty v kavárně ani pro ty, kteří používají vlastní nádoby. Oběd vám proto zdarma "
                    "nachystáme do vašich čistých jídlonosičů (při předání je jen kus za kus vyměníte s kurýrem), "
                    "nebo ho bezpečně zatavíme do našich menu boxů za 15\u00a0Kč/ks."))

ROZVOZ_PAGE = svatky_pruh(obedy=True) + page_hero(
    tx("Rozvoz obědů"), tx("Rozvoz obědů zdarma v Rousínově, Vyškově a okolí"),
    th("Polední menu vám přivezeme domů i do kanceláře. Rozvoz je zdarma a polévka je v ceně menu."),
    f'<a class="btn btn-gold" href="{ORDER}">{tx("Objednat oběd")}</a><a class="btn btn-line" href="/obedove-menu/">{tx("Menu na tento týden")}</a>',
    ring=ring_photo("rozvoz-obedu-predani", ta("Předání obědu v papírové tašce u dveří zákazníka"))
) + f'''
<section class="sec sec--paper" aria-labelledby="h-jak">
<div class="wrap">
<h2 id="h-jak">{tx("Jak to funguje")}</h2>
<ol class="steps">
<li><span class="step-num" aria-hidden="true">1</span><h3>{tx("Vyberte si z menu")}</h3><p class="muted">{th("Polévka a pět jídel. Menu zveřejňujeme vždy na celý týden dopředu.")}</p></li>
<li><span class="step-num" aria-hidden="true">2</span><h3>{tx("Objednejte online")}</h3><p class="muted">{md_html(ORDER_INFO)}</p></li>
<li><span class="step-num" aria-hidden="true">3</span><h3>{tx("Jídlo přichystáme a přivezeme")}</h3><p class="muted">{th("Jídlo vám přichystáme do menu boxů anebo vlastních jídlonosičů a hromadným rozvozem rozvážíme. Před příjezdem budete informováni kurýrem formou SMS.")}</p></li>
</ol>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-doprava">
<div class="wrap">
<h2 id="h-doprava">{tx("Jak to máme s dopravou a obaly?")}</h2>
<div class="routes">
<div class="route"><h3>{DELIVERY_FREE[0]}</h3><p class="muted">{DELIVERY_FREE[1]}</p></div>
<div class="route"><h3>{PACKAGING_WHY[0]}</h3><p class="muted">{PACKAGING_WHY[1]}</p></div>
</div>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-kdy">
<div class="wrap">
<h2 id="h-kdy">{tx("Kdy vozíme")}</h2>
<div class="routes">
<div class="route"><p class="route-time">{tx("od 10:00")}</p><h3>{tx("Trasa směr Pozořice")}</h3><p class="muted">{th("Vyjíždíme směr Pozořice a zpět.")}</p></div>
<div class="route"><p class="route-time">{tx("od 11:00")}</p><h3>{tx("Trasa Rousínov – Vyškov")}</h3><p class="muted">{th("Do Vyškova obvykle dorazíme mezi 12:00 a 12:30.")}</p></div>
</div>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-kam">
<div class="wrap">
<h2 id="h-kam">{tx("Kam vozíme")}</h2>
<p class="muted">{th("Rozvážíme po Rousínově a do okolních obcí:")}</p>
{villages()}
<p class="muted">{th("Vozíme i do dalších obcí v okolí. Nevíte, jestli i k vám? Zavolejte na 605 226 781.")}</p>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-faq">
<div class="wrap">
<h2 id="h-faq">{tx("Časté dotazy")}</h2>
{faq_html(FAQ_ROZVOZ)}
</div>
</section>
<section class="sec sec--night">
<div class="wrap band-in">
<h2>{tx("Objednejte si oběd na dnešek")}</h2>
<a class="btn btn-gold" href="{ORDER}">{tx("Objednat online")}</a>
</div>
</section>'''

CAKE_LEAD_TIME = th("Dort prosím objednávejte alespoň 7\u00a0dní předem.")

DORTY_PAGE = page_hero(
    tx("Dorty a zákusky"), tx("Dorty na objednávku a zákusky z naší cukrářské výroby"),
    th("Zákusky a dezerty vyrábíme sami v naší cukrářské výrobě přímo v Rousínově. Na objednávku upečeme dort "
       "na narozeniny, výročí i firemní oslavu."),
    f'<a class="btn btn-gold" href="#poptavka-dortu">{tx("Poptat dort")}</a><a class="btn btn-line" href="tel:{TEL}">{tx("Zavolat {telefon}", telefon=TEL_H)}</a>',
    ring=ring_photo("dorty-kava-zakusky", ta("Pistáciový zákusek s jahodami, čokoládový dezert a káva s latte art na stole v kavárně"))
) + f'''
<section class="sec sec--paper" aria-labelledby="h-dort">
<div class="wrap split">
{wide("dort-na-objednavku", ta("Dětský dort na objednávku v mořském stylu s mušlemi, korálem a narvalem"))}
<div class="prose">
<h2 id="h-dort">{tx("Dort podle vašeho přání")}</h2>
<p>{th("Řekněte nám, pro koho dort bude, kolik hostů čekáte a jaké chutě máte rádi. Domluvíme velikost, příchuť i zdobení a termín, kdy si dort vyzvednete.")}</p>
<p class="muted">{CAKE_LEAD_TIME}</p>
</div>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-zakusky">
<div class="wrap split split--rev">
<div class="prose">
<h2 id="h-zakusky">{tx("Zákusky z vitríny")}</h2>
<p>{th("Ve vitríně v kavárně najdete zákusky a dezerty z naší výroby. Dejte si je ke kávě, nebo si je odneste domů. Ty bezlepkové jsou označené zelenou kartičkou.")}</p>
<p>{th("Na oslavu vám zákusky rádi připravíme i na objednávku.")}</p>
</div>
{wide("zakusky-vitrina", ta("Domácí cheesecaky zdobené malinami, borůvkami, čokoládou a preclíky"))}
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-ukazky">
<div class="wrap">
<h2 class="h3" id="h-ukazky">{tx("Ukázky naší práce")}</h2>
<div class="gallery">{shot("ukazka-zakusky", tx("Větrník a další zákusky"), ta("Čokoládový zákusek s pipetou, choux s čokoládovým krémem a malinou a karamelový větrník"))}{shot("ukazka-pavlovy", tx("Pavlovy s ovocem"), ta("Tři pavlovy se šlehačkou, jahodami a borůvkami a šálek espressa"))}{shot("ukazka-panna-cotta", tx("Panna cotta s ovocem"), ta("Panna cotta s červenou a žlutou ovocnou vrstvou ve třech kelímcích"))}</div>
</div>
</section>
{faq_section("h-faq-dorty", FAQ_DORTY)}
<section class="sec sec--paper sec--tight" id="poptavka-dortu" aria-labelledby="h-poptavka-dortu">
<div class="wrap form-wrap">
<div class="form-intro prose">
<h2 id="h-poptavka-dortu">{tx("Poptávka dortu")}</h2>
<p class="muted">{th("Vyplňte, co o dortu zatím víte. Ozveme se vám, doladíme podrobnosti a potvrdíme cenu i termín.")}</p>
<p class="muted">{th("Raději voláte? 605 226 781")}</p>
</div>
{CAKE_FORM}
</div>
</section>'''

CATERING_KINDS = (
    kind_card("#misy", tx("Obložené mísy"),
              th("Salámová, sýrová nebo mix mísa z čerstvých surovin. Kilogram obvykle stačí pro 5–6 osob."),
              [tx("Od {cena} za kilogram", cena=kc(PLATTER_MIN)), tx("Objednávka 2\u00a0pracovní dny předem")],
              tx("Ceník mís"))
    + kind_card("#kanapky", tx("Kanapky v krabičkách"),
                th("Mix šunkových, sýrových i sezónních kanapek v krabičkách po 15 až 50 kusech."),
                [tx("Od {cena} za krabičku", cena=kc(CANAPE_MIN)), tx("Objednávka 2\u00a0pracovní dny předem")],
                tx("Ceník kanapek"))
    + kind_card("#catering-na-miru", tx("Catering na míru"),
                th("Teplý i studený raut podle vašich přání – od pohoštění na firemní poradu až po rodinnou "
                   "oslavu či svatbu."),
                [tx("Řízečky, žebra, grilované maso i studené rauty"), tx("Zapůjčení gastronádob a kalkulace na míru")],
                tx("Více o cateringu na míru")))

CUSTOM_CATERING = "".join(f"<li>{x}</li>" for x in (
    th("**Teplý catering:** Smažené kuřecí a vepřové řízečky, mini smažené sýry, pečená vepřová žebra nebo "
       "šťavnaté grilované maso. Vše doplníme vhodnými přílohami, čerstvým pečivem nebo lehkými zeleninovými "
       "a těstovinovými saláty."),
    th("**Studený catering:** Čerstvé obložené chlebíčky a croissanty, křupavé kanapky v krabičkách, bohaté salámové, "
       "sýrové i mix mísy a další studené chuťovky z čerstvých surovin."),
    th("**Sladká tečka z naší cukrárny:** Minizákusky, větrníky, cheesecaky nebo slavnostní dort na objednávku "
       "z naší vlastní cukrářské výroby v Rousínově.")))

# ---------------------------------------------------------------- vyskakovací okno (pop-up) na stránce
# site.js ho otevře jednou za návštěvu a jen od–do (český čas); po datu „do“ ho build do stránky už nevloží.
def popup(pid, od, do, title, text, button):
    if TODAY > do:
        return ""
    return (f'\n<dialog class="popup" id="{pid}" data-popup data-popup-from="{od.isoformat()}" '
            f'data-popup-until="{do.isoformat()}" aria-labelledby="{pid}-h"><form method="dialog" class="popup-in">'
            f'<button class="popup-x" value="x" aria-label="{ta("Zavřít")}">×</button>'
            f'<h2 id="{pid}-h">{title}</h2><p>{text}</p>'
            f'<button class="btn btn-ink" value="ok" autofocus>{button}</button></form></dialog>')


SILVESTR_POPUP = popup(
    "silvestr", datetime.date(2026, 12, 30), datetime.date(2026, 12, 31), tx("Objednávky na Silvestra"),
    th("Z důvodu naplněné kapacity již objednávky na Silvestra bohužel nepřijímáme. "
       "Děkujeme za pochopení a přejeme vám všem šťastný nový rok."), tx("Rozumím"))

CATERING_PAGE = page_hero(
    tx("Catering"), tx("Obložené mísy, kanapky a catering na míru v Rousínově"),
    th("Chystáte firemní poradu, rodinnou oslavu nebo svatební raut? Připravíme pro vás studené obložené mísy, "
       "chlebíčky a kanapky i teplý catering s řízečky, žebry či grilovaným masem. Rozvážíme po Rousínově, "
       "do Vyškova i okolí."),
    f'<a class="btn btn-gold" href="#objednavka-misy">{tx("Objednat mísy a kanapky")}</a><a class="btn btn-line" href="tel:{TEL}">{tx("Zavolat {telefon}", telefon=TEL_H)}</a>',
    ring=ring_photo("catering-raut-stul", ta("Catering na míru: vyhřívaná gastronádoba, pečená žebra s chlebem, kanapky a bramborový salát"))
) + f'''
<section class="sec sec--paper" aria-labelledby="h-druhy">
<div class="wrap">
<h2 id="h-druhy">{tx("Vyberte si catering")}</h2>
<div class="kinds">{CATERING_KINDS}</div>
</div>
</section>
<section class="sec sec--paper sec--tight" id="misy" aria-labelledby="h-misy">
<div class="wrap">
<div class="sec-head">
<h2 id="h-misy">{tx("Obložené mísy")}</h2>
<p class="muted">{th("Vybrat si můžete salámovou, sýrovou nebo kombinovanou mísu. Kilogram mísy obvykle stačí pro 5–6 osob. Mísa je i originální dárek.")}</p>
</div>
{platters()}
<p class="note-box">{th("Mísy připravujeme z čerstvých surovin, proto je prosím objednávejte nejméně 2 pracovní dny předem, i na víkend. Po objednání vám zavoláme, objednávku zkontrolujeme a doptáme se na podrobnosti.")}</p>
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-misy-foto">
<div class="wrap">
<h2 class="h3" id="h-misy-foto">{tx("Jak mísy vypadají")}</h2>
<div class="gallery">{shot("misa-salamova", tx("Salámová mísa"), ta("Salámová mísa se šunkou, salámy a klobáskami"))}{shot("misa-syrova", tx("Sýrová mísa"), ta("Sýrová mísa s plísňovými sýry, mozzarellou a zeleninou"))}{shot("misa-mix", tx("Mix mísa"), ta("Mix mísa se šunkou, salámem, sýry a mozzarellou"))}</div>
<div class="btns sec-btns"><a class="btn btn-ink" href="#objednavka-misy">{tx("Objednat mísy")}</a></div>
</div>
</section>
<section class="sec sec--paper sec--tight" id="kanapky" aria-labelledby="h-kanapky">
<div class="wrap">
<div class="sec-head">
<h2 id="h-kanapky">{tx("Kanapky v krabičkách")}</h2>
<p class="muted">{th("V krabičkách najdete mix šunkových a sýrových kanapek. Do nabídky zařazujeme i kanapky ze sezónních surovin. Velikost krabičky si vyberte podle počtu hostů.")}</p>
</div>
{canape_boxes()}
<p class="note-box">{th("Kanapky připravujeme z čerstvých surovin, proto je prosím objednávejte nejméně 2 pracovní dny předem, i na víkend. Po objednání vám zavoláme, objednávku zkontrolujeme a doptáme se na podrobnosti.")}</p>
<div class="btns sec-btns"><a class="btn btn-ink" href="#objednavka-misy">{tx("Objednat kanapky")}</a></div>
</div>
</section>
<section class="sec sec--paper sec--tight" id="catering-na-miru" aria-labelledby="h-na-miru">
<div class="wrap split split--photos">
<div class="photo-stack">{wide("catering-raut", ta("Teplý a studený raut: vyhřívaná gastronádoba, pečená žebra s pečivem, bramborový salát a kanapky"), PHOTO_STACK_SIZES)}{wide("studeny-catering", ta("Studený catering: obložené croissanty se šunkou a sýrem a kanapky s mozzarellou, šunkou, salámem a sýrovým krémem"), PHOTO_STACK_SIZES)}</div>
<div class="prose">
<h2 id="h-na-miru">{tx("Catering na míru – od firemní porady po velkou oslavu")}</h2>
<p>{th("Chystáte rychlé občerstvení na dopolední poradu, rodinnou oslavu, svatbu nebo firemní večírek? Sestavíme pro vás pohoštění přesně podle počtu hostů a typu akce – ať už potřebujete jen pár táců se studeným občerstvením, nebo kompletní teplý i studený raut.")}</p>
<ul class="perks">{CUSTOM_CATERING}</ul>
<p>{th("Aby teplá jídla zůstala v perfektní kondici po celou dobu akce, rádi vám zapůjčíme vyhřívané gastronádoby. Catering připravujeme v Rousínově a po domluvě jej dovezeme do Vyškova i okolních obcí. Napište nám termín, místo a přibližný počet hostů – navrhneme složení i kalkulaci na míru.")}</p>
<div class="btns"><a class="btn btn-ink" href="#poptavka-cateringu">{tx("Poptat catering na míru")}</a></div>
</div>
</div>
</section>
{faq_section("h-faq-catering", FAQ_CATERING)}
<section class="sec sec--paper sec--tight" id="objednavka-misy" aria-labelledby="h-objednavka-misy">
<div class="wrap form-wrap">
<div class="form-intro prose">
<h2 id="h-objednavka-misy">{tx("Objednávka mís a kanapek")}</h2>
<p class="muted">{th("Vyberte mísy nebo kanapky a termín. Objednávku vám potvrdíme telefonicky.")}</p>
<p class="muted">{th("Mísy i kanapky objednávejte nejméně 2 pracovní dny předem.")}</p>
<p class="muted">{th("Raději voláte? 605 226 781")}</p>
</div>
{PLATTER_FORM}
</div>
</section>
<section class="sec sec--paper sec--tight" id="poptavka-cateringu" aria-labelledby="h-poptavka-cateringu">
<div class="wrap form-wrap">
<div class="form-intro prose">
<h2 id="h-poptavka-cateringu">{tx("Poptávka cateringu na míru")}</h2>
<p class="muted">{th("Napište nám, na kdy, kam a pro kolik hostů pohoštění chystáte – a zda máte chuť spíše na studený raut, teplá jídla, nebo kombinaci obojího. Ozveme se vám, doladíme detaily a připravíme nezávaznou nabídku.")}</p>
<p class="muted">{th("Raději voláte? 605 226 781")}</p>
</div>
{CATERING_FORM}
</div>
</section>''' + SILVESTR_POPUP

KAVARNA_PAGE = page_hero(
    tx("Kavárna"), tx("Rodinná kavárna na Sušilově náměstí v Rousínově"),
    th("Výběrová i klasická směsná káva, filtrovaná káva, zákusky z naší cukrárny, snídaně i sklenka vína. "
       "Otevřeno každý den, za hezkého počasí i na zahrádce."),
    f'<a class="btn btn-gold" href="#rezervace">{tx("Rezervovat stůl")}</a><a class="btn btn-line" href="/kontakt/">{tx("Otevírací doba")}</a>',
    ring=ring_photo("kavarna-espresso", ta("Espresso teče z páky kávovaru do šálku na baru kavárny"))
) + f'''
<section class="sec sec--paper" aria-labelledby="h-onas">
<div class="wrap split">
{wide("kavarna-interier", ta("Interiér kavárny Cafe Moya s dřevěnými stoly, zelenými obrazy z mechu a barem"))}
<div class="prose">
<h2 id="h-onas">{tx("Místo pro setkání")}</h2>
<p>{th("Jsme rodinná kavárna v centru Rousínova už od roku 2020. Kávu připravujeme s péčí, dezerty vyrábíme sami a dbáme na kvalitní suroviny.")}</p>
<p>{th("Stavte se za námi s přáteli, s rodinou nebo na pracovní schůzku – ať už si hlídáte lepek, nebo dáváte přednost alternativnímu mléku, rádi vám vyjdeme vstříc.")}</p>
<h3>{tx("Dobré vědět")}</h3>
{perks()}
</div>
</div>
</section>
<section class="sec sec--night" id="napojovy-listek" aria-labelledby="h-nabidka">
<div class="wrap">
<div class="sec-head">
<h2 id="h-nabidka">{tx("Co u nás ochutnáte")}</h2>
<p class="muted">{th("Ve všední dny od 8 do 19 h, o víkendu od 9 do 19 h.")}</p>
</div>
{COLS}
</div>
</section>
<section class="sec sec--paper" aria-labelledby="h-zahradka">
<div class="wrap split split--rev">
<div class="prose">
<h2 id="h-zahradka">{tx("Klidná zahrádka")}</h2>
<p>{th("Za hezkého počasí můžete sedět venku na zahrádce pod slunečníky. Hodí se na kávu, zmrzlinový pohár i sklenku vína.")}</p>
</div>
{wide("kavarna-zahradka", ta("Zahrádka kavárny Cafe Moya se slunečníky, stolky a květinami"))}
</div>
</section>
<section class="sec sec--paper sec--tight" aria-labelledby="h-kavarna-foto">
<div class="wrap">
<h2 class="h3" id="h-kavarna-foto">{tx("Z naší kavárny")}</h2>
<div class="gallery">{shot("kavarna-kava", tx("Káva a zákusky"), ta("Cappuccino, ovocný dortík a letní drink s jahodou na stolku na zahrádce"), tall=True)}{shot("kavarna-napoje", tx("Nápoje a dezerty"), ta("Matcha latte, ledový nápoj a dezert z pusinek s jahodami"), tall=True)}{shot("kavarna-snidane", tx("Snídaně"), ta("Snídaně: míchaná vajíčka na toastu, palačinky s jahodami, cappuccino a čaj"), tall=True)}</div>
</div>
</section>
{faq_section("h-faq-kavarna", FAQ_KAVARNA)}
<section class="sec sec--paper sec--tight" id="rezervace" aria-labelledby="h-rezervace">
<div class="wrap form-wrap">
<div class="form-intro prose">
<h2 id="h-rezervace">{tx("Rezervace stolu")}</h2>
<p class="muted">{th("Napište nám, kdy a kolik vás přijde. Rezervaci vám potvrdíme telefonicky.")}</p>
<p class="muted">{th("Raději voláte? 605 226 781")}</p>
</div>
{TABLE_FORM}
</div>
</section>'''

KONTAKT_PAGE = page_hero(
    tx("Kontakt"), tx("Kontakt a otevírací doba"),
    th("Najdete nás v centru Rousínova na Sušilově náměstí. Rádi vám poradíme s objednávkou i rezervací."),
    f'<a class="btn btn-gold" href="tel:{TEL}">{tx("Zavolat {telefon}", telefon=TEL_H)}</a><a class="btn btn-line" href="mailto:{EMAIL}">{tx("Napsat e-mail")}</a>',
    ring=ring_photo("kontakt-vchod-kavarna", ta("Vchod do kavárny Cafe Moya na Sušilově náměstí v Rousínově"))
) + f'''
<section class="sec sec--paper" aria-labelledby="h-adresa">
<div class="wrap contact">
<div class="contact-info prose">
<h2 id="h-adresa">{tx("Adresa a otevírací doba")}</h2>
{ADDRESS}
{hours()}
<h3>{tx("Telefon a e-mail")}</h3>
<dl class="hours">
<div><dt>{tx("Kavárna, dorty, catering")}</dt><dd><a href="tel:{TEL}">{TEL_H}</a></dd></div>
<div><dt>{tx("Rozvoz obědů po 9:00")}</dt><dd><a href="tel:{TEL2}">{TEL2_H}</a></dd></div>
<div><dt>{tx("E-mail")}</dt><dd><a href="mailto:{EMAIL}">{EMAIL}</a></dd></div>
</dl>
<h3>{tx("Parkování a přístup")}</h3>
<p>{th("Parkovat můžete přímo před kavárnou na Sušilově náměstí s hodinou parkování ZDARMA.")}<br>{th("Do kavárny vede bezbariérový přístup a pejsci jsou u nás vítáni.")}</p>
<div class="btns"><a class="btn btn-ink" href="{MAPY}">{tx("Navigovat přes Mapy.com")}</a><a class="btn btn-line" href="{GMAPS}">{tx("Google Maps")}</a></div>
<h3>{tx("Provozovatel")}</h3>
<p class="muted">{operator_html(lines=True)}</p>
</div>
{MAP}
</div>
</section>'''

CF_PRIVACY = (f'<p>{th("Návštěvnost měříme také službou Cloudflare Web Analytics. Ta nepoužívá cookies ani jiné ukládání v prohlížeči a pracuje jen se souhrnnými údaji, například s počtem návštěv, prohlíženými stránkami a typem zařízení.")}</p>\n'
              if CF_BEACON_TOKEN else "")
# Kdo zprávy z formulářů doručuje (jen když formuláře odesílá Web3Forms)
FORMS_PRIVACY = (f'<p>{th("Zprávy z formulářů nám na e-mail doručuje služba Web3Forms.")}</p>'
                 if WEB3FORMS_KEY else "")

# Lišta se souhlasem s měřením: skrytá, site.js ji ukáže, dokud návštěvník nevybere
CONSENT_BAR = (f'<div class="consent" data-consent data-ga="{GA_ID}" role="region" '
               f'aria-label="{ta("Souhlas s měřením návštěvnosti")}" hidden>'
               f'<p><strong>{tx("Smíme měřit návštěvnost?")}</strong> '
               f'{th("S vaším souhlasem použijeme Google Analytics, abychom věděli, co na webu hledáte, a mohli ho zlepšovat.")} '
               f'<a href="/ochrana-osobnich-udaju/#cookies">{tx("Více informací")}</a></p>'
               f'<div class="consent-btns"><button type="button" class="btn btn-gold" data-consent-yes>{tx("Povolit měření")}</button>'
               f'<button type="button" class="btn btn-line" data-consent-no>{tx("Jen nezbytné")}</button></div></div>')
# Jáňa – animovaná postavička vpravo dole (kreslí ji src/jana.js). Texty bublin jdou do tabulky textů
# jako ostatní; první je pozdrav, další tipy se střídají a neukazují odkaz na stránku, kde návštěvník právě je.
JANA_TIPS = [
    dict(text=t("Dobrý den, já jsem Jáňa! Vítejte v Cafe Moya.")),
    dict(text=t("Ve všední dny vaříme polední menu."), link="/obedove-menu/", label=t("Polední menu")),
    dict(text=t("Dort na oslavu? Objednejte ho aspoň týden předem."), link="/dorty-na-objednavku/",
         label=t("Dorty na objednávku")),
    dict(text=t("Obědy vám rádi přivezeme."), link="/rozvoz-obedu/", label=t("Rozvoz obědů")),
    dict(text=t("Obložené mísy a kanapky připravíme na každou oslavu."), link="/catering/", label=t("Catering")),
    # sezónní pozdrav místo prvního textu (třídy zapíná vanoce.js); platí první, který sedí, proto nový rok první:
    # od 27. 12. do 6. 1. přeje do nového roku, o Vánocích (1.–26. 12.) krásné Vánoce
    dict(text=t("Dobrý den, já jsem Jáňa! Šťastný nový rok vám přeje celá Cafe Moya."), season="novy-rok"),
    dict(text=t("Dobrý den, já jsem Jáňa! Krásné Vánoce vám přeje celá Cafe Moya."), season="vanoce"),
]


def jana_html():
    tips = [dict(text=vlnka(x["text"]), **({"link": x["link"], "label": vlnka(x["label"])} if x.get("link") else {}),
                 **({"season": x["season"]} if x.get("season") else {}))
            for x in JANA_TIPS]
    data = json.dumps(tips, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (f'<aside class="jana" data-jana aria-label="{ta("Jáňa z Cafe Moya")}" hidden>'
            f'<button type="button" class="jana-btn" aria-label="{ta("Jáňa z Cafe Moya, tipy")}" '
            f'aria-expanded="false" aria-controls="jana-bublina"><canvas width="152" height="152" aria-hidden="true"></canvas></button>'
            f'<div class="jana-bub" id="jana-bublina" hidden><span class="jana-dots" hidden><i></i><i></i><i></i></span>'
            f'<p class="jana-text"></p><a class="jana-link" href="/" hidden></a>'
            f'<button type="button" class="jana-close" aria-label="{ta("Zavřít bublinu")}">×</button></div>'
            f'<script type="application/json" data-jana-tips>{data}</script></aside>')


JANA_HTML = jana_html()
CF_BEACON = (f'<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" '
             f'data-cf-beacon=\'{{"token": "{CF_BEACON_TOKEN}"}}\'></script>\n' if CF_BEACON_TOKEN else "")

PRIVACY_PAGE = page_hero(
    tx("Ochrana osobních údajů"), tx("Ochrana osobních údajů"),
    th("Jak nakládáme s údaji, které nám pošlete přes formuláře na webu, a jak měříme návštěvnost.")
) + f'''
<section class="sec sec--paper">
<div class="wrap prose">
<p>{th("Správcem osobních údajů je {provozovatel} (dále jen „Cafe Moya“).", provozovatel=operator_full())}</p>
<h2 class="h3">{tx("Jaké údaje zpracováváme a proč")}</h2>
<p>{th("Když nám přes web pošlete poptávku dortu nebo cateringu, objednávku mís a kanapek nebo rezervaci stolu, zpracujeme vaše jméno, telefon, e-mail a údaje, které do formuláře napíšete. Použijeme je jen k vyřízení vaší žádosti a uchováme je jen po dobu nezbytně nutnou.")}</p>
{FORMS_PRIVACY}
<h2 class="h3" id="cookies">{tx("Cookies a měření návštěvnosti")}</h2>
<p>{th("Bez vašeho souhlasu web neukládá do prohlížeče nic kromě vaší volby v liště se souhlasem, aby se lišta neukazovala znovu.")}</p>
<p>{th("Když v liště povolíte měření, použijeme službu Google Analytics od společnosti Google Ireland Limited. Ta do prohlížeče uloží cookies _ga a _ga_… s platností až 2 roky a zjistí, které stránky si prohlížíte, odkud jste na web přišli a jaké zařízení používáte. Údaje nám pomáhají web zlepšovat. Google je může zpracovávat i v USA v rámci certifikace EU-US Data Privacy Framework.")}</p>
<p>{th("Souhlas můžete kdykoli odvolat nebo znovu udělit přes odkaz Nastavení cookies v patičce webu.")}</p>
{CF_PRIVACY}<p>{th("Mapa na stránkách pochází z OpenStreetMap; při jejím zobrazení se váš prohlížeč připojí k jejich serverům, které návštěvníky nesledují.")}</p>
<h2 class="h3">{tx("Vaše práva")}</h2>
<p>{th("Máte právo na přístup ke svým údajům, na jejich opravu nebo výmaz a právo vznést námitku. Stačí napsat na info@cafemoya.cz. Stížnost můžete podat u Úřadu pro ochranu osobních údajů ([www.uoou.cz](https://www.uoou.cz)).")}</p>
</div>
</section>'''

# Stránka 404 jako rozcestník: karty na všechny hlavní stránky webu
NOTFOUND_LINKS = (
    kind_card("/obedove-menu/", tx("Polední menu"),
              th("Každý všední den polévka a pět hlavních jídel. Výdej od 11 do 14 hodin."), [],
              tx("Menu na tento týden"))
    + kind_card("/rozvoz-obedu/", tx("Rozvoz obědů"),
                th("Obědy vám zdarma přivezeme do Rousínova, Vyškova a okolních obcí."), [],
                tx("Jak funguje rozvoz"))
    + kind_card("/kavarna/", tx("Kavárna"),
                th("Výběrová i klasická káva, snídaně, zákusky a sklenka vína. Otevřeno každý den."), [],
                tx("O kavárně"))
    + kind_card("/dorty-na-objednavku/", tx("Dorty a zákusky"),
                th("Dorty na objednávku, zákusky z naší cukrářské výroby i sweet bar na oslavu."), [],
                tx("Dorty na objednávku"))
    + kind_card("/catering/", tx("Catering"),
                th("Obložené mísy, kanapky v krabičkách a catering na míru s teplým i studeným rautem."), [],
                tx("Nabídka cateringu"))
    + kind_card("/kontakt/", tx("Kontakt"),
                th("Adresa na Sušilově náměstí, otevírací doba, parkování i telefon."), [],
                tx("Kontakt a otevírací doba")))

NOTFOUND_PAGE = f'''<section class="sec sec--night">
<div class="wrap prose">
<h1>{tx("Tuhle stránku jsme nenašli")}</h1>
<p class="lead muted">{th("Možná se změnila adresa nebo je v odkazu překlep. Vyberte si, kam chcete pokračovat, nebo nám zavolejte na 605 226 781.")}</p>
<div class="btns"><a class="btn btn-gold" href="/obedove-menu/">{tx("Polední menu")}</a><a class="btn btn-line" href="/">{tx("Úvodní stránka")}</a></div>
</div>
</section>
<section class="sec sec--paper" aria-labelledby="h-kam-dal">
<div class="wrap">
<h2 id="h-kam-dal">{tx("Kam dál?")}</h2>
<div class="kinds">{NOTFOUND_LINKS}</div>
</div>
</section>'''

# ---------------------------------------------------------------- strukturovaná data
# Na každé stránce je jeden propojený graf schema.org: web, podnik, stránka, drobečková navigace
# a podle stránky menu nebo služba. Všechny údaje odpovídají viditelnému textu na stránce.
BIZ_ID = SITE + "/#kavarna"
WEB_ID = SITE + "/#web"
CITIES = ["Rousínov"] + VILLAGES
SERVICES = [("/rozvoz-obedu/", t_seo("Rozvoz obědů zdarma")),
            ("/dorty-na-objednavku/", t_seo("Dorty na objednávku a zákusky")),
            ("/catering/", t_seo("Obložené mísy a catering"))]


def cities():
    return [{"@type": "City", "name": c} for c in CITIES]


def business_node():
    return {
        "@type": ["CafeOrCoffeeShop", "Bakery"],
        "@id": BIZ_ID,
        "name": "Cafe Moya",
        "description": BUSINESS_DESC,
        "foundingDate": "2020",
        "url": SITE + "/",
        "logo": SITE + "/assets/apple-touch-icon.png",
        "image": [SITE + "/assets/foto/kavarna-interier-1200.webp", SITE + "/assets/foto/kavarna-zahradka-1200.webp",
                  SITE + "/assets/foto/uvod-kava-1000.webp", SITE + "/assets/foto/kontakt-vchod-kavarna-800.webp"],
        "legalName": OPERATOR,
        "taxID": OPERATOR_DIC,
        "identifier": {"@type": "PropertyValue", "propertyID": "IČO", "value": OPERATOR_ICO},
        "telephone": TEL,
        "email": EMAIL,
        "address": {"@type": "PostalAddress", "streetAddress": "Sušilovo náměstí 61/39",
                    "addressLocality": "Rousínov", "postalCode": "683 01",
                    "addressRegion": "Jihomoravský kraj", "addressCountry": "CZ"},
        "geo": {"@type": "GeoCoordinates", "latitude": 49.203344, "longitude": 16.882403},
        "hasMap": MAPY,
        "openingHoursSpecification": [
            {"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "opens": "08:00", "closes": "19:00"},
            {"@type": "OpeningHoursSpecification",
             "dayOfWeek": ["Saturday", "Sunday"], "opens": "09:00", "closes": "19:00"}] + svatky_jsonld(),
        "servesCuisine": ["Česká kuchyně", "Káva", "Dezerty"],
        "hasMenu": SITE + "/obedove-menu/",
        "acceptsReservations": True,
        "currenciesAccepted": "CZK",
        "paymentAccepted": "Platební karta, elektronické stravenky Pluxee, papírové stravenky Ticket Restaurant "
                           "a Chèque Déjeuner",
        "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": name, "value": True}
                           for name in AMENITY_FEATURES],
        "areaServed": cities(),
        "sameAs": [FACEBOOK, EJIDELNICEK, INSTAGRAM, FIRMY],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Nabídka Cafe Moya", "itemListElement": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "@id": SITE + path + "#sluzba",
                                               "name": name, "url": SITE + path}}
            for path, name in SERVICES]},
        "potentialAction": [
            {"@type": "OrderAction", "name": "Objednat polední menu s rozvozem nebo osobním odběrem",
             "target": {"@type": "EntryPoint", "urlTemplate": ORDER, "inLanguage": "cs",
                        "actionPlatform": ["https://schema.org/DesktopWebPlatform",
                                           "https://schema.org/MobileWebPlatform"]},
             "deliveryMethod": ["http://purl.org/goodrelations/v1#DeliveryModeOwnFleet",
                                "http://purl.org/goodrelations/v1#DeliveryModePickUp"]},
            {"@type": "ReserveAction", "name": "Rezervovat stůl v kavárně",
             "target": {"@type": "EntryPoint", "urlTemplate": SITE + "/kavarna/#rezervace", "inLanguage": "cs"},
             "result": {"@type": "FoodEstablishmentReservation", "name": "Rezervace stolu"}}],
    }


def service_node(path, name, service_type, description, **extra):
    node = {"@type": "Service", "@id": SITE + path + "#sluzba", "name": name, "serviceType": service_type,
            "description": description, "url": SITE + path, "provider": {"@id": BIZ_ID}}
    node.update(extra)
    return node


ROZVOZ_SERVICE = service_node(
    "/rozvoz-obedu/", t_seo("Rozvoz obědů zdarma"), "Rozvoz poledního menu",
    t_seo("Rozvoz poledního menu zdarma po Rousínově, do Vyškova a do obcí {obce}. "
          "Objednávky online předem, nejpozději do 9:00 daného dne, pro oblast Vyškova do 10:30.",
          obce=villages_text()),
    areaServed=cities(),
    offers={"@type": "Offer", "price": "0", "priceCurrency": "CZK",
            "description": t_seo("Rozvoz je zdarma. Platí se jídlo a menu box za 15 Kč/ks, pokud zákazník "
                                 "nemá vlastní jídlonosič.")},
    availableChannel={"@type": "ServiceChannel", "serviceUrl": ORDER,
                      "servicePhone": {"@type": "ContactPoint", "telephone": TEL2}})

DORTY_SERVICE = service_node(
    "/dorty-na-objednavku/", t_seo("Dorty na objednávku a zákusky"), "Cukrářská výroba",
    t_seo("Dorty na objednávku na narozeniny, výročí, křtiny i firemní akce a zákusky z vlastní výroby, "
          "včetně bezlepkových. Sweet bar na oslavy a svatby. Poptávka přes web nebo telefon."))

CATERING_SERVICE = service_node(
    "/catering/", t_seo("Obložené mísy, kanapky a catering na míru"), "Catering",
    t_seo("Obložené mísy salámové, sýrové i mix, kanapky v krabičkách po 15 až 50 kusech a catering na míru: "
          "teplý i studený raut na firemní poradu, školení, rodinnou oslavu, svatbu nebo firemní večírek. "
          "Teplý catering: smažené kuřecí a vepřové řízečky, mini smažené sýry, pečená vepřová žebra nebo "
          "grilované maso s přílohami, pečivem a saláty. Studený catering: chlebíčky, obložené croissanty, "
          "kanapky a obložené mísy. Na přání zapůjčíme vyhřívané gastronádoby. Catering "
          "připravujeme v Rousínově a po domluvě dovezeme do Vyškova i okolních obcí. Mísy i kanapky "
          "objednávejte nejméně 2 pracovní dny předem."),
    hasOfferCatalog={"@type": "OfferCatalog", "name": "Obložené mísy a kanapky", "itemListElement": [
        {"@type": "Offer", "name": f"{name} {w}".replace(NB, " "), "price": str(price), "priceCurrency": "CZK",
         "itemOffered": {"@type": "MenuItem", "name": f"{name} {w}".replace(NB, " ")}}
        for name, sizes in ORDER_ITEMS for w, price in sizes]})


def menu_node():
    sections = []
    for d in cooking_days():
        items = []
        if d["soup"]:
            soup, alg = d["soup"]
            item = {"@type": "MenuItem", "name": soup,
                    "description": t_seo("Polévka v ceně menu.") + (f" Alergeny: {alg}" if alg else "")}
            if gluten_free(alg):
                item["suitableForDiet"] = "https://schema.org/GlutenFreeDiet"
            items.append(item)
        for name, garnish, alg, price in d["dishes"]:
            desc = ". ".join(x for x in (garnish, f"Alergeny: {alg}" if alg else "") if x)
            item = {"@type": "MenuItem", "name": name}
            if desc:
                item["description"] = desc
            if gluten_free(alg):
                item["suitableForDiet"] = "https://schema.org/GlutenFreeDiet"
            if price:
                item["offers"] = {"@type": "Offer", "price": str(price), "priceCurrency": "CZK",
                                  "validFrom": d["date"], "validThrough": d["date"]}
            items.append(item)
        sections.append({"@type": "MenuSection",
                         "name": f"{d['name']} {plain(dm(d['date']))} {d['date'][:4]}",
                         "hasMenuItem": items})
    weeks = " a ".join(f"{w['week']}. týden ({plain(w['label'])})" for w in WEEKS)
    node = {"@type": "Menu", "@id": SITE + "/obedove-menu/#menu",
            "name": "Polední menu Cafe Moya" + (f", {weeks}" if weeks else ""),
            "description": t_seo("Polední menu ve všední dny od 11 do 14 h: polévka a pět hlavních jídel, "
                                 "polévka je v ceně.") + " " + GLUTEN_TEXT,
            "inLanguage": "cs", "mainEntityOfPage": {"@id": SITE + "/obedove-menu/#stranka"}}
    if sections:
        node["hasMenuSection"] = sections
    return node


def website_node():
    return {"@type": "WebSite", "@id": WEB_ID, "url": SITE + "/", "name": "Cafe Moya", "inLanguage": "cs",
            "publisher": {"@id": BIZ_ID}}


def page_node(p):
    url = SITE + p["path"]
    base = p.get("page_type", "WebPage")
    node = {"@type": [base, "FAQPage"] if p.get("faq") else base, "@id": url + "#stranka", "url": url,
            "name": p["title"], "description": p["desc"], "inLanguage": "cs",
            "isPartOf": {"@id": WEB_ID}, "about": {"@id": BIZ_ID}}
    if p.get("image"):
        node["primaryImageOfPage"] = {"@type": "ImageObject", "url": SITE + p["image"]}
    if p.get("crumb"):
        node["breadcrumb"] = {"@id": url + "#drobecky"}
    if p.get("faq"):
        node["mainEntity"] = [{"@type": "Question", "name": q,
                               "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in p["faq"]]
    return node


def crumbs_node(p):
    url = SITE + p["path"]
    return {"@type": "BreadcrumbList", "@id": url + "#drobecky", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": t("Úvod"), "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": p["crumb"], "item": url}]}


def graph(p):
    nodes = [website_node(), business_node(), page_node(p)]
    if p.get("crumb"):
        nodes.append(crumbs_node(p))
    nodes += p.get("nodes", [])
    return {"@context": "https://schema.org", "@graph": nodes}

# ---------------------------------------------------------------- seznam stránek
PAGES = [
    dict(path="/", title=t("Cafe Moya Rousínov – kavárna, cukrárna a obědy s rozvozem"),
         desc=t("Rodinná kavárna a cukrárna na Sušilově náměstí v Rousínově u Vyškova. Dorty na objednávku, "
                "zákusky, obložené mísy a polední menu s rozvozem zdarma."),
         body=HOME, faq=FAQ_HOME, image="/assets/foto/uvod-kava-1000.webp"),
    dict(path="/obedove-menu/", title=t("Obědové menu Rousínov – denní menu na celý týden | Cafe Moya"),
         desc=plain(t("Polední menu Cafe Moya v Rousínově: polévka a pět jídel od {cena}, výdej Po–Pá "
                      "11–14 h. Rozvoz zdarma do Rousínova, Vyškova a okolních obcí.", cena=kc(LUNCH_MIN))),
         body=MENU_PAGE, crumb=t("Polední menu"), faq=FAQ_MENU, nodes=[menu_node()]),
    dict(path="/rozvoz-obedu/", title=t("Rozvoz obědů zdarma – Rousínov, Vyškov a okolí | Cafe Moya"),
         desc=t("Rozvážíme polední menu zdarma po Rousínově, do Vyškova, Pozořic, Holubic a dalších obcí. "
                "Objednávky online do 9:00, pro Vyškov do 10:30."),
         body=ROZVOZ_PAGE, crumb=t("Rozvoz obědů"), faq=FAQ_ROZVOZ, nodes=[ROZVOZ_SERVICE]),
    dict(path="/dorty-na-objednavku/", title=t("Dorty na objednávku Rousínov u Vyškova – cukrárna Cafe Moya"),
         desc=t("Dorty na objednávku na narozeniny, výročí, křtiny i firemní akce a zákusky z vlastní výroby. "
                "Cukrárna Cafe Moya na Sušilově náměstí v Rousínově."),
         body=DORTY_PAGE, crumb=t("Dorty a zákusky"), faq=FAQ_DORTY, nodes=[DORTY_SERVICE],
         image="/assets/foto/dort-na-objednavku-1200.webp"),
    dict(path="/catering/", title=t("Obložené mísy a catering – Rousínov u Vyškova | Cafe Moya"),
         desc=plain(t("Obložené mísy od {cena} za kilogram, kanapky v krabičkách od {cena_kanapky} a catering "
                      "na míru – teplý i studený raut. Rousínov, Vyškov a okolí.",
                      cena=kc(PLATTER_MIN), cena_kanapky=kc(CANAPE_MIN))),
         body=CATERING_PAGE, crumb=t("Catering"), faq=FAQ_CATERING, nodes=[CATERING_SERVICE],
         image="/assets/foto/chlebicky-pohosteni-1200.webp"),
    dict(path="/kavarna/", title=t("Kavárna Rousínov – káva, zákusky a snídaně | Cafe Moya"),
         desc=t("Rodinná kavárna na Sušilově náměstí v Rousínově. Káva, domácí zákusky, snídaně, víno a koktejly. "
                "Zahrádka, Wi-Fi, pejsci vítáni, parkování před kavárnou."),
         body=KAVARNA_PAGE, crumb=t("Kavárna"), faq=FAQ_KAVARNA, image="/assets/foto/kavarna-interier-1200.webp"),
    dict(path="/kontakt/", title=t("Kontakt a otevírací doba – Cafe Moya Rousínov"),
         desc=t("Cafe Moya, Sušilovo náměstí 61/39, Rousínov. Otevřeno Po–Pá 8–19 h, So–Ne 9–19 h. "
                "Parkování přímo před kavárnou, hodina zdarma. Telefon 605 226 781."),
         body=KONTAKT_PAGE, crumb=t("Kontakt"), page_type="ContactPage",
         image="/assets/foto/kontakt-vchod-kavarna-800.webp"),
    dict(path="/ochrana-osobnich-udaju/", title=t("Ochrana osobních údajů | Cafe Moya"),
         desc=t("Jak Cafe Moya nakládá s osobními údaji, které nám pošlete přes formuláře na webu."),
         body=PRIVACY_PAGE, crumb=t("Ochrana osobních údajů"), sitemap=False),
]
NOT_FOUND = dict(path="/404.html", title=t("Stránka nenalezena | Cafe Moya"),
                 desc=t("Tuto stránku jsme nenašli."), body=NOTFOUND_PAGE, noindex=True)

# Hlášky, které ukazuje site.js (polední blok, odeslání formuláře). V site.js zůstávají původní
# znění; opravené se do zveřejněného souboru doplní při sestavení.
JS_TEXTS = {x: t(x) for x in (
    "Dnes v poledne", "Zítra vaříme", "Děkujeme, máme to. Brzy se vám ozveme.",
    "Odeslání se nepovedlo. Zavolejte nám prosím na 605 226 781.",
    "Otevřeli jsme vám e-mail s vyplněnými údaji. Stačí ho odeslat.", "Zpráva z webu")}


def site_js():
    js = (SRC / "site.js").read_text(encoding="utf-8")
    for orig, new in JS_TEXTS.items():
        if new != orig:
            js = js.replace(f"'{orig}'", json.dumps(new, ensure_ascii=False))
    return js

# ---------------------------------------------------------------- sestavení dokumentů
FONT_FACES = """/* Písma Comfortaa a Nunito Sans (SIL Open Font License), uložená přímo na webu */
@font-face { font-family: 'Comfortaa'; font-style: normal; font-display: swap; font-weight: 300 700; src: url(/assets/fonts/comfortaa-latin-ext-wght-normal.woff2) format('woff2'); unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF; }
@font-face { font-family: 'Comfortaa'; font-style: normal; font-display: swap; font-weight: 300 700; src: url(/assets/fonts/comfortaa-latin-wght-normal.woff2) format('woff2'); unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }
@font-face { font-family: 'Nunito Sans'; font-style: normal; font-display: swap; font-weight: 200 1000; src: url(/assets/fonts/nunito-sans-latin-ext-wght-normal.woff2) format('woff2'); unicode-range: U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF; }
@font-face { font-family: 'Nunito Sans'; font-style: normal; font-display: swap; font-weight: 200 1000; src: url(/assets/fonts/nunito-sans-latin-wght-normal.woff2) format('woff2'); unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD; }

"""


def ld_scripts(objs):
    out = []
    for o in objs:
        s = json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        out.append(f'<script type="application/ld+json">{s}</script>')
    return "\n".join(out)


def document(p, ver):
    url = SITE + p["path"]
    meta_index = ('<meta name="robots" content="noindex">' if p.get("noindex") else
                  f'<link rel="canonical" href="{url}">\n<meta name="robots" content="max-image-preview:large">')
    return f'''<!doctype html>
<html lang="cs" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(p["title"])}</title>
<meta name="description" content="{esc(p["desc"])}">
{meta_index}
<meta property="og:type" content="website">
<meta property="og:locale" content="cs_CZ">
<meta property="og:site_name" content="Cafe Moya">
<meta property="og:title" content="{esc(p["title"])}">
<meta property="og:description" content="{esc(p["desc"])}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}/assets/og-image.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#000000">
<link rel="icon" href="/assets/favicon-48.png" sizes="48x48" type="image/png">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/comfortaa-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/nunito-sans-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/styles.css?v={ver}">
<script>document.documentElement.className = "js";</script>
{"" if p.get("noindex") else ld_scripts([graph(p)])}
</head>
<body>
{vlnka(header(p["path"]))}
<main id="obsah">
{vlnka(p["body"])}
</main>
{vlnka(footer())}
{vlnka(CONSENT_BAR)}
{JANA_HTML}
<script src="/assets/site.js?v={ver}" defer></script>
<script src="/assets/jana.js?v={ver}" defer></script>
<script src="/assets/vanoce.js?v={ver}" defer></script>
{CF_BEACON}</body>
</html>
'''


def rewrite_for_preview(text):
    def repl(m):
        href = m.group(1)
        if "#" in href:
            return 'href="#' + href.split("#", 1)[1] + '"'
        return 'href="#' + href + '"'
    return re.sub(r'href="(/[^"]*)"', repl, text)


def inline_images(text):
    """Pro jednosouborový náhled: fotky z /assets vložit přímo do HTML."""
    import base64
    text = re.sub(r'\s(?:srcset|sizes)="[^"]*"', "", text)
    def repl(m):
        data = (SRC / "assets" / m.group(1)).read_bytes()
        ext = m.group(1).rsplit(".", 1)[1]
        mime = {"webp": "image/webp", "jpg": "image/jpeg", "png": "image/png", "svg": "image/svg+xml"}[ext]
        return 'src="data:' + mime + ';base64,' + base64.b64encode(data).decode("ascii") + '"'
    return re.sub(r'src="/assets/([^"]+\.(?:webp|jpg|png|svg))"', repl, text)


def preview_map(text):
    note = ('<div class="map-preview">' + PIN + '<p><b>Sušilovo náměstí 61/39, Rousínov</b></p>'
            '<p>Tady bude mapa OpenStreetMap. V náhledu se nenačte, na webu ano.</p></div>')
    return re.sub(r"<iframe[^>]*></iframe>", note, text)


def jana_sources():
    """Pro jednosouborový náhled: obrázky Jáni jako data: adresy."""
    import base64
    return {k: "data:image/webp;base64," + base64.b64encode((SRC / "assets" / "foto" / f"jana-{k}.webp").read_bytes()).decode("ascii")
            for p in ("zaklad", "mava1", "mava2", "premysli") for k in (p, f"cela-{p}")}


def pernicek_source():
    """Pro jednosouborový náhled: vánočního perníčka (vanoce.js) jako data: adresu."""
    import base64
    return "data:image/webp;base64," + base64.b64encode((SRC / "assets" / "foto" / "pernicek-cepice.webp").read_bytes()).decode("ascii")


def preview_document(css, js, router, jana="", vanoce=""):
    fonts = ("https://fonts.googleapis.com/css2?family=Comfortaa:wght@400;700"
             "&family=Nunito+Sans:wght@400;600;700;800&display=swap").replace("&", "&amp;")
    pages = []
    for p in PAGES:
        hidden = "" if p["path"] == "/" else " hidden"
        pages.append(f'<div class="page" data-route="{p["path"]}" data-title="{esc(p["title"])}"{hidden}>\n'
                     f'{vlnka(rewrite_for_preview(preview_map(inline_images(p["body"]))))}\n</div>')
    return f'''<!doctype html>
<html lang="cs" class="js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(PAGES[0]["title"])}</title>
<link rel="stylesheet" href="{fonts}">
<style>
{css}
.page[hidden] {{ display: none; }}
.sim {{ position: fixed; left: 16px; bottom: calc(16px + env(safe-area-inset-bottom, 0px)); z-index: 30; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; max-width: calc(100% - 32px); padding: 10px 12px; border: 2px solid var(--gold); border-radius: 16px; background: #000; color: #fff; font-size: 14px; box-shadow: 0 6px 24px rgba(0, 0, 0, .35); }}
.sim span {{ margin-right: 4px; font-weight: 800; }}
.sim button {{ min-height: 40px; padding: 0 14px; border: 2px solid #fff; border-radius: 999px; background: transparent; color: #fff; font: inherit; font-weight: 700; cursor: pointer; }}
.sim button[aria-pressed="true"] {{ background: var(--gold); border-color: var(--gold); color: #000; }}
</style>
</head>
<body>
{vlnka(rewrite_for_preview(inline_images(header(None))))}
<main id="obsah">
{"".join(pages)}
</main>
{vlnka(rewrite_for_preview(inline_images(footer())))}
{vlnka(rewrite_for_preview(CONSENT_BAR))}
{JANA_HTML}
<script>window.MOYA_PREVIEW = true; window.MOYA_JANA_SRC = {json.dumps(jana_sources())}; window.MOYA_PERNICEK = {json.dumps(pernicek_source())};</script>
<script>
{js}
</script>
<script>
{jana}
</script>
<script>
{vanoce}
</script>
<script>
{router}
</script>
</body>
</html>
'''

# ---------------------------------------------------------------- doplňkové soubory
# Staré adresy webu z inPage (podle jeho sitemap.xml, 12/2026) → nové stránky, trvale (301).
OLD_URLS = [
    # polední menu a rozvoz
    ("inpage/poledni-menu", "/obedove-menu/"), ("inpage/poledni-menu-old", "/obedove-menu/"),
    ("inpage/jak-u-nas-rozvoz-funguje", "/rozvoz-obedu/"),
    ("inpage/potvrzeni-objednavky-rozvozu", "/rozvoz-obedu/"),
    ("inpage/obedove-menu-pro-firemni-zakazniky", "/rozvoz-obedu/"),   # až bude stránka Obědy pro firmy, přesměrovat na ni
    # catering
    ("inpage/oblozene-misy", "/catering/"), ("inpage/silvestrovske-oslavy", "/catering/"),
    ("inpage/silvestr-2022", "/catering/"), ("inpage/chlebicky-new", "/catering/"),
    ("inpage/mini-chlebicky", "/catering/"),
    ("fotogalerie/oblozene-misy", "/catering/"), ("fotogalerie/chlebicky", "/catering/"),
    # cukrárna a kavárna
    ("inpage/vanocni-cukrovi", "/dorty-na-objednavku/"),
    ("inpage/kavarna", "/kavarna/"), ("fotogalerie/snidane", "/kavarna/"),
    # kontakt
    ("inpage/kontakt", "/kontakt/"), ("kontaktovat", "/kontakt/"),
    ("inpage/text-pred-kontaktni-formular", "/kontakt/"),
    # úvod a pomocné stránky inPage
    ("inpage/uvod-352", "/"), ("inpage/nabidka-prace", "/"),
    ("mapa-webu", "/"), ("vyhledavani", "/"), ("stahnout", "/"), ("fotogalerie", "/"),
]
# Cokoli dalšího pod těmito složkami (akce, galerie, šablona e-shopu…) → úvodní stránka
OLD_PREFIXES = ["inpage", "fotogalerie", "kategorie"]


def htaccess():
    rules = "\n".join(f"RewriteRule ^{old}/?$ {new} [R=301,L]" for old, new in OLD_URLS)
    prefixes = "|".join(OLD_PREFIXES)
    return f"""# Cafe Moya – nastavení pro hostingy s Apache (Wedos, Forpsi, Active24 a další)
RewriteEngine On

# Vždy https://www.cafemoya.cz
RewriteCond %{{HTTPS}} !=on [OR]
RewriteCond %{{HTTP_HOST}} !^www\\.cafemoya\\.cz$ [NC]
RewriteRule ^ https://www.cafemoya.cz%{{REQUEST_URI}} [R=301,L]

# Staré adresy z inPage přesměrovat na nové stránky
{rules}
RewriteRule ^({prefixes})(/|$) / [R=301,L]

ErrorDocument 404 /404.html

<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/html "access plus 0 seconds"
  ExpiresByType text/css "access plus 1 year"
  ExpiresByType application/javascript "access plus 1 year"
  ExpiresByType font/woff2 "access plus 1 year"
  ExpiresByType image/svg+xml "access plus 1 year"
  ExpiresByType image/jpeg "access plus 1 month"
  ExpiresByType image/png "access plus 1 month"
  ExpiresByType image/webp "access plus 1 month"
</IfModule>

<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/css application/javascript image/svg+xml application/xml text/plain
</IfModule>
"""


def redirects():
    """_redirects pro Cloudflare (Workers i Pages): nejdřív přesné adresy (s lomítkem na konci i bez), pak složky."""
    lines = [f"/{old}{end}  {new}  301" for old, new in OLD_URLS for end in ("/", "")]
    lines += [f"/{prefix}/*  /  301" for prefix in OLD_PREFIXES]
    return "# Staré adresy webu z inPage → nové stránky (301 = trvale)\n" + "\n".join(lines) + "\n"


def sitemap():
    urls = "".join(f"  <url><loc>{SITE}{p['path']}</loc><lastmod>{UPDATED}</lastmod></url>\n"
                   for p in PAGES if p.get("sitemap", True))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n')


ROBOTS = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"


def llms_menu():
    """Aktuální polední menu v textu, aby AI asistenti uměli odpovědět, co se kdy vaří."""
    out = []
    for w in WEEKS:
        out += [f"Polední menu, {w['week']}. týden ({plain(w['label'])}); polévka je v ceně menu, "
                "čísla v závorkách jsou alergeny, „bez lepku“ znamená jídlo bez alergenu 1:", ""]
        for d in w["days"]:
            head = f"- {d['name']} {plain(dm(d['date']))}: "
            if d["closed"]:
                out.append(head + d["closed"])
                continue
            parts = []
            if d["soup"]:
                soup, alg = d["soup"]
                label = soup[0].lower() + soup[1:]
                label = label if "polévk" in label else "polévka " + label
                parts.append(label + (f" ({alg})" if alg else "") + (" – bez lepku" if gluten_free(alg) else ""))
            for i, (name, garnish, alg, price) in enumerate(d["dishes"], 1):
                parts.append(f"{i}. {name}" + (f", {garnish}" if garnish else "")
                             + (f" ({alg})" if alg else "") + (" – bez lepku" if gluten_free(alg) else "")
                             + (f" {plain(kc(price))}" if price else ""))
            out.append(head + ("; ".join(parts) if parts else "menu doplníme"))
        out.append("")
    return out


def llms_txt():
    """Souhrn webu v Markdownu podle návrhu llmstxt.org pro AI asistenty a agenty."""
    pages = [("/obedove-menu/", "Polední menu", "menu na celý týden s cenami a alergeny"),
             ("/rozvoz-obedu/", "Rozvoz obědů", "rozvoz zdarma, obce, časy rozvozu a uzávěrky objednávek"),
             ("/dorty-na-objednavku/", "Dorty a zákusky", "dorty na objednávku, zákusky z vitríny a poptávkový formulář"),
             ("/catering/", "Catering", "obložené mísy, kanapky v krabičkách, catering na míru, ceníky "
              "a formuláře pro objednávku i poptávku"),
             ("/kavarna/", "Kavárna", "nabídka kavárny, zahrádka a rezervace stolu"),
             ("/kontakt/", "Kontakt", "adresa, otevírací doba, telefony a mapa")]
    platters = "; ".join(f"{name} " + ", ".join(f"{w} {plain(kc(p))}" for w, p in sizes) for name, sizes in PLATTERS)
    canapes = ", ".join(f"{n} ks {plain(kc(p))} (pro {people} osob)" for n, p, people, *_ in CANAPE_BOXES)
    lines = [
        "# Cafe Moya", "",
        f"> {BUSINESS_DESC}", "",
        f"Údaje platí k {TODAY.day}. {TODAY.month}. {TODAY.year}. Aktuální stav je vždy na stránkách níže.", "",
        "- Adresa: Sušilovo náměstí 61/39, 683 01 Rousínov (okres Vyškov, Jihomoravský kraj)",
        "- Otevírací doba kavárny: pondělí až pátek 8:00–19:00, sobota a neděle 9:00–19:00",
        *svatky_llms(),
        f"- Polední menu: pondělí až pátek 11:00–14:00, polévka a pět hlavních jídel, polévka je v ceně; "
        f"v aktuálním menu {plain(lunch_price_text())}",
        f"- Rozvoz obědů: zdarma po Rousínově, do Vyškova a do obcí {villages_text()}; objednávky online předem, "
        f"nejpozději do 9:00 daného dne, pro oblast Vyškova do 10:30, později telefonicky na +420 {TEL2_H}; "
        f"obědy balíme do menu boxů za 15 Kč/ks, nebo zdarma do vlastních čistých jídlonosičů "
        f"(při předání se vymění kus za kus s kurýrem)",
        f"- Online objednávka obědů: {ORDER}",
        f"- Obložené mísy: {platters}; kilogram obvykle stačí pro 5–6 osob; objednávky nejméně 2 pracovní dny předem",
        f"- Kanapky v krabičkách: {canapes}; mix šunkových, sýrových i sezónních kanapek; "
        f"objednávky nejméně 2 pracovní dny předem",
        "- Catering na míru: teplý i studený raut podle přání zákazníka, od firemní porady po rodinnou oslavu "
        "nebo svatbu; teplý catering (smažené řízečky, mini smažené sýry, pečená žebra, grilované maso s přílohami "
        "a saláty), studený catering (chlebíčky, obložené croissanty, kanapky, mísy) a zákusky z vlastní cukrářské výroby; na přání "
        "zapůjčíme vyhřívané gastronádoby; po domluvě dovezeme do Vyškova a okolních obcí; poptávka přes web "
        "nebo telefon",
        "- Dorty na objednávku: na narozeniny, výročí, křtiny i firemní akce; poptávka přes web nebo telefon",
        "- Sweet bar na oslavy a svatby: dorty a zákusky z vlastní cukrářské výroby (minizákusky, větrníky, "
        "cheesecaky), na přání i bezlepkové; poptávka přes web nebo telefon",
        "- Bezlepkové zákusky: ve vitríně v kavárně, označené zelenou kartičkou",
        "- Platba: kartou, elektronickými stravenkami Pluxee (dříve Sodexo) a papírovými stravenkami "
        "Ticket Restaurant a Chèque Déjeuner",
        f"- Provozovatel: {OPERATOR}, IČO {OPERATOR_ICO}, DIČ {OPERATOR_DIC}, sídlo {OPERATOR_SEAT}",
        "- Parkování: přímo před kavárnou na Sušilově náměstí, hodina parkování zdarma",
        "- Vybavení: bezbariérový přístup, Wi-Fi pro hosty, pejsci vítáni, venkovní zahrádka",
        f"- Bezlepková jídla: {GLUTEN_TEXT[0].lower() + GLUTEN_TEXT[1:]}",
        f"- Rezervace stolu: formulář na {SITE}/kavarna/#rezervace nebo telefon",
        f"- Telefon: +420 {TEL_H} (kavárna, dorty, catering), +420 {TEL2_H} (rozvoz obědů po 9:00)",
        f"- E-mail: {EMAIL}", ""]
    lines += llms_menu()
    lines += ["## Stránky", ""]
    lines += [f"- [{title}]({SITE}{path}): {desc}" for path, title, desc in pages]
    lines += ["", "## Optional", "",
              f"- [Ochrana osobních údajů]({SITE}/ochrana-osobnich-udaju/): jak zpracováváme údaje z formulářů",
              f"- [Facebook]({FACEBOOK}): novinky z kavárny",
              f"- [Instagram]({INSTAGRAM}): fotky z kavárny a cukrárny",
              f"- [E-jídelníček na Facebooku]({EJIDELNICEK}): týdenní jídelníček a každý den fotky jídel "
              "z poledního menu",
              f"- [Firmy.cz]({FIRMY}): profil kavárny", ""]
    return "\n".join(lines)

def out_path(path):
    if path == "/":
        return DIST / "index.html"
    if path.endswith(".html"):
        return DIST / path.lstrip("/")
    return DIST / path.strip("/") / "index.html"


def build(preview=False):
    css = (SRC / "styles.css").read_text(encoding="utf-8")
    js = site_js()
    jana = (SRC / "jana.js").read_text(encoding="utf-8")
    vanoce = (SRC / "vanoce.js").read_text(encoding="utf-8")
    ver = hashlib.md5((css + js + jana + vanoce).encode("utf-8")).hexdigest()[:8]

    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(SRC / "assets", DIST / "assets")
    (DIST / "assets" / "styles.css").write_text(FONT_FACES + css, encoding="utf-8")
    (DIST / "assets" / "site.js").write_text(js, encoding="utf-8")
    (DIST / "assets" / "jana.js").write_text(jana, encoding="utf-8")
    (DIST / "assets" / "vanoce.js").write_text(vanoce, encoding="utf-8")

    for p in PAGES + [NOT_FOUND]:
        target = out_path(p["path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(document(p, ver), encoding="utf-8")

    (DIST / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (DIST / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    (DIST / "llms.txt").write_text(llms_txt(), encoding="utf-8")
    (DIST / ".htaccess").write_text(htaccess(), encoding="utf-8")
    (DIST / "_redirects").write_text(redirects(), encoding="utf-8")
    (DIST / ".assetsignore").write_text(".htaccess\n*.xlsx\n", encoding="utf-8")   # na web nepatří

    if preview:
        router = (SRC / "preview.js").read_text(encoding="utf-8")
        (ROOT / "preview.html").write_text(preview_document(css, js, router, jana, vanoce), encoding="utf-8")

    forms = "Web3Forms" if WEB3FORMS_KEY else "e-mail (bez klíče Web3Forms)"
    if TEXTS_SOURCE:
        print(f"Opravy textů: {len(CORRECTIONS)} ze souboru {TEXTS_SOURCE}")
        lost = [k for k in CORRECTIONS if k not in REGISTRY]
        if lost:                # původní text se mezitím v build.py změnil, oprava nemá kam
            print(f"VAROVÁNÍ: {len(lost)} oprav nemá na webu svůj původní text, např. „{lost[0][:60]}“.")
    menu = ", ".join(f"{w['week']}. týden ze souboru {w['source']}" for w in WEEKS) or "žádná tabulka s menu"
    print(f"Hotovo: {len(PAGES) + 1} stránek ve složce dist, verze {ver}, formuláře: {forms}")
    print(f"Polední menu: {menu}")


if __name__ == "__main__":
    build(preview="--nahled" in sys.argv)
