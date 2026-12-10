"""Exécute le code du candidat dans un processus séparé.

Lancé par simu/execution.py avec `python -I runner.py`. Lit sur stdin un JSON
{"jeton", "code", "fonction", "tests", "timeout_test"} et écrit une ligne JSON
par test, préfixée par le jeton (les print() du candidat sont capturés à part).
"""
import contextlib
import copy
import io
import json
import math
import signal
import sys
import traceback

MAX_SORTIE = 2000


def normaliser(valeur):
    """Rend la valeur comparable à du JSON (tuples -> listes, etc.)."""
    return json.loads(json.dumps(valeur))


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


class Delai(Exception):
    pass


def _alarme(signum, frame):
    raise Delai()


def main():
    entree = json.loads(sys.stdin.read())
    jeton = entree["jeton"]
    sortie_reelle = sys.stdout
    timeout = entree.get("timeout_test", 2)
    a_alarme = hasattr(signal, "SIGALRM")
    if a_alarme:
        signal.signal(signal.SIGALRM, _alarme)

    def emettre(obj):
        sortie_reelle.write(jeton + json.dumps(obj, ensure_ascii=False) + "\n")
        sortie_reelle.flush()

    # 1. Charger le code du candidat
    espace = {"__name__": "__candidat__"}
    tampon = io.StringIO()
    try:
        if a_alarme:
            signal.alarm(timeout)
        with contextlib.redirect_stdout(tampon):
            exec(compile(entree["code"], "solution.py", "exec"), espace)
    except Delai:
        emettre({"chargement": False, "erreur": "Le code met trop de temps à se charger."})
        return
    except BaseException:
        emettre({"chargement": False, "erreur": _trace_courte()})
        return
    finally:
        if a_alarme:
            signal.alarm(0)

    fonction = espace.get(entree["fonction"])
    if not callable(fonction):
        emettre({"chargement": False,
                 "erreur": f"La fonction `{entree['fonction']}` est introuvable dans ton code."})
        return
    emettre({"chargement": True})

    # 2. Lancer les tests un par un
    for i, test in enumerate(entree["tests"]):
        tampon = io.StringIO()
        res = {"index": i, "ok": False}
        try:
            if a_alarme:
                signal.alarm(timeout)
            with contextlib.redirect_stdout(tampon):
                obtenu = fonction(*copy.deepcopy(test["args"]))
            if a_alarme:
                signal.alarm(0)
            try:
                obtenu_norm = normaliser(obtenu)
                res["obtenu"] = obtenu_norm
                res["ok"] = egal(obtenu_norm, test["attendu"])
            except (TypeError, ValueError):
                res["obtenu"] = repr(obtenu)[:300]
                res["erreur"] = "Valeur retournée non comparable (type inattendu)."
        except Delai:
            res["erreur"] = f"Temps dépassé (plus de {timeout} s pour ce test)."
        except BaseException:
            if a_alarme:
                signal.alarm(0)
            res["erreur"] = _trace_courte()
        res["sortie"] = tampon.getvalue()[:MAX_SORTIE]
        emettre(res)


def _trace_courte():
    """Message d'erreur + lignes du code du candidat concernées (sans le runner)."""
    etype, evalue, tb = sys.exc_info()
    cadres = [c for c in traceback.extract_tb(tb) if c.filename == "solution.py"]
    lignes = [f"Ligne {c.lineno}, dans {c.name}" for c in cadres[-3:]]
    lignes.append("".join(traceback.format_exception_only(etype, evalue)).strip())
    return "\n".join(lignes)[:1500]


if __name__ == "__main__":
    main()
