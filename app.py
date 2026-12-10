"""SimuInterview.Python : simulation d'entretien technique Python (en local).

Lancement :  python app.py   puis ouvrir http://127.0.0.1:5000
"""
import json
import os
import random
import re
import secrets
import threading
import time
from datetime import datetime

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   session, url_for)

from simu.contenu import (CONFIG, EXERCICES, QUIZ, appel_lisible, bilan, markdown,
                          markdown_inline)
from simu.execution import executer

RACINE = os.path.dirname(os.path.abspath(__file__))
DOSSIER_SESSIONS = os.path.join(RACINE, "sessions")
DOSSIER_RESULTATS = os.path.join(RACINE, "resultats")
TOLERANCE_SECONDES = 20  # marge réseau après la fin du chrono
MAX_CODE = 200_000

app = Flask(__name__)


def _cle_secrete():
    """Clé gardée dans un fichier local pour pouvoir reprendre une session après un redémarrage."""
    chemin = os.path.join(RACINE, ".secret_key")
    if not os.path.exists(chemin):
        with open(chemin, "w") as f:
            f.write(secrets.token_hex(32))
    with open(chemin) as f:
        return f.read().strip()


app.secret_key = os.environ.get("SIMU_SECRET") or _cle_secrete()
app.jinja_env.filters["md"] = markdown
app.jinja_env.filters["mdi"] = markdown_inline
_verrou = threading.Lock()


# ---------- Stockage de l'état d'une session (fichiers JSON) ----------

def _chemin(sid):
    if not isinstance(sid, str) or not re.fullmatch(r"[a-f0-9]{32}", sid):
        abort(400)
    return os.path.join(DOSSIER_SESSIONS, sid + ".json")


def charger_etat():
    sid = session.get("sid")
    if not sid or not os.path.exists(_chemin(sid)):
        return None
    with open(_chemin(sid), encoding="utf-8") as f:
        return json.load(f)


def sauver_etat(etat):
    os.makedirs(DOSSIER_SESSIONS, exist_ok=True)
    tmp = _chemin(etat["id"]) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _chemin(etat["id"]))


def nouvel_etat(nom):
    graine = random.Random()
    ordre_choix = {}
    for qid, q in QUIZ.items():
        perms = []
        for question in q["questions"]:
            p = list(range(len(question["choix"])))
            graine.shuffle(p)
            perms.append(p)
        ordre_choix[qid] = perms
    return {
        "id": secrets.token_hex(16), "nom": nom, "debut": time.time(), "etape": "exercice",
        "index_ex": 0, "index_quiz": 0,
        "exercices": [{"code": ex["squelette"], "debut": None, "lancements": 0, "score": None}
                      for ex in EXERCICES],
        "quiz": {}, "ordre_choix": ordre_choix, "fin": None,
    }


def page_courante(etat):
    if etat is None:
        return url_for("accueil")
    return {"exercice": url_for("exercice"), "quiz": url_for("quiz"),
            "fin": url_for("resultats")}[etat["etape"]]


# ---------- Exercices ----------

def duree_exercice():
    return CONFIG["minutes_par_exercice"] * 60


def temps_restant(ex_etat):
    if ex_etat["debut"] is None:
        return duree_exercice()
    return duree_exercice() - (time.time() - ex_etat["debut"])


def lancer_tests_caches(i, code):
    ex = EXERCICES[i]
    return executer(code, ex["fonction"], ex["tests"],
                    CONFIG["timeout_par_test_secondes"], CONFIG["timeout_total_secondes"])


def noter_exercice(etat, code, raison, res=None):
    """Lance les 10 tests cachés sur le code (si pas déjà fait), enregistre le score et avance."""
    i = etat["index_ex"]
    ex_etat = etat["exercices"][i]
    if res is None:
        res = lancer_tests_caches(i, code)
    ex_etat.pop("validation_en_cours", None)
    ex_etat.update({
        "code": code, "score": sum(1 for r in res["resultats"] if r["ok"]),
        "detail": [r["ok"] for r in res["resultats"]], "erreur": res["erreur"],
        "fin": raison, "soumis": time.time(),
    })
    etat["index_ex"] += 1
    if etat["index_ex"] >= len(EXERCICES):
        etat["etape"] = "quiz"


