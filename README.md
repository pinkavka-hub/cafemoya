# Cvičné listy

Webová aplikace na tvorbu cvičných listů v PDF pro 2. až 4. třídu (Psaní, Matematika, Hodiny, Čtení, Angličtina). Statická stránka na Cloudflare Workers, malý Worker k ní počítá návštěvy a stažení.

- `public/index.html`: celá aplikace
- `public/psaci.json`, `public/tiskaci.json`, `public/popis.json`: tvary písmen
- `public/cteni.json`: texty, otázky a úkoly pro Čtení
- `public/anglictina.json`, `public/obrazky.json`: anglická slovíčka, věty a kresby
- `public/mereni.js`: měření na webu (ve verzi pro Claude není)
- `public/admin.html`, `public/admin.js`, `public/popisky.json`: stránka `/admin` se statistikami
- `worker/index.js`: příjem měření, přihlášení a souhrny; data jsou v D1 databázi `cvicne-listy-statistiky` (`schema.sql`)
- `wrangler.jsonc`: nastavení nasazení

Písma: Playwrite Česko (TypeTogether) a tvary odvozené z písma Andika (SIL), obě pod licencí SIL OFL 1.1. Kresby ke slovíčkům jsou z písma Noto Emoji (Google), také SIL OFL 1.1.

Heslo do `/admin` je tajná proměnná `ADMIN_HESLO` v nastavení Workeru na Cloudflare. Do repozitáře nepatří.
