# Chuzy — Asistente Personal de Voz con Rostro Animado (Estilo LOOI)

**Chuzy** es un asistente personal de voz conectado a la API oficial de Gemini (`google-genai`) con una interfaz visual animada a pantalla completa inspirada en robots de escritorio tipo **LOOI**: fondo negro puro (`#000000`), ojos redondeados color cian brillante (`#00E5FF`), aura ambiental OLED, partículas, inclinación orgánica, boca sincronizada con el volumen de salida (lip-sync RMS) y sesiones individuales persistentes por usuario.

Funciona tanto **localmente en Windows 11** (usando micrófono y bocinas del equipo, ideal para luego conectarlo a Raspberry Pi / ESP32-S3) como **en la nube (Render)** mediante audio directo en el navegador (`audio_mode = "browser"`).

---

## Cómo funciona

### 1. Flujo de conversación y voz
1. **Inicio de sesión y saludo personalizado:**
   - Al entrar, cada usuario inicia sesión con cuenta local (`usuario` + `contraseña`) o con **Google Sign-In** (OAuth 2.0).
   - Chuzy saluda por voz usando el nombre del usuario una sola vez al abrir la sesión (y solo vuelve a decir su nombre si el usuario pregunta cómo se llama).
2. **Activación manos libres o manual:**
   - **Manos libres:** al decir **"Chuzy"** o **"Hola Chuzy"** (con tolerancia fonética en `audio/stt.py` y `face/static/face.js`), Chuzy emite un tono suave y pasa automáticamente a escuchar.
   - **Manual:** pulsando la barra **`Espacio`** o tocando la pantalla / botón inferior.
   - **Botón de emergencia:** mientras escucha, piensa o habla aparece **`⏹ Parar y reiniciar`** (o tecla `Esc`) para cancelar cualquier proceso y volver de inmediato a reposo.
3. **Detección de silencio adaptativa (VAD):**
   - Mide el ruido de fondo en tiempo real y finaliza la grabación automáticamente cuando detecta que dejaste de hablar (~1 segundo de pausa), enviando el audio a transcripción (`SpeechRecognition` en español `es-MX`).
4. **Respuesta con Gemini (`llm/gemini_client.py`):**
   - Envía la consulta con el historial reciente del usuario (guardado en SQLite), su hora local y sus notas personalizadas.
   - Usa failover rápido sin reintentos largos (`HttpOptions(timeout=12000, retry_options=HttpRetryOptions(attempts=1))`) entre `gemini-3.1-flash-lite` y modelos de respaldo (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-3.5-flash`, `gemini-3.1-flash-lite-preview`).
5. **Síntesis de voz consistente (`audio/tts.py`):**
   - Usa **Gemini TTS** (`gemini-3.1-flash-tts-preview` por defecto, con `temperature=0.0` y `seed=42`) fijando `_active_tts_model` y la voz configurada por el usuario (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`) para evitar cambios aleatorios de timbre.
   - Reintenta una vez en el mismo modelo ante errores transitorios (`503`/`504`/timeout). Si todos los modelos Gemini TTS agotan su cuota gratuita diaria (`429 RESOURCE_EXHAUSTED`), puede usar un respaldo temporal con `edge-tts` (`TTS_ALLOW_EDGE_FALLBACK=true`) mapeado a una voz equivalente en español.

### 2. Estados animados del rostro (`face/static/face.js`)
- **Reposo (`idle`):** ojos cian con parpadeo aleatorio, guiño ocasional, micro-miradas e inclinación suave.
- **Escuchando (`listening`):** ojos más grandes y atentos, barras de nivel de micrófono y ondas expansivas.
- **Pensando (`thinking`):** mirada lateral elevada, barrido holográfico en los ojos y puntos animados debajo de la boca.
- **Hablando (`speaking`):** ojos felices curvados, mejillas iluminadas, arcos laterales y boca animada al ritmo del RMS real del audio.

