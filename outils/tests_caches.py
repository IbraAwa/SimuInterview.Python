"""Outil du formateur pour lire ou modifier les tests cachés.

    python outils/tests_caches.py exporter tests.json   # décode vers un JSON lisible
    python outils/tests_caches.py importer tests.json   # ré-encode dans data/tests_caches.dat

Format du JSON : {"id_exercice": [{"args": [...], "attendu": valeur}, ... 10 tests]}.
Ne laisse pas le fichier exporté dans le dossier partagé avec les candidats.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from simu import coffre  # noqa: E402


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("exporter", "importer"):
        print(__doc__)
        sys.exit(1)
    action, chemin = sys.argv[1], sys.argv[2]
    if action == "exporter":
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(coffre.charger(), f, ensure_ascii=False, indent=2)
        print(f"Tests cachés exportés dans {chemin}")
    else:
        with open(chemin, encoding="utf-8") as f:
            tests = json.load(f)
        coffre.sauver(tests)
        print(f"{sum(len(t) for t in tests.values())} tests encodés dans {coffre.FICHIER}")


if __name__ == "__main__":
    main()
