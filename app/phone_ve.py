"""Venezuelan phone normalization, WhatsApp link builder, and vertical classifier."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import quote

from app.models import CITY_LABELS, CityKey, VerticalKey

VE_MOBILE_CODES = frozenset({"412", "414", "416", "424", "426"})


def strip_accents(value: str) -> str:
    """Remove diacritics and return ASCII-friendly string."""
    nfd = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def slugify_text(value: str, max_len: int = 48) -> str:
    """Convert business or city name into a clean lowercase URL slug."""
    ascii_text = strip_accents(value).lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    if not slug:
        return "negocio"
    return slug[:max_len].strip("-") or "negocio"


def normalize_name_key(value: str) -> str:
    """Create a deterministic deduplication key for business names."""
    ascii_text = strip_accents(value).lower()
    return re.sub(r"[^a-z0-9]+", "", ascii_text)


def _normalize_single_ve_number(candidate: str) -> tuple[str | None, bool]:
    """Normalize a single phone token into E.164 digits without '+' and mobile flag."""
    digits = re.sub(r"\D+", "", candidate)
    if not digits:
        return None, False

    if digits.startswith("00"):
        digits = digits[2:]

    if digits.startswith("58"):
        national = digits[2:]
        if national.startswith("0"):
            national = national[1:]
    elif digits.startswith("0") and len(digits) == 11:
        national = digits[1:]
    elif len(digits) == 10 and (digits[:3] in VE_MOBILE_CODES or digits.startswith("2")):
        national = digits
    else:
        return None, False

    if len(national) != 10:
        return None, False

    area_or_mobile = national[:3]
    is_mobile = area_or_mobile in VE_MOBILE_CODES
    if not is_mobile and not national.startswith("2"):
        return None, False

    return f"58{national}", is_mobile


def normalize_ve_phone(phone_raw: str | None) -> tuple[str | None, bool]:
    """Normalize Venezuelan mobile/landline strings, preferring mobile WhatsApp numbers."""
    if not phone_raw or not phone_raw.strip():
        return None, False

    segments = [seg.strip() for seg in re.split(r"[;/,|]+", phone_raw) if seg.strip()]
    if not segments:
        segments = [phone_raw.strip()]

    first_valid: str | None = None
    for seg in segments:
        e164, is_mobile = _normalize_single_ve_number(seg)
        if e164 is None:
            continue
        if is_mobile:
            return e164, True
        if first_valid is None:
            first_valid = e164

    if first_valid is not None:
        return first_valid, False
    return None, False


def is_mobile_whatsapp_e164(e164: str | None) -> bool:
    """Return True if an E.164 number is a valid Venezuelan mobile number."""
    if not e164 or len(e164) != 12 or not e164.startswith("58"):
        return False
    return e164[2:5] in VE_MOBILE_CODES


def format_ve_display(e164: str | None, fallback_raw: str = "") -> str:
    """Format a normalized E.164 number cleanly for display."""
    if not e164 or len(e164) != 12 or not e164.startswith("58"):
        return fallback_raw.strip() or "Sin teléfono"
    return f"+58 {e164[2:5]}-{e164[5:]}"


def build_whatsapp_link(e164: str | None, message: str = "") -> str | None:
    """Build official https://wa.me/{e164}?text=... deep link for Venezuelan mobile numbers."""
    if not is_mobile_whatsapp_e164(e164):
        return None
    if message.strip():
        return f"https://wa.me/{e164}?text={quote(message.strip())}"
    return f"https://wa.me/{e164}"


def get_city_label(city: CityKey) -> str:
    """Return human-readable city + state label."""
    return CITY_LABELS[city]


_AUTOPARTES_SHOPS = frozenset({"car_parts", "tyres"})
_FERRETERIA_SHOPS = frozenset(
    {
        "hardware",
        "doityourself",
        "paint",
        "electrical",
        "trade",
        "building_materials",
        "agrarian",
    }
)
_RESTAURANTE_TAGS = frozenset(
    {
        "restaurant",
        "cafe",
        "fast_food",
        "ice_cream",
        "bakery",
        "pastry",
        "bar",
        "pub",
        "food_court",
        "confectionery",
    }
)
_SERVICIOS_TAGS = frozenset(
    {
        "hairdresser",
        "beauty",
        "car_repair",
        "optician",
        "massage",
        "clinic",
        "dentist",
        "veterinary",
        "doctors",
        "hospital",
        "laundry",
        "tailor",
    }
)


