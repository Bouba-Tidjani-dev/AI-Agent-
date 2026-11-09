import os

from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

for modele in client.models.list():
    actions = modele.supported_actions or []

    # On ne garde que les modèles Gemini capables de générer du texte.
    if "gemini" in modele.name and "generateContent" in actions:
        print(modele.name.replace("models/", ""), "|", modele.display_name)