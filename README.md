# Chuzy — Asistente Personal de Voz con Rostro Animado (Estilo LOOI)

**Chuzy** es un asistente personal de voz conectado a múltiples proveedores de IA (**Groq**, **DeepSeek**, endpoints **OpenAI-compatible** y **Google Gemini** mediante `google-genai`) con una interfaz visual animada a pantalla completa inspirada en robots de escritorio tipo **LOOI** y **Troko**: fondo negro puro (`#000000`), ojos OLED personalizables en color (cian `#00E5FF` por defecto o el color favorito de cada usuario), boca sincronizada con el volumen real de salida (lip-sync RMS), **19 expresiones** coherentes con el contexto, productividad integrada y sesiones individuales persistentes.

Funciona tanto **localmente en Windows 11** (micrófono y bocinas del equipo, o base de pruebas para **Raspberry Pi / ESP32-S3**) como **en la nube (Render + Neon PostgreSQL)** mediante audio directo en el navegador (`audio_mode = "browser"`).

---

## Novedades de la versión actual

- **Menú unificado (`☰ Menú`) y pantalla limpia:** todos los controles (`Perfil, memoria y voz`, `Hoy · Tareas y Pomodoro`, `Gestos y animaciones`, `Color de Chuzy`, escucha manos libres, subtítulos, pantalla completa y `Cerrar sesión`) están organizados dentro de un único menú desplegable en la esquina superior izquierda.
- **Paleta de colores personalizable por usuario:** selector flotante en vivo con **8 tonos neón OLED** predefinidos y selector hexadecimal libre (`#RRGGBB`), guardado en la cuenta (`users.face_color`) y en el token de sesión para teñir ojos, boca, aura, partículas, arcos, Pomodoro y UI.
- **Diseño 100% responsive:** se escala automáticamente en escritorio, tablet, teléfono vertical y teléfono en horizontal (soporte/stand de escritorio) manteniendo íntegro el óvalo del visor y el anillo Pomodoro sin recortes.
- **IA Multi-Proveedor con Failover y Bajo Costo (`LLM_PROVIDER=auto`):** enrutador local gratuito (`0` tokens) para hora, fecha, saludos y productividad, contexto acotado (`HISTORY_CONTEXT_LIMIT=8`), failover rápido entre **Groq** (`openai/gpt-oss-20b`), **DeepSeek** (`deepseek-chat`) y **Gemini** (`gemini-3.1-flash-lite`), además de indicador en vivo del proveedor activo (`0/50 · groq`).
- **Voz económica y caché (`TTS_PROVIDER=edge`):** usa `edge-tts` por defecto (sin costo por carácter) o **Gemini TTS** (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`) con caché en memoria para avisos repetitivos del sistema.
- **Respuestas continuas (`expect_followup`):** cuando Chuzy termina respondiendo con una pregunta, reabre el micrófono automáticamente unos segundos para escucharte sin repetir la palabra clave.
- **19 expresiones y animaciones vivas:** `happy`, `laugh`, `neutral`, `curious`, `surprised`, `shock`, `shy`, `complicit`, `confident`, `oops`, `angry`, `sad`, `thinking`, `love`, `starry`, `dizzy`, `sleepy`, `skeptical`, `cool`, movimientos orgánicos (`nod`, `shake`, `idea`, `celebrate`), seguimiento al puntero, caricia rápida y distracciones en reposo (mosca pixel / pelota).
- **Productividad integrada (`📋 Hoy`):** tareas pendientes, hábitos diarios con rachas y temporizador Pomodoro con arco visual alrededor del rostro, controlables por voz o desde el panel visual.
- **Persistencia dual (SQLite + Neon PostgreSQL):** usa **PostgreSQL** automáticamente cuando `DATABASE_URL` está configurada, o **SQLite** local (`data/chuzy.db`) sin configuración adicional.

---

## Cómo funciona

### 1. Flujo de conversación y voz
1. **Inicio de sesión y saludo personalizado:**
   - Cada usuario accede con cuenta local (`usuario` + `contraseña`) o **Google Sign-In** (OAuth 2.0).
   - Chuzy saluda por voz usando el nombre del usuario una sola vez al iniciar la sesión (y solo vuelve a decir su nombre si el usuario se lo pregunta).
2. **Activación manos libres, continua o manual:**
   - **Manos libres:** al decir **"Chuzy"** o **"Hola Chuzy"** (`audio/stt.py` y `face/static/face.js`), Chuzy emite un tono breve y empieza a escuchar.
   - **Seguimiento automático:** si Chuzy te hace una pregunta en su respuesta, deja el micrófono abierto brevemente para recibir tu contestación directa.
   - **Manual / Emergencia:** pulsa **`Espacio`** o toca el botón/pantalla para hablar; mientras escucha, piensa o habla aparece **`⏹ Parar y reiniciar`** (o tecla `Esc`) para cancelar y volver a reposo al instante.
3. **Detección de silencio adaptativa (VAD):**
   - Calibra el piso de ruido ambiental y corta la grabación automáticamente tras ~1 segundo de pausa al terminar de hablar, transcribiendo con `SpeechRecognition` (`es-MX`).
4. **Enrutamiento y LLM (`llm/gemini_client.py`):**
   - `try_local_route` resuelve sin gastar tokens consultas de hora local, fecha actual, saludos rápidos, tareas, hábitos y Pomodoro.
   - Si requiere IA, consulta al proveedor configurado (`groq` → `deepseek` → `openai` → `gemini` en modo `auto`) esperando una respuesta JSON estricta (`texto`, `emocion`, `accion`) con emociones coherentes al contexto de lo que responde.
   - Cada cuenta tiene cuota diaria configurable (`DAILY_MESSAGE_LIMIT=50`, reiniciada automáticamente cada cambio de fecha UTC) y métricas registradas en `usage_metrics`.
5. **Síntesis de voz (`audio/tts.py`):**
   - Con `TTS_PROVIDER=edge` (por defecto), sintetiza con `edge-tts` mapeando el timbre al perfil de voz elegido (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`).
   - Con `TTS_PROVIDER=gemini`, usa **Gemini TTS** (`gemini-3.1-flash-tts-preview`) y puede respaldarse en `edge-tts` si `TTS_ALLOW_EDGE_FALLBACK=true` y se agota la cuota gratuita (`429`).

