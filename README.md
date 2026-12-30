# Meccsek

Nagy betűs lista a következő 7 nap futball- és kézilabdameccseiről az M4 Sport, a Sport 1 és a Sport 2 műsorából.

- `docs/`: maga az app (telepíthető weboldal). A `matches.json` a letöltött műsor.
- `tools/fetch_matches.py`: a műsor letöltése és szűrése. AI-t nem használ.
- `tools/make_icons.py`: az ikonok rajzolása.
- `.github/workflows/frissites.yml`: minden éjjel letölti a műsort, és kiteszi az oldalt. Ha egy forrás pár napig nem elérhető, a mentett műsor marad, és csak 3 nap után jön hiba-e-mail.

Kézi frissítés: GitHub → Actions → „Műsor frissítése” → Run workflow.

Futtatás helyben: `python3 tools/fetch_matches.py`, teszt: `python3 tests/test_fetch.py`.
Ha macOS-en tanúsítványhiba jön: `SSL_CERT_FILE=/etc/ssl/cert.pem python3 tools/fetch_matches.py`.

Ismétlések is vannak a listában, jelölés nélkül. Az éjfél és 6 óra közötti ismétlések kimaradnak.
Forrás: M4 Sport: mediaklikk.hu (tartalék: musor.tv), Sport 1 és Sport 2: musor.tv. Nem kereskedelmi célú, személyes használatra.
