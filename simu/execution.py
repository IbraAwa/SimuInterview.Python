"""Lance le code du candidat dans un sous-processus Python isolé, avec limites de temps.

Le sous-processus reçoit uniquement les arguments ; les valeurs attendues restent ici
et la comparaison se fait dans ce processus (le code du candidat ne peut pas les lire).
"""
import json
import math
import os
import secrets
import subprocess
import sys
import tempfile

RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner.py")


def egal(obtenu, attendu):
    if isinstance(attendu, bool) or isinstance(obtenu, bool):
        return type(obtenu) is type(attendu) and obtenu == attendu
    if isinstance(attendu, (int, float)) and isinstance(obtenu, (int, float)):
        return math.isclose(obtenu, attendu, rel_tol=1e-9, abs_tol=1e-6)
    if isinstance(attendu, list) and isinstance(obtenu, list):
        return len(obtenu) == len(attendu) and all(egal(o, a) for o, a in zip(obtenu, attendu))
    if isinstance(attendu, dict) and isinstance(obtenu, dict):
        return obtenu.keys() == attendu.keys() and all(egal(obtenu[k], attendu[k]) for k in attendu)
    return obtenu == attendu


def _limites_posix():
    """Limite mémoire et CPU du processus enfant (Linux/macOS uniquement)."""
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    except Exception:
        pass


def executer(code, fonction, tests, timeout_test=2, timeout_total=15):
    """Retourne {"chargement": bool, "erreur": str|None, "resultats": [...]}.

    `tests` : liste de {"args": [...], "attendu": valeur}.
    Chaque résultat : {"index", "ok", "obtenu"?, "erreur"?, "sortie"}.
    Un test qui n'a pas pu s'exécuter (plantage, délai global) est compté comme échoué.
    """
    jeton = "@@" + secrets.token_hex(8) + "@@"
    entree = json.dumps({"jeton": jeton, "code": code, "fonction": fonction,
                         "appels": [t["args"] for t in tests], "timeout_test": timeout_test})
    options = {}
    if os.name == "posix":
        options["preexec_fn"] = _limites_posix
    erreur_globale = None
    with tempfile.TemporaryDirectory() as dossier:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", RUNNER], input=entree, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout_total,
                cwd=dossier, **options)
            sortie = proc.stdout
            if proc.returncode not in (0, None) and jeton not in sortie:
                erreur_globale = (proc.stderr or "").strip()[-800:] or "Le programme s'est arrêté brutalement."
        except subprocess.TimeoutExpired as e:
            sortie = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            erreur_globale = f"Temps total dépassé ({timeout_total} s). Boucle infinie ?"

    chargement, erreur_chargement, bruts = None, None, {}
    for ligne in sortie.splitlines():
        if not ligne.startswith(jeton):
            continue
        try:
            obj = json.loads(ligne[len(jeton):])
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        if "chargement" in obj:
            if chargement is None:
                chargement = obj["chargement"] is True
                erreur_chargement = obj.get("erreur")
        elif isinstance(obj.get("index"), int) and obj["index"] not in bruts:
            bruts[obj["index"]] = obj

    if chargement is False:
        erreur = erreur_chargement
    elif chargement is None:
        erreur = erreur_globale or "Ton code n'a pas pu être exécuté."
    else:
        erreur = None

    resultats = []
    for i, test in enumerate(tests):
        b = bruts.get(i) if chargement else None
        r = {"index": i, "ok": False, "sortie": ""}
        if b is None:
            r["erreur"] = erreur_globale or erreur or "Test non exécuté."
        else:
            r["sortie"] = str(b.get("sortie", ""))[:2000]
            if "obtenu" in b:
                r["obtenu"] = b["obtenu"]
                r["ok"] = egal(b["obtenu"], test["attendu"])
            elif "non_comparable" in b:
                r["obtenu"] = b["non_comparable"]
                r["erreur"] = "Valeur retournée non comparable (type inattendu)."
            else:
                r["erreur"] = str(b.get("erreur", "Erreur inconnue."))
        resultats.append(r)
    return {"chargement": bool(chargement), "erreur": erreur, "resultats": resultats}
