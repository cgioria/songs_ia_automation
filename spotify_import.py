"""
Importa una lista de canciones y crea automáticamente la playlist en tu
cuenta de Spotify. La lista de canciones puede venir de dos modos:

    - Modo archivo (default): un JSON pegado a mano en input/.
    - Modo prompt: se lo pedís a una IA (Claude u OpenAI) y el script genera
      el JSON por vos.

Requisitos:
    pip install -r requirements_spotify_only.txt

Variables de entorno necesarias:
    SPOTIFY_CLIENT_ID      -> Client ID de tu app en Spotify for Developers
    SPOTIFY_CLIENT_SECRET  -> Client Secret de esa app
    SPOTIFY_REDIRECT_URI   -> ej: http://127.0.0.1:8888/callback
                              (debe coincidir EXACTO con lo configurado en el dashboard)
    ANTHROPIC_API_KEY      -> solo si usás --motor claude (default)
    OPENAI_API_KEY         -> solo si usás --motor openai

Uso — modo archivo:
    1) Pegá la lista de canciones en input/canciones.json, con este formato:
       [
         {"title": "Nombre de la canción", "artist": "Nombre del artista"},
         {"title": "Otra canción", "artist": "Otro artista"}
       ]

    2) Corré:
       python spotify_import.py canciones.json --nombre "Mi playlist con IA"
       python spotify_import.py canciones.json --nombre "Fiesta" --publica

Uso — modo prompt:
    python spotify_import.py --prompt "40 canciones de rock argentino" --nombre "Rock AR"
    python spotify_import.py --prompt-file p1 --motor openai --nombre "Playlist"

    El archivo se busca dentro de input/, el prompt (--prompt-file) dentro de
    prompts/. El resultado (URL de la playlist y canciones no encontradas) se
    guarda como JSON en listas/; en modo prompt, la lista generada también se
    guarda en input/ como registro.
"""

import os
import re
import sys
import json
import time
import argparse
from pathlib import Path
from datetime import datetime

import spotipy
from spotipy.oauth2 import SpotifyOAuth
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
INPUT_DIR = BASE_DIR / "input"
LISTAS_DIR = BASE_DIR / "listas"
PROMPTS_DIR = BASE_DIR / "prompts"

SPOTIFY_SCOPE = "playlist-modify-public playlist-modify-private"

ANTHROPIC_MODEL = "claude-opus-4-8"
OPENAI_MODEL = "gpt-5.5"