### 3. Sesiones individuales, seguridad y persistencia
- **Aislamiento por usuario:** cada cuenta tiene su propio historial en SQLite (`messages`), nombre preferido, notas de memoria y voz (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`), además de `ClientVoiceSession` independiente por pestaña/dispositivo conectado a `/ws`.
- **Persistencia en dispositivo y nube (Render):**
  - Las contraseñas se almacenan con `PBKDF2-HMAC-SHA256` (200,000 iteraciones + sal aleatoria).
  - Los tokens de sesión (`v1.<payload>.<sig>`, 90 días) se firman con **HMAC-SHA256** (`CHUZY_SESSION_SECRET` o derivado determinísticamente) y su hash SHA-256 se guarda en `sessions`.
  - Si un hosting con disco efímero (como Render Free Tier) reinicia el contenedor y limpia `data/chuzy.db`, el servidor valida la firma HMAC del token y restaura automáticamente la sesión y preferencias del usuario (salvo si cerró sesión con **Salir**, que revoca el token en `revoked_tokens`).
  - Al marcar **«Mantener sesión abierta en este dispositivo»**, el cliente guarda el token en `localStorage` además de la cookie `HttpOnly` (`chuzy_session`), y `/ws` admite autenticación tanto por cookie como por mensaje (`auth_required` -> `auth` -> `ws_ready`) para compatibilidad con navegadores móviles y WebViews.

---

## Estructura del proyecto

```text
looi-voice-assistant/
├── main.py                  # Orquestador principal, modo local/browser, saludo y wake-word local
├── config.py                # Carga de Settings desde variables de entorno (.env)
├── requirements.txt         # Dependencias exactas de Python
├── .env.example             # Plantilla de variables de entorno
├── audio/
│   ├── __init__.py
│   ├── stt.py               # Grabación VAD adaptativa, wake-word "Chuzy"/"Hola Chuzy" y STT
│   └── tts.py               # Síntesis determinista con Gemini TTS, respaldo Edge TTS y lip-sync RMS
├── llm/
│   ├── __init__.py
│   └── gemini_client.py     # Cliente google-genai por usuario con failover rápido e historial
├── storage/
│   ├── __init__.py
│   └── db.py                # Base SQLite (users, sessions, revoked_tokens, messages) + firma HMAC
└── face/
    ├── __init__.py
    ├── server.py            # FastAPI, OAuth Google, API REST, CORS/Origin, rate limit y WebSocket /ws
    └── static/
        ├── index.html       # UI a pantalla completa, modales de acceso y perfil
        ├── style.css        # Estilos OLED negro/cian y glassmorphism
        └── face.js          # Motor Canvas 60 FPS, audio WebRTC/WebAudio, wake-word y WS client
```

---

## Instalación y ejecución en Windows 11

### Requisitos
- **Python 3.11+** (probado con Python 3.13 en Windows 11).
- Una clave de API de Gemini (`GEMINI_API_KEY`) obtenida en Google AI Studio.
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
   Edita `.env` y coloca al menos tu `GEMINI_API_KEY`:
   ```env
   GEMINI_API_KEY=tu_clave_api_de_gemini_aqui
   ```
4. Ejecuta el asistente:
   ```powershell
   python main.py
   ```
   - Por defecto abre `http://127.0.0.1:8000` en tu navegador.
   - Si no quieres que abra el navegador automáticamente:
     ```powershell
     python main.py --no-browser
     ```
   - También puedes acceder desde tu celular en la misma red Wi-Fi usando la IP local impresa en consola (ejemplo `http://192.168.1.33:8000`). *Nota:* en navegadores móviles por red local sin HTTPS, el micrófono en modo `browser` requiere HTTPS o dominio local permitido.

---

## Variables de entorno

| Variable | Por defecto | Descripción |
|---|---|---|
| `LLM_PROVIDER` | `auto` | `auto` (prioriza `groq`/`deepseek`/`openai` si hay clave, y respalda con `gemini`), o fija un proveedor. |
| `GEMINI_API_KEY` | *(opcional si usas Groq/DeepSeek)* | Clave de API de Google Gemini. |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | Modelo de lenguaje Gemini cuando se usa Gemini. |
| `GROQ_API_KEY` | `""` | Clave opcional de Groq (ultra rápido y económico / capa gratuita). |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Modelo principal en Groq (con respaldo `qwen/qwen3.8-27b` y `openai/gpt-oss-120b`). |
| `DEEPSEEK_API_KEY` | `""` | Clave opcional de DeepSeek (`deepseek-chat`). |
| `LLM_API_KEY` / `LLM_BASE_URL` | `""` | Endpoint OpenAI-compatible personalizado (OpenRouter, Ollama, etc.). |
| `HISTORY_CONTEXT_LIMIT` | `8` | Mensajes recientes enviados por turno al LLM para recortar tokens de entrada. |
| `TTS_PROVIDER` | `edge` | `edge` (**\$0** por carácter, recomendado) o `gemini` (Gemini TTS). |
| `GEMINI_TTS_MODEL` | `gemini-3.1-flash-tts-preview` | Modelo principal si activas `TTS_PROVIDER=gemini`. |
| `GEMINI_TTS_VOICE` | `Orus` | Voz por defecto (`Orus`, `Kore`, `Charon`, `Zephyr`, `Nova`). |
| `GEMINI_TTS_STYLE` | `warm, friendly, natural...` | Estilo base configurado en `Settings`. |
| `TTS_VOICE` | `es-MX-JorgeNeural` | Voz base para el respaldo opcional de `edge-tts`. |
| `TTS_ALLOW_EDGE_FALLBACK` | `true` | Permite respaldo con `edge-tts` solo si todos los modelos Gemini TTS agotan cuota (`429`). |
| `STT_LANGUAGE` | `es-MX` | Idioma de reconocimiento de voz. |
| `AUDIO_MODE` | `auto` | `auto` (usa `local` si PortAudio está disponible, si no `browser`), `local` o `browser`. |
| `WAKE_WORD_ENABLED` | `true` | Activa por defecto la escucha de `"Chuzy"` / `"Hola Chuzy"`. |
| `CHUZY_DB_PATH` | `data/chuzy.db` | Ruta de la base SQLite (con fallback automático a `data/chuzy.db` si no tiene permisos). |
| `CHUZY_SESSION_SECRET` | *(derivado automático)* | Clave secreta HMAC para firmar sesiones persistentes. Recomendado fijarla en producción. |
| `GOOGLE_CLIENT_ID` | `""` | Client ID de OAuth 2.0 de Google Cloud Console (opcional). |
| `GOOGLE_CLIENT_SECRET` | `""` | Client Secret de OAuth 2.0 de Google Cloud Console (opcional). |
| `PUBLIC_BASE_URL` | `""` | URL pública en producción (ej. `https://looi-voice-assistant.onrender.com`). |
| `HOST` | `0.0.0.0` | Host de escucha del servidor FastAPI/Uvicorn. |
| `PORT` | `8000` | Puerto HTTP/WebSocket. |

---

## Despliegue en Render

1. Conecta el repositorio en Render como **Web Service** (Python 3).
2. **Build Command:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Start Command:**
   ```bash
   python main.py --no-browser
   ```
   *(Render inyecta `PORT` automáticamente y `main.py` detecta ausencia de PortAudio para iniciar en `audio_mode = "browser"`.)*
4. **Variables recomendadas en Render -> Environment:**
   - `GEMINI_API_KEY`
   - `GEMINI_TTS_MODEL=gemini-3.1-flash-tts-preview`
   - `CHUZY_SESSION_SECRET` (cadena larga aleatoria para mantener sesiones tras reinicios)
   - `PUBLIC_BASE_URL=https://tu-servicio.onrender.com`
   - `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` (en Google Cloud Console agrega como URI de redirección autorizada `https://tu-servicio.onrender.com/api/auth/google/callback`).

---

## Atajos y endpoints

- **Atajos de teclado:**
  - `Espacio`: iniciar/detener escucha o interrumpir voz.
  - `F`: activar o salir de pantalla completa.
  - `R`: reiniciar historial de conversación (en estado `idle`).
  - `Esc`: detener proceso activo o cerrar modal de perfil.
- **Endpoints HTTP / WebSocket:**
  - `GET /` — Interfaz visual de Chuzy (con anillo Pomodoro, subtítulos y panel `📋 Hoy`).
  - `GET /health` — Estado del servidor y modo de audio activo.
  - `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` — Gestión de cuentas y sesiones.
  - `GET /api/auth/google/login`, `GET /api/auth/google/callback` — Inicio de sesión con Google.
  - `PUT /api/profile`, `GET /api/history`, `POST /api/history/clear` — Perfil, voz, notas e historial por usuario.
  - `GET /api/usage` — Consumo diario frente a `DAILY_MESSAGE_LIMIT`, tokens/caracteres del mes y costo estimado en USD.
  - `GET/POST/PATCH/DELETE /api/tasks`, `GET/POST/DELETE /api/habits`, `POST /api/habits/{id}/checkin`, `GET /api/timers/active`, `POST /api/timers`, `POST /api/timers/cancel` — Tareas, hábitos y Pomodoro por usuario (sincronizados por voz y panel visual).
  - `POST /api/chat` — API REST liviana para hardware (`ESP32-S3` / `Raspberry Pi`) autenticada por sesión o `X-Device-Key` (`DEVICE_API_KEY`).
  - `WS /ws` — Canal en tiempo real para estados del rostro, emociones, timers, audio del navegador y eventos de voz.
