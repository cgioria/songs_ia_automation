# Análisis: ¿se puede reemplazar Claude/OpenAI por un modelo local?

Investigación hecha para evaluar si el modo prompt de `spotify_import.py` puede sumar un
motor que corra en la máquina del usuario (gratis, offline, sin depender de una API paga).
Ninguna de las opciones de abajo quedó implementada en el script — esto es research, no
código funcional.

## Pregunta original

¿Existe un modelo local (de Hugging Face o similar), entrenado o no, que reemplace a
Claude/OpenAI para generar la lista de canciones a partir de un prompt?

## Opciones evaluadas

### 1. LLM generativo local vía Ollama

Ollama es la herramienta estándar para correr modelos abiertos en la propia máquina.
Expone una API HTTP compatible con OpenAI (mismo formato de `chat.completions.create`),
así que en teoría se podría reusar el mismo cliente `openai` que ya usa el proyecto,
apuntando `base_url` a `http://localhost:11434/v1` en vez de la nube. Tiene integración
directa con modelos GGUF publicados en Hugging Face (`ollama run hf.co/usuario/repo`).

**Problema:** un modelo genérico (Llama, Qwen, Mistral, etc.) corriendo localmente no tiene
por qué tener mejor conocimiento musical que Claude/GPT — más bien lo contrario, salvo que
sea un modelo mucho más grande de lo que es práctico correr en una laptop. Ver hallazgo
clave más abajo.

### 2. Búsqueda semántica con SentenceTransformers

Hugging Face documentó este enfoque para el mismo problema (generador de playlists por
texto): un modelo de embeddings liviano (ej. `sentence-transformers/msmarco-MiniLM-L-6-v3`)
compara el prompt del usuario contra embeddings precalculados de un corpus de canciones
(letras, en el caso del ejemplo de Hugging Face) y devuelve las más parecidas por
similaridad semántica.

**Problema:** un modelo de embeddings no *genera* nada — solo compara. Sin un corpus de
canciones ya armado (con su letra/metadata y embeddings precalculados), no hay contra qué
buscar. El corpus del ejemplo de Hugging Face no es público (derechos de autor sobre las
letras), así que habría que conseguir o armar uno propio.

### 3. Modelos "entrenados en música" (SongSage, JAM)

Existen modelos de lenguaje entrenados específicamente con datos musicales, como SongSage
("A Large Musical Language Model with Lyric Generative Pre-training") o JAM. Suena como la
respuesta obvia, pero no sirven para este caso de uso.

**Problema:** son modelos de **generación** de letras/composición musical — inventan
canciones nuevas, no recomiendan canciones reales que existan en el catálogo de Spotify.
Usar uno de estos daría una lista de temas ficticios con 0% de éxito en la búsqueda de
Spotify (`buscar_uris` no encontraría nada).

## Hallazgo clave: los LLMs tienen cobertura musical escasa, sin importar el tamaño

Hay evidencia académica específica sobre esto. El paper **ArtistMus** (benchmark de 1000
preguntas de conocimiento musical, 500 artistas globales) parte de esta premisa, ya
validada en la literatura: los LLMs —locales o de nube, grandes o chicos— tienen cobertura
escasa de música en sus datos de entrenamiento, porque el contenido musical específico
(discografías, letras, fechas de lanzamiento, datos de artistas de nicho) es una porción
chica de lo que se usa para entrenarlos. Esto explica por qué incluso Claude/GPT pueden
fallar con temas muy específicos (ej. el prompt de electrónica alemana de los 70).

Un modelo genérico corriendo local (vía Ollama, por ejemplo) va a tener este mismo problema,
agravado: son en general más chicos que los modelos de frontera (Claude, GPT), y "más chico"
generalmente implica todavía menos conocimiento de cola larga.

## Por qué RAG es la respuesta que valida la evidencia

El propio paper de ArtistMus propone la solución: **RAG** (Retrieval-Augmented Generation).
En vez de confiar en lo que el modelo "sabe" de memoria (su conocimiento paramétrico), se
lo alimenta con una base de datos real al momento de generar la respuesta. Esto es válido
tanto para un modelo de nube como para uno local — y es la razón por la que el "problema
del corpus" de la opción 2 no se puede evitar eligiendo otro modelo: es inherente a resolver
esto bien, se use el motor que se use.

## Recomendación

Si en algún momento se quiere ir por el camino local, el único enfoque respaldado por la
evidencia es conseguir un corpus real (ej. un dataset público de Hugging Face con canciones
+ metadata, como el "Spotify Million Song Dataset", ~57k canciones con letra) y usarlo para
uno de estos dos fines:

- **Búsqueda semántica directa** (opción 2, ya con corpus resuelto), o
- **Grounding real de un modelo generativo local** (RAG: el corpus se le pasa como contexto
  al modelo antes de que arme la lista, en vez de confiar en su memoria paramétrica).

Es bastante más trabajo que "instalar un paquete y listo" (hay que conseguir el dataset,
indexarlo, y decidir cómo se integra con el flujo de `spotify_import.py`), pero es el único
camino que la evidencia respalda como confiable para temas específicos o de nicho.

## Fuentes

- [ArtistMus: A Globally Diverse, Artist-Centric Benchmark for Retrieval-Augmented Music Question Answering](https://arxiv.org/pdf/2512.05430)
- [The Music Maestro or The Musically Challenged, A Massive Music Evaluation Benchmark for Large Language Models](https://arxiv.org/pdf/2406.15885)
- [Use Ollama with any GGUF Model on Hugging Face Hub](https://huggingface.co/docs/hub/ollama)
- [OpenAI compatibility · Ollama Blog](https://ollama.com/blog/openai-compatibility)
- [playlist-generator.md · huggingface/blog](https://github.com/huggingface/blog/blob/main/playlist-generator.md)
- [m-a-p/MusicPile · Datasets at Hugging Face](https://huggingface.co/datasets/m-a-p/MusicPile)
- [SongSage: A Large Musical Language Model with Lyric Generative Pre-training](https://arxiv.org/abs/2601.01153)
- [vishnupriyavr/spotify-million-song-dataset · Datasets at Hugging Face](https://huggingface.co/datasets/vishnupriyavr/spotify-million-song-dataset)
