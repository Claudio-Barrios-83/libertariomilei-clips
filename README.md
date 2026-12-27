# LibertarioMilei Clips

Pipeline modular en Python para generar clips automatizados de los canales **LibertarioMilei** / **Soy Liberal** (TikTok, YouTube Shorts, Facebook Reels y YouTube long-form 16:9).

Cada video incluye intro/outro con TTS (edge-tts liviano o **clonación de voz open-source** con Coqui XTTS-v2), avatar PNGTuber **Kuka**, subtítulos dinámicos y un CTA visual fuerte **SUSCRIBITE** en el outro (9:16 y 16:9).

## Requisitos

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) en el `PATH` (`ffmpeg` + `ffprobe`)
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (vía `requirements.txt`)
- Runtime JS opcional pero recomendado para HD en YouTube: `deno` o `node` (el pipeline detecta automáticamente y pasa `--js-runtimes`)

Dependencias Python (runtime liviano, sin pesos multi-GB):

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Clonación de voz 100% open-source (opcional)

Para usar **tu propia voz** con Coqui XTTS-v2 (sin APIs de pago):

```bash
pip install -r requirements-voice-clone.txt
```

Necesitás un clip de referencia de **30–60 segundos** en `.ogg` o `.wav` (mono preferible). Si pasás `.ogg`, el pipeline lo convierte a WAV 22.05 kHz mono con `ffmpeg` antes de XTTS.

## Cookies de YouTube (HD confiable)

YouTube a menudo exige cookies + runtime JS para formatos 720p/1080p. Podés:

1. Exportar cookies en formato Netscape (extensión del navegador) a un archivo local, por ejemplo `~/yt-cookies.txt`.
2. Pasarlas de una de estas formas (prioridad: CLI → job JSON → env):

```bash
# Variable de entorno (solo se usa si el archivo existe)
export YT_COOKIES_FILE="$HOME/yt-cookies.txt"

# Flag CLI
python -m libertariomilei_clips run examples/spicy4tuna_demo.json \
  --cookies-file "$HOME/yt-cookies.txt"

# O en el job JSON:
# "cookies_file": "/ruta/absoluta/yt-cookies.txt"
```

El `.gitignore` ignora `*cookies*.txt` y `*.cookies` para que **nunca** se suban credenciales al repo.

Si tenés `deno` o `node` instalado, yt-dlp recibe automáticamente `--js-runtimes <runtime>` para resolver el challenge `n` de YouTube.

## Avatares Kuka

Los sprites transparentes viven en `assets/kuka/`:

| Archivo     | Expresión              |
|-------------|------------------------|
| `idle.png`  | Escéptico, boca cerrada |
| `talk.png`  | Hablando               |
| `shock.png` | Sorprendido / sudando  |
| `angry.png` | Enojado gritando       |

Si actualizás la hoja chroma-key verde (`#00FF00`):

```bash
python scripts/slice_avatar.py assets/kuka/kuka_sheet.jpg -o assets/kuka/
# o
python -m libertariomilei_clips slice-avatar assets/kuka/kuka_sheet.jpg -o assets/kuka/
```

## Job JSON

Ejemplos:

- [`examples/spicy4tuna_demo.json`](examples/spicy4tuna_demo.json) — TTS liviano `edge_tts`
- [`examples/spicy4tuna_xtts.json`](examples/spicy4tuna_xtts.json) — clonación con XTTS

Campos principales:

- `youtube_url`, `start`, `end` — segmento a cortar (`yt-dlp`)
- `source_path` — video local en lugar de `youtube_url` (p. ej. algo que te mandaron por WhatsApp). Va en `input/` (ignorado por git); las rutas pueden ser relativas al cwd o al JSON
- `segments` — lista de tramos `[inicio, fin]` del video original que se unen con jump-cuts (reemplaza `start`/`end`)
- `source_credit` — texto de "Fuente: …" abajo a la izquierda
- `video_focus_y` — centro vertical (0–1) del recorte de la franja de video; útil con fuentes verticales (default `0.5`)
- `video_band_h` — alto de la franja de video en el 9:16 (default `668`, como los Shorts del canal; con fuentes verticales conviene ~`820`)
- `intro_freeze_at` / `outro_freeze_at` — segundo del clip (ya cortado) que queda congelado durante el intro/outro TTS; elegí un fotograma nítido porque el del intro es lo primero que se ve en el feed
- `cookies_file` — ruta opcional a cookies Netscape (también `YT_COOKIES_FILE` / `--cookies-file`)
- `headline` — titular impactante (1–3 líneas)
- `brand` — `LibertarioMilei` o `Soy Liberal`
- `format` — `vertical` (1080×1920), `horizontal` (1920×1080) o `both`
- `intro_text` / `outro_text` — guion TTS
- `voice` / `voice_rate` — voz y rate de **edge-tts** (fallback / default)
- `tts` — bloque del proveedor:
  - `provider`: `"edge_tts"` (default) o `"xtts"`
  - `voice_sample_path`: clip de referencia para XTTS (`.ogg` / `.wav`)
  - `language`: idioma XTTS (default `"es"`)
  - `fallback_to_edge`: si XTTS no está instalado o falla, usar edge-tts (default `true`)
