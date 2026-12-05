# Web Agency Studio (Venezuela)

> Fábrica autónoma de demos web multi-arquitectura, CRM local en SQLite, despliegue en vivo con 1 clic en Vercel y copiloto de ventas por WhatsApp diseñado para **GrokBot**, agentes IA y operadores humanos.

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

**Web Agency Studio** localiza comercios reales sin página web en **Maracaibo (Zulia)**, **Valencia (Carabobo)** y **Ciudad Bolívar (Bolívar)**, clasifica su rubro automáticamente, construye un sitio web interactivo conectado al WhatsApp `+58` del negocio, toma capturas desktop (`1280x800`) y móvil (`390x844`), lo publica en producción en **Vercel** en un solo endpoint y clasifica respuestas de WhatsApp según el rol de quien responde (**Dueño / Encargado / Empleado**) para proponer el cierre adecuado.

---

## Tabla de contenidos

- [Capacidades principales](#capacidades-principales)
- [Inicio rápido](#inicio-rápido)
- [Variables de entorno](#variables-de-entorno)
- [Guía de operación para GrokBot y agentes IA](#guía-de-operación-para-grokbot-y-agentes-ia)
- [Referencia completa de la API REST](#referencia-completa-de-la-api-rest)
- [Arquitectura y estructura del proyecto](#arquitectura-y-estructura-del-proyecto)
- [Seguridad, privacidad y cumplimiento](#seguridad-privacidad-y-cumplimiento)
- [Pruebas, linting y auditoría visual](#pruebas-linting-y-auditoría-visual)

---

## Capacidades principales

1. **Prospección geográfica enfocada en Venezuela (`app/prospector.py`, `app/phone_ve.py`)**
   - Fuentes abiertas y oficiales: **OpenStreetMap Overpass** (con respaldo automático), **Photon** acotado estrictamente a coordenadas de Venezuela (`VE`), y **Google Places API (New)** opcional vía `GOOGLE_PLACES_API_KEY`.
   - Deduplicación inteligente por nombre normalizado + ciudad y enriquecimiento sin sobrescribir estados del pipeline CRM.
   - Normalización estricta de teléfonos venezolanos al formato E.164 sin `+` (`58412`, `58414`, `58416`, `58424`, `58426`) diferenciando líneas móviles WhatsApp de fijos (`0261`, `0241`, `0285`).
   - Clasificación automática en 5 rubros adaptados:
     - `autopartes`: Autopartes, repuestos, parabrisas, baterías y cauchos.
     - `ferreteria`: Ferreterías, pinturas, electricidad, refrigeración y materiales.
     - `restaurante`: Restaurantes, panaderías, pastelerías, cafés y comida rápida.
     - `servicios`: Barberías, clínicas, odontología, estética y talleres mecánicos.
     - `comercio`: Comercios locales generales.

2. **Motor de generación multi-arquitectura + Cola artesanal para IA (`app/site_generator.py`, `app/server.py`)**
   - Cada clic en regenerar (`rotate_style=true`) rota entre 4 direcciones visuales distintas con tipografía, paleta y estructura propia para evitar diseños repetitivos:
     - `editorial_poster` (*Editorial Poster*)
     - `gallery_split` (*Galería Split*)
     - `noir_atelier` (*Noir Atelier*)
     - `daylight_press` (*Daylight Press*)
   - Todos los sitios generados incluyen buscador/filtros interactivos, carrito/lista de pedido en USD referencial + métodos locales (`Pago Móvil`, `Efectivo $`, `Zelle`, `Punto`) y envío formateado directo a `https://wa.me/{whatsapp_e164}?text=...`.
   - **Modo artesanal con agente (GrokBot / Antigravity):** Permite encolar negocios en `data/antigravity_design_queue.json`, escribir `index.html`, `styles.css`, `app.js`, `vercel.json` y `assets/*` personalizados y registrarlos con `POST /api/leads/{id}/mark-agent-ready`.

3. **Capturas headless y publicación en Vercel con 1 clic (`app/screenshotter.py`, `app/vercel_deployer.py`)**
   - Captura automática de `preview_desktop.png` (`1280x800`) y `preview_mobile.png` (`390x844`) mediante Playwright (Chromium, Edge o Chrome).
   - Publicación directa en producción vía **Vercel REST API v13** usando `VERCEL_TOKEN` (o `vercel` CLI como respaldo): empaqueta código UTF-8 + imágenes binarias en `assets/*` (`base64`), espera `readyState == "READY"` y selecciona el alias público limpio `<proyecto>.vercel.app`.

4. **Copiloto de ventas y detección de rol WhatsApp (`app/pitch_copilot.py`)**
   - Genera mensajes iniciales en español venezolano natural (modalidad **Con Foto Previa** o **Con Link Directo**).
   - Clasifica respuestas entrantes en **`DUENO`**, **`ENCARGADO`**, **`EMPLEADO`** o **`DESCONOCIDO`**, detecta objeciones frecuentes (`objecion_precio`, `ya_tiene_redes`, `miedo_mensualidad`) y construye el enlace oficial `wa.me` listo para aprobar y enviar.

---

## Inicio rápido

**Requisitos:** Python **3.12+** y [`uv`](https://docs.astral.sh/uv/) (o `pip`).

### Opción A: Con `uv` (recomendado)

```bash
git clone https://github.com/simonbermudez480-prog/web-agency-studio.git
cd web-agency-studio

uv venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

uv pip install -e ".[dev]"
```

### Opción B: Con `pip` estándar

```bash
git clone https://github.com/simonbermudez480-prog/web-agency-studio.git
cd web-agency-studio

python -m venv .venv
source .venv/bin/activate  # En Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Instalar navegador para capturas PNG (opcional)

Si quieres usar `POST /api/leads/{id}/capture` en servidores Linux o máquinas sin Edge/Chrome preinstalado:

```bash
playwright install chromium
```

### Configurar entorno y arrancar el servidor

```bash
cp .env.example .env
# Edita .env y agrega VERCEL_TOKEN (y opcionalmente GOOGLE_PLACES_API_KEY)

python run.py --host 127.0.0.1 --port 8780
```

Abre el panel web en: `http://127.0.0.1:8780` (documentación OpenAPI interactiva en `http://127.0.0.1:8780/docs`).

---

## Variables de entorno

El servidor lee primero las variables del sistema operativo y, si no están definidas, busca en `.env` dentro de la raíz del repositorio (`app/config.py`).

| Variable | Requerida | Valor por defecto | Descripción |
| --- | --- | --- | --- |
| `VERCEL_TOKEN` | No (recomendada) | `""` | Token personal de Vercel (`https://vercel.com/account/tokens`) para publicar demos en producción vía REST API v13 con 1 clic. |
| `GOOGLE_PLACES_API_KEY` | No | `""` | Clave de Google Places API (New). Si se omite, prospecta con OpenStreetMap Overpass y Photon sin costo. |
| `HOST` | No | `127.0.0.1` | Host de escucha cuando se ejecuta `python run.py` sin `--host`. |
| `PORT` | No | `8780` | Puerto de escucha cuando se ejecuta `python run.py` sin `--port`. |
| `PLAYWRIGHT_BROWSER_CHANNEL` | No | `""` | Fuerza un canal de navegador para capturas (ej. `msedge`, `chrome`). Si se deja vacío, prueba Chromium integrado, Edge y Chrome en orden. |

---

## Guía de operación para GrokBot y agentes IA

Si eres **GrokBot** (o cualquier agente autónomo con acceso HTTP + sistema de archivos) operando este estudio sobre un servidor local en `http://127.0.0.1:8780`, sigue exactamente este flujo de trabajo:

### 1. Verificar estado del servidor y credenciales

```bash
curl -s http://127.0.0.1:8780/api/health
```

Respuesta esperada:

```json
{
  "ok": true,
  "service": "web-agency-studio",
  "port": 8780,
  "vercel": {
    "token_configured": true,
    "cli_installed": false,
    "ready": true,
    "mode": "api_token"
  },
  "google_places_configured": false,
  "stats": { "total_leads": 0, "with_whatsapp": 0 }
}
```

- Si `vercel.ready` es `false`, avisa al usuario antes de intentar desplegar para que configure `VERCEL_TOKEN` en `.env` o autentique `vercel` CLI.

### 2. Prospectar negocios sin web en Venezuela (o cargar ejemplos)

```bash
curl -s -X POST http://127.0.0.1:8780/api/prospect/search \
  -H "Content-Type: application/json" \
  -d '{
    "city": "maracaibo",
    "vertical": "ferreteria",
    "only_without_website": true,
    "limit": 30
  }'
```

Valores válidos de `city`: `"maracaibo"`, `"valencia"`, `"ciudad_bolivar"`.  
Valores válidos de `vertical`: `"all"`, `"autopartes"`, `"ferreteria"`, `"restaurante"`, `"servicios"`.

Para entornos offline o pruebas rápidas, carga los 3 negocios de muestra curados o importa una lista:

```bash
curl -s -X POST http://127.0.0.1:8780/api/prospect/seed-examples
```

### 3. Filtrar leads listos para contactar (móvil WhatsApp + sin web)

```bash
curl -s "http://127.0.0.1:8780/api/leads?only_whatsapp=true&only_no_website=true"
```

### 4. Construir la web demo (dos modalidades)

#### Modalidad A: Generación automática instantánea (multi-arquitectura)

Ideal para prototipado masivo o rotar entre los 4 estilos (`editorial_poster`, `gallery_split`, `noir_atelier`, `daylight_press`):

```bash
curl -s -X POST http://127.0.0.1:8780/api/leads/1/generate-demo \
  -H "Content-Type: application/json" \
  -d '{
    "offer_price_usd": 35,
    "style_preset": "auto",
    "rotate_style": true
  }'
```

#### Modalidad B: Web 100% artesanal hecha por GrokBot

1. Encola el lead (opcional si viene desde la UI, o directamente consulta la cola):

```bash
curl -s -X POST http://127.0.0.1:8780/api/leads/1/request-agent-design \
  -H "Content-Type: application/json" \
  -d '{"design_brief": "Destacar horario 7am-7pm, catálogo de repuestos Toyota y carrito WhatsApp", "offer_price_usd": 45}'

curl -s http://127.0.0.1:8780/api/agent/queue
```

2. Lee `target_dir` o `demo_slug` de la cola y crea archivos estáticos autocontenidos dentro de `generated_demos/<demo_slug>/`:
   - `index.html` (HTML5 semántico, `lang="es"`, accesible, sin recursos rotos ni URLs externas inventadas)
   - `styles.css` (responsive `390px` a `1440px`, soporte Light/Dark de alto contraste y `[hidden] { display: none !important; }`)
   - `app.js` (filtros, carrito o agenda interactiva y construcción de enlace `https://wa.me/<whatsapp_e164>?text=...`)
   - `vercel.json` con `{"cleanUrls": true, "trailingSlash": false}`
   - `assets/*` (imágenes locales verificadas con licencia abierta si aplica; no uses `loading="lazy"` si vas a validar `naturalWidth` inmediato en capturas full-page)
3. Registra la entrega en el CRM:

```bash
curl -s -X POST http://127.0.0.1:8780/api/leads/1/mark-agent-ready \
  -H "Content-Type: application/json" \
  -d '{"design_style": "GrokBot Artesanal", "offer_price_usd": 45}'
```

### 5. Capturar fotos para WhatsApp y publicar en vivo en Vercel

```bash
# 1. Capturar preview_desktop.png (1280x800) y preview_mobile.png (390x844)
curl -s -X POST http://127.0.0.1:8780/api/leads/1/capture

# 2. Publicar carpeta generated_demos/<demo_slug>/ en Vercel en producción
curl -s -X POST http://127.0.0.1:8780/api/leads/1/deploy
```

El endpoint `/deploy` devuelve la URL pública lista para enviar (`https://demo-<slug>.vercel.app`) y actualiza automáticamente el pitch recomendado con el enlace directo.

### 6. Redactar mensaje inicial y responder según rol (`Dueño / Encargado / Empleado`)

```bash
# Obtener pitches iniciales + enlaces https://wa.me/...
curl -s "http://127.0.0.1:8780/api/leads/1?offer_price_usd=35"

# Analizar respuesta real pegada desde WhatsApp
curl -s -X POST http://127.0.0.1:8780/api/copilot/analyze-reply \
  -H "Content-Type: application/json" \
  -d '{
    "lead_id": 1,
    "reply_text": "Buenas, soy el encargado, pásamelo para revisarlo. ¿No cobran mensualidad?",
    "offer_price_usd": 35
  }'
```

El copiloto responde con `detected_role`, `detected_objection`, `recommended_reply_es`, `strategy_tip_es`, `next_step_es` y `whatsapp_reply_url`.

---

## Referencia completa de la API REST

| Método | Ruta | Descripción |
| --- | --- | --- |
| `GET` | `/` | Dashboard web del CRM en español. |
| `GET` | `/api/health` | Estado del servicio, detección de `VERCEL_TOKEN` / CLI y `GOOGLE_PLACES_API_KEY`, más métricas del CRM. |
| `GET` | `/api/leads` | Lista leads con filtros opcionales: `city`, `vertical`, `status`, `only_whatsapp`, `only_no_website`, `q`. |
| `GET` | `/api/leads/{lead_id}` | Detalle de un lead + pitches iniciales (`offer_price_usd` opcional). |
| `POST` | `/api/leads` | Crea o actualiza un lead manual y genera su pitch inicial. |
| `POST` | `/api/leads/import` | Importación masiva vía JSON (`items`) o líneas delimitadas (`raw_lines` separadas por `\|`, `;`, `,` o tab). |
| `PATCH` | `/api/leads/{lead_id}` | Actualización parcial (`status`, `phone_raw`, `notes`, `vercel_url`, etc.). |
| `DELETE` | `/api/leads/{lead_id}` | Elimina un lead del CRM. |
| `POST` | `/api/prospect/search` | Busca negocios en Overpass/Photon/Google Places sin sitio web e inserta/enriquece leads. |
| `POST` | `/api/prospect/seed-examples` | Inserta 3 negocios de ejemplo en Maracaibo, Valencia y Ciudad Bolívar. |
| `POST` | `/api/leads/{lead_id}/generate-demo` | Genera o rota el demo estático instantáneo en `generated_demos/<slug>/`. |
| `GET` | `/api/agent/queue` *(y `/api/antigravity/queue`)* | Sincroniza `data/antigravity_design_queue.json` y devuelve los diseños artesanales pendientes. |
| `POST` | `/api/leads/{lead_id}/request-agent-design` *(y `/request-antigravity`)* | Marca un lead en cola para diseño artesanal (`antigravity_queued`) y devuelve brief + comando listo. |
| `POST` | `/api/leads/{lead_id}/mark-agent-ready` *(y `/mark-antigravity-ready`)* | Valida `index.html` artesanal (bloqueando path traversal) y publica el demo en el visor local `/demos/...`. |
| `POST` | `/api/leads/{lead_id}/capture` | Genera `preview_desktop.png` y `preview_mobile.png` headless dentro del directorio del demo. |
| `POST` | `/api/leads/{lead_id}/deploy` | Sube archivos UTF-8 y assets binarios a Vercel REST API v13, espera `READY` y retorna la URL pública. |
| `POST` | `/api/copilot/analyze-reply` | Clasifica rol (`DUENO`/`ENCARGADO`/`EMPLEADO`/`DESCONOCIDO`) y objeciones en respuestas de WhatsApp. |
| `POST` | `/api/copilot/export-brief` | Exporta un resumen completo JSON del lead a `data/agency_pitch_brief.json`. |

---

## Arquitectura y estructura del proyecto

```text
web-agency-studio/
├── docs/github-actions-ci.example.yml  # Plantilla CI lista para copiar a .github/workflows/ci.yml
├── app/
│   ├── __init__.py
│   ├── config.py               # Lectura segura de .env / entorno y validación anti path-traversal
│   ├── models.py               # Esquemas Pydantic v2 y catálogos de ciudades/rubros VE
│   ├── phone_ve.py             # Normalizador E.164 VE, enlaces wa.me y clasificador por rubro
│   ├── pitch_copilot.py        # Generador de mensajes y clasificador de rol/objeciones WhatsApp
│   ├── prospector.py           # Cliente resiliente Overpass + Photon + Google Places (New)
│   ├── screenshotter.py        # Captura headless Chromium/Edge/Chrome en hilo seguro
│   ├── server.py               # Aplicación FastAPI, rutas CRM, aliases para agentes y archivos estáticos
│   ├── site_generator.py       # Motor de 4 arquitecturas anti-slop para los 5 rubros
│   ├── storage.py              # Persistencia SQLite WAL thread-safe y migraciones idempotentes
│   ├── vercel_deployer.py      # Despliegue REST API v13 (UTF-8 + base64) con polling READY + fallback CLI
│   └── static/                 # Interfaz web CRM (index.html, styles.css, app.js)
├── scripts/
│   └── verify_studio_ui.py     # Auditoría visual end-to-end con Playwright
├── tests/
│   └── test_studio.py          # Suite unitaria e integración (FastAPI TestClient, httpx.MockTransport)
├── .env.example                # Plantilla limpia de variables opcionales
├── .gitignore                  # Excluye .env, SQLite DBs, colas JSON, demos y capturas locales
├── AGENTS.md                   # Guía corta y directa de ejecución para GrokBot y agentes autónomos
├── LICENSE                     # Licencia MIT
├── pyproject.toml              # Empaquetado PEP 621 + configuración de pytest, ruff y mypy
├── requirements.txt            # Dependencias runtime equivalentes para pip
└── run.py                      # Punto de entrada CLI configurable (--host/--port o HOST/PORT)
```

---

## Seguridad, privacidad y cumplimiento

- **Sin automatización riesgosa de WhatsApp:** No usa clientes no oficiales ni envío masivo automatizado que ponga en riesgo líneas telefónicas por spam. Todo contacto saliente genera un enlace oficial `https://wa.me/{e164}?text=...` para revisión y envío humano.
- **Protección contra Path Traversal:** `resolve_safe_demo_dir()` en `app/config.py` valida que cada `demo_slug` resuelva estrictamente dentro de `generated_demos/` antes de leer, capturar o subir archivos a Vercel.
- **Datos y secretos fuera del repositorio:** `.gitignore` excluye automáticamente `.env`, bases de datos SQLite (`data/*.db*`), colas generadas (`data/*.json`), demos generados (`generated_demos/`) y capturas (`screenshots/`).
- **Escapado XSS en demos generados:** `app/site_generator.py` escapa con `html.escape()` todos los datos del negocio (nombre, dirección, subcategoría) antes de incrustarlos en HTML o scripts.
- **Nunca exponer tokens en logs ni respuestas:** Las rutas `/api/health` y `/api/leads/{id}/deploy` solo reportan booleanos (`token_configured`, `ready`) o mensajes de estado, nunca valores crudos de `VERCEL_TOKEN` ni `GOOGLE_PLACES_API_KEY`.

---

## Pruebas, linting y auditoría visual

```bash
# Suite completa unitaria e integración (mocks deterministas, sin red real)
pytest tests/test_studio.py -v

# Linter y formato estático
ruff check app tests scripts run.py

# Verificación estricta de tipos
mypy --strict app
```

Para correr la auditoría visual completa con el servidor activo en `http://127.0.0.1:8780`:

```bash
python scripts/verify_studio_ui.py --url http://127.0.0.1:8780
```