### 2. Sesiones individuales, seguridad y persistencia
- **Aislamiento por usuario:** historial (`messages`), notas de memoria, voz, color (`face_color`), tareas (`tasks`), hábitos (`habits`), temporizadores (`timers`) y métricas (`usage_metrics`) aislados por `user_id`.
- **Seguridad:** contraseñas con `PBKDF2-HMAC-SHA256` (200,000 iteraciones + sal aleatoria), cookie `HttpOnly`, validación de `Origin` y rate limiting en login/registro.
- **Tokens firmados `v1.`:** firmados con **HMAC-SHA256** (`CHUZY_SESSION_SECRET`). Si un entorno con disco efímero reinicia SQLite, el servidor valida el token firmado y restaura la sesión y preferencias del usuario (incluyendo su color favorito), salvo si cerró sesión explícitamente con **Cerrar sesión** (`revoked_tokens`).
- **Dualidad SQLite / PostgreSQL:** al definir `DATABASE_URL=postgresql://...` (ej. **Neon**), `storage/db.py` crea y migra automáticamente las tablas en PostgreSQL mediante `psycopg`.

---

## Estructura del proyecto

```text
looi-voice-assistant/
├── main.py                  # Orquestador principal, modo local/browser, wake-word, saludo y rutas
├── config.py                # Carga y validación de Settings desde variables de entorno (.env)
├── requirements.txt         # Dependencias de Python (FastAPI, google-genai, psycopg, edge-tts, etc.)
├── render.yaml              # Configuración lista para despliegue en Render
├── .env.example             # Plantilla documentada de variables de entorno
├── audio/
│   ├── __init__.py
│   ├── stt.py               # Grabación VAD adaptativa, wake-word "Chuzy"/"Hola Chuzy" y STT
│   └── tts.py               # Caché TTS, Edge TTS, Gemini TTS determinista y lip-sync RMS
├── llm/
│   ├── __init__.py
│   └── gemini_client.py     # Enrutador local (0 tokens), multi-LLM failover (Groq/DeepSeek/Gemini)
├── storage/
│   ├── __init__.py
│   └── db.py                # Capa dual SQLite + PostgreSQL/Neon, usuarios, métricas y productividad
└── face/
    ├── __init__.py
    ├── server.py            # FastAPI, OAuth Google, API REST, productividad, /api/chat y /ws
    └── static/
        ├── index.html       # UI OLED, menú unificado, paleta de color, modales Hoy/Gestos/Perfil
        ├── style.css        # Estilos responsive OLED negro + acento dinámico (--chuzy-accent)
        └── face.js          # Motor Canvas 60 FPS, 19 expresiones, paleta en vivo, WebAudio y WS
```

