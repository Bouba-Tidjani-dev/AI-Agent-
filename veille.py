"""La news IA de la semaine : cherche, choisit, envoie."""

import json
import os
import smtplib
import sys
from datetime import date
from email.message import EmailMessage

from dotenv import load_dotenv
from google import genai
from google.genai import types
from tavily import TavilyClient

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.8-flash"

# Les réglages que chacun peut changer pour adapter l'agent.
PUBLIC = "étudiants et jeunes développeurs francophones d'Afrique"
REQUETES = [
    "AI news this week major announcement breakthrough",
    "intelligence artificielle annonce majeure cette semaine",
]

CONSIGNES = f"""Tu choisis LA news IA de la semaine pour : {PUBLIC}.

Critères : choisis l'actualité la plus importante de la semaine, celle qui aura
le plus de conséquences réelles pour ce public. Elle doit reposer sur un fait
concret dans les articles fournis (une sortie, un résultat, une découverte, une
décision), et pouvoir s'expliquer sans jargon. Préfère une actualité rapportée
par plusieurs articles. Évite la publicité, les rumeurs et les annonces purement
commerciales.

Honnêteté :
1. Attribue toujours une affirmation à sa source (« selon la société X »).
2. Distingue ce qui est annoncé de ce qui est confirmé. Ne présente jamais comme
   établi un résultat qui n'a pas été validé de façon indépendante.
3. Le titre ne doit pas affirmer comme un fait ce qui n'est qu'une annonce.

Règles :
1. Choisis une seule actualité parmi les articles fournis.
2. Utilise uniquement le contenu fourni. N'invente rien. Recopie l'URL exactement.
3. Si aucune actualité ne mérite d'être envoyée, réponds {{"rien": true}}.

Réponds uniquement en JSON, avec ce format :
{{
  "titre": "titre court et prudent",
  "ce_qui_sest_passe": "2 à 3 phrases simples, avec les sources des affirmations",
  "pourquoi_ca_compte": "1 à 2 phrases",
  "reste_a_confirmer": "1 phrase sur ce qui n'est pas encore vérifié, ou une chaîne vide",
  "a_retenir": "1 phrase",
  "url": "lien exact de l'article"
}}"""


def variable(nom: str) -> str:
    """Lit une variable du .env, ou s'arrête avec un message clair."""
    valeur = os.getenv(nom)

    if not valeur:
        raise SystemExit(f"{nom} est absente de ton fichier .env")

    return valeur


def chercher() -> list[dict]:
    """Les yeux : cherche les actualités des 7 derniers jours avec Tavily."""
    client = TavilyClient(api_key=variable("TAVILY_API_KEY"))
    articles = []
    deja_vus = set()

    for requete in REQUETES:
        reponse = client.search(
            query=requete,
            topic="news",
            days=7,
            max_results=6,
        )

        for resultat in reponse.get("results", []):
            url = resultat.get("url", "")

            # On ignore les liens vides, les doublons et les pages d'index.
            if not url or url in deja_vus or "/tag/" in url or "/category/" in url:
                continue

            deja_vus.add(url)
            articles.append(
                {
                    "titre": resultat.get("title", ""),
                    "url": url,
                    "date": resultat.get("published_date", ""),
                    "extrait": resultat.get("content", ""),
                }
            )

    return articles


def choisir(articles: list[dict]) -> dict | None:
    """Le cerveau : Gemini choisit LA news de la semaine, ou rien."""
    client = genai.Client(api_key=variable("GEMINI_API_KEY"))

    reponse = client.models.generate_content(
        model=MODEL,
        contents=(
            f"Date du jour : {date.today().isoformat()}\n\n"
            f"Articles :\n{json.dumps(articles, ensure_ascii=False)}"
        ),
        config=types.GenerateContentConfig(
            system_instruction=CONSIGNES,
            response_mime_type="application/json",
        ),
    )

    try:
        choix = json.loads(reponse.text)
    except (json.JSONDecodeError, TypeError):
        raise SystemExit(f"Réponse de Gemini illisible :\n{reponse.text}")

    if choix.get("rien"):
        return None

    # Sécurité : le lien choisi doit venir de la recherche, pas de l'imagination du modèle.
    if choix.get("url") not in {article["url"] for article in articles}:
        raise SystemExit("Le lien choisi ne vient pas de la recherche : rien n'est envoyé.")

    return choix


def envoyer(choix: dict, apercu: bool) -> None:
    """Les mains : écrit l'email et l'envoie (ou l'affiche en mode aperçu)."""
    blocs = [
        choix["titre"],
        f"Ce qui s'est passé\n{choix['ce_qui_sest_passe']}",
        f"Pourquoi ça compte\n{choix['pourquoi_ca_compte']}",
    ]

    # Le bloc « À vérifier » n'apparaît que s'il y a quelque chose à dire.
    if choix.get("reste_a_confirmer"):
        blocs.append(f"À vérifier\n{choix['reste_a_confirmer']}")

    blocs += [
        f"À retenir : {choix['a_retenir']}",
        f"Lire la source : {choix['url']}",
        "Pour ne plus recevoir ce message, réponds simplement « stop ».",
    ]

    corps = "\n\n".join(blocs) + "\n"

    if apercu:
        print("----- APERÇU (rien n'est envoyé) -----\n")
        print(corps)
        return

    expediteur = variable("EMAIL_SENDER")
    mot_de_passe = variable("EMAIL_PASSWORD")
    destinataires = [
        adresse.strip()
        for adresse in variable("EMAIL_TO").split(",")
        if adresse.strip()
    ]

    message = EmailMessage()
    message["Subject"] = f"La news IA de la semaine : {choix['titre']}"
    message["From"] = f"Brief IA <{expediteur}>"
    # Les destinataires ne se voient pas : on les passe à part, pas dans l'en-tête.
    message["To"] = expediteur
    message.set_content(corps)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as serveur:
        serveur.login(expediteur, mot_de_passe)
        serveur.send_message(message, to_addrs=destinataires)

    print(f"Email envoyé à {len(destinataires)} personne(s).")


def main() -> None:
    articles = chercher()
    print(f"{len(articles)} articles trouvés.")

    if not articles:
        print("Aucun article cette semaine : rien n'est envoyé.")
        return

    choix = choisir(articles)

    if choix is None:
        print("Aucune actualité à la hauteur cette semaine : rien n'est envoyé.")
        return

    print(f"Choix de Gemini : {choix['titre']}\n")
    envoyer(choix, apercu="apercu" in sys.argv)


if __name__ == "__main__":
    main()