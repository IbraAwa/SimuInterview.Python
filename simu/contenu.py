"""Chargement du contenu (config, exercices, quiz) et calcul des scores."""
import html
import json
import math
import os
import re

from simu import coffre

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RACINE, "data")


def _charger(chemin):
    with open(os.path.join(DATA, chemin), encoding="utf-8") as f:
        return json.load(f)


CONFIG = _charger("config.json")
EXERCICES = _charger("exercices.json")["exercices"]
_TESTS_CACHES = coffre.charger()
for _ex in EXERCICES:
    _ex["tests"] = _TESTS_CACHES[_ex["id"]]
QUIZ = {qid: _charger(os.path.join("quiz", qid + ".json")) for qid in CONFIG["ordre_quiz"]}
ORDRE_NIVEAUX = list(CONFIG["niveaux"])


# ---------- Mini-markdown (gras, code, listes, paragraphes) ----------

def markdown_inline(texte):
    t = html.escape(texte)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    return t


def markdown(texte):
    blocs = []
    for bloc in texte.strip().split("\n\n"):
        lignes = bloc.split("\n")
        items = [l for l in lignes if l.startswith("- ")]
        if items:
            debut = [l for l in lignes if not l.startswith("- ")]
            h = "".join(f"<p>{markdown_inline(l)}</p>" for l in debut)
            h += "<ul>" + "".join(f"<li>{markdown_inline(l[2:])}</li>" for l in items) + "</ul>"
            blocs.append(h)
        else:
            blocs.append("<p>" + "<br>".join(markdown_inline(l) for l in lignes) + "</p>")
    return "".join(blocs)


def appel_lisible(fonction, args):
    return f"{fonction}(" + ", ".join(_repr(a) for a in args) + ")"


def _repr(v):
    r = repr(v)
    return r if len(r) <= 400 else r[:400] + "…"


# ---------- Scores ----------

def points_min(seuil, total):
    """Nombre de points minimum pour atteindre un seuil (ex. 0.65 de 20 -> 13)."""
    return math.ceil(round(seuil * total, 6))


def bilan(etat):
    """Calcule le détail des scores, les critères de réussite, la note /100 et le message."""
    # Partie technique : par niveau (paire d'exercices)
    niveaux = []
    for niv in ORDRE_NIVEAUX:
        infos = CONFIG["niveaux"][niv]
        exos = [(i, ex) for i, ex in enumerate(EXERCICES) if ex["niveau"] == niv]
        score = sum(etat["exercices"][i].get("score") or 0 for i, _ in exos)
        total = 10 * len(exos)
        mini = points_min(infos["seuil"], total)
        niveaux.append({
            "niveau": niv, "libelle": infos["libelle"], "seuil": infos["seuil"],
            "score": score, "total": total, "minimum": mini, "reussi": score >= mini,
            "exercices": [{"titre": ex["titre"], "score": etat["exercices"][i].get("score") or 0,
                           "fin": etat["exercices"][i].get("fin")} for i, ex in exos],
        })
    tech_score = sum(n["score"] for n in niveaux)
    tech_total = sum(n["total"] for n in niveaux)
    tech_ok = all(n["reussi"] for n in niveaux)

    quiz = []
    for qid in CONFIG["ordre_quiz"]:
        q = QUIZ[qid]
        total = len(q["questions"])
        score = (etat["quiz"].get(qid) or {}).get("score") or 0
        mini = points_min(q["seuil"], total)
        quiz.append({"id": qid, "titre": q["titre"], "seuil": q["seuil"], "score": score,
                     "total": total, "minimum": mini, "reussi": score >= mini})
    quiz_score = sum(q["score"] for q in quiz)
    quiz_total = sum(q["total"] for q in quiz)
    quiz_ok = all(q["reussi"] for q in quiz)

    brut = tech_score + quiz_score
    maxi = tech_total + quiz_total
    brut_min = sum(n["minimum"] for n in niveaux) + sum(q["minimum"] for q in quiz)
    # Échelle recalée : 0 -> 0 %, minimum des seuils -> 50 %, sans-faute -> 100 %
    if brut <= brut_min:
        note = 50 * brut / brut_min if brut_min else 0
    else:
        note = 50 + 50 * (brut - brut_min) / (maxi - brut_min)
    note = round(note, 1)

    tous = tech_ok and quiz_ok
    nb_rates = sum(not n["reussi"] for n in niveaux) + sum(not q["reussi"] for q in quiz)
    rates = [n["niveau"] for n in niveaux if not n["reussi"]] + [q["id"] for q in quiz if not q["reussi"]]
    if rates == ["dur"] and "cas_seulement_dur_rate" in CONFIG:
        # Tout est réussi sauf la paire d'exercices difficiles : on le dit clairement
        palier = CONFIG["cas_seulement_dur_rate"]
    else:
        palier = CONFIG["paliers"][-1]
        for p in CONFIG["paliers"]:
            if note >= p["min"] and (tous or not p["tous_seuils"]):
                palier = p
                break

    return {
        "niveaux": niveaux, "tech_score": tech_score, "tech_total": tech_total, "tech_ok": tech_ok,
        "quiz": quiz, "quiz_score": quiz_score, "quiz_total": quiz_total, "quiz_ok": quiz_ok,
        "brut": brut, "maxi": maxi, "brut_min": brut_min, "note": note,
        "tous_seuils": tous, "nb_seuils_rates": nb_rates,
        "message": palier["message"], "ton": palier["ton"],
    }