---

## Instalación y ejecución en Windows 11

### Requisitos
- **Python 3.11+** (probado con Python 3.13 en Windows 11).
- Al menos una clave de API de IA: **`GROQ_API_KEY`**, **`GEMINI_API_KEY`**, **`DEEPSEEK_API_KEY`** o **`LLM_API_KEY`**.
- Micrófono y bocinas configurados como predeterminados en Windows 11.

### Pasos
1. Clona el repositorio y entra a la carpeta del proyecto:
   ```powershell
   git clone https://github.com/Hardcode275/looi-voice-assistant.git
   cd looi-voice-assistant
   ```
2. Crea y activa un entorno virtual e instala las dependencias:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Crea tu archivo `.env` a partir de `.env.example`:
   ```powershell
   Copy-Item .env.example .env
   ```
   Edita `.env` y coloca tu clave de IA (por ejemplo `GROQ_API_KEY` y/o `GEMINI_API_KEY`):
   ```env
   LLM_PROVIDER=auto
   GROQ_API_KEY=tu_clave_de_groq_aqui
   GEMINI_API_KEY=tu_clave_de_gemini_aqui
   TTS_PROVIDER=edge
   ```
4. Ejecuta el asistente:
   ```powershell
   python main.py
   ```
   - Por defecto abre `http://127.0.0.1:8000` en tu navegador.
   - Sin abrir navegador automáticamente:
     ```powershell
     python main.py --no-browser
     ```
   - En red Wi-Fi local puedes abrir la IP impresa en consola (ejemplo `http://192.168.1.35:8000`). *Nota:* en navegadores móviles fuera de `localhost`, capturar micrófono desde navegador (`audio_mode = "browser"`) requiere HTTPS.

---

## Variables de entorno principales