CANCIONES_SCHEMA = {
    "type": "object",
    "properties": {
        "canciones": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "artist": {"type": "string"},
                    "motivo": {"type": "string"},
                },
                "required": ["title", "artist"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["canciones"],
    "additionalProperties": False,
}

PROMPT_JSON_OPENAI = (
    'Devolvé la respuesta como un objeto JSON con esta forma exacta: '
    '{"canciones": [{"title": "...", "artist": "..."}]}. '
    'No agregues texto ni explicaciones fuera del JSON.'
)


def _validar_canciones(canciones) -> None:
    if not isinstance(canciones, list) or not canciones:
        print("El JSON debe ser una lista no vacía de canciones.")
        sys.exit(1)


def cargar_canciones(nombre_archivo: str) -> list[dict]:
    path = INPUT_DIR / Path(nombre_archivo).name

    if not path.exists():
        print(f"No encontré el archivo: {path}")
        sys.exit(1)

    with open(path, "r", encoding="utf-8") as f:
        try:
            canciones = json.load(f)
        except json.JSONDecodeError as e:
            print("El archivo no tiene un JSON válido:", e)
            sys.exit(1)

    _validar_canciones(canciones)
    return canciones


def cargar_prompt(nombre_archivo: str) -> str:
    path = PROMPTS_DIR / Path(nombre_archivo).name

    if not path.exists():
        print(f"No encontré el archivo de prompt: {path}")
        sys.exit(1)

    return path.read_text(encoding="utf-8").strip()


def generar_canciones_con_claude(prompt: str) -> list[dict]:
    import anthropic

    client = anthropic.Anthropic()
    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=8000,
        output_config={"format": {"type": "json_schema", "schema": CANCIONES_SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    texto = next(b.text for b in response.content if b.type == "text")
    return json.loads(texto)["canciones"]


def generar_canciones_con_openai(prompt: str) -> list[dict]:
    from openai import OpenAI

    client = OpenAI()
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": PROMPT_JSON_OPENAI},
            {"role": "user", "content": prompt},
        ],
    )
    return json.loads(response.choices[0].message.content)["canciones"]


def generar_canciones_con_ia(prompt: str, motor: str) -> list[dict]:
    env_var = "ANTHROPIC_API_KEY" if motor == "claude" else "OPENAI_API_KEY"
    if not os.environ.get(env_var):
        print(f"Falta la variable de entorno {env_var} en tu .env para usar --motor {motor}.")
        sys.exit(1)

    if motor == "claude":
        canciones = generar_canciones_con_claude(prompt)
    else:
        canciones = generar_canciones_con_openai(prompt)

    _validar_canciones(canciones)
    return canciones


def guardar_canciones_generadas(nombre: str, canciones: list[dict]) -> Path:
    INPUT_DIR.mkdir(exist_ok=True)

    slug = re.sub(r"[^\w\-]+", "_", nombre).strip("_") or "canciones"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = INPUT_DIR / f"{slug}_{timestamp}.json"

    with open(path, "w", encoding="utf-8") as f:
        json.dump(canciones, f, ensure_ascii=False, indent=2)

    return path


def get_spotify_client() -> spotipy.Spotify:
    auth_manager = SpotifyOAuth(
        client_id=os.environ["SPOTIFY_CLIENT_ID"],
        client_secret=os.environ["SPOTIFY_CLIENT_SECRET"],
        redirect_uri=os.environ["SPOTIFY_REDIRECT_URI"],
        scope=SPOTIFY_SCOPE,
        open_browser=True,
    )
    return spotipy.Spotify(auth_manager=auth_manager)


def buscar_uris(sp: spotipy.Spotify, canciones: list[dict]) -> tuple[list[str], list[dict]]:
    """Busca cada canción en Spotify. Devuelve (uris_encontradas, canciones_no_encontradas)."""
    uris = []
    no_encontradas = []

    for cancion in canciones:
        query = f"track:{cancion['title']} artist:{cancion['artist']}"
        resultado = sp.search(q=query, type="track", limit=1)
        items = resultado["tracks"]["items"]

        if not items:
            # fallback: búsqueda más laxa, sin filtros de campo exactos
            query_laxa = f"{cancion['title']} {cancion['artist']}"
            resultado = sp.search(q=query_laxa, type="track", limit=1)
            items = resultado["tracks"]["items"]

        if items:
            uris.append(items[0]["uri"])
        else:
            no_encontradas.append(cancion)

        time.sleep(0.05)  # evitar saturar la API

    return uris, no_encontradas


def crear_playlist(sp: spotipy.Spotify, nombre: str, descripcion: str,
                    uris: list[str], publica: bool = False) -> str:
    # Spotify deprecó POST /users/{user_id}/playlists en la migración de feb 2026
    # (devuelve 403 en apps en Development Mode desde el 09/03/2026). El reemplazo
    # es POST /me/playlists, que spotipy aún no expone como método propio, así que
    # lo llamamos directo con el cliente HTTP interno.
    playlist = sp._post(
        "me/playlists",
        payload={
            "name": nombre,
            "public": publica,
            "description": descripcion,
        },
    )

    # Spotify acepta como máximo 100 tracks por llamada
    for i in range(0, len(uris), 100):
        sp.playlist_add_items(playlist["id"], uris[i:i + 100])

    return playlist["external_urls"]["spotify"]


def guardar_resultado(nombre: str, url: str, canciones: list[dict],
                       no_encontradas: list[dict]) -> Path:
    LISTAS_DIR.mkdir(exist_ok=True)

    slug = re.sub(r"[^\w\-]+", "_", nombre).strip("_") or "playlist"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = LISTAS_DIR / f"{slug}_{timestamp}.json"

    resultado = {
        "nombre": nombre,
        "url": url,
        "fecha": datetime.now().isoformat(),
        "total_canciones": len(canciones),
        "encontradas": len(canciones) - len(no_encontradas),
        "no_encontradas": no_encontradas,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)

    return path


def main():
    parser = argparse.ArgumentParser(description="Importa canciones a una playlist nueva de Spotify.")
    parser.add_argument("archivo", nargs="?",
                         help="Nombre del archivo JSON dentro de input/ con la lista de canciones (modo archivo)")
    parser.add_argument("--prompt", help="Prompt para generar la lista de canciones con IA (modo prompt)")
    parser.add_argument("--prompt-file",
                         help="Nombre de un archivo de texto dentro de prompts/ con el prompt (modo prompt)")
    parser.add_argument("--motor", choices=["claude", "openai"], default="claude",
                         help="Motor de IA a usar en modo prompt (default: claude)")
    parser.add_argument("--nombre", default="Playlist con IA", help="Nombre de la playlist")
    parser.add_argument("--publica", action="store_true", help="Crear la playlist como pública (default: privada)")
    args = parser.parse_args()

    modo_prompt = args.prompt or args.prompt_file
    if modo_prompt and args.archivo:
        parser.error("Usá un archivo (modo archivo) o --prompt/--prompt-file (modo prompt), no ambos.")
    if not modo_prompt and not args.archivo:
        parser.error("Pasá un archivo (modo archivo) o --prompt/--prompt-file (modo prompt).")

    if modo_prompt:
        prompt = args.prompt or cargar_prompt(args.prompt_file)
        print(f"Generando canciones con IA (motor: {args.motor})...")
        canciones = generar_canciones_con_ia(prompt, args.motor)
        ruta_canciones = guardar_canciones_generadas(args.nombre, canciones)
        print(f"Generadas {len(canciones)} canciones -> guardadas en {ruta_canciones}")
    else:
        canciones = cargar_canciones(args.archivo)
        print(f"Cargadas {len(canciones)} canciones desde {args.archivo}")

    print("Conectando con Spotify (se abrirá el navegador para autorizar)...")
    sp = get_spotify_client()

    print("Buscando canciones en el catálogo de Spotify...")
    uris, no_encontradas = buscar_uris(sp, canciones)
    print(f"Encontradas: {len(uris)} / {len(canciones)}")

    if not uris:
        print("No se encontró ninguna canción en Spotify. Abortando.")
        sys.exit(1)

    descripcion = "Generada con IA e importada automáticamente."

    print("Creando la playlist en Spotify...")
    url = crear_playlist(sp, args.nombre, descripcion, uris, publica=args.publica)

    print("\n✅ Playlist creada con éxito:")
    print(url)

    if no_encontradas:
        print(f"\n⚠️  {len(no_encontradas)} canciones no se encontraron en Spotify:")
        for c in no_encontradas:
            print(f"   - {c['title']} — {c['artist']}")

    ruta_lista = guardar_resultado(args.nombre, url, canciones, no_encontradas)
    print(f"\n📄 Resultado guardado en: {ruta_lista}")


if __name__ == "__main__":
    main()
