"""Open-data business prospector for Maracaibo, Valencia & Ciudad Bolívar."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.config import read_env_setting
from app.models import (
    CityKey,
    ProspectSearchRequest,
    ProspectSearchResponse,
    UpsertLeadInput,
)
from app.phone_ve import classify_vertical
from app.storage import LeadStore

USER_AGENT = "WebAgencyStudio/1.0 (+https://vercel.com; local-prospector)"
OVERPASS_PRIMARY = "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
OVERPASS_FALLBACK = "https://overpass-api.de/api/interpreter"
PHOTON_URL = "https://photon.komoot.io/api/"
GOOGLE_PLACES_TEXT_URL = "https://places.googleapis.com/v1/places:searchText"


@dataclass(frozen=True)
class CityGeoConfig:
    """Geographic bounding boxes and coordinates for supported Venezuelan cities."""

    key: CityKey
    label: str
    short_name: str
    main_bbox: tuple[float, float, float, float]
    tight_bbox: tuple[float, float, float, float]
    center: tuple[float, float]


CITY_CONFIGS: dict[CityKey, CityGeoConfig] = {
    "maracaibo": CityGeoConfig(
        key="maracaibo",
        label="Maracaibo, Zulia",
        short_name="Maracaibo",
        main_bbox=(10.58, -71.72, 10.74, -71.56),
        tight_bbox=(10.62, -71.68, 10.71, -71.59),
        center=(10.6545, -71.6406),
    ),
    "valencia": CityGeoConfig(
        key="valencia",
        label="Valencia, Carabobo",
        short_name="Valencia",
        main_bbox=(10.14, -68.05, 10.26, -67.95),
        tight_bbox=(10.16, -68.03, 10.24, -67.97),
        center=(10.1806, -68.0039),
    ),
    "ciudad_bolivar": CityGeoConfig(
        key="ciudad_bolivar",
        label="Ciudad Bolívar, Bolívar",
        short_name="Ciudad Bolívar",
        main_bbox=(8.04, -63.62, 8.17, -63.48),
        tight_bbox=(8.07, -63.59, 8.15, -63.51),
        center=(8.1292, -63.5409),
    ),
}

_PHOTON_KEYWORDS: dict[str, list[str]] = {
    "autopartes": ["repuestos", "autopartes", "parabrisas", "baterias"],
    "ferreteria": ["ferreteria", "materiales", "pinturas", "refrigeracion"],
    "restaurante": ["restaurante", "cafe", "panaderia", "pizzeria"],
    "servicios": ["barberia", "clinica", "odontologia", "peluqueria"],
    "all": ["repuestos", "ferreteria", "restaurante", "barberia", "clinica"],
}


def build_overpass_query(
    bbox: tuple[float, float, float, float],
    vertical: str,
    limit: int = 80,
) -> str:
    """Build an indexed Overpass query scoped by shop/amenity tags (never unscoped name scans)."""
    s, w, n, e = bbox
    safe_limit = max(10, min(limit, 150))

    if vertical == "autopartes":
        filters = [
            f'  nwr["shop"~"car_parts|tyres|trade"]({s},{w},{n},{e});',
        ]
    elif vertical == "ferreteria":
        shop_rx = "hardware|doityourself|paint|electrical|trade|building_materials"
        filters = [
            f'  nwr["shop"~"{shop_rx}"]({s},{w},{n},{e});',
        ]
    elif vertical == "restaurante":
        filters = [
            f'  nwr["amenity"~"restaurant|cafe|fast_food|ice_cream"]({s},{w},{n},{e});',
            f'  nwr["shop"~"bakery|pastry"]({s},{w},{n},{e});',
        ]
    elif vertical == "servicios":
        filters = [
            f'  nwr["shop"~"hairdresser|beauty|car_repair|optician|massage"]({s},{w},{n},{e});',
            f'  nwr["amenity"~"clinic|dentist|veterinary|doctors"]({s},{w},{n},{e});',
        ]
    else:
        filters = [
            f'  nwr["shop"~"hardware|doityourself|paint|electrical|trade|'
            f'hairdresser|beauty|car_repair|car_parts|bakery"]({s},{w},{n},{e});',
            f'  nwr["amenity"~"restaurant|cafe|fast_food|clinic|dentist|veterinary"]'
            f"({s},{w},{n},{e});",
        ]

    body = "\n".join(filters)
    return f"[out:json][timeout:18];\n(\n{body}\n);\nout center {safe_limit};"


def _extract_osm_address(tags: dict[str, Any], city_label: str) -> str:
    parts: list[str] = []
    street = str(tags.get("addr:street") or "").strip()
    housenum = str(tags.get("addr:housenumber") or "").strip()
    suburb = str(tags.get("addr:suburb") or tags.get("addr:neighbourhood") or "").strip()
    if street:
        parts.append(f"{street} {housenum}".strip())
    if suburb:
        parts.append(suburb)
    full = ", ".join(parts).strip()
    return full or city_label


def _extract_osm_phone(tags: dict[str, Any]) -> str:
    candidates = [
        tags.get("contact:whatsapp"),
        tags.get("contact:mobile"),
        tags.get("mobile"),
        tags.get("phone"),
        tags.get("contact:phone"),
    ]
    cleaned: list[str] = []
    seen: set[str] = set()
    for val in candidates:
        if not val or not str(val).strip():
            continue
        text = str(val).strip()
        norm = "".join(ch for ch in text if ch.isdigit()) or text.lower()
        if norm not in seen:
            seen.add(norm)
            cleaned.append(text)
    return "; ".join(cleaned)


def _extract_osm_website(tags: dict[str, Any]) -> str | None:
    for key in ("website", "contact:website", "url"):
        val = tags.get(key)
        if val and str(val).strip():
            return str(val).strip()
    return None


def _within_ve_city(lat: float | None, lon: float | None, cfg: CityGeoConfig) -> bool:
    if lat is None or lon is None:
        return False
    c_lat, c_lon = cfg.center
    return abs(lat - c_lat) <= 0.25 and abs(lon - c_lon) <= 0.25


def _parse_overpass_elements(
    elements: list[dict[str, Any]],
    city_cfg: CityGeoConfig,
) -> list[UpsertLeadInput]:
    parsed: list[UpsertLeadInput] = []
    for el in elements:
        tags = el.get("tags") or {}
        if not isinstance(tags, dict):
            continue
        name = str(tags.get("name") or "").strip()
        if not name or len(name) < 2:
            continue

        shop = str(tags.get("shop") or "").strip()
        amenity = str(tags.get("amenity") or "").strip()
        vertical, sub_cat = classify_vertical(name, shop, amenity)
        website = _extract_osm_website(tags)
        phone_raw = _extract_osm_phone(tags)
        address = _extract_osm_address(tags, city_cfg.label)

        parsed.append(
            UpsertLeadInput(
                name=name,
                city=city_cfg.key,
                vertical=vertical,
                sub_category=sub_cat,
                address=address,
                phone_raw=phone_raw,
                existing_website=website,
                source="osm_overpass",
            )
        )
    return parsed


def _parse_photon_features(
    features: list[dict[str, Any]],
    city_cfg: CityGeoConfig,
) -> list[UpsertLeadInput]:
    parsed: list[UpsertLeadInput] = []
    for feat in features:
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if not isinstance(props, dict) or len(coords) < 2:
            continue

        lon = float(coords[0])
        lat = float(coords[1])
        country_code = str(props.get("countrycode") or "").upper()
        country_name = str(props.get("country") or "").lower()

        if (country_code and country_code != "VE") or (
            country_name and "venezuela" not in country_name
        ):
            continue
        if not _within_ve_city(lat, lon, city_cfg):
            continue

        name = str(props.get("name") or "").strip()
        if not name or len(name) < 2:
            continue

        osm_key = str(props.get("osm_key") or "").lower()
        osm_val = str(props.get("osm_value") or "").lower()
        shop = osm_val if osm_key == "shop" else ""
        amenity = osm_val if osm_key == "amenity" else ""
        vertical, sub_cat = classify_vertical(name, shop, amenity)

        addr_parts = [
            str(props.get("street") or "").strip(),
            str(props.get("district") or props.get("locality") or "").strip(),
            str(props.get("city") or "").strip(),
        ]
        address = ", ".join(p for p in addr_parts if p) or city_cfg.label

        parsed.append(
            UpsertLeadInput(
                name=name,
                city=city_cfg.key,
                vertical=vertical,
                sub_category=sub_cat,
                address=address,
                phone_raw="",
                existing_website=None,
                source="osm_photon",
            )
        )
    return parsed


async def _query_overpass_once(
    client: httpx.AsyncClient,
    url: str,
    query: str,
) -> tuple[list[dict[str, Any]], int, str | None]:
    try:
        resp = await client.post(url, data={"data": query})
    except httpx.HTTPError as exc:
        return [], 0, f"{url}: {type(exc).__name__}"

    if resp.status_code != 200:
        return [], resp.status_code, f"{url} -> HTTP {resp.status_code}"

    try:
        payload = resp.json()
    except ValueError:
        return [], resp.status_code, f"{url} -> respuesta no JSON"

    elements = payload.get("elements")
    if not isinstance(elements, list):
        return [], resp.status_code, f"{url} -> formato inesperado"
    return elements, 200, None


async def _fetch_overpass_resilient(
    client: httpx.AsyncClient,
    city_cfg: CityGeoConfig,
    vertical: str,
    limit: int,
) -> tuple[list[UpsertLeadInput], list[str], list[str]]:
    warnings: list[str] = []
    sources: list[str] = []
    fetch_limit = max(limit * 2, 80)

    # Attempt 1: Primary Mail.ru mirror on full city bbox
    q_main = build_overpass_query(city_cfg.main_bbox, vertical, limit=fetch_limit)
    els, code, err = await _query_overpass_once(client, OVERPASS_PRIMARY, q_main)
    if code == 200:
        sources.append("overpass_mailru")
        return _parse_overpass_elements(els, city_cfg), sources, warnings
    if err:
        warnings.append(err)

    # Attempt 2: Tight center bbox retry after 1.6s pacing on 504/502/429/timeout
    if code in {0, 429, 502, 504}:
        await asyncio.sleep(1.6)
        q_tight = build_overpass_query(city_cfg.tight_bbox, vertical, limit=fetch_limit)
        els_tight, code_tight, err_tight = await _query_overpass_once(
            client, OVERPASS_PRIMARY, q_tight
        )
        if code_tight == 200:
            sources.append("overpass_mailru_centro")
            return _parse_overpass_elements(els_tight, city_cfg), sources, warnings
        if err_tight:
            warnings.append(err_tight)

    # Attempt 3: Official fallback Overpass mirror with tight bbox
    await asyncio.sleep(1.6)
    q_tight_fb = build_overpass_query(city_cfg.tight_bbox, vertical, limit=fetch_limit)
    els_fb, code_fb, err_fb = await _query_overpass_once(client, OVERPASS_FALLBACK, q_tight_fb)
    if code_fb == 200:
        sources.append("overpass_de")
        return _parse_overpass_elements(els_fb, city_cfg), sources, warnings
    if err_fb:
        warnings.append(err_fb)

    return [], sources, warnings


async def _fetch_photon_keywords(
    client: httpx.AsyncClient,
    city_cfg: CityGeoConfig,
    vertical: str,
) -> tuple[list[UpsertLeadInput], list[str], list[str]]:
    keywords = _PHOTON_KEYWORDS.get(vertical, _PHOTON_KEYWORDS["all"])
    lat, lon = city_cfg.center
    collected: list[UpsertLeadInput] = []
    warnings: list[str] = []
    ok_any = False

    for kw in keywords[:3]:
        params: dict[str, str | int | float] = {
            "q": f"{kw} {city_cfg.short_name}",
            "lat": lat,
            "lon": lon,
            "limit": 15,
        }
        try:
            resp = await client.get(PHOTON_URL, params=params)
            if resp.status_code == 200:
                ok_any = True
                data = resp.json()
                feats = data.get("features") or []
                if isinstance(feats, list):
                    collected.extend(_parse_photon_features(feats, city_cfg))
            else:
                warnings.append(f"photon ({kw}) -> HTTP {resp.status_code}")
        except (httpx.HTTPError, ValueError) as exc:
            warnings.append(f"photon ({kw}) -> {type(exc).__name__}")

    sources = ["photon_osm"] if ok_any else []
    return collected, sources, warnings


async def _fetch_google_places(
    client: httpx.AsyncClient,
    city_cfg: CityGeoConfig,
    vertical: str,
    api_key: str,
) -> tuple[list[UpsertLeadInput], list[str], list[str]]:
    query_map = {
        "autopartes": f"repuestos autopartes en {city_cfg.label} Venezuela",
        "ferreteria": f"ferreteria en {city_cfg.label} Venezuela",
        "restaurante": f"restaurante cafe en {city_cfg.label} Venezuela",
        "servicios": f"barberia clinica en {city_cfg.label} Venezuela",
        "all": f"negocios locales ferreteria restaurante en {city_cfg.label} Venezuela",
    }
    text_query = query_map.get(vertical, query_map["all"])
    lat, lon = city_cfg.center
    headers = {
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": (
            "places.displayName,places.formattedAddress,"
            "places.nationalPhoneNumber,places.websiteUri,places.primaryTypeDisplayName"
        ),
        "Content-Type": "application/json",
    }
    body = {
        "textQuery": text_query,
        "languageCode": "es",
        "regionCode": "VE",
        "locationBias": {
            "circle": {
                "center": {"latitude": lat, "longitude": lon},
                "radius": 12000.0,
            }
        },
        "pageSize": 20,
    }
    try:
        resp = await client.post(GOOGLE_PLACES_TEXT_URL, headers=headers, json=body)
        if resp.status_code != 200:
            return [], [], [f"google_places -> HTTP {resp.status_code}"]
        payload = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        return [], [], [f"google_places -> {type(exc).__name__}"]

    items: list[UpsertLeadInput] = []
    for place in payload.get("places") or []:
        display = (place.get("displayName") or {}).get("text") or ""
        if not display:
            continue
        type_text = ((place.get("primaryTypeDisplayName") or {}).get("text")) or ""
        v_key, sub_cat = classify_vertical(display, type_text, type_text)
        items.append(
            UpsertLeadInput(
                name=display,
                city=city_cfg.key,
                vertical=v_key,
                sub_category=type_text or sub_cat,
                address=str(place.get("formattedAddress") or city_cfg.label),
                phone_raw=str(place.get("nationalPhoneNumber") or ""),
                existing_website=place.get("websiteUri"),
                source="google_places_official",
            )
        )
    return items, ["google_places_official"], []


async def discover_prospects(
    store: LeadStore,
    req: ProspectSearchRequest,
    client: httpx.AsyncClient | None = None,
    studio_root: Path | None = None,
) -> ProspectSearchResponse:
    """Search official/open POI directories for Venezuelan businesses lacking a website."""
    city_cfg = CITY_CONFIGS[req.city]
    candidates: list[UpsertLeadInput] = []
    sources_used: list[str] = []
    warnings: list[str] = []

    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(timeout=22.0, headers={"User-Agent": USER_AGENT})

    try:
        google_key = read_env_setting("GOOGLE_PLACES_API_KEY", studio_root)
        if google_key:
            g_items, g_src, g_warn = await _fetch_google_places(
                client, city_cfg, req.vertical, google_key
            )
            candidates.extend(g_items)
            sources_used.extend(g_src)
            warnings.extend(g_warn)

        op_items, op_src, op_warn = await _fetch_overpass_resilient(
            client, city_cfg, req.vertical, req.limit
        )
        candidates.extend(op_items)
        sources_used.extend(op_src)
        warnings.extend(op_warn)

        # Supplement via Photon when vertical requested or Overpass returned sparse results
        if len(candidates) < req.limit or not op_items:
            ph_items, ph_src, ph_warn = await _fetch_photon_keywords(
                client, city_cfg, req.vertical
            )
            candidates.extend(ph_items)
            sources_used.extend(ph_src)
            warnings.extend(ph_warn)
    finally:
        if owns_client:
            await client.aclose()

    skipped_with_website = 0
    filtered: list[UpsertLeadInput] = []
    for item in candidates:
        if req.only_without_website and item.existing_website:
            skipped_with_website += 1
            continue
        if req.vertical != "all" and item.vertical != req.vertical:
            continue
        filtered.append(item)

    # Sort phone-equipped leads before phone-less leads before applying cap
    filtered.sort(key=lambda it: (0 if it.phone_raw else 1, it.name.lower()))
    capped = filtered[: req.limit]

    inserted = 0
    updated = 0
    with_whatsapp = 0
    persisted_leads = []

    for item in capped:
        lead, was_inserted = store.upsert_lead(item)
        if was_inserted:
            inserted += 1
        else:
            updated += 1
        if lead.is_mobile_whatsapp:
            with_whatsapp += 1
        persisted_leads.append(lead)

    return ProspectSearchResponse(
        city=req.city,
        vertical=req.vertical,
        found=len(persisted_leads),
        inserted=inserted,
        updated=updated,
        with_whatsapp=with_whatsapp,
        skipped_with_website=skipped_with_website,
        sources_used=list(dict.fromkeys(sources_used)),
        warnings=warnings,
        leads=persisted_leads,
    )


def seed_curated_ve_examples(store: LeadStore) -> list[UpsertLeadInput]:
    """Return 3 realistic Venezuelan sample leads across the 3 target cities."""
    samples = [
        UpsertLeadInput(
            name="Ferretería La Chinita Express",
            city="maracaibo",
            vertical="ferreteria",
            sub_category="Ferretería y Herramientas",
            address="Av. 5 de Julio con Calle 72, Maracaibo, Zulia",
            phone_raw="0414-0000101",
            existing_website=None,
            source="ejemplo_curado",
            notes="Ejemplo listo para probar catálogo con carrito de cotización WhatsApp.",
        ),
        UpsertLeadInput(
            name="Brasas del Cabriales",
            city="valencia",
            vertical="restaurante",
            sub_category="Restaurante y Parrilla",
            address="Av. Bolívar Norte, El Viñedo, Valencia, Carabobo",
            phone_raw="0424-0000202",
            existing_website=None,
            source="ejemplo_curado",
            notes="Ejemplo listo para probar menú interactivo con pedidos Delivery/Retiro.",
        ),
        UpsertLeadInput(
            name="Orinoco Barber & Studio",
            city="ciudad_bolivar",
            vertical="servicios",
            sub_category="Barbería y Estética",
            address="Paseo Orinoco, Sector Casco Histórico, Ciudad Bolívar",
            phone_raw="0412-0000303",
            existing_website=None,
            source="ejemplo_curado",
            notes="Ejemplo listo para probar menú de servicios y agenda de citas WhatsApp.",
        ),
    ]
    for sample in samples:
        store.upsert_lead(sample)
    return samples
