import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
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
        ]:
            self.assertIsNone(classify(title, desc), (title, desc))


if __name__ == "__main__":
    unittest.main()