def avancer_si_expire(etat):
    """Si le chrono de l'exercice en cours est écoulé, on le note avec le dernier code sauvegardé."""
    while etat["etape"] == "exercice":
        ex_etat = etat["exercices"][etat["index_ex"]]
        if ex_etat["debut"] is None or temps_restant(ex_etat) > -TOLERANCE_SECONDES:
            return
        if ex_etat.get("validation_en_cours", 0) > time.time() - 60:
            return
        noter_exercice(etat, ex_etat["code"], "temps écoulé")
        sauver_etat(etat)


@app.route("/")
def accueil():
    etat = charger_etat()
    return render_template("accueil.html", etat=etat, config=CONFIG, exercices=EXERCICES,
                           quiz=[QUIZ[q] for q in CONFIG["ordre_quiz"]])


@app.post("/demarrer")
def demarrer():
    nom = (request.form.get("nom") or "").strip()[:80] or "Candidat"
    etat = nouvel_etat(nom)
    sauver_etat(etat)
    session["sid"] = etat["id"]
    return redirect(url_for("exercice"))


@app.post("/abandonner")
def abandonner():
    session.pop("sid", None)
    return redirect(url_for("accueil"))


@app.route("/exercice")
def exercice():
    with _verrou:
        etat = charger_etat()
        if etat is None:
            return redirect(url_for("accueil"))
        avancer_si_expire(etat)
        if etat["etape"] != "exercice":
            return redirect(page_courante(etat))
        i = etat["index_ex"]
        ex_etat = etat["exercices"][i]
        if ex_etat["debut"] is None:
            ex_etat["debut"] = time.time()
            sauver_etat(etat)
    ex = EXERCICES[i]
    exemples = [{"appel": appel_lisible(ex["fonction"], t["args"]), "attendu": repr(t["attendu"])}
                for t in ex["exemples"]]
    return render_template(
        "exercice.html", etat=etat, ex=ex, i=i, nb=len(EXERCICES), exemples=exemples,
        niveau=CONFIG["niveaux"][ex["niveau"]]["libelle"], code=ex_etat["code"],
        restant=max(0, int(temps_restant(ex_etat))),
        lancements_restants=CONFIG["lancements_test_max"] - ex_etat["lancements"],
        lancements_max=CONFIG["lancements_test_max"])


def _code_recu():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("code"), str):
        abort(400)
    if len(data["code"]) > MAX_CODE:
        abort(413)
    return data["code"], data


def _etat_exercice_ou_erreur(index_attendu):
    etat = charger_etat()
    if etat is None or etat["etape"] != "exercice" or etat["index_ex"] != index_attendu:
        return etat, (jsonify({"erreur": "Cet exercice est terminé.", "suivant": page_courante(etat)}), 409)
    return etat, None


@app.post("/api/exercice/<int:i>/sauvegarder")
def api_sauvegarder(i):
    code, _ = _code_recu()
    with _verrou:
        etat, err = _etat_exercice_ou_erreur(i)
        if err:
            return err
        ex_etat = etat["exercices"][i]
        if temps_restant(ex_etat) > -TOLERANCE_SECONDES:
            ex_etat["code"] = code
            sauver_etat(etat)
    return jsonify({"ok": True, "restant": max(0, int(temps_restant(ex_etat)))})


@app.post("/api/exercice/<int:i>/tester")
def api_tester(i):
    code, _ = _code_recu()
    with _verrou:
        etat, err = _etat_exercice_ou_erreur(i)
        if err:
            return err
        ex_etat = etat["exercices"][i]
        if temps_restant(ex_etat) <= 0:
            return jsonify({"erreur": "Le temps est écoulé pour cet exercice."}), 409
        if ex_etat["lancements"] >= CONFIG["lancements_test_max"]:
            return jsonify({"erreur": "Tu as utilisé tous tes lancements de test."}), 409
        ex_etat["lancements"] += 1
        ex_etat["code"] = code
        sauver_etat(etat)
    ex = EXERCICES[i]
    res = executer(code, ex["fonction"], ex["exemples"],
                   CONFIG["timeout_par_test_secondes"], CONFIG["timeout_total_secondes"])
    details = []
    for t, r in zip(ex["exemples"], res["resultats"]):
        details.append({
            "appel": appel_lisible(ex["fonction"], t["args"]), "attendu": repr(t["attendu"]),
            "obtenu": repr(r["obtenu"]) if "obtenu" in r else None,
            "ok": r["ok"], "erreur": r.get("erreur"), "sortie": r.get("sortie", ""),
        })
    return jsonify({"erreur": res["erreur"], "tests": details,
                    "lancements_restants": CONFIG["lancements_test_max"] - ex_etat["lancements"]})


