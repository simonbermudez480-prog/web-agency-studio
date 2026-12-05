"""Unit and integration tests for Web Agency Studio (Venezuela)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

STUDIO_ROOT = Path(__file__).resolve().parent.parent
if str(STUDIO_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDIO_ROOT))

from app.config import read_env_setting, resolve_safe_demo_dir  # noqa: E402
from app.models import Lead, ProspectSearchRequest, UpsertLeadInput  # noqa: E402
from app.phone_ve import (  # noqa: E402
    build_whatsapp_link,
    classify_vertical,
    normalize_ve_phone,
)
from app.pitch_copilot import analyze_whatsapp_reply, generate_initial_pitch  # noqa: E402
from app.prospector import discover_prospects  # noqa: E402
from app.server import create_app  # noqa: E402
from app.site_generator import generate_demo_site  # noqa: E402
from app.storage import LeadStore  # noqa: E402
from app.vercel_deployer import _collect_demo_files, _pick_public_vercel_host  # noqa: E402


def test_normalize_ve_phone_and_whatsapp_links() -> None:
    """Venezuelan mobile, landline, multi-number, and invalid strings normalize accurately."""
    assert normalize_ve_phone("0414-1234567") == ("584141234567", True)
    assert normalize_ve_phone("+58 424 953 7288") == ("584249537288", True)
    assert normalize_ve_phone("0412 555 12 34") == ("584125551234", True)
    assert normalize_ve_phone("0261-7981513") == ("582617981513", False)
    assert normalize_ve_phone("+58 261 7981513; +58 416 7654321") == (
        "584167654321",
        True,
    )
    assert normalize_ve_phone("abc123") == (None, False)

    wa_ok = build_whatsapp_link("584141234567", "Hola equipo")
    assert wa_ok is not None and wa_ok.startswith("https://wa.me/584141234567?text=")
    assert build_whatsapp_link("582617981513", "Hola") is None


def test_classify_vertical_all_categories() -> None:
    """Business classifier separates Autopartes, Ferretería, Restaurante, Servicios & Comercio."""
    assert classify_vertical("Repuestos Tokio", "car_parts", "")[0] == "autopartes"
    assert classify_vertical("Vidrios Venezuela, C.A.", "car_parts", "")[0] == "autopartes"
    assert classify_vertical("Infinity", "car_repair", "")[0] == "servicios"
    assert classify_vertical("Ferretería El Zulia", "hardware", "")[0] == "ferreteria"
    assert classify_vertical("Grupo Electrofrio", "trade", "")[0] == "ferreteria"
    assert classify_vertical("Hello Sushi", "", "restaurant")[0] == "restaurante"
    assert classify_vertical("Orinoco Barber & Studio", "hairdresser", "")[0] == "servicios"
    assert classify_vertical("Clínica Dental Sur", "", "dentist")[0] == "servicios"
    assert classify_vertical("Variedades La Esquina", "gift", "")[0] == "comercio"


def test_site_generator_verticals_and_xss_escaping(tmp_path: Path) -> None:
    """Site generator builds distinct anti-slop demos across all 5 verticals with XSS escaping."""
    base_kwargs = {
        "id": 1,
        "slug": "negocio-seguro",
        "city": "maracaibo",
        "city_label": "Maracaibo, Zulia",
        "sub_category": "Demo",
        "address": "Av. 5 de Julio, Maracaibo",
        "phone_raw": "0414-5559988",
        "whatsapp_e164": "584145559988",
        "is_mobile_whatsapp": True,
        "whatsapp_url": "https://wa.me/584145559988",
        "demo_slug": "demo-xss",
        "created_at": "2026-12-03T12:00:00+00:00",
        "updated_at": "2026-12-03T12:00:00+00:00",
    }

    fer_lead = Lead(
        name='Ferretería <script>alert("xss")</script> Zulia',
        vertical="ferreteria",
        **base_kwargs,
    )
    fer_dir, fer_style = generate_demo_site(fer_lead, tmp_path, style_preset="editorial_poster")
    assert fer_style == "editorial_poster"
    html_text = (fer_dir / "index.html").read_text(encoding="utf-8")
    assert '<script>alert("xss")</script>' not in html_text
    assert "&lt;script&gt;alert" in html_text
    assert "Lista de Cotización" in html_text
    assert "Pago Móvil" in html_text
    assert (fer_dir / "styles.css").exists()
    assert (fer_dir / "app.js").exists()
    assert json.loads((fer_dir / "vercel.json").read_text(encoding="utf-8"))["cleanUrls"] is True

    aut_lead = fer_lead.model_copy(
        update={
            "name": "Repuestos Tokio",
            "vertical": "autopartes",
            "demo_slug": "demo-aut",
        }
    )
    aut_dir, aut_style = generate_demo_site(aut_lead, tmp_path, style_preset="daylight_press")
    assert aut_style == "daylight_press"
    aut_html = (aut_dir / "index.html").read_text(encoding="utf-8")
    assert "Cotizador de Repuestos" in aut_html
    assert "Marca / Modelo / Año" in aut_html

    res_lead = fer_lead.model_copy(
        update={"name": "Brasas del Cabriales", "vertical": "restaurante", "demo_slug": "demo-res"}
    )
    res_dir, _ = generate_demo_site(res_lead, tmp_path, style_preset="gallery_split")
    assert "Tu Pedido Rápido" in (res_dir / "index.html").read_text(encoding="utf-8")

    srv_lead = fer_lead.model_copy(
        update={"name": "Orinoco Barber", "vertical": "servicios", "demo_slug": "demo-srv"}
    )
    srv_dir, _ = generate_demo_site(srv_lead, tmp_path, style_preset="noir_atelier")
    assert "Reserva tu Cita" in (srv_dir / "index.html").read_text(encoding="utf-8")

    com_lead = fer_lead.model_copy(
        update={"name": "Bazar Centro", "vertical": "comercio", "demo_slug": "demo-com"}
    )
    com_dir, _ = generate_demo_site(com_lead, tmp_path)
    assert "Consultar por WhatsApp" in (com_dir / "index.html").read_text(encoding="utf-8")


def test_pitch_copilot_role_classification_and_objections() -> None:
    """Role detector differentiates Dueño, Encargado, Empleado, and price/IG objections."""
    lead = Lead(
        id=9,
        name="Ferretería El Puente",
        slug="ferreteria-el-puente",
        city="maracaibo",
        city_label="Maracaibo, Zulia",
        vertical="ferreteria",
        sub_category="Ferretería",
        address="Av. Bella Vista",
        phone_raw="0414-5551122",
        whatsapp_e164="584145551122",
        is_mobile_whatsapp=True,
        whatsapp_url="https://wa.me/584145551122",
        vercel_url="https://demo-ferreteria.vercel.app",
        created_at="2026-12-03T12:00:00+00:00",
        updated_at="2026-12-03T12:00:00+00:00",
    )

    pitches = generate_initial_pitch(lead, offer_price_usd=40)
    assert "Maracaibo" in pitches.recommended_with_photo_es
    assert "$40" in pitches.direct_link_pitch_es

    owner = analyze_whatsapp_reply(lead, "Hola, soy el dueño, cuánto cuesta y qué incluye?", 40)
    assert owner.detected_role == "DUENO"
    assert owner.whatsapp_reply_url is not None

    manager = analyze_whatsapp_reply(
        lead, "Soy el encargado de tienda, pásamelo para revisarlo", 40
    )
    assert manager.detected_role == "ENCARGADO"

    employee = analyze_whatsapp_reply(
        lead, "Buenas, no soy el dueño, yo solo atiendo aquí en caja, le digo al jefe", 40
    )
    assert employee.detected_role == "EMPLEADO"
    assert employee.detected_objection is None

    objection = analyze_whatsapp_reply(
        lead, "Soy el dueño pero ya tengo instagram y está caro ahorita", 40
    )
    assert objection.detected_role == "DUENO"
    assert objection.detected_objection in {"objecion_precio", "ya_tiene_redes"}
    assert objection.objection_counter_es != ""


@pytest.mark.asyncio
async def test_prospector_filters_spain_and_existing_websites(tmp_path: Path) -> None:
    """Prospector rejects foreign Valencia results and existing websites when filtering."""
    store = LeadStore(tmp_path / "prospector.db")

    def handler(request: httpx.Request) -> httpx.Response:
        if "overpass" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "elements": [
                        {
                            "tags": {
                                "name": "Ferretería Sin Web",
                                "shop": "hardware",
                                "phone": "0424-1112233",
                            }
                        },
                        {
                            "tags": {
                                "name": "Tienda Con Web",
                                "shop": "hardware",
                                "phone": "0414-9998877",
                                "website": "https://tiendaconweb.com",
                            }
                        },
                    ]
                },
            )
        # Photon response containing Valencia, Spain (must be rejected) + Valencia, VE
        return httpx.Response(
            200,
            json={
                "features": [
                    {
                        "geometry": {"coordinates": [-0.3763, 39.4699]},
                        "properties": {
                            "name": "Ferretería Valencia España",
                            "countrycode": "ES",
                            "country": "Spain",
                            "osm_key": "shop",
                            "osm_value": "hardware",
                        },
                    },
                    {
                        "geometry": {"coordinates": [-68.005, 10.185]},
                        "properties": {
                            "name": "Restaurante Carabobo",
                            "countrycode": "VE",
                            "country": "Venezuela",
                            "osm_key": "amenity",
                            "osm_value": "restaurant",
                            "street": "Av. Bolívar Norte",
                        },
                    },
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        res = await discover_prospects(
            store,
            ProspectSearchRequest(city="valencia", vertical="all", only_without_website=True),
            client=client,
        )

    names = {lead.name for lead in res.leads}
    assert "Ferretería Sin Web" in names
    assert "Restaurante Carabobo" in names
    assert "Tienda Con Web" not in names
    assert "Ferretería Valencia España" not in names
    assert res.skipped_with_website == 1
    assert res.with_whatsapp >= 1
    store.close()


def test_fastapi_crm_end_to_end_and_vercel_auth_required(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Full CRM CRUD, demo serving, brief export, and unauthenticated Vercel handling work."""
    monkeypatch.delenv("VERCEL_TOKEN", raising=False)
    monkeypatch.setattr("shutil.which", lambda _cmd: None)

    studio_root = tmp_path / "studio"
    app = create_app(studio_root=studio_root, db_path=studio_root / "data" / "studio.db")

    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True

        created = client.post(
            "/api/leads",
            json={
                "name": "Ferretería Los Haticos",
                "city": "maracaibo",
                "vertical": "ferreteria",
                "phone_raw": "0414-3334455",
                "address": "Av. Los Haticos",
            },
        )
        assert created.status_code == 201
        lead_id = created.json()["lead"]["id"]

        # Duplicate insert enriches without creating second row
        dup = UpsertLeadInput(
            name="Ferretería Los Haticos",
            city="maracaibo",
            phone_raw="0414-3334455",
        )
        assert dup.city == "maracaibo"
        raw_bulk = (
            "Café Central | Valencia | restaurante | 0424-2223344 | El Viñedo\n"
            "Ferretería Los Haticos | Maracaibo | ferreteria | 0414-3334455 | Av. Los Haticos"
        )
        imp = client.post(
            "/api/leads/import",
            json={"default_city": "valencia", "raw_lines": raw_bulk},
        )
        assert imp.status_code == 200
        assert imp.json()["inserted"] == 1
        assert imp.json()["updated"] == 1

        gen1 = client.post(f"/api/leads/{lead_id}/generate-demo", json={"offer_price_usd": 35})
        assert gen1.status_code == 200
        assert gen1.json()["design_version"] == 1
        style1 = gen1.json()["design_style"]
        demo_url1 = gen1.json()["demo_url"]

        served1 = client.get(demo_url1)
        assert served1.status_code == 200
        assert "Ferretería Los Haticos" in served1.text
        assert "no-store" in served1.headers.get("cache-control", "")

        # Second regenerate MUST rotate style, increment version, and produce distinct HTML
        gen2 = client.post(f"/api/leads/{lead_id}/generate-demo", json={"offer_price_usd": 35})
        assert gen2.status_code == 200
        assert gen2.json()["design_version"] == 2
        assert gen2.json()["design_style"] != style1
        served2 = client.get(gen2.json()["demo_url"])
        assert served2.status_code == 200
        assert served2.text != served1.text

        # Full Antigravity artisanal queue workflow
        q_req = client.post(
            f"/api/leads/{lead_id}/request-antigravity",
            json={"design_brief": "Destaca herramientas de obra", "offer_price_usd": 45},
        )
        assert q_req.status_code == 200
        assert q_req.json()["lead"]["build_mode"] == "antigravity_queued"
        queue_res = client.get("/api/antigravity/queue").json()
        assert queue_res["queued_count"] == 1
        assert Path(queue_res["queue_path"]).exists()

        ready_res = client.post(
            f"/api/leads/{lead_id}/mark-antigravity-ready",
            json={"design_style": "Antigravity Bespoke"},
        )
        assert ready_res.status_code == 200
        assert ready_res.json()["lead"]["build_mode"] == "antigravity_bespoke"
        assert ready_res.json()["lead"]["design_version"] == 3
        assert client.get("/api/antigravity/queue").json()["queued_count"] == 0

        deploy = client.post(f"/api/leads/{lead_id}/deploy")
        assert deploy.status_code == 200
        assert deploy.json()["ok"] is False
        assert deploy.json()["status"] == "auth_required"

        analysis = client.post(
            "/api/copilot/analyze-reply",
            json={"lead_id": lead_id, "reply_text": "Soy el encargado, pásamelo para verlo"},
        )
        assert analysis.status_code == 200
        assert analysis.json()["detected_role"] == "ENCARGADO"

        brief = client.post(
            "/api/copilot/export-brief",
            json={"lead_id": lead_id, "offer_price_usd": 35},
        )
        assert brief.status_code == 200
        assert Path(brief.json()["path"]).exists()


