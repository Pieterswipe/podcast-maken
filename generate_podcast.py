import sys
import os
import re
import subprocess
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

# Laad de API-sleutel uit het .env bestand
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Stem per spreker (OpenAI heeft 6 stemmen: alloy, echo, fable, onyx, nova, shimmer)
STEMMEN = {
    "Spreker1": "alloy",
    "Spreker2": "echo",
}


def maak_gespreksscript(tekst: str) -> str:
    """Stuur de tekst naar GPT en vraag een podcastgesprek terug."""
    print("Script aan het schrijven...")
    antwoord = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": (
                    "Jij bent een podcastschrijver. Zet de gegeven tekst om naar een "
                    "levendig gesprek tussen twee sprekers: Spreker1 en Spreker2. "
                    "Schrijf in het Nederlands. "
                    "Gebruik exact dit formaat voor elke zin (één zin per regel):\n"
                    "Spreker1: [zin]\n"
                    "Spreker2: [zin]\n"
                    "Wissel steeds af. Geen extra tekst of uitleg, alleen het gesprek."
                ),
            },
            {"role": "user", "content": tekst},
        ],
    )
    return antwoord.choices[0].message.content


def maak_audio_fragment(tekst: str, stem: str, bestandsnaam: str):
    """Zet één zin om naar een audiobestand."""
    antwoord = client.audio.speech.create(
        model="tts-1",
        voice=stem,
        input=tekst,
    )
    antwoord.stream_to_file(bestandsnaam)


def genereer_podcast(invoertekst: str, uitvoerbestand: str = "podcast_output.mp3"):
    """Hoofdfunctie: tekst → script → audio → podcast."""

    # Stap 1: Maak het gespreksscript
    script = maak_gespreksscript(invoertekst)
    print("\n--- Gegenereerd script ---")
    print(script)
    print("--------------------------\n")

    # Stap 2: Splits het script per regel
    regels = [r.strip() for r in script.strip().splitlines() if r.strip()]

    # Stap 3: Zet elke regel om naar audio
    tijdelijke_bestanden = []

    for i, regel in enumerate(regels):
        # Zoek de spreker en de tekst
        match = re.match(r"^(Spreker1|Spreker2):\s*(.+)$", regel)
        if not match:
            continue

        spreker = match.group(1)
        zin = match.group(2)
        stem = STEMMEN[spreker]

        print(f"Audio maken voor {spreker}: {zin[:50]}...")

        tijdelijk = f"fragment_{i}.mp3"
        maak_audio_fragment(zin, stem, tijdelijk)
        tijdelijke_bestanden.append(tijdelijk)

    # Stap 4: Plak alle fragmenten aan elkaar via ffmpeg
    print("\nPodcast aan het samenstellen...")
    lijst_bestand = "fragmenten_lijst.txt"
    with open(lijst_bestand, "w") as f:
        for bestand in tijdelijke_bestanden:
            f.write(f"file '{bestand}'\n")

    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lijst_bestand, "-c", "copy", uitvoerbestand],
        check=True,
        capture_output=True,
    )

    # Stap 5: Ruim tijdelijke bestanden op
    for bestand in tijdelijke_bestanden:
        Path(bestand).unlink(missing_ok=True)
    Path(lijst_bestand).unlink(missing_ok=True)

    print(f"\nKlaar! Podcast opgeslagen als: {uitvoerbestand}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Gebruik: python generate_podcast.py \"Hier komt jouw tekst\"")
        sys.exit(1)

    invoer = " ".join(sys.argv[1:])
    genereer_podcast(invoer)
