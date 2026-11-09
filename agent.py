"""Agent conversationnel avec Gemini, outils locaux et mémoire JSON persistante."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from tavily import TavilyClient

load_dotenv()

MEMORY_FILE = Path("memory.json")
MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash"


# ---------- MÉMOIRE ----------

def load_memory() -> dict:
    if not MEMORY_FILE.exists():
        return {}

    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save_memory(memory: dict) -> None:
    MEMORY_FILE.write_text(
        json.dumps(memory, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def remember(user_id: str, key: str, value: str) -> str:
    """Enregistre une information pour un utilisateur."""
    memory = load_memory()
    memory.setdefault(user_id, {})[key] = value
    save_memory(memory)
    return f"Information enregistrée : {key}."


def recall(user_id: str, key: str) -> str:
    """Récupère une information enregistrée."""
    saved = load_memory().get(user_id, {})
    value = saved.get(key)

    if value is not None:
        return value

    if saved:
        return f"Clé introuvable. Clés disponibles : {', '.join(saved)}."

    return "Aucune information enregistrée."


# ---------- RECHERCHE WEB ----------

def web_search(query: str, max_results: int = 3) -> str:
    """Recherche sur le Web avec Tavily."""
    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        return "Recherche Web indisponible : clé TAVILY_API_KEY manquante."

    response = TavilyClient(api_key=api_key).search(
        query=query,
        search_depth="basic",
        max_results=max(1, min(int(max_results), 5)),
    )

    results = response.get("results", [])

    if not results:
        return "Aucun résultat trouvé."

    return "\n\n".join(
        f"Titre : {result.get('title', 'Sans titre')}\n"
        f"URL : {result.get('url', '')}\n"
        f"Résumé : {result.get('content', '')}"
        for result in results
    )


def current_time_utc() -> str:
    """Renvoie l'heure actuelle en UTC."""
    return datetime.now(timezone.utc).isoformat()


# ---------- OUTILS POUR GEMINI ----------

TOOLS = [
    types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="remember",
                description="Enregistre un fait ou une préférence pour l'utilisateur actuel.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "key": types.Schema(
                            type=types.Type.STRING,
                            description="Le nom de l'information à enregistrer.",
                        ),
                        "value": types.Schema(
                            type=types.Type.STRING,
                            description="L'information à enregistrer.",
                        ),
                    },
                    required=["key", "value"],
                ),
            ),
            types.FunctionDeclaration(
                name="recall",
                description="Récupère une information précédemment enregistrée pour l'utilisateur actuel.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "key": types.Schema(
                            type=types.Type.STRING,
                            description="Le nom de l'information à récupérer.",
                        ),
                    },
                    required=["key"],
                ),
            ),
            types.FunctionDeclaration(
                name="web_search",
                description="Recherche des informations récentes sur Internet et renvoie les sources.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "query": types.Schema(
                            type=types.Type.STRING,
                            description="La question ou les termes à rechercher.",
                        ),
                        "max_results": types.Schema(
                            type=types.Type.INTEGER,
                            description="Nombre de résultats souhaités, entre 1 et 5.",
                        ),
                    },
                    required=["query", "max_results"],
                ),
            ),
            types.FunctionDeclaration(
                name="current_time_utc",
                description="Renvoie la date et l'heure actuelles en UTC.",
            ),
        ]
    )
]


# ---------- EXÉCUTION DES OUTILS ----------

def run_tool(name: str, arguments: dict, user_id: str) -> str:
    if name == "remember":
        return remember(user_id, **arguments)

    if name == "recall":
        return recall(user_id, **arguments)

    if name == "web_search":
        return web_search(**arguments)

    if name == "current_time_utc":
        return current_time_utc()

    return f"Outil inconnu : {name}"


# ---------- AGENT GEMINI ----------

def ask_agent(message: str, user_id: str = "default") -> str:
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY est absente. Vérifie ton fichier .env."
        )

    client = genai.Client(api_key=api_key)

    # Charge la mémoire de l'utilisateur pour la donner directement au modèle.
    known = load_memory().get(user_id, {})
    known_text = json.dumps(known, ensure_ascii=False) if known else "aucune"

    instructions = (
        "Tu es un assistant concis qui répond toujours en français. "
        f"Informations déjà connues sur l'utilisateur : {known_text}. "
        "Utilise-les directement pour répondre, sans appeler recall. "
        "Utilise remember pour mémoriser une nouvelle information, avec une clé courte "
        "en français, par exemple club_supporte. "
        "Utilise web_search pour les informations actuelles et cite les URL des sources "
        "obtenues. Utilise current_time_utc si l'utilisateur demande l'heure UTC. "
        "N'invente jamais les résultats d'un outil."
    )

    # Historique de la conversation.
    contents = [
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message)],
        )
    ]

    # Limite le nombre de tours pour éviter une boucle infinie.
    for _ in range(6):
        response = client.models.generate_content(
            model=MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=instructions,
                tools=TOOLS,
            ),
        )

        # Affiche la consommation de tokens de cet appel.
        usage = response.usage_metadata
        if usage:
            print(
                f"[tokens] entrée: {usage.prompt_token_count or 0}, "
                f"sortie: {usage.candidates_token_count or 0}, "
                f"réflexion: {usage.thoughts_token_count or 0}"
            )

        if not response.candidates:
            return "Gemini n'a pas fourni de réponse exploitable."

        model_content = response.candidates[0].content

        # Conserve la réponse complète du modèle dans l'historique.
        contents.append(model_content)

        # Récupère les appels d'outils, même si parts est vide ou None.
        calls = [
            part.function_call
            for part in (model_content.parts or [])
            if part.function_call
        ]

        # Aucun outil demandé : on renvoie la réponse finale.
        if not calls:
            return response.text or "Je n'ai pas pu générer de réponse textuelle."

        # Regroupe toutes les réponses d'outils du tour dans un seul message.
        response_parts = []

        for call in calls:
            try:
                arguments = dict(call.args) if call.args else {}
                print(f"[outil] {call.name} {arguments}")
                result = run_tool(call.name, arguments, user_id)
            except Exception as error:
                result = f"Erreur lors de l'exécution de l'outil : {error}"

            response_parts.append(
                types.Part.from_function_response(
                    name=call.name,
                    response={"result": result},
                )
            )

        contents.append(
            types.Content(
                role="user",
                parts=response_parts,
            )
        )

    return "Trop d'étapes, j'arrête."


# ---------- PROGRAMME PRINCIPAL ----------

def main() -> None:
    user_id = input("Identifiant (Entrée = default) > ").strip() or "default"

    print(f"Agent prêt pour '{user_id}'. Tapez 'quit' pour sortir.")

    while True:
        message = input("Vous > ").strip()

        if message.lower() in {"quit", "exit", "q"}:
            print("À bientôt !")
            break

        if message:
            try:
                print(f"Agent > {ask_agent(message, user_id)}")
            except Exception as error:
                print(f"Erreur : {error}")


if __name__ == "__main__":
    main()