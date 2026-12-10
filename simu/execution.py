"""Lance le code du candidat dans un sous-processus Python isolé, avec limites de temps."""
import json
import os
import secrets
import subprocess
import sys
import tempfile

RUNNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner.py")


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

    Chaque résultat : {"index", "ok", "obtenu"?, "erreur"?, "sortie"}.
    Un test qui n'a pas pu s'exécuter (plantage, délai global) est compté comme échoué.
    """
    jeton = "@@" + secrets.token_hex(8) + "@@"
    entree = json.dumps({"jeton": jeton, "code": code, "fonction": fonction,
                         "tests": tests, "timeout_test": timeout_test})
    options = {}
    if os.name == "posix":
        options["preexec_fn"] = _limites_posix
    erreur_globale = None
    with tempfile.TemporaryDirectory() as dossier:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", RUNNER], input=entree, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout_total, cwd=dossier, **options)
            sortie = proc.stdout
            if proc.returncode not in (0, None) and jeton not in sortie:
                erreur_globale = (proc.stderr or "").strip()[-800:] or "Le programme s'est arrêté brutalement."
        except subprocess.TimeoutExpired as e:
            sortie = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            erreur_globale = f"Temps total dépassé ({timeout_total} s). Boucle infinie ?"

    chargement, erreur_chargement, resultats = None, None, {}
    for ligne in sortie.splitlines():
        if not ligne.startswith(jeton):
            continue
        obj = json.loads(ligne[len(jeton):])
        if "chargement" in obj:
            chargement = obj["chargement"]
            erreur_chargement = obj.get("erreur")
        else:
            resultats[obj["index"]] = obj

    if chargement is False:
        erreur = erreur_chargement
    elif chargement is None:
        erreur = erreur_globale or "Ton code n'a pas pu être exécuté."
    else:
        erreur = None

    liste = []
    for i in range(len(tests)):
        r = resultats.get(i)
        if r is None:
            r = {"index": i, "ok": False, "sortie": "",
                 "erreur": erreur_globale or erreur or "Test non exécuté."}
        liste.append(r)
    return {"chargement": bool(chargement), "erreur": erreur, "resultats": liste}