| Variable | Por defecto | Descripción |
|---|---|---|
| `LLM_PROVIDER` | `auto` | `auto` (prioriza `groq` / `deepseek` / `openai` si hay clave y respalda con `gemini`) o un proveedor fijo. |
| `GROQ_API_KEY` | `""` | Clave de Groq (baja latencia y capa gratuita). |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Modelo principal en Groq (con respaldo `qwen/qwen3.8-27b` y `openai/gpt-oss-120b`). |
| `DEEPSEEK_API_KEY` | `""` | Clave opcional de DeepSeek (`deepseek-chat`). |
| `GEMINI_API_KEY` | `""` | Clave de Google Gemini (`google-genai`). |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Modelo base cuando se usa Gemini. |
| `LLM_API_KEY` / `LLM_BASE_URL` / `LLM_MODEL` | `""` | Endpoint OpenAI-compatible personalizado (OpenRouter, Ollama, vLLM, etc.). |
| `HISTORY_CONTEXT_LIMIT` | `8` | Mensajes recientes enviados al LLM por turno para controlar tokens de entrada. |
| `MAX_OUTPUT_TOKENS` | `150` | Tope de tokens de salida por respuesta de voz. |
| `DAILY_MESSAGE_LIMIT` | `50` | Cuota diaria de peticiones LLM por usuario (se reinicia cada día UTC). |
| `TTS_PROVIDER` | `edge` | `edge` (sin costo por carácter, recomendado) o `gemini` (Gemini TTS). |
| `GEMINI_TTS_MODEL` | `gemini-3.1-flash-tts-preview` | Modelo usado si activas `TTS_PROVIDER=gemini`. |
| `GEMINI_TTS_VOICE` | `Orus` | Voz por defecto (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`). |
| `TTS_VOICE` | `es-MX-JorgeNeural` | Voz base para `edge-tts`. |
| `TTS_ALLOW_EDGE_FALLBACK` | `true` | Respaldo automático con `edge-tts` si Gemini TTS devuelve `429`. |
| `STT_LANGUAGE` | `es-MX` | Idioma de reconocimiento de voz. |
| `AUDIO_MODE` | `auto` | `auto` (`local` si hay PortAudio, si no `browser`), `local` o `browser`. |
| `WAKE_WORD_ENABLED` | `true` | Activa la detección por defecto de `"Chuzy"` / `"Hola Chuzy"`. |
| `DATABASE_URL` | `""` | Cadena PostgreSQL (ej. **Neon**). Si está vacía, usa SQLite local. |
| `CHUZY_DB_PATH` | `data/chuzy.db` | Ruta de la base de datos SQLite local. |
| `CHUZY_SESSION_SECRET` | *(derivado automático)* | Clave secreta HMAC para firmar sesiones persistentes (recomendado fijarla en producción). |
| `DEVICE_API_KEY` | `""` | Llave opcional `X-Device-Key` para conectar hardware externo a `POST /api/chat`. |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | `""` | Credenciales OAuth 2.0 de Google Cloud Console (opcional). |
| `PUBLIC_BASE_URL` | `""` | URL pública en producción (ej. `https://looi-voice-assistant.onrender.com`). |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Dirección y puerto HTTP/WebSocket del servidor. |

---

## Despliegue en Render + Neon

1. Conecta el repositorio en Render como **Web Service** (usa `render.yaml` o Python 3):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python main.py --no-browser`
   - *(Render inyecta `PORT` automáticamente y `main.py` inicia en modo `browser` al no haber PortAudio.)*
2. Configura las variables en **Render → Environment**:
   - `LLM_PROVIDER=auto`, `TTS_PROVIDER=edge`
   - Tu(s) clave(s): `GROQ_API_KEY`, `GEMINI_API_KEY` y/o `DEEPSEEK_API_KEY`
   - `DATABASE_URL` (tu connection string de **Neon PostgreSQL** para persistencia en la nube)
   - `CHUZY_SESSION_SECRET` (cadena aleatoria larga para conservar sesiones tras reinicios)
   - `PUBLIC_BASE_URL=https://tu-servicio.onrender.com`
   - `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` (en Google Cloud Console registra `https://tu-servicio.onrender.com/api/auth/google/callback` como URI autorizada).

---

## Atajos y endpoints

- **Atajos de teclado:**
  - `Espacio`: iniciar/detener escucha o interrumpir voz.
  - `F`: activar o salir de pantalla completa.
  - `R`: reiniciar historial de conversación (en estado `idle`).
  - `Esc`: cerrar el menú, paleta o modales activos, o detener el proceso de voz activo.
- **Endpoints HTTP / WebSocket:**
  - `GET /` — Interfaz visual de Chuzy con `☰ Menú`, paleta de colores en vivo, gestos, subtítulos y panel `📋 Hoy`.
  - `GET /health` — Estado del servidor y modo de audio activo.
  - `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` — Gestión de cuentas y sesiones.
  - `GET /api/auth/google/login`, `GET /api/auth/google/callback` — Inicio de sesión con Google.
  - `PUT /api/profile`, `GET /api/history`, `POST /api/history/clear` — Perfil, voz, color favorito (`face_color`), notas e historial por usuario.
  - `GET /api/usage` — Consumo diario frente a `DAILY_MESSAGE_LIMIT`, tokens/caracteres del mes y costo estimado en USD.
  - `GET/POST/PATCH/DELETE /api/tasks`, `GET/POST/DELETE /api/habits`, `POST /api/habits/{id}/checkin`, `GET /api/timers/active`, `POST /api/timers`, `POST /api/timers/cancel` — Tareas, hábitos y Pomodoro por usuario.
  - `POST /api/chat` — API REST liviana para hardware (`ESP32-S3` / `Raspberry Pi`) autenticada por sesión o cabecera `X-Device-Key`.
  - `WS /ws` — Canal en tiempo real para estados del rostro, emociones, timers, uso, audio del navegador y eventos de voz.
