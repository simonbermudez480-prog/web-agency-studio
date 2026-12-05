"""FastAPI application serving the Web Agency Studio CRM and live generated demos."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, cast

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import read_env_setting, resolve_safe_demo_dir
from app.models import (
    AntigravityReadyBody,
    AntigravityRequestBody,
    BulkImportRequest,
    CaptureResult,
    CityKey,
    DeployResult,
    GenerateDemoRequest,
    Lead,
    LeadStatus,
    LeadUpdate,
    ManualLeadCreate,
    ProspectSearchRequest,
    ProspectSearchResponse,
    ReplyAnalyzeRequest,
    ReplyAnalyzeResponse,
    UpsertLeadInput,
    VerticalKey,
)
from app.phone_ve import classify_vertical, strip_accents
from app.pitch_copilot import (
    analyze_whatsapp_reply,
    export_pitch_brief,
    generate_initial_pitch,
)
from app.prospector import discover_prospects, seed_curated_ve_examples
from app.screenshotter import capture_demo_previews
from app.site_generator import (
    STYLE_LABELS,
    generate_demo_site,
    resolve_next_style,
)
from app.storage import LeadStore
from app.vercel_deployer import deploy_demo_to_vercel, get_vercel_auth_status


class ExportBriefRequest(BaseModel):
    """Request body to export a lead context brief for Antigravity deep analysis."""

    lead_id: int
    offer_price_usd: int = Field(default=35, ge=5, le=2000)
    extra_notes: str = ""


def _parse_city_token(token: str, default: CityKey) -> CityKey:
    clean = strip_accents(token).lower().strip()
    if "maracaibo" in clean or "zulia" in clean:
        return "maracaibo"
    if "valencia" in clean or "carabobo" in clean:
        return "valencia"
    if "bolivar" in clean or "ciudad" in clean:
        return "ciudad_bolivar"
    return default


def _parse_vertical_token(token: str, name: str) -> VerticalKey:
    clean = strip_accents(token).lower().strip()
    if clean in {"autopartes", "ferreteria", "restaurante", "servicios", "comercio"}:
        return cast(VerticalKey, clean)
    v_key, _ = classify_vertical(f"{name} {token}")
    return v_key


def _sync_antigravity_queue_file(
    store: LeadStore,
    data_dir: Path,
    generated_dir: Path,
) -> Path:
    """Persist pending Antigravity custom design jobs to data/antigravity_design_queue.json."""
    queue_path = data_dir / "antigravity_design_queue.json"
    queued = store.list_antigravity_queue()
    items: list[dict[str, Any]] = []
    for lead in queued:
        slug = lead.demo_slug or f"{lead.slug}-{lead.id}"
        items.append(
            {
                "id": lead.id,
                "name": lead.name,
                "city": lead.city,
                "city_label": lead.city_label,
                "vertical": lead.vertical,
                "sub_category": lead.sub_category,
                "address": lead.address,
                "phone_raw": lead.phone_raw,
                "whatsapp_e164": lead.whatsapp_e164,
                "demo_slug": slug,
                "target_dir": str(generated_dir / slug),
                "design_brief": lead.design_brief,
                "mark_ready_endpoint": f"/api/leads/{lead.id}/mark-antigravity-ready",
            }
        )
    payload = {
        "updated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "queued_count": len(items),
        "queue": items,
    }
    queue_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return queue_path


def create_app(
    studio_root: Path | None = None,
    db_path: Path | None = None,
) -> FastAPI:
    """Create configured FastAPI instance with isolated DB/demo paths."""
    root = studio_root or Path(__file__).resolve().parent.parent
    static_dir = Path(__file__).resolve().parent / "static"
    generated_dir = root / "generated_demos"
    data_dir = root / "data"
    resolved_db = db_path or (data_dir / "studio.db")

    static_dir.mkdir(parents=True, exist_ok=True)
    generated_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    store = LeadStore(resolved_db)
    store.reclassify_autopartes_leads()
    _sync_antigravity_queue_file(store, data_dir, generated_dir)

    app = FastAPI(
        title="Web Agency Studio (Venezuela)",
        description="Fábrica local de demos web y CRM seguro de prospección WhatsApp.",
        version="1.1.0",
    )
    app.state.store = store
    app.state.studio_root = root
    app.state.generated_dir = generated_dir
    app.state.data_dir = data_dir

    @app.middleware("http")
    async def no_cache_demos_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/demos/") or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
        return response

    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    app.mount("/demos", StaticFiles(directory=str(generated_dir), html=True), name="demos")

    @app.get("/", include_in_schema=False)
    def serve_dashboard() -> FileResponse:
        return FileResponse(static_dir / "index.html")

    @app.get("/favicon.ico", include_in_schema=False)
    def serve_favicon() -> Response:
        svg = (
            "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
            "fill='none' stroke='%232563EB' stroke-width='2'>"
            "<rect width='18' height='14' x='3' y='4' rx='2'/></svg>"
        )
        return Response(content=svg, media_type="image/svg+xml")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "web-agency-studio",
            "port": 8780,
            "vercel": get_vercel_auth_status(root),
            "google_places_configured": bool(read_env_setting("GOOGLE_PLACES_API_KEY", root)),
            "stats": store.get_stats(),
        }

    @app.get("/api/leads")
    def list_leads_endpoint(
        city: Literal["all", "maracaibo", "valencia", "ciudad_bolivar"] = "all",
        vertical: Literal[
            "all", "autopartes", "ferreteria", "restaurante", "servicios", "comercio"
        ] = "all",
        status: str = "all",
        only_whatsapp: bool = False,
        only_no_website: bool = False,
        q: str = Query(default=""),
    ) -> dict[str, Any]:
        city_filter: CityKey | None = None if city == "all" else city
        vert_filter: VerticalKey | None = None if vertical == "all" else vertical
        status_filter: LeadStatus | None = (
            None
            if status == "all"
            else cast(
                LeadStatus,
                status
                if status
                in {
                    "nuevo",
                    "demo_lista",
                    "captura_lista",
                    "contactado",
                    "respondio",
                    "cerrado",
                    "descartado",
                }
                else "nuevo",
            )
        )
        leads = store.list_leads(
            city=city_filter,
            vertical=vert_filter,
            status=status_filter,
            only_whatsapp=only_whatsapp,
            only_no_website=only_no_website,
            query=q,
        )
        return {"leads": [lead.model_dump() for lead in leads], "stats": store.get_stats()}

    @app.get("/api/leads/{lead_id}")
    def get_lead_detail(
        lead_id: int,
        offer_price_usd: int = Query(default=35, ge=5, le=2000),
    ) -> dict[str, Any]:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")
        pitches = generate_initial_pitch(lead, offer_price_usd=offer_price_usd)
        return {"lead": lead.model_dump(), "pitches": pitches.model_dump()}

    @app.post("/api/leads", status_code=201)
    def create_lead_endpoint(body: ManualLeadCreate) -> dict[str, Any]:
        lead, created = store.upsert_lead(
            UpsertLeadInput(
                name=body.name,
                city=body.city,
                vertical=body.vertical,
                sub_category=body.sub_category,
                address=body.address,
                phone_raw=body.phone_raw,
                existing_website=body.existing_website,
                source="manual",
                notes=body.notes,
            )
        )
        pitches = generate_initial_pitch(lead, offer_price_usd=body.offer_price_usd)
        updated = store.record_demo_artifacts(
            lead.id, last_pitch_es=pitches.recommended_with_photo_es
        )
        assert updated is not None
        return {
            "lead": updated.model_dump(),
            "created": created,
            "pitches": pitches.model_dump(),
            "stats": store.get_stats(),
        }

    @app.post("/api/leads/import")
    def bulk_import_endpoint(body: BulkImportRequest) -> dict[str, Any]:
        inserted = 0
        updated = 0
        imported_leads: list[Lead] = []

        for item in body.items:
            lead, was_new = store.upsert_lead(
                UpsertLeadInput(
                    name=item.name,
                    city=item.city,
                    vertical=item.vertical,
                    sub_category=item.sub_category,
                    address=item.address,
                    phone_raw=item.phone_raw,
                    existing_website=item.existing_website,
                    source="importado",
                    notes=item.notes,
                )
            )
            inserted += 1 if was_new else 0
            updated += 0 if was_new else 1
            imported_leads.append(lead)

        for raw in body.raw_lines.splitlines():
            line = raw.strip()
            if not line:
                continue
            sep = "|" if "|" in line else ("\t" if "\t" in line else ",")
            parts = [p.strip() for p in line.split(sep)]
            name = parts[0] if parts else ""
            if len(name) < 2:
                continue
            city = (
                _parse_city_token(parts[1], body.default_city)
                if len(parts) > 1
                else body.default_city
            )
            vertical = (
                _parse_vertical_token(parts[2], name)
                if len(parts) > 2
                else classify_vertical(name)[0]
            )
            phone = parts[3] if len(parts) > 3 else ""
            address = parts[4] if len(parts) > 4 else ""
            lead, was_new = store.upsert_lead(
                UpsertLeadInput(
                    name=name,
                    city=city,
                    vertical=vertical,
                    address=address,
                    phone_raw=phone,
                    source="importado_lista",
                )
            )
            inserted += 1 if was_new else 0
            updated += 0 if was_new else 1
            imported_leads.append(lead)

        return {
            "inserted": inserted,
            "updated": updated,
            "leads": [lead.model_dump() for lead in imported_leads],
            "stats": store.get_stats(),
        }

    @app.patch("/api/leads/{lead_id}")
    def update_lead_endpoint(
        lead_id: int,
        patch: LeadUpdate,
        offer_price_usd: int = Query(default=35, ge=5, le=2000),
    ) -> dict[str, Any]:
        updated = store.update_lead(lead_id, patch)
        if updated is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")
        pitches = generate_initial_pitch(updated, offer_price_usd=offer_price_usd)
        return {
            "lead": updated.model_dump(),
            "pitches": pitches.model_dump(),
            "stats": store.get_stats(),
        }

    @app.delete("/api/leads/{lead_id}")
    def delete_lead_endpoint(lead_id: int) -> dict[str, Any]:
        deleted = store.delete_lead(lead_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")
        return {"deleted": True, "stats": store.get_stats()}

    @app.post("/api/prospect/search", response_model=ProspectSearchResponse)
    async def prospect_search_endpoint(body: ProspectSearchRequest) -> ProspectSearchResponse:
        return await discover_prospects(store, body, studio_root=root)

    @app.post("/api/prospect/seed-examples")
    def seed_examples_endpoint() -> dict[str, Any]:
        samples = seed_curated_ve_examples(store)
        leads = store.list_leads()
        return {
            "seeded": len(samples),
            "leads": [lead.model_dump() for lead in leads],
            "stats": store.get_stats(),
        }

    @app.post("/api/leads/{lead_id}/generate-demo")
    def generate_demo_endpoint(
        lead_id: int,
        body: GenerateDemoRequest | None = None,
    ) -> dict[str, Any]:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        req = body or GenerateDemoRequest()
        demo_slug = lead.demo_slug or f"{lead.slug}-{lead.id}"
        new_version = int(lead.design_version or 0) + 1
        chosen_style = resolve_next_style(
            lead.design_style,
            requested=req.style_preset,
            rotate=req.rotate_style,
        )
        lead_with_slug = lead.model_copy(update={"demo_slug": demo_slug})
        generate_demo_site(
            lead_with_slug,
            generated_dir,
            style_preset=cast(Any, chosen_style),
            version=new_version,
            custom_tagline=req.custom_tagline,
        )

        demo_local_url = f"/demos/{demo_slug}/index.html?v={new_version}"
        next_status: LeadStatus = "demo_lista" if lead.status == "nuevo" else lead.status
        updated = store.record_demo_artifacts(
            lead.id,
            demo_slug=demo_slug,
            demo_local_url=demo_local_url,
            status=next_status,
            design_version=new_version,
            design_style=chosen_style,
            build_mode="instant",
        )
        assert updated is not None
        pitches = generate_initial_pitch(updated, offer_price_usd=req.offer_price_usd)
        updated = store.record_demo_artifacts(
            lead.id,
            last_pitch_es=pitches.recommended_with_photo_es,
        )
        assert updated is not None

        return {
            "lead": updated.model_dump(),
            "demo_url": demo_local_url,
            "design_version": new_version,
            "design_style": chosen_style,
            "design_style_label": STYLE_LABELS.get(chosen_style, chosen_style),
            "pitches": pitches.model_dump(),
            "stats": store.get_stats(),
        }

    @app.get("/api/antigravity/queue")
    @app.get("/api/agent/queue")
    def get_antigravity_queue_endpoint() -> dict[str, Any]:
        queue_path = _sync_antigravity_queue_file(store, data_dir, generated_dir)
        queued = store.list_antigravity_queue()
        return {
            "queued_count": len(queued),
            "queue_path": str(queue_path),
            "leads": [lead.model_dump() for lead in queued],
        }

    @app.post("/api/leads/{lead_id}/request-antigravity")
    @app.post("/api/leads/{lead_id}/request-agent-design")
    def request_antigravity_endpoint(
        lead_id: int,
        body: AntigravityRequestBody | None = None,
    ) -> dict[str, Any]:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        req = body or AntigravityRequestBody()
        demo_slug = lead.demo_slug or f"{lead.slug}-{lead.id}"
        updated = store.record_demo_artifacts(
            lead.id,
            demo_slug=demo_slug,
            build_mode="antigravity_queued",
            design_brief=req.design_brief.strip(),
        )
        assert updated is not None
        queue_path = _sync_antigravity_queue_file(store, data_dir, generated_dir)
        cmd = (
            "Construye la web artesanal pendiente en "
            "data/antigravity_design_queue.json "
            f"para #{updated.id} ({updated.name}) siguiendo /design-taste-frontend "
            "/ui-styling /ui-ux-pro-max y márcala lista en "
            f"/api/leads/{updated.id}/mark-agent-ready"
        )
        return {
            "ok": True,
            "lead": updated.model_dump(),
            "queue_path": str(queue_path),
            "antigravity_command": cmd,
            "stats": store.get_stats(),
        }

    @app.post("/api/leads/{lead_id}/mark-antigravity-ready")
    @app.post("/api/leads/{lead_id}/mark-agent-ready")
    def mark_antigravity_ready_endpoint(
        lead_id: int,
        body: AntigravityReadyBody | None = None,
    ) -> dict[str, Any]:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        req = body or AntigravityReadyBody()
        demo_slug = lead.demo_slug or f"{lead.slug}-{lead.id}"
        try:
            demo_dir = resolve_safe_demo_dir(generated_dir, demo_slug)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Slug de demo inválido.") from exc

        index_file = demo_dir / "index.html"
        if not index_file.exists():
            raise HTTPException(
                status_code=400,
                detail=f"Falta index.html artesanal en generated_demos/{demo_slug}/",
            )

        new_version = int(lead.design_version or 0) + 1
        demo_local_url = f"/demos/{demo_slug}/index.html?v={new_version}"
        next_status: LeadStatus = "demo_lista" if lead.status == "nuevo" else lead.status
        updated = store.record_demo_artifacts(
            lead.id,
            demo_slug=demo_slug,
            demo_local_url=demo_local_url,
            status=next_status,
            design_version=new_version,
            design_style=req.design_style.strip() or "Antigravity Artesanal",
            build_mode="antigravity_bespoke",
        )
        assert updated is not None
        pitches = generate_initial_pitch(updated, offer_price_usd=req.offer_price_usd)
        updated = store.record_demo_artifacts(
            lead.id,
            last_pitch_es=pitches.recommended_with_photo_es,
        )
        assert updated is not None
        _sync_antigravity_queue_file(store, data_dir, generated_dir)

        return {
            "ok": True,
            "lead": updated.model_dump(),
            "demo_url": demo_local_url,
            "pitches": pitches.model_dump(),
            "stats": store.get_stats(),
        }

    @app.post("/api/leads/{lead_id}/capture", response_model=CaptureResult)
    async def capture_preview_endpoint(lead_id: int) -> CaptureResult:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        res = await capture_demo_previews(lead, generated_dir)
        if res.ok and res.desktop_url and res.mobile_url:
            next_status: LeadStatus = (
                "captura_lista" if lead.status in {"nuevo", "demo_lista"} else lead.status
            )
            updated = store.record_demo_artifacts(
                lead.id,
                screenshot_desktop=res.desktop_url,
                screenshot_mobile=res.mobile_url,
                status=next_status,
            )
            return res.model_copy(update={"lead": updated})
        return res

    @app.post("/api/leads/{lead_id}/deploy", response_model=DeployResult)
    async def deploy_vercel_endpoint(lead_id: int) -> DeployResult:
        lead = store.get_lead(lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        res = await deploy_demo_to_vercel(lead, generated_dir, root)
        if res.ok and res.vercel_url:
            updated = store.record_demo_artifacts(lead.id, vercel_url=res.vercel_url)
            assert updated is not None
            pitches = generate_initial_pitch(updated)
            updated = store.record_demo_artifacts(
                lead.id, last_pitch_es=pitches.direct_link_pitch_es
            )
            return res.model_copy(update={"lead": updated})
        return res

    @app.post("/api/copilot/analyze-reply", response_model=ReplyAnalyzeResponse)
    def analyze_reply_endpoint(body: ReplyAnalyzeRequest) -> ReplyAnalyzeResponse:
        lead = store.get_lead(body.lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")

        analysis = analyze_whatsapp_reply(
            lead,
            body.reply_text,
            offer_price_usd=body.offer_price_usd,
        )
        next_status: LeadStatus = (
            lead.status if lead.status in {"cerrado", "descartado"} else "respondio"
        )
        store.record_demo_artifacts(
            lead.id,
            detected_role=analysis.detected_role,
            status=next_status,
            last_pitch_es=analysis.recommended_reply_es,
        )
        return analysis

    @app.post("/api/copilot/export-brief")
    def export_brief_endpoint(body: ExportBriefRequest) -> dict[str, Any]:
        lead = store.get_lead(body.lead_id)
        if lead is None:
            raise HTTPException(status_code=404, detail="Negocio no encontrado.")
        brief_path = export_pitch_brief(
            lead,
            data_dir / "agency_pitch_brief.json",
            offer_price_usd=body.offer_price_usd,
            extra_notes=body.extra_notes,
        )
        return {"ok": True, "path": str(brief_path)}

    return app


app = create_app()
