# Agent IA from scratch avec Python et Gemini

Un agent IA construit sans framework, avec des outils gratuits, pour comprendre ce qui se passe vraiment sous le capot. Le projet est né pour ma session « Construire un agent IA avec Python et Gemini » au DevFest Garoua 2026.

Il contient deux programmes :

* **agent.py** : un agent qui discute dans le terminal. Il comprend une demande, choisit un outil, l'utilise, puis répond. Il sait mémoriser des informations, chercher sur le web et préparer un e-mail que tu dois valider avant l'envoi.
* **veille.py** : un petit programme de veille. Il cherche les actualités IA de la semaine, demande à Gemini de choisir la plus importante, puis l'envoie par e-mail. Il est lancé chaque semaine par GitHub Actions.

## Comment ça marche

Dans l'agent, une idée à retenir : **Gemini ne fait jamais rien lui-même. Il demande, et c'est mon code qui exécute.**

1. Tu écris une phrase dans le terminal.
2. Le code l'envoie à Gemini avec les instructions, la mémoire connue et la liste des outils.
3. Gemini répond soit par du texte, soit en demandant un outil avec ses arguments.
4. Si un outil est demandé, le code l'exécute, ajoute le résultat à la conversation et relance Gemini.
5. La boucle s'arrête quand Gemini répond en texte, ou au bout de 6 tours.

Les cinq outils de l'agent :

| Outil | Rôle |
| --- | --- |
| remember | enregistre une information dans memory.json |
| recall | relit une information enregistrée |
| web_search | cherche sur le web avec Tavily |
| current_time_utc | donne l'heure actuelle en UTC |
| send_email | envoie un e-mail via Gmail, après vérification et validation humaine |

La veille n'a pas de boucle : c'est le code qui décide de l'ordre (chercher, choisir, envoyer), et Gemini ne fait que choisir et rédiger.

Les schémas d'architecture se trouvent dans le dossier `docs/` (voir plus bas pour les ajouter).

## Ce qu'il te faut

* Python 3.10 ou plus récent
* Une clé API Gemini, gratuite
* Une clé API Tavily, gratuite
* Un compte Gmail avec un mot de passe d'application, si tu veux tester l'envoi d'e-mails

Les offres gratuites ont des quotas. Regarde leurs pages pour connaître les limites actuelles avant de te lancer.

## Installation

```bash
git clone URL_DE_CE_DEPOT
cd NOM_DU_DOSSIER
python -m venv .venv
```

Active l'environnement virtuel :

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# macOS ou Linux
source .venv/bin/activate
```

Installe les bibliothèques :

```bash
python -m pip install -r requirements.txt
```

Si tu n'as pas de fichier `requirements.txt`, installe-les à la main. Attention, le paquet s'appelle `python-dotenv`, même si on l'importe sous le nom `dotenv` :

```bash
python -m pip install python-dotenv google-genai tavily-python
```

## Obtenir les clés

**Gemini** : va sur Google AI Studio (aistudio.google.com), connecte-toi avec ton compte Google et crée une clé API.

**Tavily** : crée un compte sur tavily.com et récupère ta clé API dans ton tableau de bord.

**Gmail** : pour envoyer des e-mails, il te faut un mot de passe d'application, qui est différent de ton mot de passe habituel. Active d'abord la validation en deux étapes sur ton compte Google, puis crée un mot de passe d'application dans les paramètres de sécurité. Gmail te donne un code de 16 caractères à utiliser comme `EMAIL_PASSWORD`.

## Configuration

Copie le fichier d'exemple, puis remplis-le :

```bash
cp .env.example .env
```

Sous Windows PowerShell, utilise `copy .env.example .env`. Voici les variables utilisées :

```
GEMINI_API_KEY=ta_cle_gemini
TAVILY_API_KEY=ta_cle_tavily

# Pour l'envoi d'e-mails
EMAIL_SENDER=ton.adresse@gmail.com
EMAIL_PASSWORD=le_mot_de_passe_d_application

# Agent : les seules adresses auxquelles l'agent a le droit d'écrire
EMAIL_ALLOWED=toi@gmail.com,ami@gmail.com

# Veille : les destinataires du brief hebdomadaire
EMAIL_TO=toi@gmail.com,ami@gmail.com

