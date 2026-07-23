# Songs IA Automation

## En criollo: ¿qué es esto?

Le pedís a una IA (Claude, ChatGPT, etc.) una lista de canciones sobre cualquier tema —protesta social, una fiesta, nostalgia noventosa, lo que sea— y este proyecto toma esa lista y **crea la playlist directamente en tu Spotify**, sin tocar el mouse para buscar tema por tema.

**El flujo, en su versión más simple (un solo comando):**

1. Corrés el script pasándole el tema: *"40 canciones sobre X"*.
2. El script le pide la lista a una IA (Claude u OpenAI) por vos.
3. Un minuto después, la playlist ya está armada en tu cuenta de Spotify.

También podés hacerlo en modo manual: le pedís vos la lista a una IA (en un chat), pegás el resultado en una carpeta, y corrés el script sobre ese archivo. Sirve para revisar o editar la lista antes de importarla.

**Lo que reemplaza:** buscar cada canción a mano en Spotify y agregarla una por una a una playlist nueva. Con 40-60 temas, eso son 20-30 minutos de trabajo repetitivo. Acá es un solo comando.

Es un ejemplo chico de **IA + automatización trabajando juntas**: la IA aporta el criterio creativo (qué canciones elegir) y el código se encarga de la parte mecánica y repetitiva (buscarlas y cargarlas).

**Qué necesitás para correrlo:**