def test_collect_demo_files_includes_binary_assets_and_excludes_previews(tmp_path: Path) -> None:
    """Vercel uploader collects utf-8 code + base64 images while skipping screenshots/temp."""
    demo_dir = tmp_path / "demo-bakery"
    (demo_dir / "assets").mkdir(parents=True)
    (demo_dir / ".taste-skill").mkdir(parents=True)
    (demo_dir / "index.html").write_text("<h1>Rayito</h1>", encoding="utf-8")
    (demo_dir / "assets" / "bread.jpg").write_bytes(b"\xff\xd8\xff\xe0test-jpg")
    (demo_dir / "preview_desktop.png").write_bytes(b"png-ignore")
    (demo_dir / "assets" / "credits.json").write_text("{}", encoding="utf-8")
    (demo_dir / ".taste-skill" / "direction.json").write_text("{}", encoding="utf-8")

    collected = _collect_demo_files(demo_dir)
    by_name = {item["file"]: item for item in collected}
    assert by_name["index.html"]["encoding"] == "utf-8"
    assert by_name["assets/bread.jpg"]["encoding"] == "base64"
    assert "preview_desktop.png" not in by_name
    assert "assets/credits.json" not in by_name
    assert ".taste-skill/direction.json" not in by_name


def test_pick_public_vercel_host_prefers_clean_production_alias() -> None:
    """Host picker avoids team-scoped auth-gated URLs when production alias exists."""
    data = {
        "url": "demo-rayito-n889099ty.vercel.app",
        "alias": [
            "demo-rayito-simon-progs-projects.vercel.app",
            "demo-rayito.vercel.app",
        ],
    }
    assert _pick_public_vercel_host(data, "demo-rayito") == "demo-rayito.vercel.app"
    fallback = _pick_public_vercel_host(
        {"alias": ["demo-x-simon-progs-projects.vercel.app", "demo-x-abc.vercel.app"]},
        "other",
    )
    assert fallback == "demo-x-abc.vercel.app"


