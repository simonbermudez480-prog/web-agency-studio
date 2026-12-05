# AGENTS.md — Runbook para GrokBot y Agentes IA

Instrucciones operativas concisas para **GrokBot** u otros agentes autónomos que operen **Web Agency Studio**.

## 1. Arranque y verificación mínima

```bash
pip install -e ".[dev]"
python run.py --host 127.0.0.1 --port 8780
```

Verificar antes de operar:

```bash
pytest tests/test_studio.py -v
ruff check app tests scripts run.py
mypy --strict app
curl -s http://127.0.0.1:8780/api/health
```

## 2. Flujo autónomo recomendado por lead

1. **Descubrir o listar leads sin web y con WhatsApp `+58`:**
   - `POST /api/prospect/search` (`city` in `maracaibo | valencia | ciudad_bolivar`)
   - `GET /api/leads?only_whatsapp=true&only_no_website=true`
2. **Construir demo:**
   - **Rápido:** `POST /api/leads/{id}/generate-demo` (`{"style_preset": "auto", "rotate_style": true, "offer_price_usd": 35}`)
   - **Artesanal hecho por agente:** leer `GET /api/agent/queue`, escribir `generated_demos/<demo_slug>/{index.html,styles.css,app.js,vercel.json}` (y `assets/*` opcionales), y confirmar con `POST /api/leads/{id}/mark-agent-ready`.
3. **Capturar vistas previas:** `POST /api/leads/{id}/capture`.
4. **Publicar en Vercel (solo si `/api/health` reporta `vercel.ready == true`):** `POST /api/leads/{id}/deploy`.
5. **Preparar mensaje / analizar respuesta:** `GET /api/leads/{id}` y `POST /api/copilot/analyze-reply`.

## 3. Reglas obligatorias para demos artesanales

- Todos los enlaces y botones de pedido/cotización deben apuntar al WhatsApp real del lead (`https://wa.me/{whatsapp_e164}?text=...`).
- Soporta responsive de `390px` a `1440px` sin desbordamiento horizontal (`scrollWidth <= innerWidth`).
- Define `[hidden] { display: none !important; }` en CSS para modales o carritos ocultos.
- No uses URLs de imágenes externas inventadas ni `loading="lazy"` si vas a verificar `naturalWidth > 0` de inmediato tras cargar la página.
- Incluye modo claro y oscuro de alto contraste y evita cualquier emoji innecesario si usas iconografía SVG.

## 4. Seguridad e higiene estricta

- **Nunca** imprimas, registres ni hagas commit de `.env`, `VERCEL_TOKEN`, `GOOGLE_PLACES_API_KEY`, `data/*.db`, ni bases de teléfonos reales.
- **Nunca** envíes mensajes automáticos por WhatsApp usando clientes no oficiales/headless ni eludas controles de acceso o CAPTCHAs. Devuelve siempre los textos y enlaces `wa.me` al operador humano.
- Usa `resolve_safe_demo_dir()` cuando manipules rutas dentro de `generated_demos/`.
