# LibertarioMilei Clips

Pipeline modular en Python para generar clips automatizados de los canales **LibertarioMilei** / **Soy Liberal** (TikTok, YouTube Shorts, Facebook Reels y YouTube long-form 16:9).

Cada video incluye intro/outro con voz argentina (`edge-tts`), avatar PNGTuber **Kuka**, subtítulos dinámicos y un CTA visual fuerte **SUSCRIBITE** en el outro (9:16 y 16:9).

## Requisitos

- Python 3.10+
- [FFmpeg](https://ffmpeg.org/) en el `PATH` (`ffmpeg` + `ffprobe`)
- Dependencias Python:

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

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

Ejemplo listo: [`examples/spicy4tuna_demo.json`](examples/spicy4tuna_demo.json).

Campos principales:

- `youtube_url`, `start`, `end` — segmento a cortar (`yt-dlp`)
- `headline` — titular impactante (1–3 líneas)
- `brand` — `LibertarioMilei` o `Soy Liberal`
- `format` — `vertical` (1080×1920), `horizontal` (1920×1080) o `both`
- `intro_text` / `outro_text` — guion TTS (`es-AR-TomasNeural` por defecto)
- `subscribe_cta` — texto del badge visual (default `SUSCRIBITE`)
- `reactions` — expresiones + globos cómicos durante el clip
- `generate_thumbnail` — thumbnail amarillo/negro/blanco con CTA

El outro **siempre** invita a suscribirse: si `outro_text` no menciona suscribirse, el pipeline agrega automáticamente la frase CTA.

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

Dry-run (sin YouTube ni edge-tts; genera placeholders, placas, badge CTA y scripts FFmpeg):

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

- Badge amarillo de marca + titular blanco/amarillo
- Clip 16:9 enmarcado al centro
- Subtítulos dinámicos
- Kuka abajo a la derecha (lip-sync en intro/outro, reacciones en el medio)
- Badge **SUSCRIBITE** (campana + flecha) visible durante todo el outro

### Horizontal 16:9 (YouTube long-form)

- Intro/outro brandados + clip enmarcado
- Kuka en la esquina
- Mismo CTA **SUSCRIBITE** prominente en el outro

## Automatización en la nube

1. Instalar deps + FFmpeg en la imagen/VM.
2. Guardar jobs diarios en `examples/` o un bucket.
3. Correr:

```bash
python -m libertariomilei_clips run path/al/job.json --output-dir /salida
```

4. Subir `output/*.mp4` y `*_thumb.jpg` a tu flujo de publicación.

Variables útiles: montar `assets/kuka/` y cachear `tmp/` entre corridas.

## Tests

```bash
pytest -q
```

Cubre validación de jobs (incl. CTA Suscribite), chroma-key/transparencia del avatar, timeline RMS de lip-sync y generación de filtros/comandos FFmpeg.

## Estructura

```
assets/kuka/               # sprites PNG transparentes + hoja fuente
examples/                  # jobs JSON de ejemplo
libertariomilei_clips/     # paquete Python modular
scripts/slice_avatar.py    # helper reutilizable de recorte chroma-key
cli.py                     # entry-point en la raíz
tests/
```
