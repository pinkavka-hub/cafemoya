-- Statistiky cvičných listů. Žádné IP adresy, žádné cookies návštěvníků.
CREATE TABLE IF NOT EXISTS udalosti (
  id INTEGER PRIMARY KEY,
  cas INTEGER NOT NULL,              -- ms od roku 1970
  den TEXT NOT NULL,                 -- den v Česku, 2027-01-02
  typ TEXT NOT NULL,                 -- navsteva | predmet | stazeni
  novy INTEGER NOT NULL DEFAULT 0,   -- 1 = první otevření tohoto návštěvníka v daný den
  predmet TEXT, tema TEXT, trida INTEGER, stran INTEGER,
  jazyk TEXT,                        -- už se neplní
  zeme TEXT, zarizeni TEXT
);
CREATE INDEX IF NOT EXISTS udalosti_den ON udalosti (den, typ);
-- otisky slouží jen k rozpoznání opakované návštěvy během jednoho dne, další den se mažou i se solí
CREATE TABLE IF NOT EXISTS sul (den TEXT PRIMARY KEY, hodnota TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS otisky (den TEXT NOT NULL, otisk TEXT NOT NULL, PRIMARY KEY (den, otisk)) WITHOUT ROWID;