def classify_vertical(
    name: str,
    osm_shop: str = "",
    osm_amenity: str = "",
) -> tuple[VerticalKey, str]:
    """Classify a Venezuelan business into one of the 5 tailored demo verticals."""
    shop = osm_shop.strip().lower()
    amenity = osm_amenity.strip().lower()
    haystack = strip_accents(f"{name} {shop} {amenity}").lower()

    autopartes_kws = (
        "autoparte",
        "repuesto",
        "tokio",
        "diesel",
        "parabrisas",
        "vidrios venezuela",
        "amortiguador",
        "embrague",
        "radiador",
        "bateria",
        "caucho",
        "freno",
        "motor",
    )
    if (
        "taller" not in haystack
        and shop != "car_repair"
        and (shop in _AUTOPARTES_SHOPS or any(kw in haystack for kw in autopartes_kws))
    ):
        sub = shop or "car_parts"
        return "autopartes", _human_subcategory(sub, "Autopartes y Repuestos")

    if shop in _FERRETERIA_SHOPS or any(
        kw in haystack
        for kw in (
            "ferret",
            "herram",
            "pintur",
            "plomer",
            "electri",
            "materiales",
            "construc",
            "refriger",
            "electrofrio",
            "tornill",
            "hidro",
            "tuberia",
            "acero",
            "cemento",
            "cerrajer",
        )
    ):
        sub = shop or "ferreteria"
        return "ferreteria", _human_subcategory(sub, "Ferretería y Materiales")

    if (
        shop in _RESTAURANTE_TAGS
        or amenity in _RESTAURANTE_TAGS
        or any(
            kw in haystack
            for kw in (
                "restaur",
                "cafe",
                "cafet",
                "pizza",
                "sushi",
                "burger",
                "hamburg",
                "pollo",
                "arepa",
                "panader",
                "pastel",
                "parrill",
                "grill",
                "marisqu",
                "bodegon",
                "helad",
                "empanad",
                "cachap",
                "comida",
                "tasca",
                "shawarma",
                "tequeno",
            )
        )
    ):
        sub = amenity or shop or "restaurante"
        return "restaurante", _human_subcategory(sub, "Gastronomía y Pedidos")

    if (
        shop in _SERVICIOS_TAGS
        or amenity in _SERVICIOS_TAGS
        or any(
            kw in haystack
            for kw in (
                "barber",
                "peluqu",
                "salon",
                "estet",
                "bellez",
                "spa",
                "unas",
                "clinic",
                "odont",
                "dental",
                "medic",
                "consultor",
                "veterin",
                "taller",
                "mecanic",
                "caucho",
                "optic",
                "laboratorio",
                "fisio",
                "auto lavado",
                "autolavado",
            )
        )
    ):
        sub = amenity or shop or "servicios"
        return "servicios", _human_subcategory(sub, "Servicios y Citas")

    raw_tag = shop or amenity
    return "comercio", _human_subcategory(raw_tag, "Comercio Local")


def _human_subcategory(tag: str, default: str) -> str:
    """Convert raw OSM/category tag into clean Spanish subtitle."""
    mapping = {
        "hardware": "Ferretería y Herramientas",
        "doityourself": "Bricolaje y Hogar",
        "paint": "Pinturas y Acabados",
        "electrical": "Materiales Eléctricos",
        "trade": "Suministros Industriales",
        "car_parts": "Autopartes y Repuestos",
        "restaurant": "Restaurante",
        "cafe": "Café y Bistró",
        "fast_food": "Comida Rápida",
        "bakery": "Panadería y Pastelería",
        "pastry": "Repostería",
        "ice_cream": "Heladería",
        "hairdresser": "Barbería y Peluquería",
        "beauty": "Estética y Belleza",
        "clinic": "Clínica y Salud",
        "dentist": "Odontología",
        "doctors": "Consultorio Médico",
        "veterinary": "Veterinaria",
        "car_repair": "Taller Mecánico",
        "optician": "Óptica",
        "pharmacy": "Farmacia Local",
    }
    clean = tag.strip().lower()
    if clean in mapping:
        return mapping[clean]
    if clean and clean not in {
        "autopartes",
        "ferreteria",
        "restaurante",
        "servicios",
        "comercio",
    }:
        return clean.replace("_", " ").title()
    return default
