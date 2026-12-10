# SimuInterview.Python

Simulation d'entretien technique Python en local, dans l'esprit de Coderbyte. Les exercices sont de l'algorithmique pure : le candidat code directement dans le navigateur, sous chrono, puis enchaîne sur des quiz. À la fin, il obtient une note sur 100 et un verdict du type « Tu passes chez Odoo ».

## Lancer l'application

Il faut Python 3.10 ou plus récent.

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux / macOS : source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Ouvre ensuite http://127.0.0.1:5000 dans ton navigateur.

## Déroulement

### 1. Partie technique : 8 exercices, 80 minutes

| Niveau | Exercices | Seuil (sur la paire, /20) |
|---|---|---|
| Très facile | Somme des nombres pairs · Inverser les mots | 75 % (15/20) |
| Facile | Palindrome · Fréquence des mots | 70 % (14/20) |
| Moyen | Fusionner des intervalles · Parenthèses équilibrées | 60 % (12/20) |
| Dur | Plus longue sous-chaîne sans répétition · Ordre topologique | 50 % (10/20) |

- **10 minutes par exercice.** À la fin du chrono, le code est validé automatiquement.
- **Pas de retour en arrière** : un exercice validé est terminé.
- **Tester** lance les 3 exemples de l'énoncé, avec 4 lancements maximum par exercice.
- **Valider** lance les 10 tests cachés : 1 point par test réussi, donc chaque exercice est noté sur 10 et la partie technique sur 80.
- La partie technique est réussie si **chaque paire** atteint son seuil.

### 2. Quiz : 53 questions

| Quiz | Questions | Seuil |
|---|---|---|
| Bases de Python | 20 | 65 % |
| Orienté objet en Python | 20 | 65 % |
| Git et GitHub | 5 | 50 % |
| SQL, bases de données et SGBD | 8 | 50 % |

Chaque bonne réponse vaut 1 point. L'ordre des choix est mélangé à chaque simulation.

### 3. Note et verdict

Le total brut est sur 133 points (80 + 53). Il est converti en note sur 100 :

- 0 point = 0 ;
- atteindre **tout juste** chaque seuil (84 points) = **50** ;
- sans-faute (133 points) = 100.

| Condition | Message |
|---|---|
| Tous les seuils atteints et note ≥ 85 | Tu passes chez Odoo tranquille |
| Tous les seuils atteints et note ≥ 65 | Tu passes chez Odoo |
| Tous les seuils atteints | À la limite de ne pas passer chez Odoo |
| Note ≥ 45 (au moins un seuil raté) | À la limite de passer chez Odoo |
| Note ≥ 35 | Encore du travail à fournir pour s'approcher d'Odoo |
| Note ≥ 20 | Mauvais résultat |
| Moins de 20 | Encore beaucoup de travail |

Les résultats sont enregistrés dans le dossier `resultats/` (un fichier JSON par simulation, avec le code rendu).

## Modifier le contenu

Tout se trouve dans `data/` :

- `config.json` : durée par exercice, nombre de lancements de test, seuils et paliers de messages ;
- `exercices.json` : énoncés, code de départ, 3 exemples visibles et 10 tests cachés par exercice (`args` = arguments de la fonction, `attendu` = valeur attendue) ;
- `quiz/*.json` : questions des quiz (`reponse` = index de la bonne réponse dans `choix`, en partant de 0).

Pense à redémarrer `python app.py` après une modification.

## Sécurité

Le code du candidat est exécuté sur la machine, dans un processus Python séparé, avec une limite de temps par test (2 s) et par lancement (15 s). Sous Linux et macOS, la mémoire est aussi limitée. Ce n'est pas un vrai bac à sable : l'outil est prévu pour s'entraîner en local, pas pour être exposé sur Internet.

## Structure

```
app.py               routes Flask (exercices, quiz, résultats)
simu/contenu.py      chargement du contenu et calcul des scores
simu/execution.py    lancement du code dans un sous-processus
simu/runner.py       exécution des tests côté sous-processus
templates/           pages HTML
static/              CSS, JS et éditeur CodeMirror 5 (licence MIT)
data/                configuration, exercices et quiz
```