- Python instalado.
- Una cuenta de Spotify y una app creada en [Spotify for Developers](https://developer.spotify.com/dashboard) (gratis) — de ahí salen las credenciales para que el script pueda crear playlists en tu cuenta.
- Si vas a usar el modo automático (que la IA arme la lista por vos): una API key de Claude (Anthropic) o de OpenAI, según cuál prefieras usar. Si vas a pegar la lista a mano, no hace falta.

> Lo que sigue es la documentación técnica: instalación, configuración y detalles para quien quiera correrlo o adaptarlo.

---

## Resumen técnico

Convierte una lista de canciones en una **playlist real de Spotify**, creada automáticamente en tu cuenta. La lista puede generarla el propio script llamando a la API de Claude u OpenAI (`--prompt`), o venir de un JSON que pegás a mano en `input/`.

El script busca cada tema en el catálogo de Spotify, crea la playlist y guarda un reporte del resultado en `listas/`.

---

## Estructura del proyecto

```
songs_ia_automation/
├── spotify_import.py              # Script principal
├── requirements_spotify_only.txt  # Dependencias (spotipy, dotenv, anthropic, openai)
├── .gitignore                     # Excluye .env, .cache, .venv, __pycache__
├── .env.example                   # Plantilla de variables de entorno (SÍ versionado)
├── .env                           # Credenciales reales (NO se sube a git)
├── .cache                         # Token OAuth cacheado (lo genera spotipy)
├── input/                         # ← JSON de canciones: a mano o generados por IA
│   ├── canciones.ejemplo.json     # Plantilla de referencia
│   └── canciones.json
├── prompts/                       # ← Prompts guardados para reusar/versionar
│   ├── p1
│   ├── p2
│   └── p3
└── listas/                        # ← Acá se guardan los reportes de cada import
    └── Mi_playlist_con_IA_20260704_170512.json
```

---

## Flujo general

> La lista de canciones puede salir de **dos modos**: que el script se la pida a una IA (`--prompt` / `--prompt-file`), o pegarla vos a mano en `input/`. De ahí en adelante, el resto del proceso es idéntico.

### Diagrama ASCII

```text
   ¿DE DÓNDE SALE LA LISTA DE CANCIONES?

   Opción A — MODO PROMPT (automático, un solo comando)
   │
   ├─▶ 0. python spotify_import.py --prompt "40 canciones sobre X" --motor claude
   │        └─ el script le pide la lista a Claude u OpenAI
   │        └─ la guarda en input/ (queda como registro)
   │
   Opción B — MODO ARCHIVO (manual, vos manejás el prompt)
   │
   ├─▶ 0. Le pedís vos a una IA (chat) la lista, pidiendo salida JSON
   ├─▶ 1. Pegás esa lista en input/canciones.json
   ├─▶ 2. python spotify_import.py canciones.json

   ▼  DE ACÁ EN ADELANTE, IGUAL PARA LOS DOS MODOS
   │
   ├─▶ 3. Cargar .env  +  autenticar con Spotify   (OAuth, abre el navegador)
   │
   ├─▶ 4. Buscar cada canción en el catálogo       (GET  /search)
   │
   ├─▶ 5. Crear la playlist                        (POST /me/playlists)
   │
   ├─▶ 6. Agregar los tracks en lotes de 100       (POST /playlists/{id}/tracks)
   │
   ▼
   7. Guardar reporte en  listas/*.json  +  imprimir la URL en consola
```

### Diagrama (imagen)

![Flujo general](docs/flujo_general.png)

<details>
<summary>Ver / editar la fuente Mermaid</summary>

```mermaid
flowchart TD
    A([Inicio]) --> M{¿Modo prompt<br/>o modo archivo?}

    M -- Prompt --> PR1[/"--prompt o --prompt-file<br/>+ --motor claude/openai"/]
    PR1 --> PR2[Llamar a la API de la IA<br/>Claude u OpenAI]
    PR2 --> PR3[Guardar lista generada<br/>en input/ como registro]

    M -- Archivo --> AR1[/"0. Prompt manual a una IA<br/>pidiendo salida JSON"/]
    AR1 --> AR2[/"1. Pegar lista en<br/>input/canciones.json"/]

    PR3 --> B[Cargar .env<br/>load_dotenv]
    AR2 --> B

    B --> C[Leer JSON desde input/]
    C --> D{¿JSON válido<br/>y no vacío?}
    D -- No --> Z1[Error y salir]
    D -- Sí --> E[Autenticar con Spotify<br/>OAuth: abre el navegador]
    E --> BUS[Buscar cada canción<br/>en el catálogo]
    BUS --> G{¿Se encontró<br/>alguna URI?}
    G -- No --> Z2[Abortar: nada que agregar]
    G -- Sí --> H[Crear playlist<br/>POST /me/playlists]
    H --> I[Agregar tracks<br/>en lotes de 100]
    I --> J[Guardar reporte<br/>en listas/*.json]
    J --> K([Playlist creada<br/>+ URL en consola])

    style PR1 fill:#ffd166,stroke:#e8a600,color:#000
    style PR2 fill:#a7c7ff,stroke:#3a6ea5,color:#000
    style PR3 fill:#a7c7ff,stroke:#3a6ea5,color:#000
    style AR1 fill:#ffd166,stroke:#e8a600,color:#000
    style AR2 fill:#ffd166,stroke:#e8a600,color:#000
    style K fill:#1db954,stroke:#0d7a35,color:#fff
    style Z1 fill:#e63946,stroke:#a4161a,color:#fff
    style Z2 fill:#e63946,stroke:#a4161a,color:#fff
```
</details>

---

## Flujo de interacción con Spotify

![Flujo Spotify](docs/flujo_spotify.png)

<details>
<summary>Ver / editar la fuente Mermaid</summary>

```mermaid
sequenceDiagram
    participant U as Usuario
    participant IA as IA (Claude / OpenAI)
    participant S as spotify_import.py
    participant B as Navegador
    participant API as Spotify Web API

    alt Modo prompt (automático)
        U->>S: python spotify_import.py --prompt "..." --motor claude
        S->>IA: Llamada a la API (prompt + schema JSON)
        IA-->>S: Array JSON con title y artist
        S->>S: Guarda la lista generada en input/
    else Modo archivo (manual)
        U->>IA: Prompt pidiendo canciones en JSON (chat manual)
        IA-->>U: Array JSON con title y artist
        U->>S: Pega en input/ y ejecuta el script
    end

    S->>S: load_dotenv() lee .env
    S->>API: SpotifyOAuth (client_id, secret, redirect_uri)
    API-->>B: Abre pantalla de autorización
    B-->>U: "¿Autorizar la app?"
    U->>B: Acepta
    B-->>S: Código → token (guardado en .cache)

    loop Por cada canción
        S->>API: GET /search (track + artist)
        API-->>S: URI del track (o vacío)
    end

    S->>API: POST /me/playlists  (crear playlist)
    API-->>S: playlist (id y url)

    loop Lotes de 100 tracks
        S->>API: POST /playlists/(id)/tracks
        API-->>S: OK
    end

    S->>S: Guarda reporte en listas/
    S-->>U: Imprime URL de la playlist
```
</details>

> En **modo prompt**, el script arma esa llamada a la IA solo (con schema JSON forzado, en el caso de Claude). En **modo archivo**, sos vos quien le pide la lista a una IA y le exigís que responda **solo con un array JSON** de objetos `{ "title", "artist" }`.

---

## Instalación

Requiere Python 3.10+ y un entorno virtual (`.venv` ya creado en el proyecto).

```powershell
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" -m pip install -r "c:\Code\songs_ia_automation\requirements_spotify_only.txt"
```

Dependencias:
- **spotipy** — cliente de la Spotify Web API
- **python-dotenv** — carga las credenciales desde `.env`
- **anthropic** — SDK de Claude, usado en modo prompt con `--motor claude` (default)
- **openai** — SDK de OpenAI, usado en modo prompt con `--motor openai`

---

## Configuración (`.env`)

1. Copiá la plantilla a un `.env` real:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Necesitás una app en [Spotify for Developers](https://developer.spotify.com/dashboard). Completá `SPOTIFY_CLIENT_ID` y `SPOTIFY_CLIENT_SECRET` en el `.env` con los datos de esa app:

   ```env
   SPOTIFY_CLIENT_ID="tu_client_id"
   SPOTIFY_CLIENT_SECRET="tu_client_secret"
   SPOTIFY_REDIRECT_URI="http://127.0.0.1:8888/callback"
   ```

3. Si vas a usar el **modo prompt** (ver abajo), completá también la API key del motor que quieras usar:

   ```env
   ANTHROPIC_API_KEY="tu_anthropic_api_key"   # para --motor claude (default)
   OPENAI_API_KEY="tu_openai_api_key"         # para --motor openai
   ```

   Solo hace falta la del motor que efectivamente uses.

> El **Redirect URI** debe coincidir **exacto** con el configurado en el dashboard de la app (Settings → Redirect URIs). Spotify exige `http://127.0.0.1` (no `localhost`) para direcciones loopback.

> El prefijo `export` y las comillas en el `.env` son opcionales; `python-dotenv` los tolera.

> `.env` está en `.gitignore` — nunca se sube. `.env.example` sí está versionado y sirve de plantilla (sin secretos reales).

---

## Uso

Elegí un modo. Los dos terminan en el mismo lugar (tu playlist de Spotify); lo que cambia es quién arma el JSON de canciones:

| | Modo prompt | Modo archivo |
|---|---|---|
| ¿Quién le pide la lista a la IA? | El script (`spotify_import.py`) | Vos, a mano, en un chat |
| Comandos necesarios | 1 | 2 (chat + script) |
| Revisar/editar la lista antes de importar | No en el momento — se guarda en `input/` después de generarla | Sí, antes de correr el script |
| Requiere | `ANTHROPIC_API_KEY` u `OPENAI_API_KEY` en `.env` | Nada extra |

### Escribir un buen prompt de contenido

Esto aplica a los dos modos: cuanto más específico y con más reglas armás el prompt, mejor filtra la IA y menos canciones "no encontradas" o fuera de tema terminan en la lista. Este es un prompt real usado en este proyecto (guardado en [`prompts/p2`](prompts/p2)), para "música tecno alemana y europea de los 70":

```text
Armame una lista de hasta 40 canciones de música electrónica alemana y europea de los años
70 (krautrock, kosmische musik, electrónica pionera) de artistas como Kraftwerk, Tangerine
Dream, Can, Neu!, Cluster, Harmonia, Popol Vuh, Jean-Michel Jarre, Klaus Schulze. Reglas
estrictas: (1) el tema debe haber sido publicado originalmente entre 1970 y 1979 — si no
podés confirmar el año, NO lo incluyas; (2) priorizá temas instrumentales o con voz
mínima/robótica, nada de baladas cantadas tradicionales; (3) no repitas artista más de 3
veces; (4) excluí versiones en vivo, remixes o remasterizaciones posteriores, priorizá el
tema original de estudio; (5) en `motivo`, indicá el año de lanzamiento y qué elemento
sonoro lo hace representativo (secuenciador, sintetizador modular, caja de ritmos, drone,
etc.), no solo el nombre del género; (6) repartí la lista entre las tres corrientes de la
escena — pop electrónico con secuenciador (Kraftwerk, La Düsseldorf), Berlin school ambient
de sintetizador extendido (Tangerine Dream, Klaus Schulze, Ash Ra Tempel) y krautrock de
banda (Can, Neu!, Harmonia, Faust) — no la limites al estilo de un solo artista; (7) como el
pedido es "alemana y europea", al menos un 20% de los temas deben ser de otros países
europeos (Francia, Reino Unido, Bélgica, Italia, Países Bajos); (8) excluí crossover no
electrónico: si el tema es principalmente acústico, orquestal o folk, no lo incluyas aunque
sea de un artista de la lista — necesita un componente electrónico audible. Devolveme SOLO
un array JSON con este formato exacto: `[{"title": "...", "artist": "...", "motivo": "..."}]`,
sin texto adicional ni markdown.
```

> "Tecno" en sentido estricto es un género de los 80s en adelante; para los 70s lo que existía era krautrock/kosmische musik y la electrónica pionera (Kraftwerk, Tangerine Dream, etc.), que es la escena que este prompt apunta a describir.

**Por qué funciona bien este prompt:**
- Usa un **rango de años como filtro objetivo** (1970-1979), fácil de verificar y mucho menos ambiguo que un criterio de "vibra" o "energía".
- **Nombra artistas de referencia** para anclar el criterio de la IA sin restringir la lista solo a ellos.
- Excluye **versiones en vivo/remixes**, un problema común al buscar temas viejos en Spotify (aparecen remasters con años de reedición engañosos).
- **Fuerza diversidad de subgéneros** (regla 6): sin esto, la IA tiende a devolver una lista dominada por el artista más famoso del género (acá, puro Kraftwerk).
- **Fuerza diversidad geográfica** (regla 7): el pedido decía "alemana y europea", pero sin una cuota explícita la IA por defecto casi no sale de Alemania.
- **Filtra crossover no electrónico** (regla 8): varios de los artistas nombrados también grabaron temas acústicos o folk (Popol Vuh es el caso típico), y sin esta regla se cuelan igual por estar en la lista de artistas de referencia.

> Guardá tus prompts en `prompts/` a medida que los ajustás — te sirve para reproducir o iterar una playlist sin reescribir el prompt desde cero. El texto de arriba es el contenido del prompt; la parte de "devolveme SOLO un array JSON, sin markdown" **solo hace falta en modo archivo** (ver más abajo por qué).

---

### Modo prompt (automático)

El script llama directo a la API de la IA y arma el JSON por vos:

```powershell
# Con Claude (default) — el JSON viene garantizado por schema, no hace falta pedir "sin markdown"
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py --prompt "40 canciones de rock argentino" --nombre "Rock AR"

# Con OpenAI
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py --prompt "40 canciones de rock argentino" --motor openai --nombre "Rock AR"

# Usando un prompt ya guardado en prompts/ (ej: el prompt afinado de arriba)
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py --prompt-file p1 --motor claude --nombre "Playlist"
```

Con `--motor claude`, la respuesta se fuerza por *schema* (`output_config.format`) — Claude no puede devolver otra cosa que no sea el JSON esperado. Con `--motor openai` se usa `response_format: json_object`, así que el prompt igual debe pedir explícitamente una salida en JSON (si usás tu propio prompt en vez del de `prompts/p1`, mencionalo).

La lista generada se guarda automáticamente en `input/` (con nombre y timestamp) antes de seguir con Spotify, así queda un registro de qué se generó en cada corrida.

### Modo archivo (manual)

Vos manejás el prompt a mano, en un chat con la IA que prefieras.

**Paso 1 — Pegar la lista en `input/`.** Al prompt de contenido (arriba) agregale la instrucción de formato:

```text
Devolveme SOLO un array JSON con este formato exacto, sin texto adicional ni markdown:
[{"title": "...", "artist": "..."}]
```

> Pedir "SOLO un array JSON, sin markdown" es clave acá: en este modo no hay schema que lo garantice, así que la salida se pega directo en `input/` solo si la IA respetó el formato.

Guardá la respuesta en `input/canciones.json`:

```json
[
  { "title": "La marcha peronista", "artist": "Hugo del Carril" },
  { "title": "Solo le pido a Dios", "artist": "Mercedes Sosa" }
]
```

> Campos extra (como `motivo`) se ignoran; solo se usan `title` y `artist`. Hay una plantilla mínima en [`input/canciones.ejemplo.json`](input/canciones.ejemplo.json).

**Paso 2 — Correr el script:**

```powershell
# Playlist privada (default)
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py canciones.json --nombre "Mi playlist con IA"

# Playlist pública
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py canciones.json --nombre "Fiesta" --publica
```

---

En los dos modos, la **primera vez** se abre el navegador para autorizar con Spotify. Después, el token queda en `.cache` y no vuelve a pedirlo.

### Argumentos

| Argumento        | Requerido | Default            | Descripción                                                        |
|------------------|-----------|---------------------|---------------------------------------------------------------------|
| `archivo`        | Solo en modo archivo | —       | Nombre del JSON dentro de `input/` (ej: `canciones.json`)           |
| `--prompt`       | Solo en modo prompt (o `--prompt-file`) | — | Texto del prompt para generar la lista con IA                      |
| `--prompt-file`  | Solo en modo prompt (o `--prompt`) | —       | Nombre de un archivo de texto dentro de `prompts/` con el prompt    |
| `--motor`        | No        | `claude`            | `claude` u `openai` — motor de IA a usar en modo prompt              |
| `--nombre`       | No        | `Playlist con IA`  | Nombre de la playlist a crear                                       |
| `--publica`      | No        | privada             | Si se pasa, la playlist se crea pública                             |

`archivo` y `--prompt`/`--prompt-file` son mutuamente excluyentes: pasás uno u otro, nunca ambos.

---

## Salida

**En modo prompt**, antes de tocar Spotify, la lista generada se guarda como JSON en `input/` (mismo formato que `canciones.ejemplo.json`), con nombre `{nombre_slug}_{timestamp}.json`.

**En los dos modos**, además de imprimir la URL de la playlist en consola, se guarda un reporte JSON en `listas/`:

```json
{
  "nombre": "Mi playlist con IA",
  "url": "https://open.spotify.com/playlist/...",
  "fecha": "2026-07-04T17:05:12.123456",
  "total_canciones": 43,
  "encontradas": 42,
  "no_encontradas": [
    { "title": "Tema raro", "artist": "Artista desconocido" }
  ]
}
```

El nombre del archivo es `{nombre_slug}_{timestamp}.json`, así que cada corrida queda registrada por separado.

---

## Notas técnicas y troubleshooting

### `export`/`python.exe` no reconocidos en PowerShell
`export VAR=...` es sintaxis de **bash**, no de PowerShell. En PowerShell no hace falta setear variables a mano: el script carga el `.env` solo. Y para ejecutar el Python del venv usá el operador `&` con la ruta entre comillas:

```powershell
& "c:\Code\songs_ia_automation\.venv\Scripts\python.exe" spotify_import.py ...
```

### Error 403 Forbidden al crear la playlist
**Causa (importante):** en la migración de la Web API de **febrero 2026**, Spotify **eliminó el endpoint `POST /users/{user_id}/playlists`** para apps en Development Mode. Desde el **9 de marzo de 2026** ese endpoint devuelve `403 Forbidden`.

`spotipy` (hasta la v2.26.0) usa ese endpoint viejo en `user_playlist_create()`. **La solución** —ya aplicada en este proyecto— es llamar directo al endpoint nuevo:

```python
# spotify_import.py → crear_playlist()
playlist = sp._post("me/playlists", payload={...})   # POST /me/playlists
```

Síntoma característico: las **búsquedas (GET) funcionan** pero **crear playlist (POST) da 403**. Si volviera a fallar tras una futura actualización de spotipy, revisá que se siga usando `/me/playlists`.

### Canciones no encontradas
El script primero busca con filtros exactos (`track:… artist:…`) y, si no encuentra, reintenta con una búsqueda más laxa. Las que igual no aparecen se listan en el reporte bajo `no_encontradas` (no rompen la ejecución).

### `Falta la variable de entorno ANTHROPIC_API_KEY / OPENAI_API_KEY`
Estás en modo prompt y no completaste la API key del motor que elegiste. Agregala a tu `.env` (sección "Configuración" más arriba) — solo hace falta la del motor que uses, no ambas.

---

## Seguridad

- El `.env` contiene secretos: **no lo subas a git**. Ya está excluido en [`.gitignore`](.gitignore).
- El `.cache` guarda tokens de acceso: también está excluido; tampoco debería versionarse.
- Usá [`.env.example`](.env.example) como plantilla versionada: tiene los nombres de todas las variables (Spotify + IA) sin secretos reales.

---

## Speech para LinkedIn

Borrador listo para copiar y editar. Sin emojis ni links inventados a propósito — completá el link al repo si lo publicás, y sumale emojis/hashtags a gusto si buscás más alcance.

```text
Quería usar IA para generar playlists en Spotify. Me encontré con que Spotify sí tiene algo para eso (Prompted Playlist), pero está en beta, pide Premium y por ahora solo anda en inglés y en un puñado de países -EEUU, Canadá, Reino Unido, Irlanda, Australia, Suecia-, y solo con un motor de IA. Para el resto del mundo, Latinoamérica incluida, ni pagando la tenés disponible.

La alternativa es armar la lista vos: pensar qué temas encajan, buscarlos uno por uno, agregarlos a mano.

¿Cuánto tarda eso? Para una playlist de 50 canciones sobre un tema específico -no "rock de los 80", algo puntual-, entre pensar qué temas realmente encajan y buscarlos/agregarlos uno por uno en Spotify, fácil se te va una hora. A veces más, si el tema es raro y tenés que investigar.

Por eso terminé escribiendo un script que lo hace por mí.

Así que armé esto:

1. Le pido a una IA -la que tengas a mano, no importa cuál- que arme la lista, con reglas bien específicas. Lo podés hacer a mano, pegándole el prompt a cualquier chat, o dejar que el script llame directo a la API (hoy soporta Claude y OpenAI, pero la idea aplica a cualquier motor).
2. Un script en Python busca cada canción en el catálogo de Spotify.
3. Crea la playlist automáticamente en mi cuenta.

Un comando, y en un minuto la playlist ya está armada.

Cosas que aprendí en el camino:

- El prompt importa tanto como el código. Uno vago da una lista genérica. Uno con reglas verificables ("¿podés citar un verso que lo confirme?", "no repitas artista más de X veces") da una lista que realmente sirve.
- A mitad de camino, Spotify migró su API y rompió silenciosamente el endpoint que estaba usando para crear playlists. Terminé debuggeando un 403 que no tenía nada que ver con permisos.
- Automatizar no reemplaza el criterio: la IA sigue eligiendo qué canciones van, el código solo se encarga de la parte mecánica y repetitiva.

Es un proyecto chico, pero buen ejemplo de cómo la IA generativa y la automatización tradicional se complementan: una pone el criterio, la otra ejecuta.

Repo / detalles técnicos: [link al repo]

#IA #GenerativeAI #PromptEngineering #Python #Spotify #Automatizacion #BuildInPublic
```