- `subscribe_cta` — texto del badge visual (default `SUSCRIBITE`)
- `reactions` — expresiones de Kuka + etiqueta amarilla (`bubble`, p. ej. `"EL KUKA DEFIENDE AL CHORRO"`) durante el clip; `at` es relativo al clip ya cortado
- `subtitles` — `{"source": "auto" | "whisper" | "file" | "none"}`. Con `"file"`, `path` apunta a un `.vtt`/`.srt` corregido a mano y `"timing": "source"` indica que los tiempos son del video original (se reacomodan solos según `segments`). Marcá palabras clave con `*asteriscos*` para pintarlas de amarillo; también funciona en `intro_text`/`outro_text`, que se subtitulan automáticamente
- `generate_thumbnail` — thumbnail amarillo/negro/blanco con CTA

El outro **siempre** invita a suscribirse: si `outro_text` no menciona suscribirse, el pipeline agrega automáticamente la frase CTA.

### Ejemplo XTTS (voz propia)

```json
"tts": {
  "provider": "xtts",
  "voice_sample_path": "voices/mi_voz.ogg",
  "language": "es",
  "fallback_to_edge": true
}
```

```bash
mkdir -p voices
# Grabá ~45s de tu voz en voices/mi_voz.ogg (o .wav)
python -m libertariomilei_clips run examples/spicy4tuna_xtts.json \
  --voice-sample voices/mi_voz.ogg \
  --tts-provider xtts
```

## Uso local

Validar un job:

```bash
python -m libertariomilei_clips validate examples/spicy4tuna_demo.json
# o: python cli.py validate examples/spicy4tuna_demo.json
```

Ejecutar (descarga + TTS + render):

```bash
python -m libertariomilei_clips run examples/spicy4tuna_demo.json
```

Con cookies + XTTS:

```bash
export YT_COOKIES_FILE="$HOME/yt-cookies.txt"
python -m libertariomilei_clips run examples/spicy4tuna_xtts.json \
  --voice-sample voices/mi_voz.ogg
```

Dry-run (sin YouTube ni TTS real; genera placeholders, placas, badge CTA y scripts FFmpeg):

```bash
python -m libertariomilei_clips run examples/spicy4tuna_demo.json --dry-run
```

Solo thumbnail:

```bash
python -m libertariomilei_clips thumbnail --job examples/spicy4tuna_demo.json -o output/demo_thumb.jpg
```

Salidas en `output/` (videos + thumb) y artefactos intermedios en `tmp/`.

## Formatos

### Vertical 9:16 (TikTok / Shorts / Reels)

Replica el formato actual de los Shorts del canal (amarillo `#FFC800`, fondo `#0A0A0A`, tipografía Barlow incluida en `assets/fonts/`):

- Bordes amarillos arriba y abajo, pastilla **LIBERTARIOMILEI** y titular centrado (1ª línea blanca, resto amarillo; el tamaño se ajusta solo)
- Franja de video a lo ancho entre dos líneas amarillas (su posición sigue al alto del titular)
- Debajo, el mismo video desenfocado y oscurecido con subtítulos grandes y palabras clave en amarillo
- "Fuente: …" abajo a la izquierda
- Kuka chico abajo a la derecha de la franja con su etiqueta amarilla (lip-sync en intro/outro, reacciones en el medio)
- Intro/outro con un fotograma congelado y badge **SUSCRIBITE** sobre la franja durante todo el outro

Ejemplo completo con video local: [`jobs/2026-12-27-autos-chile/`](jobs/2026-12-27-autos-chile/).

### Horizontal 16:9 (YouTube long-form)

- Intro/outro brandados + clip enmarcado
- Kuka en la esquina
- Mismo CTA **SUSCRIBITE** prominente en el outro

## Automatización en la nube

1. Instalar deps + FFmpeg (+ `deno`/`node` recomendado) en la imagen/VM.
2. Montar cookies de YouTube vía secreto/`YT_COOKIES_FILE` (nunca en git).
3. Guardar jobs diarios en `examples/` o un bucket.
4. Correr:

```bash
python -m libertariomilei_clips run path/al/job.json --output-dir /salida
```

5. Subir `output/*.mp4` y `*_thumb.jpg` a tu flujo de publicación.

Variables útiles: montar `assets/kuka/`, cachear `tmp/` entre corridas, y opcionalmente `voices/` + `requirements-voice-clone.txt` para XTTS.

## Tests

```bash
pytest -q
```

Cubre validación de jobs (incl. CTA Suscribite y bloque `tts`), comandos yt-dlp (cookies / `YT_COOKIES_FILE` / `--js-runtimes`), selección de proveedor TTS + conversión `.ogg`→`.wav`, chroma-key del avatar, lip-sync RMS y filtros FFmpeg.

## Estructura

```
assets/kuka/               # sprites PNG transparentes + hoja fuente
assets/fonts/              # Barlow (OFL, licencia en assets/licenses/)
examples/                  # jobs JSON de ejemplo
jobs/                      # jobs reales (JSON + subtítulos .vtt corregidos)
input/                     # videos fuente locales (ignorado por git)
libertariomilei_clips/     # paquete Python modular
scripts/slice_avatar.py    # helper reutilizable de recorte chroma-key
cli.py                     # entry-point en la raíz
requirements.txt           # runtime liviano
requirements-voice-clone.txt  # Coqui XTTS + torch (opcional)
tests/
```
