"""Domain models and API schemas for Web Agency Studio (Venezuela)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

CityKey = Literal["maracaibo", "valencia", "ciudad_bolivar"]
VerticalKey = Literal["autopartes", "ferreteria", "restaurante", "servicios", "comercio"]
LeadStatus = Literal[
    "nuevo",
    "demo_lista",
    "captura_lista",
    "contactado",
    "respondio",
    "cerrado",
    "descartado",
]
ContactRole = Literal["DUENO", "ENCARGADO", "EMPLEADO", "DESCONOCIDO"]
BuildMode = Literal["none", "instant", "antigravity_queued", "antigravity_bespoke"]
StylePreset = Literal[
    "auto",
    "editorial_poster",
    "gallery_split",
    "noir_atelier",
    "daylight_press",
]

CITY_LABELS: dict[CityKey, str] = {
    "maracaibo": "Maracaibo, Zulia",
    "valencia": "Valencia, Carabobo",
    "ciudad_bolivar": "Ciudad Bolívar, Bolívar",
}

VERTICAL_LABELS: dict[VerticalKey, str] = {
    "autopartes": "Autopartes y Repuestos",
    "ferreteria": "Ferretería",
    "restaurante": "Restaurante / Café",
    "servicios": "Servicios / Salud / Barbería",
    "comercio": "Comercio Local",
}


class Lead(BaseModel):
    """Persisted prospect lead and agency pipeline state."""

    id: int
    name: str
    slug: str
    city: CityKey
    city_label: str
    vertical: VerticalKey
    sub_category: str = ""
    address: str = ""
    phone_raw: str = ""
    whatsapp_e164: str | None = None
    is_mobile_whatsapp: bool = False
    whatsapp_url: str | None = None
    existing_website: str | None = None
    source: str = "manual"
    status: LeadStatus = "nuevo"
    demo_slug: str | None = None
    demo_local_url: str | None = None
    vercel_url: str | None = None
    screenshot_desktop: str | None = None
    screenshot_mobile: str | None = None
    notes: str = ""
    last_pitch_es: str = ""
    detected_role: ContactRole = "DESCONOCIDO"
    design_version: int = 0
    design_style: str = ""
    build_mode: BuildMode = "none"
    design_brief: str = ""
    created_at: str
    updated_at: str


class UpsertLeadInput(BaseModel):
    """Normalized lead payload stored into SQLite."""

    name: str = Field(min_length=1, max_length=180)
    city: CityKey
    vertical: VerticalKey | None = None
    sub_category: str = ""
    address: str = ""
    phone_raw: str = ""
    existing_website: str | None = None
    source: str = "manual"
    notes: str = ""


class ManualLeadCreate(BaseModel):
    """API request body to create a single manual prospect lead."""

    name: str = Field(min_length=2, max_length=180)
    city: CityKey = "maracaibo"
    vertical: VerticalKey | None = None
    sub_category: str = ""
    address: str = ""
    phone_raw: str = ""
    existing_website: str | None = None
    notes: str = ""
    offer_price_usd: int = Field(default=35, ge=5, le=2000)


class BulkImportRequest(BaseModel):
    """API request body to bulk import delimited lines or structured items."""

    raw_lines: str = ""
    items: list[ManualLeadCreate] = Field(default_factory=list)
    default_city: CityKey = "maracaibo"


class LeadUpdate(BaseModel):
    """Partial lead update request body."""

    name: str | None = Field(default=None, min_length=2, max_length=180)
    city: CityKey | None = None
    vertical: VerticalKey | None = None
    sub_category: str | None = None
    address: str | None = None
    phone_raw: str | None = None
    existing_website: str | None = None
    status: LeadStatus | None = None
    vercel_url: str | None = None
    notes: str | None = None
    last_pitch_es: str | None = None
    detected_role: ContactRole | None = None


class ProspectSearchRequest(BaseModel):
    """Parameters to discover open-data Venezuelan businesses."""

    city: CityKey = "maracaibo"
    vertical: Literal["all", "autopartes", "ferreteria", "restaurante", "servicios"] = "all"
    only_without_website: bool = True
    limit: int = Field(default=40, ge=5, le=120)


class ProspectSearchResponse(BaseModel):
    """Result summary from a prospect discovery sweep."""

    city: CityKey
    vertical: str
    found: int
    inserted: int
    updated: int
    with_whatsapp: int
    skipped_with_website: int
    sources_used: list[str]
    warnings: list[str]
    leads: list[Lead]


class GenerateDemoRequest(BaseModel):
    """Optional overrides when generating or rotating a bespoke demo website."""

    offer_price_usd: int = Field(default=35, ge=5, le=2000)
    custom_tagline: str = ""
    style_preset: StylePreset = "auto"
    rotate_style: bool = True


class AntigravityRequestBody(BaseModel):
    """Request to queue a lead for a hand-crafted Antigravity artisanal build."""

    design_brief: str = ""
    offer_price_usd: int = Field(default=35, ge=5, le=2000)


class AntigravityReadyBody(BaseModel):
    """Mark a queued lead as finished by Antigravity with custom style metadata."""

    design_style: str = "Antigravity Artesanal"
    design_notes: str = ""
    offer_price_usd: int = Field(default=35, ge=5, le=2000)


class PitchBundle(BaseModel):
    """First-contact WhatsApp outreach options for a lead."""

    recommended_with_photo_es: str
    direct_link_pitch_es: str
    whatsapp_photo_url: str | None = None
    whatsapp_link_url: str | None = None
    offer_price_usd: int = 35


class ReplyAnalyzeRequest(BaseModel):
    """Paste a WhatsApp reply to classify role and generate a natural answer."""

    lead_id: int
    reply_text: str = Field(min_length=1, max_length=2000)
    offer_price_usd: int = Field(default=35, ge=5, le=2000)


class ReplyAnalyzeResponse(BaseModel):
    """Role classification, objection handling, and copy-ready Spanish reply."""

    lead_id: int
    detected_role: ContactRole
    confidence: float
    role_label_es: str
    detected_objection: str | None = None
    objection_counter_es: str = ""
    recommended_reply_es: str
    strategy_tip_es: str
    next_step_es: str
    whatsapp_reply_url: str | None = None


class DeployResult(BaseModel):
    """Outcome of publishing a generated demo site to Vercel."""

    ok: bool
    status: Literal["deployed", "auth_required", "demo_missing", "error"]
    message: str
    vercel_url: str | None = None
    lead: Lead | None = None


class CaptureResult(BaseModel):
    """Outcome of capturing desktop + mobile Playwright previews."""

    ok: bool
    message: str
    desktop_url: str | None = None
    mobile_url: str | None = None
    lead: Lead | None = None