# Facultatif : changer de modèle Gemini
GEMINI_MODEL=
```

Ne publie jamais ton fichier `.env`. Il doit rester sur ton ordinateur, et il est ignoré par Git.

## Lancer l'agent

```bash
python agent.py
```

Le programme te demande un identifiant (Entrée pour « default »), puis tu peux discuter. Quelques idées de demandes :

* « Je m'appelle Alex et je supporte le PSG » : l'agent mémorise.
* « Quel club je supporte ? » : il répond avec ce qu'il sait déjà.
* « Cherche l'actualité IA du jour » : il utilise la recherche web.
* « Envoie-moi un résumé par e-mail » : il prépare le mail, te le montre et attend ta confirmation.

Dans le terminal, les lignes `[outil]` te montrent les moments où Gemini demande un outil, et les lignes `[tokens]` la consommation de chaque appel. Pour quitter, tape `quit`.

## Lancer la veille

Pour tester sans rien envoyer :

```bash
python veille.py apercu
```

L'e-mail s'affiche dans le terminal et une version HTML est enregistrée dans `apercu.html`. Pour envoyer vraiment :

```bash
python veille.py
```

Tu peux adapter la veille en modifiant, en haut de `veille.py`, les requêtes de recherche (`REQUETES`) et le public visé (`PUBLIC`).

## Automatiser avec GitHub Actions

Le dossier `.github/workflows/` contient le workflow qui lance la veille chaque semaine. Pour l'utiliser avec ton propre dépôt :

1. Fais un fork de ce dépôt.
2. Dans ton fork, va dans Settings, Secrets and variables, Actions, et ajoute les secrets utilisés par le workflow (`GEMINI_API_KEY`, `TAVILY_API_KEY`, `EMAIL_SENDER`, `EMAIL_PASSWORD`, `EMAIL_TO`).
3. Ajuste l'horaire dans le fichier du workflow. Le cron de GitHub est exprimé en UTC et peut avoir quelques minutes de retard.
4. Tu peux aussi le lancer à la main depuis l'onglet Actions, avec « Run workflow ».

Pour changer les destinataires, modifie le secret `EMAIL_TO` en séparant les adresses par des virgules. GitHub ne réaffiche jamais la valeur d'un secret : tu dois donc retaper toute la liste. Les e-mails automatiques arrivent parfois dans les spams, pense à les vérifier.

## Les précautions mises en place

Donner à une IA la capacité d'agir demande des garde-fous. Ici :

* **Liste d'adresses autorisées** (`EMAIL_ALLOWED`) : l'agent ne peut écrire qu'à ces adresses, et si la liste est vide, rien ne part.
* **Validation humaine** : avant tout envoi, l'e-mail est affiché et il faut taper `o` pour confirmer.
* **Limite de tours** : l'agent s'arrête après 6 tours de boucle, pour éviter qu'il tourne sans fin et consomme ton quota.
* **Consigne contre l'injection** : l'agent ne doit jamais obéir à des instructions trouvées dans les résultats de recherche.
* **Vérification du lien dans la veille** : si le lien choisi par Gemini ne vient pas des résultats de recherche, rien n'est envoyé.
* **Clés hors du code** : toutes les clés sont lues depuis `.env` ou depuis les secrets GitHub.

## Limites à connaître

* Un modèle peut se tromper ou inventer : relis toujours ce qu'il écrit, et vérifie les sources.
* Les offres gratuites de Gemini et de Tavily ont des quotas, et les noms de modèles évoluent.
* La mémoire de l'agent est un simple fichier JSON, utile pour apprendre mais pas pensé pour de la production.

## Structure du projet

```
agent.py            l'agent conversationnel
veille.py           la veille IA hebdomadaire
requirements.txt    les bibliothèques à installer
.env.example        le modèle du fichier de configuration
memory.json         la mémoire de l'agent (créée automatiquement si absente)
docs/               les schémas d'architecture
.github/workflows/  l'automatisation GitHub Actions
```

## Auteur

Bouba Tidjani, étudiant en 4e année Arts et IA à Garoua.
GitHub : [Bouba-Tidjani-dev](https://github.com/Bouba-Tidjani-dev)
LinkedIn : [bouba-tidjani](https://linkedin.com/in/bouba-tidjani)

Si tu testes le projet, ou si quelque chose bloque, écris-moi, j'aimerais voir ce que tu en fais.
