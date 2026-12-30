import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import fetch_matches as f
from fetch_matches import classify


class Classify(unittest.TestCase):
    def test_matches(self):
        for title, desc, want in [
            ("Labdarúgás", "Újpest FC - Ferencvárosi TC", ("FUTBALL", "Újpest FC", "Ferencvárosi TC", "")),
            ("OTP Bank Liga", "Nyíregyháza Spartacus FC - Vasas FC", ("FUTBALL", "Nyíregyháza Spartacus FC", "Vasas FC", "")),
            ("Labdarúgás", "Panathinaikos - Brighton & Hove Albion", ("FUTBALL", "Panathinaikos", "Brighton & Hove Albion", "")),
            ("Kézilabda", "Hannover-Burgdorf - Magdeburg", ("KÉZILABDA", "Hannover-Burgdorf", "Magdeburg", "")),
            ("Női kézilabda Európa-bajnokság", "Hollandia - Németország középdöntő", ("KÉZILABDA", "Hollandia", "Németország", "")),
            ("Női kézilabda Bajnokok Ligája", "FTC - Győr", ("KÉZILABDA", "FTC", "Győr", "")),
            ("Kézilabda", "1. elődöntő", ("KÉZILABDA", "", "", "1. elődöntő")),
            ("Női kézilabda Európa-bajnokság", "Mérkőzés az 5. helyért", ("KÉZILABDA", "", "", "Mérkőzés az 5. helyért")),
            ("Fizz Liga", "Újpest FC - Nyíregyháza Spartacus FC mérkőzés", ("FUTBALL", "Újpest FC", "Nyíregyháza Spartacus FC", "")),
            ("FIFA labdarúgó világbajnokság", "Mexikó - Anglia nyolcaddöntő mérkőzés", ("FUTBALL", "Mexikó", "Anglia", "")),
            ("Női kézilabda Európa-bajnokság", "elődöntő mérkőzés", ("KÉZILABDA", "", "", "Elődöntő")),
        ]:
            self.assertEqual(classify(title, desc), want, (title, desc))

    def test_not_matches(self):
        for title, desc in [
            ("Labdarúgás", "Felvezető műsor"), ("Labdarúgás", "Bajnokok Ligája-magazin"),
            ("Értékelő műsor", "Kézilabda"), ("Harmadik félidő", "Kézilabdaműsor"),
            ("Ez történt a kézilabda Eb-n", ""), ("Futsal NBI", "MVFC Berettyóújfalu - Nyírbátor"),
            ("Férfi kosárlabda NB I", "Falco - Szolnok"), ("Vízilabda Bajnokok Ligája", "FTC - Marseille"),
            ("NBA", "Miami Heat - Sacramento Kings"), ("ONE", "Ricardo Bravo - Bampara Kouyate"),
            ("Labdarúgás", "török bajnokság"), ("Röplabda", "KNRC - TFSE"),
            ("M4 Csatorna ID-k", "Kézilabda (női) - HUN-NOR (2026)"),
            ("Jégkorong Erste Liga", "DVTK Jegesmedvék - UTE mérkőzés"),
            ("Férfi kosárlabda Magyar Kupa", "Szolnok - Falco döntő"),
        ]:
            self.assertIsNone(classify(title, desc), (title, desc))


class Sources(unittest.TestCase):
    def test_parts_are_joined(self):
        t = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        at = lambda m: t + timedelta(minutes=m)
        parts = [(at(0), at(50), "L", "A - B", False), (at(50), at(100), "L", "A - B", False),
                 (at(300), at(350), "L", "A - B", False)]
        self.assertEqual([(p[0], p[1]) for p in f.join_parts(parts)], [(at(0), at(100)), (at(300), at(350))])

    def test_blocked_source_keeps_saved_matches(self):
        now = int(datetime.now(timezone.utc).timestamp())
        keep = {"channel": "Sport 1", "start": now + 100, "end": now + 200}
        over = {"channel": "Sport 1", "start": now - 200, "end": now - 100}
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "m.json"
            for age, ok in ((1, True), (5, False)):
                was = now - age * 86400
                out.write_text(json.dumps({"updated": was, "matches": [over, keep]}))
                with mock.patch.object(f, "download", side_effect=OSError("tiltva")), \
                        mock.patch.object(sys, "argv", ["x", "--out", str(out)]), \
                        contextlib.redirect_stdout(io.StringIO()):
                    f.main()
                data = json.loads(out.read_text())
                self.assertEqual(data["matches"], [keep])
                self.assertEqual(data["channels"]["Sport 1"], was)
                if ok:
                    f.check(out)
                else:
                    self.assertRaises(SystemExit, f.check, out)


if __name__ == "__main__":
    unittest.main()
