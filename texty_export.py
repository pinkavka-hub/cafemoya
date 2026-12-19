#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cafe Moya – export všech textů webu do Excelu (k opravě a zpětnému nahrání).

Použití:   python3 texty_export.py [soubor.xlsx]      výchozí název: texty-webu.xlsx

Tabulka je seřazená po stránkách v pořadí, v jakém texty na webu jdou. Opravuje se sloupec
„Text na webu“; podle sloupce „Původní text“ pak build.py pozná, který text se má změnit.
Když už je v repozitáři opravená tabulka, export ukáže texty i s jejími opravami.
Potřebuje knihovnu openpyxl (na Cloudflaru se nespouští, tam stačí build.py).
"""
import contextlib
import html
import importlib.util
import io
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

HERE = Path(__file__).resolve().parent
PAGES = [("/", "index.html", "Úvodní stránka"), ("/obedove-menu/", "obedove-menu/index.html", "Polední menu"),
         ("/rozvoz-obedu/", "rozvoz-obedu/index.html", "Rozvoz obědů"),
         ("/dorty-na-objednavku/", "dorty-na-objednavku/index.html", "Dorty a zákusky"),
         ("/catering/", "catering/index.html", "Catering"), ("/kavarna/", "kavarna/index.html", "Kavárna"),
         ("/kontakt/", "kontakt/index.html", "Kontakt"),
         ("/ochrana-osobnich-udaju/", "ochrana-osobnich-udaju/index.html", "Ochrana osobních údajů"),
         ("/404.html", "404.html", "Stránka nenalezena")]
ALL_PAGES, JS_GROUP, SEO_GROUP = "Všechny stránky", "Hlášky na webu", "Jen pro Google a AI"
MENU_GROUP = "Polední menu"
SPECIAL_HINTS = {"Kolik stojí obložené mísy?": "Odpověď skládá web sám z ceníku mís. Změnu cen mi prosím napište.",
                 "Kolik stojí kanapky a pro kolik lidí stačí?":
                     "Odpověď skládá web sám z ceníku kanapek. Změnu cen nebo velikostí krabiček mi prosím napište.",
                 "[Sem vložíme celý nápojový lístek s cenami.]":
                     "Celý nápojový lístek mi prosím pošlete, udělám z něj přehlednou část stránky."}
PLACEHOLDER_INFO = {"cena": "cena z ceníku", "ceny": "ceny z aktuálního poledního menu",
                    "telefon": "telefonní číslo", "obce": "obce, kam vozíme",
                    "objednavky": "adresa online objednávek", "ejidelnicek": "adresa e-jídelníčku na Facebooku", "datum": "poslední den týdne v menu",
                    "nazev": "název polévky z menu", "tyden": "číslo týdne z menu",
                    "cena_kanapky": "nejnižší cena krabičky kanapek", "pocet": "počet kanapek v krabičce",
                    "osoby": "pro kolik osob krabička stačí", "druhy": "počet druhů kanapek",
                    "kusy": "kusů od každého druhu"}
JS_KINDS = {"Dnes v poledne": "Štítek nad dnešním menu na úvodní stránce",
            "Zítra vaříme": "Štítek nad zítřejším menu na úvodní stránce",
            "Zpráva z webu": "Předmět e-mailu, když formulář nemá vlastní"}


def load_build():
    spec = importlib.util.spec_from_file_location("moya_build", HERE / "build.py")
    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(module)
        module.build()
    return module


class Blocks(HTMLParser):
    """Projde stránku a posbírá textové bloky (nadpis, odstavec, tlačítko…) s jejich okolím."""
    TAGS = {"title", "h1", "h2", "h3", "p", "li", "summary", "figcaption", "label", "option", "button",
            "dt", "dd", "a", "span", "legend"}
    VOID = {"img", "input", "meta", "link", "br", "hr", "source"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.open, self.blocks, self.skip = [], [], [], 0

    def add(self, kind, text, extra=""):
        self.blocks.append({"pos": len(self.blocks), "kind": kind, "text": text,
                            "ctx": " ".join(self.ctx()) + " " + extra})

    def ctx(self):
        out = []
        for tag, attrs in self.stack:
            out.append(tag)
            out += [f".{c}" for c in attrs.get("class", "").split()]
            if attrs.get("id"):
                out.append("#" + attrs["id"])
        return out

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("script", "style"):
            self.skip += 1
            return
        if tag == "meta" and a.get("name") == "description":
            self.add("meta-desc", a.get("content", ""))
        if tag == "img" and a.get("alt"):
            self.add("img-alt", a["alt"])
        if a.get("placeholder"):
            self.add("placeholder", a["placeholder"])
        if tag == "form" and a.get("data-subject"):
            self.add("subject", a["data-subject"])
        if "data-platter-picker" in a:          # texty, které výběr mís ukazuje až při vyplňování
            for attr in ("data-label", "data-total", "data-required"):
                if a.get(attr):
                    self.add("picker-" + attr[5:], a[attr])
        if tag == "a" and a.get("href", "").startswith("mailto:") and "subject=" in a["href"]:
            self.add("subject", parse_qs(urlparse(a["href"]).query).get("subject", [""])[0])
        if tag in self.VOID:
            return
        self.stack.append((tag, a))
        if tag in self.TAGS:
            self.open.append({"tag": tag, "attrs": a, "ctx": " ".join(self.ctx()), "parts": [],
                              "pos": len(self.blocks), "anc": [t for t, _ in self.stack[:-1]]})
            self.blocks.append(None)        # místo v pořadí, vyplní se po uzavření

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip -= 1
            return
        if tag in self.VOID:
            return
        while self.stack:
            t, _ = self.stack.pop()
            if self.open and self.open[-1]["tag"] == t and len(self.open) and t in self.TAGS:
                o = self.open.pop()
                cls = o["attrs"].get("class", "")
                self.blocks[o["pos"]] = {"pos": o["pos"], "kind": t, "cls": cls, "attrs": o["attrs"],
                                         "text": "".join(o["parts"]), "ctx": o["ctx"], "anc": o["anc"]}
            if t == tag:
                break

    def handle_data(self, data):
        if not self.skip:
            for o in self.open:
                o["parts"].append(data)


def kind_of(block):
    k, ctx, cls = block["kind"], block.get("ctx", ""), block.get("cls", "")
    if k == "title":
        return "Titulek ve vyhledávači (Google)"
    if k == "meta-desc":
        return "Popis ve vyhledávači (Google)"
    if k == "img-alt":
        return "Popis fotky (čte ho Google a nevidomí)"
    if k == "placeholder":
        return "Nápověda v prázdném poli formuláře"
    if k == "subject":
        return "Předmět e-mailu, který vám z webu přijde"
    if k == "picker-label":
        return "Popisek objednaných mís a kanapek v e-mailu"
    if k == "picker-total":
        return "Slovo před cenou celkem ve výběru mís a kanapek"
    if k == "picker-required":
        return "Upozornění, když není vybraná žádná mísa ani krabička kanapek"
    if k == "legend":
        return "Nadpis výběru ve formuláři"
    if "picker-name" in cls:
        return "Název mísy nebo krabičky ve formuláři"
    if "picker-sum" in cls:
        return "Souhrn výběru mís a kanapek ve formuláři"
    if ".crumbs" in ctx:
        return "Drobečková navigace"
    if "#hlavni-menu" in ctx:
        return "Tlačítko v hlavním menu" if "btn" in cls else "Položka hlavního menu"
    if ".site-footer" in ctx:
        return "Nadpis v patičce" if k == "h2" else ("Text v patičce" if k == "p" else "Odkaz v patičce")
    if k == "a" and "skip" in cls:
        return "Odkaz pro ovládání klávesnicí"
    if k == "button":
        return "Tlačítko menu na mobilu" if "nav-toggle" in ctx else "Tlačítko odeslání formuláře"
    if k == "a" and "btn" in cls:
        return "Tlačítko"
    if ".map-links" in ctx:
        return "Odkaz pod mapou"
    if k == "summary":
        return "Otázka v častých dotazech"
    if "details" in ctx.split() and k == "p":
        return "Odpověď v častých dotazech"
    if k == "h1":
        return "Hlavní nadpis stránky"
    if k == "h2":
        return "Nadpis sekce"
    if k == "h3":
        if ".platter" in ctx:
            return "Název mísy"
        if ".box" in ctx:
            return "Velikost krabičky kanapek"
        return "Druh cateringu na kartě rozcestníku" if ".kind" in ctx else "Podnadpis"
    if k == "label":
        return "Název pole ve formuláři"
    if k == "option":
        return "Možnost výběru ve formuláři"
    if k == "figcaption":
        return "Popisek pod fotkou"
    if ".facts" in ctx:
        return "Štítek pod úvodním textem – " + ("popisek" if k == "dt" else "údaj")
    if k == "dt":
        if block.get("contact"):
            return "Popisek u telefonu a e-mailu"
        return "Řádek otevírací doby" if ".hours" in ctx else "Popisek"
    if ".consent" in ctx:
        return "Lišta se souhlasem s měřením návštěvnosti"
    if ".gf-legend" in ctx:
        return "Vysvětlivka k ikonce bez lepku v poledním menu"
    if ".fb-box" in ctx:
        return "Text v rámečku s náhledem e-jídelníčku z Facebooku"
    if ".kind" in ctx:
        return "Údaj na kartě druhu cateringu" if k == "li" else "Text na kartě druhu cateringu"
    if ".box" in ctx:
        return "Text na kartě krabičky kanapek"
    if ".perks" in ctx:
        return "Položka seznamu Catering na míru" if "#catering-na-miru" in ctx else "Položka seznamu Dobré vědět"
    if ".allergens" in ctx:
        return "Alergen v seznamu"
    if ".price-list" in ctx:
        return "Nápoj v nabídce K menu"
    if "today-badge" in cls:
        return "Štítek u dnešního dne"
    if ".menu-list" in ctx or "data-when" in block.get("attrs", {}):
        return "Text v poledním menu"
    if "menu-note" in cls:
        return "Poznámka u poledního menu"
    if "form-note" in cls:
        return "Poznámka pod formulářem"
    if "lead" in cls:
        return "Úvodní text pod nadpisem"
    if "hero-note" in cls:
        return "Poznámka pod tlačítky"
    if "note-box" in cls:
        return "Zvýrazněná poznámka"
    return "Text"


def page_blocks(b, file):
    parser = Blocks()
    parser.feed((b.DIST / file).read_text(encoding="utf-8"))
    items = [x for x in parser.blocks if x]
    for i, x in enumerate(items):
        x["norm"] = b.norm_text(html.unescape(x["text"]))
        if x["kind"] in ("title", "meta-desc"):
            x["pos"] += 100000                  # titulek a popis pro Google až na konec stránky
        if x["kind"] == "dt":                   # popisek, za kterým je telefon nebo e-mail
            for y in items[i + 1:i + 4]:
                if y["kind"] == "dt":
                    break
                if y["kind"] == "a" and y.get("attrs", {}).get("href", "").startswith(("tel:", "mailto:")):
                    x["contact"] = True
    # odkaz uprostřed odstavce nebo odpovědi není samostatný text (je součástí odstavce)
    # a časy či telefony v přehledu otevírací doby jsou údaje, ne texty z tabulky
    return [x for x in items if not (x["kind"] == "a" and {"p", "summary"} & set(x.get("anc", [])))
            and not (x["kind"] == "dd" and ".hours" in x.get("ctx", ""))]


def collect(b):
    """Pro každý text webu: skupina (stránka), pořadí, typ místa a kde všude se ještě používá."""
    blocks = {name: page_blocks(b, file) for _, file, name in PAGES}
    js = set(b.JS_TEXTS)
    shown_of = {key: b.norm_text(b.plain(b.t(e["text"], **e["values"]))) for key, e in b.REGISTRY.items()}
    same, owned = {}, set(shown_of.values())
    for key, shown in shown_of.items():
        same.setdefault(shown, []).append(key)
    rows = []
    for order, (key, e) in enumerate(b.REGISTRY.items()):
        shown, seo = shown_of[key], e.get("seo", False)
        hits = []
        # text jen pro Google, který jen náhodou zní jako nápis na stránce, k nápisu nepatří
        if e["text"] not in js and not (seo and any(not b.REGISTRY[k].get("seo") for k in same[shown] if k != key)):
            hits = [(name, [x for x in blocks[name] if x["norm"] == shown]) for _, _, name in PAGES]
            hits = [(name, xs) for name, xs in hits if xs]
            # text složený s jiným (např. „Ano. “ + věta, popisek + „ *“)
            parts = [] if seo else [(name, [x for x in blocks[name] if shown in x["norm"] and x["norm"] != shown
                                            and x["norm"] not in owned
                                            and (len(shown) >= 20 or x["norm"] == shown + " *")])
                                    for _, _, name in PAGES]
            parts = [(name, xs) for name, xs in parts if xs]
            hits = hits or parts
            if hits is not parts:               # jen pro nápovědu: kde je text ještě jako součást jiného
                names_exact = {n for n, _ in hits}
                hits = hits + [(n, xs) for n, xs in parts if n not in names_exact] + \
                    [(n, xs) for n, xs in parts if n in names_exact]
        other, also = [], []
        if e["text"] in js:
            group, pos, kind = JS_GROUP, order, JS_KINDS.get(e["text"], "Hláška po odeslání formuláře")
        elif not hits:
            if seo:
                group, pos, kind = SEO_GROUP, order, "Popis pro vyhledávače a AI (na stránce není vidět)"
            else:
                group, pos, kind = MENU_GROUP, 90000 + order, "Poznámka u poledního menu (zobrazí se jen někdy)"
        else:
            names = list(dict.fromkeys(n for n, _ in hits))
            visible = [n for n in names if n != "Stránka nenalezena"]
            if len(visible) >= 6:
                group = ALL_PAGES
                rep = next((xs for n, xs in hits if n == "Kontakt"), None) or next(
                    (xs for n, xs in hits if n != PAGES[0][2]), hits[0][1])
            else:
                group, rep = names[0], hits[0][1]
                other = names[1:]
            pos, kind = rep[0]["pos"], kind_of(rep[0])
            for _, xs in hits:
                for xb in xs:
                    k2 = kind_of(xb)
                    if k2 != kind and k2 not in also:
                        also.append(k2)
        rows.append({"key": key, "orig": e["text"], "values": e["values"], "group": group, "pos": pos,
                     "kind": kind, "other": other, "also": also[:3]})
    groups = [ALL_PAGES] + [name for _, _, name in PAGES] + [JS_GROUP, SEO_GROUP]
    rows.sort(key=lambda r: (groups.index(r["group"]), r["pos"]))
    return rows, groups


def hint(b, r):
    out = []
    for name in dict.fromkeys(b.PLACEHOLDER.findall(r["orig"])):
        value = b.plain(str(r["values"].get(name, "")))
        value = value if len(value) <= 70 else value[:67] + "…"
        out.append(f"{{{name}}} doplní web ({PLACEHOLDER_INFO.get(name, 'hodnota z webu')}, teď: {value})")
    if r["kind"].startswith("Titulek ve vyhledávači"):
        out.append("Ideálně do 60 znaků, jinak ho Google zkrátí.")
    if r["kind"].startswith("Popis ve vyhledávači"):
        out.append("Ideálně 120–155 znaků.")
    if "**" in r["orig"]:
        out.append("**…** = tučně")
    if b.MD_LINK.search(r["orig"]):
        out.append("[text](adresa) = odkaz, adresu neměňte")
    if "[doplnit" in r["orig"]:
        out.append("Doplňte prosím, zatím je tu jen poznámka.")
    if r["orig"] in SPECIAL_HINTS:
        out.append(SPECIAL_HINTS[r["orig"]])
    if r["other"]:
        out.append("Stejný text je i na: " + ", ".join(r["other"]) + ".")
    if r["also"]:
        out.append("Použitý i jako: " + ", ".join(k[0].lower() + k[1:] for k in r["also"]) + ".")
    return " ".join(out)


def write(b, rows, groups, target):
    wb = Workbook()
    ws = wb.active
    ws.title = "Texty"
    arial = "Arial"
    thin = Side(style="thin", color="D9D9D9")
    border = Border(bottom=thin)
    head_fill = PatternFill("solid", fgColor="1F1F1F")
    edit_fill = PatternFill("solid", fgColor="FFF2CC")
    band = [PatternFill("solid", fgColor="FFFFFF"), PatternFill("solid", fgColor="F6F1E4")]
    wrap = Alignment(wrap_text=True, vertical="top")

    ws["A1"] = "Texty webu Cafe Moya k opravě"
    ws["A1"].font = Font(name=arial, size=14, bold=True)
    ws["A2"] = ("Opravujte jen žlutý sloupec „Text na webu“. Prázdná buňka znamená, že zůstane původní text. "
                "Části ve {složených závorkách} doplní web sám, nechte je v textu. Podrobný návod je na listu „Návod“.")
    ws["A2"].font = Font(name=arial, size=10, italic=True)
    for col in range(1, 9):                 # ať je Arial i v prázdných buňkách záhlaví
        for r in (1, 2):
            if col > 1:
                ws.cell(row=r, column=col).font = Font(name=arial, size=10)
    ws.merge_cells("A2:H2")
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[2].height = 30

    headers = [("Č.", 6), ("Stránka", 20), ("Kde na stránce", 26), (b.TEXTS_EDIT, 70), ("Znaků", 8),
               ("Nápověda", 36), ("Poznámka", 28), (b.TEXTS_HEADER, 50)]
    for col, (name, width) in enumerate(headers, 1):
        c = ws.cell(row=3, column=col, value=name)
        c.font = Font(name=arial, size=10, bold=True, color="FFFFFF")
        c.fill = head_fill
        c.alignment = Alignment(vertical="center", wrap_text=True)
        ws.column_dimensions[c.column_letter].width = width

    last_group, shade = None, 1
    for i, r in enumerate(rows, 1):
        row = i + 3
        if r["group"] != last_group:
            last_group, shade = r["group"], 1 - shade
        current = b.CORRECTIONS.get(r["key"], r["orig"])
        values = [i, r["group"], r["kind"], current, f"=LEN(D{row})", hint(b, r), None, r["orig"]]
        for col, value in enumerate(values, 1):
            c = ws.cell(row=row, column=col, value=value)
            c.font = Font(name=arial, size=10, color="7F7F7F" if col == 8 else "000000")
            c.alignment = wrap if col != 5 else Alignment(horizontal="center", vertical="top")
            c.fill = edit_fill if col == 4 else band[shade]
            c.border = border
    ws.freeze_panes = "D4"
    ws.auto_filter.ref = f"A3:H{len(rows) + 3}"
    ws.sheet_view.zoomScale = 110

    guide = wb.create_sheet("Návod")
    guide.column_dimensions["A"].width = 18
    guide.column_dimensions["B"].width = 55
    guide.column_dimensions["C"].width = 55
    lines = [
        ("Jak texty opravit", None, None, "title"),
        ("1.", "Opravte text přímo ve žlutém sloupci „Text na webu“ na listu Texty. Ostatní sloupce neměňte.", None, ""),
        ("2.", "Sloupec „Původní text“ nechte, jak je. Podle něj web pozná, který text jste opravil.", None, ""),
        ("3.", "Když buňku v „Text na webu“ necháte prázdnou, na webu zůstane původní text.", None, ""),
        ("4.", "Části ve složených závorkách, například {cena} nebo {telefon}, doplní web sám. "
               "Nechte je v textu. Kdyby chyběly, web použije původní text.", None, ""),
        ("5.", "[text](adresa) je odkaz: měnit můžete text v hranatých závorkách, adresu v kulatých nechte. "
               "**text** se zobrazí tučně. Telefon 605 226 781 a e-mail se proklikají samy.", None, ""),
        ("6.", "Sloupec Poznámka je pro vás. Web ho nečte, takže tam můžete psát třeba, co chcete změnit jinak.", None, ""),
        ("", None, None, ""),
        ("Jak opravy dostat na web", None, None, "title"),
        ("1.", "Uložte soubor jako sešit Excelu (.xlsx). Název může zůstat, nebo ho klidně změňte.", None, ""),
        ("2.", "Na GitHubu na hlavní stránce repozitáře cafemoya klikněte na Add file → Upload files, "
               "přetáhněte soubor a potvrďte Commit changes.", None, ""),
        ("3.", "Asi za dvě minuty jsou opravy na webu. Při další úpravě nahrajte soubor se stejným názvem "
               "a GitHub ho přepíše.", None, ""),
        ("4.", "Tabulku mi můžete poslat i do chatu a opravy na web dostanu já.", None, ""),
        ("", None, None, ""),
        ("Co v tabulce není", None, None, "title"),
        ("", "Ceny, otevírací doba, adresa, telefony, e-mail a obce rozvozu. Jsou na webu na více místech najednou "
             "a v datech pro Google, proto mi jejich změny napište. Polední menu má vlastní týdenní tabulku.", None, ""),
        ("", None, None, ""),
        ("Ukázka opravy", "Text na webu – před", "Text na webu – po opravě", "head"),
        ("Tlačítko", "Poptat dort", "Objednat dort", ""),
        ("Text s cenou", "Mísy od {cena} za kilogram. Objednávejte nejméně dva pracovní dny předem.",
         "Obložené mísy už od {cena} za kilogram. Objednávejte dva dny předem.", ""),
        ("Text s odkazem", "Rozvážíme po Rousínově, do Vyškova a [dalších obcí v okolí](/rozvoz-obedu/).",
         "Vozíme po Rousínově, do Vyškova a [do okolních obcí](/rozvoz-obedu/).", ""),
    ]
    for i, (a, bb, cc, style) in enumerate(lines, 1):
        for col, value in enumerate((a, bb, cc), 1):
            c = guide.cell(row=i, column=col, value=value)
            c.font = Font(name=arial, size=12 if style == "title" else 10, bold=style in ("title", "head"),
                          color="FFFFFF" if style == "head" else "000000")
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if style == "head":
                c.fill = head_fill
            elif i > 18 and col == 3:
                c.fill = edit_fill
        if bb and style == "" and not cc and a in ("1.", "2.", "3.", "4.", "5.", "6.", ""):
            guide.merge_cells(start_row=i, start_column=2, end_row=i, end_column=3)
    wb.save(target)


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "texty-webu.xlsx"
    b = load_build()
    rows, groups = collect(b)
    write(b, rows, groups, target)
    counts = {}
    for r in rows:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    print(f"Hotovo: {len(rows)} textů v {target.name}")
    for g in groups:
        if g in counts:
            print(f"  {g}: {counts[g]}")


if __name__ == "__main__":
    main()