@app.post("/api/exercice/<int:i>/valider")
def api_valider(i):
    code, data = _code_recu()
    # 1. Sous verrou : vérifier l'état et réserver la validation (bloque les doubles clics)
    with _verrou:
        etat, err = _etat_exercice_ou_erreur(i)
        if err:
            return err
        ex_etat = etat["exercices"][i]
        if ex_etat.get("validation_en_cours", 0) > time.time() - 60:
            return jsonify({"erreur": "Validation déjà en cours.", "suivant": page_courante(etat)}), 409
        if temps_restant(ex_etat) < -TOLERANCE_SECONDES:
            code = ex_etat["code"]  # trop tard : on garde la dernière sauvegarde
        ex_etat["validation_en_cours"] = time.time()
        sauver_etat(etat)
    # 2. Hors verrou : exécution des 10 tests (jusqu'à 15 s) sans bloquer le reste de l'appli
    res = lancer_tests_caches(i, code)
    # 3. Sous verrou : enregistrer le score si l'exercice n'a pas été noté entre-temps
    with _verrou:
        etat = charger_etat()
        if etat and etat["etape"] == "exercice" and etat["index_ex"] == i:
            raison = "temps écoulé" if data.get("auto") else "validé"
            noter_exercice(etat, code, raison, res)
            sauver_etat(etat)
    return jsonify({"suivant": page_courante(etat)})


@app.errorhandler(413)
def code_trop_long(_):
    return jsonify({"erreur": f"Ton code est trop long ({MAX_CODE} caractères maximum)."}), 413


@app.errorhandler(400)
def requete_invalide(_):
    return jsonify({"erreur": "Requête invalide."}), 400


# ---------- Quiz ----------

@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    with _verrou:
        etat = charger_etat()
        if etat is None:
            return redirect(url_for("accueil"))
        if etat["etape"] != "quiz":
            return redirect(page_courante(etat))
        qid = CONFIG["ordre_quiz"][etat["index_quiz"]]
        q = QUIZ[qid]
        if request.method == "POST":
            if request.form.get("quiz_id") != qid:
                # Double envoi ou formulaire d'un quiz déjà terminé : on ne note rien
                return redirect(page_courante(etat))
            reponses = []
            for n, question in enumerate(q["questions"]):
                v = request.form.get(f"q{n}")
                reponses.append(int(v) if v is not None and re.fullmatch(r"[0-9]{1,2}", v) else None)
            score = sum(1 for n, question in enumerate(q["questions"])
                        if reponses[n] == question["reponse"])
            etat["quiz"][qid] = {"reponses": reponses, "score": score}
            etat["index_quiz"] += 1
            if etat["index_quiz"] >= len(CONFIG["ordre_quiz"]):
                etat["etape"] = "fin"
                etat["fin"] = time.time()
            sauver_etat(etat)
            return redirect(page_courante(etat))
    questions = []
    for n, question in enumerate(q["questions"]):
        perm = etat["ordre_choix"][qid][n]
        questions.append({"n": n, "question": question["question"], "code": question.get("code"),
                          "choix": [(k, question["choix"][k]) for k in perm]})
    return render_template("quiz.html", etat=etat, q=q, questions=questions,
                           index=etat["index_quiz"], nb=len(CONFIG["ordre_quiz"]))


# ---------- Résultats ----------

@app.route("/resultats")
def resultats():
    etat = charger_etat()
    if etat is None:
        return redirect(url_for("accueil"))
    if etat["etape"] != "fin":
        return redirect(page_courante(etat))
    b = bilan(etat)
    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    fichier = os.path.join(DOSSIER_RESULTATS, f"{datetime.fromtimestamp(etat['debut']):%Y%m%d-%H%M%S}"
                           f"-{re.sub(r'[^A-Za-z0-9_-]+', '_', etat['nom'])[:40]}.json")
    if not os.path.exists(fichier):
        with open(fichier, "w", encoding="utf-8") as f:
            json.dump(construire_rapport(etat), f, ensure_ascii=False, indent=2)
    duree = int((etat["fin"] or time.time()) - etat["debut"])
    return render_template("resultats.html", etat=etat, b=b, duree=duree)