def test_config_reads_dotenv_and_blocks_path_traversal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Config helper reads .env quotes cleanly and rejects demo_slug path traversal."""
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    studio_root = tmp_path / "studio"
    studio_root.mkdir()
    (studio_root / ".env").write_text(
        '# Comment line\nGOOGLE_PLACES_API_KEY="test-places-key"\n',
        encoding="utf-8",
    )
    assert read_env_setting("GOOGLE_PLACES_API_KEY", studio_root) == "test-places-key"

    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "env-override-key")
    assert read_env_setting("GOOGLE_PLACES_API_KEY", studio_root) == "env-override-key"

    generated_root = studio_root / "generated_demos"
    generated_root.mkdir()
    safe_dir = resolve_safe_demo_dir(generated_root, "panaderia-sol-1")
    assert safe_dir == (generated_root / "panaderia-sol-1").resolve()

    for bad_slug in ("", "../outside", "../../etc/passwd", "sub/dir", "sub\\dir"):
        with pytest.raises(ValueError, match="Invalid demo_slug"):
            resolve_safe_demo_dir(generated_root, bad_slug)


def test_agent_alias_endpoints_work(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Agent-agnostic route aliases mirror Antigravity queue and ready endpoints."""
    monkeypatch.delenv("VERCEL_TOKEN", raising=False)
    studio_root = tmp_path / "studio"
    app = create_app(studio_root=studio_root, db_path=tmp_path / "agent.db")

    with TestClient(app) as client:
        created = client.post(
            "/api/leads",
            json={
                "name": "Panadería Sol Oriental",
                "city": "ciudad_bolivar",
                "vertical": "restaurante",
                "phone_raw": "0414-7778899",
            },
        )
        assert created.status_code == 201
        lead_id = created.json()["lead"]["id"]
        slug = f"{created.json()['lead']['slug']}-{lead_id}"

        req = client.post(
            f"/api/leads/{lead_id}/request-agent-design",
            json={"design_brief": "Tema calido para panaderia con menu WhatsApp"},
        )
        assert req.status_code == 200
        assert req.json()["lead"]["build_mode"] == "antigravity_queued"
        assert "data/antigravity_design_queue.json" in req.json()["antigravity_command"]

        queue_res = client.get("/api/agent/queue")
        assert queue_res.status_code == 200
        assert queue_res.json()["queued_count"] == 1

        demo_dir = studio_root / "generated_demos" / slug
        demo_dir.mkdir(parents=True, exist_ok=True)
        (demo_dir / "index.html").write_text("<h1>Panaderia Sol Oriental</h1>", encoding="utf-8")

        ready = client.post(
            f"/api/leads/{lead_id}/mark-agent-ready",
            json={"design_style": "GrokBot Artesanal", "offer_price_usd": 40},
        )
        assert ready.status_code == 200
        assert ready.json()["ok"] is True
        assert ready.json()["lead"]["build_mode"] == "antigravity_bespoke"
        assert ready.json()["lead"]["design_style"] == "GrokBot Artesanal"
        assert client.get("/api/agent/queue").json()["queued_count"] == 0


