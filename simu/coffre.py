"""Stockage encodé des tests cachés (data/tests_caches.dat).

Ce n'est pas du chiffrement fort : le but est que les réponses attendues ne soient
pas lisibles en ouvrant simplement un fichier du projet. Le formateur peut les
modifier avec `python outils/tests_caches.py exporter|importer`.
"""
import base64
import json
import os
import zlib

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER = os.path.join(RACINE, "data", "tests_caches.dat")
_CLE = b"SimuInterview.Python/tests-caches/v1"


def _xor(donnees):
    return bytes(b ^ _CLE[i % len(_CLE)] for i, b in enumerate(donnees))


def encoder(tests_par_exercice):
    brut = json.dumps(tests_par_exercice, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(_xor(zlib.compress(brut, 9))).decode("ascii")


def decoder(texte):
    return json.loads(zlib.decompress(_xor(base64.b64decode(texte))).decode("utf-8"))


def charger():
    """Retourne {id_exercice: [{"args": [...], "attendu": ...}, ...]}."""
    with open(FICHIER, encoding="ascii") as f:
        return decoder(f.read().strip())


def sauver(tests_par_exercice):
    with open(FICHIER, "w", encoding="ascii") as f:
        f.write(encoder(tests_par_exercice) + "\n")