# ---------- Rapport complet (PDF via le navigateur) et export JSON ----------

def _texte_choix(question, index):
    if isinstance(index, int) and 0 <= index < len(question["choix"]):
        return question["choix"][index]
    return None


def construire_rapport(etat):
    b = bilan(etat)
    exercices = []
    for i, ex in enumerate(EXERCICES):
        e = etat["exercices"][i]
        duree = int(e["soumis"] - e["debut"]) if e.get("soumis") and e.get("debut") else None
        exercices.append({
            "numero": i + 1, "id": ex["id"], "titre": ex["titre"], "niveau": ex["niveau"],
            "niveau_libelle": CONFIG["niveaux"][ex["niveau"]]["libelle"],
            "score": e.get("score") or 0, "detail": e.get("detail") or [False] * len(ex["tests"]),
            "fin": e.get("fin") or "non rendu", "lancements": e.get("lancements", 0),
            "lancements_max": CONFIG["lancements_test_max"], "duree_s": duree,
            "duree_max_s": duree_exercice(), "erreur": e.get("erreur"), "code": e.get("code", ""),
        })
    quiz = []
    for qid in CONFIG["ordre_quiz"]:
        q = QUIZ[qid]
        reponses = (etat["quiz"].get(qid) or {}).get("reponses") or [None] * len(q["questions"])
        lignes = []
        for n, question in enumerate(q["questions"]):
            rep = reponses[n] if n < len(reponses) else None
            lignes.append({
                "numero": n + 1, "question": question["question"], "code": question.get("code"),
                "reponse_donnee": _texte_choix(question, rep), "index_donne": rep,
                "bonne_reponse": question["choix"][question["reponse"]],
                "correct": rep == question["reponse"],
            })
        resume = next(x for x in b["quiz"] if x["id"] == qid)
        quiz.append({"id": qid, "titre": q["titre"], "score": resume["score"], "total": resume["total"],
                     "minimum": resume["minimum"], "seuil": q["seuil"], "reussi": resume["reussi"],
                     "questions": lignes})
    return {
        "application": "SimuInterview.Python", "version_rapport": 1,
        "nom": etat["nom"], "debut": datetime.fromtimestamp(etat["debut"]).isoformat(timespec="seconds"),
        "fin": datetime.fromtimestamp(etat["fin"]).isoformat(timespec="seconds") if etat.get("fin") else None,
        "duree_totale_s": int((etat.get("fin") or time.time()) - etat["debut"]),
        "bilan": b, "exercices": exercices, "quiz": quiz,
    }


def _etat_termine():
    etat = charger_etat()
    if etat is None or etat["etape"] != "fin":
        return None
    return etat


@app.route("/rapport")
def rapport():
    etat = _etat_termine()
    if etat is None:
        return redirect(page_courante(charger_etat()))
    r = construire_rapport(etat)
    date = datetime.fromtimestamp(etat["debut"])
    nom_fichier = f"Rapport-SimuInterview-{re.sub(r'[^A-Za-z0-9_-]+', '-', etat['nom'])}-{date:%Y-%m-%d}"
    return render_template("rapport.html", r=r, b=r["bilan"], nom_fichier=nom_fichier,
                           genere=datetime.now().strftime("%d/%m/%Y %H:%M"))


@app.route("/rapport.json")
def rapport_json():
    etat = _etat_termine()
    if etat is None:
        return redirect(page_courante(charger_etat()))
    r = construire_rapport(etat)
    date = datetime.fromtimestamp(etat["debut"])
    nom = f"Rapport-SimuInterview-{re.sub(r'[^A-Za-z0-9_-]+', '-', etat['nom'])}-{date:%Y-%m-%d}.json"
    reponse = app.response_class(json.dumps(r, ensure_ascii=False, indent=2),
                                 mimetype="application/json")
    reponse.headers["Content-Disposition"] = f'attachment; filename="{nom}"'
    return reponse


if __name__ == "__main__":
    print("\n  SimuInterview.Python → http://127.0.0.1:5000\n")
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
