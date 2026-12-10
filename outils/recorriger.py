"""Outil du formateur : recorrige un rapport .json envoyé par un candidat.

    python outils/recorriger.py Rapport-SimuInterview-Sarah-2026-12-10.json

Le code de chaque exercice est relancé sur les 10 tests cachés et les réponses aux quiz
sont recomptées à partir des choix enregistrés. Toute différence avec les scores
annoncés dans le rapport est signalée (rapport modifié à la main, triche…).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from simu.contenu import CONFIG, EXERCICES, QUIZ, bilan  # noqa: E402
from simu.execution import executer  # noqa: E402


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        rapport = json.load(f)

    par_id = {e["id"]: e for e in rapport["exercices"]}
    etat = {"exercices": [], "quiz": {}}
    ecarts = 0
    print(f"Candidat : {rapport['nom']} · simulation du {rapport['debut']}\n")
    print("EXERCICES                                annoncé  recalculé")
    for ex in EXERCICES:
        e = par_id.get(ex["id"], {})
        res = executer(e.get("code", ""), ex["fonction"], ex["tests"],
                       CONFIG["timeout_par_test_secondes"], CONFIG["timeout_total_secondes"])
        score = sum(1 for r in res["resultats"] if r["ok"])
        etat["exercices"].append({"score": score})
        alerte = "" if score == e.get("score") else "   <-- ÉCART"
        ecarts += bool(alerte)
        print(f"  {ex['titre'][:38]:38} {str(e.get('score')):>7}  {score:>9}{alerte}")

    print("\nQUIZ")
    quiz_rapport = {q["id"]: q for q in rapport["quiz"]}
    for qid in CONFIG["ordre_quiz"]:
        lignes = quiz_rapport.get(qid, {}).get("questions", [])
        reponses = [l.get("index_donne") for l in lignes]
        score = sum(1 for n, question in enumerate(QUIZ[qid]["questions"])
                    if n < len(reponses) and reponses[n] == question["reponse"])
        etat["quiz"][qid] = {"score": score}
        annonce = quiz_rapport.get(qid, {}).get("score")
        alerte = "" if score == annonce else "   <-- ÉCART"
        ecarts += bool(alerte)
        print(f"  {QUIZ[qid]['titre'][:38]:38} {str(annonce):>7}  {score:>9}{alerte}")

    b = bilan(etat)
    annonce = rapport.get("bilan", {})
    print(f"\nNote recalculée : {b['note']}/100 ({b['brut']}/{b['maxi']}) · annoncée : {annonce.get('note')}/100")
    print(f"Verdict recalculé : {b['message']}")
    if ecarts or b["note"] != annonce.get("note"):
        print("\n⚠ Le rapport ne correspond pas au recalcul : à vérifier avec le candidat.")
    else:
        print("\n✓ Le rapport est cohérent avec le recalcul.")


if __name__ == "__main__":
    main()
