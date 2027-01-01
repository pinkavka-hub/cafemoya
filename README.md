# Cvičné listy

Webová aplikace na tvorbu cvičných listů v PDF pro 2. až 4. třídu (Psaní, Matematika, Hodiny, Čtení, Angličtina). Statická stránka bez serveru, hostovaná na Cloudflare Workers.

- `public/index.html`: celá aplikace
- `public/psaci.json`, `public/tiskaci.json`, `public/popis.json`: tvary písmen
- `public/cteni.json`: texty, otázky a úkoly pro Čtení
- `public/anglictina.json`, `public/obrazky.json`: anglická slovíčka, věty a kresby
- `wrangler.jsonc`: nastavení nasazení

Písma: Playwrite Česko (TypeTogether) a tvary odvozené z písma Andika (SIL), obě pod licencí SIL OFL 1.1. Kresby ke slovíčkům jsou z písma Noto Emoji (Google), také SIL OFL 1.1.
