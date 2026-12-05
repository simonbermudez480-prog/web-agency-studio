# ruff: noqa: E501
"""Multi-architecture anti-slop demo website generator for Venezuelan verticals."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from app.models import Lead, StylePreset, VerticalKey

STYLE_SEQUENCE: tuple[str, ...] = (
    "editorial_poster",
    "gallery_split",
    "noir_atelier",
    "daylight_press",
)

STYLE_LABELS: dict[str, str] = {
    "editorial_poster": "Editorial Poster",
    "gallery_split": "Galería Split",
    "noir_atelier": "Noir Atelier",
    "daylight_press": "Daylight Press",
}


def resolve_next_style(
    current_style: str,
    requested: StylePreset = "auto",
    rotate: bool = True,
) -> str:
    """Pick an explicit style or advance cleanly to a distinct next art direction."""
    if requested != "auto" and requested in STYLE_SEQUENCE:
        return requested
    if current_style in STYLE_SEQUENCE:
        idx = STYLE_SEQUENCE.index(current_style)
        return STYLE_SEQUENCE[(idx + 1) % len(STYLE_SEQUENCE)] if rotate else current_style
    return STYLE_SEQUENCE[0]


_AUTOPARTES_CATALOG: list[dict[str, Any]] = [
    {
        "id": "aut-01",
        "sku": "FR-310",
        "category": "Toyota",
        "name": "Juego Pastillas de Freno Cerámicas Delanteras",
        "desc": "Corolla, Yaris, Hilux y Fortuner. Baja emisión de polvo y frenado parejo.",
        "price": 32.0,
        "badge": "Stock hoy",
    },
    {
        "id": "aut-02",
        "sku": "CR-114",
        "category": "Toyota",
        "name": "Parabrisas Laminado Templado con Filtro UV",
        "desc": "Vidrio de seguridad homologado con instalación o entrega protegida en ciudad.",
        "price": 125.0,
        "badge": "Garantía sellado",
    },
    {
        "id": "aut-03",
        "sku": "MT-402",
        "category": "Mitsubishi",
        "name": "Kit de Tiempo Completo (Correa Dentada + Tensor)",
        "desc": "Lancer, Signo y Montero Sport. Repuesto sellado de alta durabilidad.",
        "price": 68.0,
        "badge": "Kit OEM",
    },
    {
        "id": "aut-04",
        "sku": "FL-208",
        "category": "Chevrolet",
        "name": "Bomba de Gasolina Eléctrica Sumergible + Malla",
        "desc": "Aveo, Optra, Spark y Silverado. Presión estable para trabajo diario.",
        "price": 44.0,
        "badge": "Más pedido",
    },
    {
        "id": "aut-05",
        "sku": "SU-519",
        "category": "Chevrolet",
        "name": "Par Amortiguadores Delanteros a Gas",
        "desc": "Estabilidad firme en asfalto y vías urbanas de alto tráfico.",
        "price": 76.0,
        "badge": "Par sellado",
    },
    {
        "id": "aut-06",
        "sku": "EL-710",
        "category": "Ford",
        "name": "Batería 12V Libre Mantenimiento 750 CCA",
        "desc": "Fiesta, EcoSport, F-150 y camionetas. Revisión de carga en mostrador.",
        "price": 95.0,
        "badge": "Garantía 12m",
    },
    {
        "id": "aut-07",
        "sku": "FL-105",
        "category": "Hyundai",
        "name": "Combo Afinación: Filtro Aceite + Aire + 4 Bujías Iridium",
        "desc": "Tucson, Elantra, Getz y Accent. Listo para montar en tu taller.",
        "price": 34.0,
        "badge": "Combo taller",
    },
    {
        "id": "aut-08",
        "sku": "TR-622",
        "category": "Mitsubishi",
        "name": "Terminal y Rótula de Dirección Reforzada",
        "desc": "Ajuste exacto sin juego en el volante. Despacho inmediato.",
        "price": 24.0,
        "badge": "Disponible",
    },
    {
        "id": "aut-09",
        "sku": "CR-209",
        "category": "Ford",
        "name": "Cristal Puerta Lateral y Empaque Automotriz",
        "desc": "Vidrio templado a medida para sedán, rústico o vehículo de carga.",
        "price": 62.0,
        "badge": "A medida",
    },
    {
        "id": "aut-10",
        "sku": "EN-830",
        "category": "Hyundai",
        "name": "Radiador de Aluminio Soldado Alta Disipación",
        "desc": "Ideal para clima cálido y tráfico pesado en ciudad.",
        "price": 112.0,
        "badge": "Reforzado",
    },
]

_FERRETERIA_CATALOG: list[dict[str, Any]] = [
    {
        "id": "fer-01",
        "sku": "HR-550",
        "category": "Herramientas",
        "name": "Taladro Percutor 1/2\" 650W Velocidad Variable",
        "desc": "Incluye mandril metálico, tope de profundidad y garantía local.",
        "price": 42.0,
        "badge": "Más pedido",
    },
    {
        "id": "fer-02",
        "sku": "HR-212",
        "category": "Herramientas",
        "name": "Juego Llaves Combinadas Cr-V 12 Piezas (8-19mm)",
        "desc": "Acero cromo-vanadio templado con estuche enrollable.",
        "price": 24.5,
        "badge": "Disponible",
    },
    {
        "id": "fer-03",
        "sku": "HR-780",
        "category": "Herramientas",
        "name": "Esmeril Angular 4-1/2\" Uso Profesional + 3 Discos",
        "desc": "Motor 850W para corte y desbaste continuo.",
        "price": 38.0,
        "badge": "Disponible",
    },
    {
        "id": "fer-04",
        "sku": "PL-104",
        "category": "Plomería",
        "name": "Bomba Periférica de Agua 1/2 HP Impulsor Bronce",
        "desc": "Silenciosa y resistente a trabajo residencial.",
        "price": 46.0,
        "badge": "Garantía 6m",
    },
    {
        "id": "fer-05",
        "sku": "PL-220",
        "category": "Plomería",
        "name": "Tubo PVC Presión Agua Fría 1/2\" x 6 Metros",
        "desc": "Alta presión SCH-40, precio especial por bulto.",
        "price": 4.25,
        "badge": "Por mayor",
    },
    {
        "id": "fer-06",
        "sku": "EL-112",
        "category": "Electricidad",
        "name": "Cable Cobre THHN Calibre #12 AWG (Rollo 100m)",
        "desc": "100% cobre antiflama certificado.",
        "price": 54.0,
        "badge": "Certificado",
    },
    {
        "id": "fer-07",
        "sku": "PI-401",
        "category": "Pintura",
        "name": "Pintura Caucho Mate Blanco Cubriente (Galón 3.78L)",
        "desc": "Alto rendimiento para interiores y fachadas.",
        "price": 18.5,
        "badge": "Alto cubriente",
    },
    {
        "id": "fer-08",
        "sku": "CO-901",
        "category": "Construcción",
        "name": "Saco Cemento Gris Uso Estructural 42.5 kg",
        "desc": "Retiro en depósito o despacho directo a obra.",
        "price": 7.8,
        "badge": "Entrega obra",
    },
    {
        "id": "fer-09",
        "sku": "CO-940",
        "category": "Construcción",
        "name": "Manto Impermeabilizante Granulado 3.2mm (Rollo 10m2)",
        "desc": "Protección térmica e impermeable para techos.",
        "price": 32.0,
        "badge": "Stock local",
    },
]

_RESTAURANTE_MENU: list[dict[str, Any]] = [
    {
        "id": "res-01",
        "sku": "ENT-01",
        "category": "Entradas",
        "name": "Ración de Tequeños Artesanales (6 pzas) + Tártara",
        "desc": "Masa crujiente rellena de queso blanco llanero recién fritos.",
        "price": 5.5,
        "badge": "Favorito",
    },
    {
        "id": "res-02",
        "sku": "ENT-02",
        "category": "Entradas",
        "name": "Cesta de Tostones con Queso Rallado y Guasacaca",
        "desc": "Plátano verde dorado al punto acompañado de nata fresca.",
        "price": 6.0,
        "badge": "Recién hecho",
    },
    {
        "id": "res-03",
        "sku": "PLT-01",
        "category": "Platos Fuertes",
        "name": "Parrilla Mixta para 2 Personas (Res, Pollo y Chorizo)",
        "desc": "Incluye yuca al mojo, ensalada fresca, bollitos y guasacaca.",
        "price": 18.0,
        "badge": "Más pedido",
    },
    {
        "id": "res-04",
        "sku": "PLT-02",
        "category": "Platos Fuertes",
        "name": "Hamburguesa Doble Smash + Papas Rústicas",
        "desc": "200g de carne a la plancha, cheddar fundido, tocineta y salsa casa.",
        "price": 8.5,
        "badge": "Especial",
    },
    {
        "id": "res-05",
        "sku": "PLT-03",
        "category": "Platos Fuertes",
        "name": "Club House Clásico de Pollo, Jamón y Tocineta",
        "desc": "Pan tostado en 3 pisos con papas fritas crujientes.",
        "price": 9.0,
        "badge": "Disponible",
    },
    {
        "id": "res-06",
        "sku": "CMB-01",
        "category": "Combos",
        "name": "Combo Familiar 4 Hamburguesas + 4 Bebidas 355ml",
        "desc": "Empaque térmico sellado para delivery o retiro rápido.",
        "price": 26.0,
        "badge": "Ahorra 18%",
    },
    {
        "id": "res-07",
        "sku": "CMB-02",
        "category": "Combos",
        "name": "Almuerzo Ejecutivo del Día + Papelón con Limón",
        "desc": "Proteína a la plancha, 2 contornos y bebida fría.",
        "price": 7.0,
        "badge": "12pm - 3pm",
    },
    {
        "id": "res-08",
        "sku": "BEB-01",
        "category": "Bebidas",
        "name": "Jarra Papelón con Limón Bien Frío (1 Litro)",
        "desc": "Preparado al momento con limón fresco.",
        "price": 4.0,
        "badge": "Frío",
    },
    {
        "id": "res-09",
        "sku": "BEB-02",
        "category": "Bebidas",
        "name": "Café Latte o Cappuccino + Torta de la Casa",
        "desc": "Grano tostado nacional molido al instante.",
        "price": 5.0,
        "badge": "Tarde",
    },
]

_SERVICIOS_BARBER: list[dict[str, Any]] = [
    {
        "id": "srv-01",
        "sku": "35 min",
        "category": "Cortes",
        "name": "Corte Clásico o Degradado (Fade) + Lavado",
        "desc": "Asesoría según tu rostro, perfilado a navaja y peinado.",
        "price": 8.0,
        "badge": "Más solicitado",
    },
    {
        "id": "srv-02",
        "sku": "45 min",
        "category": "Combos",
        "name": "Combo VIP: Corte + Barba con Toalla Caliente",
        "desc": "Aceites hidratantes, exfoliación y bálsamo calmante.",
        "price": 12.0,
        "badge": "Recomendado",
    },
    {
        "id": "srv-03",
        "sku": "20 min",
        "category": "Barba",
        "name": "Diseño y Perfilado de Barba + Vaporizador",
        "desc": "Contornos limpios a navaja y loción post-afeitado.",
        "price": 6.0,
        "badge": "Rápido",
    },
    {
        "id": "srv-04",
        "sku": "30 min",
        "category": "Estética",
        "name": "Limpieza Facial Exprés + Cejas",
        "desc": "Remoción suave de impurezas y mascarilla hidratante.",
        "price": 10.0,
        "badge": "Cuidado",
    },
]

_SERVICIOS_CLINICA: list[dict[str, Any]] = [
    {
        "id": "cli-01",
        "sku": "40 min",
        "category": "Consulta",
        "name": "Consulta General de Valoración y Diagnóstico",
        "desc": "Evaluación presencial completa con plan de tratamiento claro.",
        "price": 20.0,
        "badge": "Disponible hoy",
    },
    {
        "id": "cli-02",
        "sku": "45 min",
        "category": "Preventivo",
        "name": "Limpieza Dental Ultrasónica + Profilaxis",
        "desc": "Eliminación de cálculo dental, pulido e higiene.",
        "price": 25.0,
        "badge": "Más solicitado",
    },
    {
        "id": "cli-03",
        "sku": "30 min",
        "category": "Control",
        "name": "Control de Seguimiento y Revisión",
        "desc": "Chequeo de evolución y ajuste de indicaciones médicas.",
        "price": 15.0,
        "badge": "Rápido",
    },
    {
        "id": "cli-04",
        "sku": "60 min",
        "category": "Especialidad",
        "name": "Atención Especializada / Procedimiento Programado",
        "desc": "Coordinación previa por WhatsApp con presupuesto claro.",
        "price": 35.0,
        "badge": "Previa cita",
    },
]

_SERVICIOS_TALLER: list[dict[str, Any]] = [
    {
        "id": "tal-01",
        "sku": "45 min",
        "category": "Mantenimiento",
        "name": "Cambio de Aceite + Filtro + Revisión de 12 Puntos",
        "desc": "Servicio expreso sin esperas con chequeo completo de fluidos.",
        "price": 28.0,
        "badge": "Más solicitado",
    },
    {
        "id": "tal-02",
        "sku": "60 min",
        "category": "Diagnóstico",
        "name": "Diagnóstico Computarizado (Escáner OBD2)",
        "desc": "Lectura de sensores, fallas electrónicas y reporte claro.",
        "price": 18.0,
        "badge": "Hoy mismo",
    },
    {
        "id": "tal-03",
        "sku": "50 min",
        "category": "Frenos",
        "name": "Revisión y Cambio de Pastillas de Freno",
        "desc": "Limpieza de cáliper, purgado y ajuste de pedal.",
        "price": 25.0,
        "badge": "Garantía",
    },
    {
        "id": "tal-04",
        "sku": "45 min",
        "category": "Alineación",
        "name": "Alineación Computarizada + Balanceo 4 Ruedas",
        "desc": "Corrección de dirección para proteger tus cauchos.",
        "price": 22.0,
        "badge": "Recomendado",
    },
    {
        "id": "tal-05",
        "sku": "60 min",
        "category": "Climatización",
        "name": "Recarga de Gas y Revisión Aire Acondicionado",
        "desc": "Prueba de fugas y rendimiento térmico en cabina.",
        "price": 30.0,
        "badge": "Disponible",
    },
    {
        "id": "tal-06",
        "sku": "90 min",
        "category": "Mantenimiento",
        "name": "Limpieza de Inyectores por Ultrasonido",
        "desc": "Recupera respuesta del motor y reduce consumo.",
        "price": 35.0,
        "badge": "Afinación",
    },
]

_COMERCIO_CATALOG: list[dict[str, Any]] = [
    {
        "id": "com-01",
        "sku": "PD-01",
        "category": "Destacados",
        "name": "Artículo Estrella de Alta Rotación",
        "desc": "Garantía local, entrega rápida en mostrador o delivery en ciudad.",
        "price": 15.0,
        "badge": "Disponible",
    },
    {
        "id": "com-02",
        "sku": "PD-02",
        "category": "Destacados",
        "name": "Combo Ahorro Semanal (2 Unidades)",
        "desc": "Precio especial por consulta directa desde WhatsApp.",
        "price": 26.0,
        "badge": "Promoción",
    },
    {
        "id": "com-03",
        "sku": "PD-03",
        "category": "Novedades",
        "name": "Línea Premium Recién Llegada",
        "desc": "Consulta disponibilidad de modelos y colores al instante.",
        "price": 32.0,
        "badge": "Nuevo",
    },
    {
        "id": "com-04",
        "sku": "PD-04",
        "category": "Servicios",
        "name": "Cotización Especial al Mayor para Empresas",
        "desc": "Atención prioritaria y despacho programado.",
        "price": 45.0,
        "badge": "Al mayor",
    },
]


def _pick_vertical_pack(vertical: VerticalKey, sub_category: str, name: str, city_short: str) -> dict[str, Any]:
    """Select authentic domain copy, concise <=2-line hero headline, and live catalog."""
    lower = f"{name} {sub_category}".lower()
    if vertical == "autopartes":
        return {
            "primary": "#991B1B",
            "primary_hover": "#7F1D1D",
            "accent": "#047857",
            "badge_label": sub_category or "Autopartes y Repuestos",
            "hero_title": f"Repuestos exactos en {city_short}",
            "hero_sub": "Elige la marca de tu vehículo, revisa piezas disponibles y solicita tu presupuesto directo al WhatsApp del mostrador.",
            "action_mode": "autoparts",
            "cta_label": "Cotizar Repuesto por WhatsApp",
            "search_placeholder": "Buscar pastillas, parabrisas, kit de tiempo, bomba...",
            "items": _AUTOPARTES_CATALOG,
            "categories": ["Todos", "Toyota", "Mitsubishi", "Chevrolet", "Ford", "Hyundai"],
        }
    if vertical == "ferreteria":
        return {
            "primary": "#C2410C",
            "primary_hover": "#9A3412",
            "accent": "#047857",
            "badge_label": sub_category or "Ferretería y Materiales",
            "hero_title": f"Materiales listos en {city_short}",
            "hero_sub": "Arma tu lista de herramientas o materiales de obra y envía la cotización directa a nuestro WhatsApp sin hacer fila.",
            "action_mode": "cart",
            "cta_label": "Enviar Cotización por WhatsApp",
            "search_placeholder": "Buscar taladro, PVC, pintura, cable THHN...",
            "items": _FERRETERIA_CATALOG,
            "categories": ["Todos", "Herramientas", "Plomería", "Electricidad", "Pintura", "Construcción"],
        }
    if vertical == "restaurante":
        return {
            "primary": "#B91C1C",
            "primary_hover": "#991B1B",
            "accent": "#B45309",
            "badge_label": sub_category or "Cocina y Pedidos",
            "hero_title": f"Sabor al instante en {city_short}",
            "hero_sub": "Explora la carta del día, elige delivery o retiro en local y confirma tu pedido directo por WhatsApp sin recargos.",
            "action_mode": "order",
            "cta_label": "Enviar Pedido por WhatsApp",
            "search_placeholder": "Buscar parrilla, hamburguesa, tequeños, combos...",
            "items": _RESTAURANTE_MENU,
            "categories": ["Todos", "Entradas", "Platos Fuertes", "Combos", "Bebidas"],
        }
    if vertical == "servicios":
        is_clinic = any(
            k in lower for k in ("clinic", "odont", "dental", "medic", "veterin", "salud", "optic")
        )
        is_taller = any(
            k in lower for k in ("taller", "mecanic", "car_repair", "caucho", "freno", "auto")
        )
        if is_clinic:
            return {
                "primary": "#0F766E",
                "primary_hover": "#115E59",
                "accent": "#0369A1",
                "badge_label": sub_category or "Salud y Citas",
                "hero_title": "Atención médica sin esperas",
                "hero_sub": f"Revisa consultas y especialidades en {city_short}, elige el horario que prefieras y aparta tu cita directo por WhatsApp.",
                "action_mode": "booking",
                "cta_label": "Agendar Cita por WhatsApp",
                "search_placeholder": "Buscar consulta o tratamiento...",
                "items": _SERVICIOS_CLINICA,
                "categories": ["Todos", "Consulta", "Preventivo", "Control", "Especialidad"],
            }
        if is_taller:
            return {
                "primary": "#0F766E",
                "primary_hover": "#115E59",
                "accent": "#B45309",
                "badge_label": sub_category or "Taller Automotriz",
                "hero_title": f"Taller puntual en {city_short}",
                "hero_sub": "Diagnóstico honesto, mantenimiento preventivo y reserva de cupo directo por WhatsApp para que no pierdas el día.",
                "action_mode": "booking",
                "cta_label": "Reservar Cupo por WhatsApp",
                "search_placeholder": "Buscar aceite, frenos, escáner, aire acondicionado...",
                "items": _SERVICIOS_TALLER,
                "categories": ["Todos", "Mantenimiento", "Diagnóstico", "Frenos", "Alineación", "Climatización"],
            }
        return {
            "primary": "#0F766E",
            "primary_hover": "#115E59",
            "accent": "#0369A1",
            "badge_label": sub_category or "Barbería y Estética",
            "hero_title": f"Tu turno listo en {city_short}",
            "hero_sub": "Selecciona tu corte o combo favorito, escoge día y hora y confirma tu silla directo por WhatsApp.",
            "action_mode": "booking",
            "cta_label": "Agendar Cita por WhatsApp",
            "search_placeholder": "Buscar corte, barba o servicio...",
            "items": _SERVICIOS_BARBER,
            "categories": ["Todos", "Cortes", "Combos", "Barba", "Estética"],
        }

    return {
        "primary": "#1D4ED8",
        "primary_hover": "#1E40AF",
        "accent": "#047857",
        "badge_label": sub_category or "Comercio Local",
        "hero_title": f"Catálogo abierto en {city_short}",
        "hero_sub": "Consulta productos disponibles hoy, precios referenciales al detal o mayor y coordina tu entrega directa por WhatsApp.",
        "action_mode": "cart",
        "cta_label": "Consultar por WhatsApp",
        "search_placeholder": "Buscar artículo o promoción...",
        "items": _COMERCIO_CATALOG,
        "categories": ["Todos", "Destacados", "Novedades", "Servicios"],
    }


def _safe_json_for_script(data: dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False)
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _architecture_css(style_key: str, primary: str, primary_hover: str, restaurant_warm: bool) -> str:
    """Return truly distinct CSS layout, type, radius, and surface rules per architecture."""
    # Base defaults; each style overrides hero/catalog/surface/default theme meaningfully
    light_bg = "#FFFBF7" if (restaurant_warm and style_key != "daylight_press") else "#F5F4F0"
    if style_key == "noir_atelier":
        default_theme_tokens = f"""
:root {{
  --primary: {primary};
  --primary-hover: {primary_hover};
  --on-primary: #FFFFFF;
  --bg: #0B0C0F;
  --surface: #13151B;
  --surface-alt: #1A1D26;
  --text: #F5F2EB;
  --text-muted: #C7C2B8;
  --hero-bg: #13151B;
  --hero-text: #F5F2EB;
  --hero-muted: #C7C2B8;
  --btn-radius: 6px;
  --wa-bg: #047857;
  --wa-hover: #065F46;
}}
html.light {{
  --bg: #F6F4EF;
  --surface: #FFFFFF;
  --surface-alt: #EAE6DC;
  --text: #121316;
  --text-muted: #4B5563;
  --hero-bg: #121316;
  --hero-text: #F6F4EF;
  --hero-muted: #D1D5DB;
}}
"""
    elif style_key == "editorial_poster":
        default_theme_tokens = f"""
:root {{
  --primary: {primary};
  --primary-hover: {primary_hover};
  --on-primary: #FFFFFF;
  --bg: {light_bg};
  --surface: #FFFFFF;
  --surface-alt: #EAE7E0;
  --text: #111214;
  --text-muted: #475569;
  --hero-bg: {primary};
  --hero-text: #FFFFFF;
  --hero-muted: #F1F5F9;
  --btn-radius: 0px;
  --wa-bg: #047857;
  --wa-hover: #065F46;
}}
html.dark {{
  --bg: #0A0D14;
  --surface: #111827;
  --surface-alt: #1E293B;
  --text: #F8FAFC;
  --text-muted: #CBD5E1;
  --hero-bg: {primary_hover};
  --hero-text: #FFFFFF;
  --hero-muted: #E2E8F0;
}}
"""
    elif style_key == "gallery_split":
        default_theme_tokens = f"""
:root {{
  --primary: {primary};
  --primary-hover: {primary_hover};
  --on-primary: #FFFFFF;
  --bg: #F8FAFC;
  --surface: #FFFFFF;
  --surface-alt: #EEF2F6;
  --text: #0F172A;
  --text-muted: #475569;
  --hero-bg: #0F172A;
  --hero-text: #F8FAFC;
  --hero-muted: #CBD5E1;
  --btn-radius: 999px;
  --wa-bg: #047857;
  --wa-hover: #065F46;
}}
html.dark {{
  --bg: #090D16;
  --surface: #111827;
  --surface-alt: #1E293B;
  --text: #F8FAFC;
  --text-muted: #CBD5E1;
  --hero-bg: #111827;
  --hero-text: #F8FAFC;
  --hero-muted: #CBD5E1;
}}
"""
    else:  # daylight_press
        default_theme_tokens = f"""
:root {{
  --primary: {primary};
  --primary-hover: {primary_hover};
  --on-primary: #FFFFFF;
  --bg: #F4F2EC;
  --surface: #FCFBF8;
  --surface-alt: #E7E3D8;
  --text: #111214;
  --text-muted: #4B5563;
  --hero-bg: #FCFBF8;
  --hero-text: #111214;
  --hero-muted: #4B5563;
  --btn-radius: 2px;
  --wa-bg: #047857;
  --wa-hover: #065F46;
}}
html.dark {{
  --bg: #111317;
  --surface: #181B21;
  --surface-alt: #232730;
  --text: #F3F4F6;
  --text-muted: #CBD5E1;
  --hero-bg: #181B21;
  --hero-text: #F3F4F6;
  --hero-muted: #CBD5E1;
}}
"""

    if style_key == "editorial_poster":
        layout_css = """
h1, .brand-name { font-family: "Fraunces", Georgia, serif; }
.hero-section {
  background: var(--hero-bg);
  color: var(--hero-text);
  padding: 56px 0 44px;
}
.hero-grid {
  display: grid;
  grid-template-columns: 1.5fr 0.75fr;
  gap: 28px;
  align-items: end;
}
.hero-info-card {
  background: rgba(15, 23, 42, 0.24);
  color: #FFFFFF;
  padding: 20px;
}
.hero-info-card dt { color: rgba(255, 255, 255, 0.78); }
.hero-info-card dd { color: #FFFFFF; }
.catalog-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 6px;
}
.item-card {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 16px;
  align-items: center;
  padding: 20px;
  background: var(--surface);
}
.item-card:nth-child(even) { background: var(--surface-alt); }
.item-footer { display: flex; align-items: center; gap: 18px; }
"""
    elif style_key == "gallery_split":
        layout_css = """
h1, h2, .brand-name { font-family: "Plus Jakarta Sans", sans-serif; }
.hero-section { padding: 28px 0 18px; }
.hero-grid {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 0;
  overflow: hidden;
  border-radius: 16px;
}
.hero-copy {
  background: var(--hero-bg);
  color: var(--hero-text);
  padding: 44px 36px;
}
.hero-sub { color: var(--hero-muted); }
.hero-info-card {
  background: var(--surface-alt);
  color: var(--text);
  padding: 36px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.catalog-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.item-card {
  background: var(--surface);
  padding: 20px;
  border-radius: 12px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
}
.item-card:nth-child(3n) { background: var(--surface-alt); }
"""
    elif style_key == "noir_atelier":
        layout_css = """
h1, h2, .brand-name { font-family: "Space Grotesk", "Inter", sans-serif; }
.hero-section {
  background: var(--hero-bg);
  color: var(--hero-text);
  padding: 52px 0 42px;
}
.hero-grid {
  display: grid;
  grid-template-columns: 1.2fr 0.8fr;
  gap: 32px;
  align-items: center;
}
.hero-info-card {
  background: var(--surface-alt);
  color: var(--text);
  padding: 24px;
  border-radius: 8px;
}
.catalog-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}
.item-card {
  background: var(--surface);
  padding: 20px;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
}
"""
    else:  # daylight_press
        layout_css = """
h1, .brand-name { font-family: "Fraunces", Georgia, serif; }
.hero-section {
  background: var(--hero-bg);
  color: var(--hero-text);
  padding: 40px 0 28px;
}
.hero-grid {
  display: grid;
  grid-template-columns: 1.35fr 0.65fr;
  gap: 28px;
  align-items: start;
}
.hero-info-card {
  background: var(--surface-alt);
  color: var(--text);
  padding: 22px;
}
.catalog-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.item-card {
  background: var(--surface);
  padding: 18px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 12px;
}
.item-card:nth-child(4n+1), .item-card:nth-child(4n+4) {
  background: var(--surface-alt);
}
"""

    return f"""/* {style_key} — Anti-slop tone-step architecture, zero glass/gradients/shadows */
{default_theme_tokens}

*, *::before, *::after {{ box-sizing: border-box; }}
html {{ font-size: 16px; scroll-behavior: smooth; }}

body {{
  margin: 0;
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  overflow-x: clip;
}}

svg {{
  width: 18px;
  height: 18px;
  stroke: currentColor;
  stroke-width: 2;
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  flex-shrink: 0;
}}

:focus-visible {{
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}}

.container {{
  width: 100%;
  max-width: 1220px;
  margin: 0 auto;
  padding: 0 20px;
}}

.site-header {{
  background: var(--surface);
  color: var(--text);
}}

.header-inner {{
  min-height: 70px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}}

.brand-lockup {{
  display: flex;
  align-items: center;
  gap: 12px;
}}

.brand-name {{
  display: block;
  font-size: 1.15rem;
  font-weight: 800;
  color: var(--text);
}}

.brand-meta {{
  display: block;
  font-size: 0.85rem;
  color: var(--text-muted);
}}

.header-actions {{
  display: flex;
  align-items: center;
  gap: 10px;
}}

.theme-btn, .btn-primary, .btn-secondary, .btn-whatsapp, .cat-pill, .mode-btn, .add-btn, .qty-btn {{
  min-height: 44px;
  border-radius: var(--btn-radius);
  font-weight: 600;
  font-size: 0.9rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 0 16px;
  cursor: pointer;
  border: 0;
  text-decoration: none;
  transition: background-color 140ms ease, transform 120ms ease;
}}

.theme-btn, .btn-secondary, .cat-pill, .mode-btn {{
  background: var(--surface-alt);
  color: var(--text);
}}

.btn-primary, .add-btn, .cat-pill.is-active, .mode-btn.is-active {{
  background: var(--primary);
  color: var(--on-primary);
}}
.btn-primary:hover, .add-btn:hover {{ background: var(--primary-hover); }}

.btn-whatsapp {{
  background: var(--wa-bg);
  color: #FFFFFF;
}}
.btn-whatsapp:hover {{ background: var(--wa-hover); }}

.qty-btn {{
  min-width: 40px;
  padding: 0 10px;
  background: var(--surface);
  color: var(--text);
}}

.full-width {{ width: 100%; }}
html.light .icon-sun {{ display: none; }}
html:not(.light) .icon-moon {{ display: none; }}

.hero-copy h1 {{
  margin: 0 0 14px;
  font-size: clamp(2.1rem, 4.4vw, 3.6rem);
  line-height: 1.04;
  letter-spacing: -0.03em;
  max-width: 16ch;
}}

.hero-sub {{
  margin: 0 0 22px;
  font-size: 1.05rem;
  max-width: 56ch;
  color: var(--hero-muted);
}}

.hero-facts {{
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 0.9rem;
  font-weight: 600;
}}

.info-card-top {{
  font-size: 0.88rem;
  font-weight: 700;
  margin-bottom: 14px;
}}

.info-list {{
  margin: 0;
  display: grid;
  gap: 10px;
}}

.info-list > div {{
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 0.88rem;
}}

.info-list dt {{ color: var(--text-muted); }}
.info-list dd {{ margin: 0; font-weight: 600; text-align: right; }}

.workspace-section {{ padding: 42px 0 64px; }}

.workspace-grid {{
  display: grid;
  grid-template-columns: 1fr 370px;
  gap: 28px;
  align-items: start;
}}

.catalog-controls {{
  display: grid;
  gap: 12px;
  margin-bottom: 18px;
}}

.search-box {{
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--surface);
  padding: 0 14px;
  min-height: 48px;
  border-radius: var(--btn-radius);
}}

.search-box input {{
  width: 100%;
  border: 0;
  background: transparent;
  color: var(--text);
  font-size: 0.95rem;
  outline: none;
}}

.category-row {{
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}}

.item-sku {{
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--text-muted);
}}

.item-title {{
  margin: 4px 0 0;
  font-size: 1.05rem;
  font-weight: 700;
  line-height: 1.3;
  color: var(--text);
}}

.item-desc {{
  margin: 6px 0 0;
  font-size: 0.875rem;
  color: var(--text-muted);
}}

.item-price {{
  font-size: 1.15rem;
  font-weight: 800;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}}

.checkout-column {{ position: sticky; top: 24px; }}

.checkout-card {{
  background: var(--surface);
  padding: 22px;
  border-radius: var(--btn-radius);
  display: grid;
  gap: 14px;
}}

.panel-header {{
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}}

.panel-header h2 {{ margin: 0; font-size: 1.15rem; }}
.panel-sub {{ margin: 4px 0 0; font-size: 0.85rem; color: var(--text-muted); }}

.pill-count {{
  font-size: 0.84rem;
  font-weight: 700;
  padding: 4px 10px;
  background: var(--surface-alt);
  border-radius: var(--btn-radius);
  white-space: nowrap;
}}

.cart-list {{ display: grid; gap: 8px; max-height: 240px; overflow-y: auto; }}

.cart-empty {{
  padding: 14px;
  background: var(--surface-alt);
  color: var(--text-muted);
  font-size: 0.875rem;
}}

.cart-line {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px;
  background: var(--surface-alt);
  font-size: 0.85rem;
}}

.delivery-toggle {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}}

.cart-form, .booking-form {{ display: grid; gap: 10px; }}
.field-row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
.field {{ display: grid; gap: 5px; }}
.field span {{ font-size: 0.84rem; font-weight: 600; color: var(--text); }}

.field input, .field select {{
  min-height: 44px;
  width: 100%;
  border-radius: var(--btn-radius);
  border: 0;
  background: var(--surface-alt);
  color: var(--text);
  padding: 0 12px;
  font-size: 0.9rem;
}}

.cart-total-row {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
  font-size: 1rem;
}}
.cart-total-row strong {{ font-size: 1.25rem; font-variant-numeric: tabular-nums; }}
.cart-actions {{ display: grid; gap: 8px; }}

.site-footer {{
  background: var(--surface-alt);
  padding: 36px 0;
  color: var(--text);
}}

.footer-inner {{
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 16px;
}}

.footer-wordmark {{
  font-size: clamp(1.35rem, 2.8vw, 2rem);
  font-weight: 800;
  margin: 0;
}}

.toast {{
  position: fixed;
  bottom: 18px;
  right: 18px;
  z-index: 60;
  max-width: 360px;
  background: #0F172A;
  color: #FFFFFF;
  padding: 12px 16px;
  border-radius: 8px;
  font-size: 0.875rem;
}}

{layout_css}

@media (max-width: 960px) {{
  .hero-grid, .workspace-grid, .catalog-grid {{ grid-template-columns: 1fr; }}
  .checkout-column {{ position: static; }}
  .item-card {{ grid-template-columns: 1fr; }}
}}

@media (max-width: 520px) {{
  .theme-label {{ display: none; }}
  .field-row {{ grid-template-columns: 1fr; }}
}}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }}
}}
"""


def generate_demo_site(
    lead: Lead,
    output_root: Path,
    *,
    style_preset: StylePreset = "auto",
    version: int = 1,
    custom_tagline: str = "",
) -> tuple[Path, str]:
    """Write standalone multi-architecture demo website and return (demo_dir, style_key)."""
    demo_slug = lead.demo_slug or f"{lead.slug}-{lead.id}"
    demo_dir = output_root / demo_slug
    demo_dir.mkdir(parents=True, exist_ok=True)

    chosen_style = (
        style_preset
        if style_preset != "auto" and style_preset in STYLE_SEQUENCE
        else STYLE_SEQUENCE[0]
    )

    city_short = lead.city_label.split(",")[0].strip()
    pack = _pick_vertical_pack(lead.vertical, lead.sub_category, lead.name, city_short)
    if custom_tagline.strip():
        pack["hero_sub"] = custom_tagline.strip()

    phone_display = (
        f"+58 {lead.whatsapp_e164[2:5]}-{lead.whatsapp_e164[5:]}"
        if lead.whatsapp_e164 and len(lead.whatsapp_e164) == 12
        else (lead.phone_raw or "WhatsApp por confirmar")
    )

    config_payload: dict[str, Any] = {
        "businessName": lead.name,
        "cityLabel": lead.city_label,
        "cityShort": city_short,
        "address": lead.address or lead.city_label,
        "vertical": lead.vertical,
        "actionMode": pack["action_mode"],
        "whatsappE164": lead.whatsapp_e164 if lead.is_mobile_whatsapp else "",
        "phoneDisplay": phone_display,
        "ctaLabel": pack["cta_label"],
        "styleKey": chosen_style,
        "version": version,
        "items": pack["items"],
    }

    esc_name = html.escape(lead.name)
    esc_city = html.escape(city_short)
    esc_city_full = html.escape(lead.city_label)
    esc_addr = html.escape(lead.address or lead.city_label)
    esc_badge = html.escape(str(pack["badge_label"]))
    esc_title = html.escape(str(pack["hero_title"]))
    esc_sub = html.escape(str(pack["hero_sub"]))
    esc_phone = html.escape(phone_display)
    esc_search_ph = html.escape(str(pack["search_placeholder"]))
    esc_style_label = html.escape(STYLE_LABELS.get(chosen_style, chosen_style))

    cat_buttons = "\n".join(
        f'<button type="button" class="cat-pill{" is-active" if idx == 0 else ""}" data-cat="{html.escape(cat)}">{html.escape(cat)}</button>'
        for idx, cat in enumerate(pack["categories"])
    )

    mode = pack["action_mode"]
    is_booking = mode == "booking"
    is_order = mode == "order"
    is_autoparts = mode == "autoparts"

    default_html_class = "dark" if chosen_style == "noir_atelier" else "light"

    vehicle_field_html = (
        """
          <label class="field">
            <span>Tu vehículo (Marca / Modelo / Año)</span>
            <input type="text" id="vehicle-model" placeholder="Ej. Toyota Corolla 2012 o Mitsubishi Lancer" />
          </label>
        """
        if is_autoparts
        else ""
    )

    sidebar_panel_html = (
        """
        <div class="panel-header">
          <div>
            <h2>Reserva tu Cita</h2>
            <p class="panel-sub">Confirmación directa por WhatsApp sin llamadas.</p>
          </div>
          <span class="pill-count" id="booking-badge">1 min</span>
        </div>
        <form id="booking-form" class="booking-form">
          <label class="field">
            <span>Servicio elegido</span>
            <select id="booking-service" required></select>
          </label>
          <label class="field">
            <span>Tu nombre</span>
            <input type="text" id="customer-name" placeholder="Ej. Carlos Pérez" required />
          </label>
          <div class="field-row">
            <label class="field">
              <span>Día preferido</span>
              <select id="booking-day">
                <option value="Hoy">Hoy</option>
                <option value="Mañana">Mañana</option>
                <option value="Este fin de semana">Este fin de semana</option>
              </select>
            </label>
            <label class="field">
              <span>Horario</span>
              <select id="booking-slot">
                <option value="Mañana (8:30am - 12:00pm)">Mañana (8:30am - 12pm)</option>
                <option value="Tarde (1:30pm - 5:00pm)">Tarde (1:30pm - 5pm)</option>
                <option value="Fin de tarde (5:00pm - 7:30pm)">Fin de tarde (5pm - 7:30pm)</option>
              </select>
            </label>
          </div>
          <label class="field">
            <span>Nota adicional (opcional)</span>
            <input type="text" id="customer-note" placeholder="Ej. Placa o preferencia de hora" />
          </label>
          <button type="submit" class="btn-whatsapp full-width" id="whatsapp-action-btn">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
            <span>Agendar por WhatsApp</span>
          </button>
        </form>
        """
        if is_booking
        else f"""
        <div class="panel-header">
          <div>
            <h2>{"Tu Pedido Rápido" if is_order else ("Cotizador de Repuestos" if is_autoparts else "Lista de Cotización")}</h2>
            <p class="panel-sub">{"Delivery o retiro directo sin intermediarios." if is_order else "Arma tu consulta y envíala lista por WhatsApp."}</p>
          </div>
          <span class="pill-count" id="cart-count-badge">0 ítems</span>
        </div>
        <div id="cart-items" class="cart-list">
          <div class="cart-empty">{"Agrega platos del menú para armar tu pedido." if is_order else "Agrega artículos del catálogo para cotizar al instante."}</div>
        </div>
        {"<div class='delivery-toggle' role='group' aria-label='Modalidad de entrega'><button type='button' class='mode-btn is-active' data-delivery='Delivery'>Delivery</button><button type='button' class='mode-btn' data-delivery='Retiro en local'>Retiro en Local</button></div>" if is_order else ""}
        <div class="cart-form">
          {vehicle_field_html}
          <label class="field">
            <span>Tu nombre o empresa</span>
            <input type="text" id="customer-name" placeholder="Ej. Carlos Mendoza" />
          </label>
          <label class="field">
            <span>{"Zona o referencia de entrega" if is_order else "Nota de entrega o consulta"}</span>
            <input type="text" id="customer-note" placeholder="{"Ej. Sector Centro, Av. Principal" if is_order else "Ej. Confirmar disponibilidad hoy"}" />
          </label>
        </div>
        <div class="cart-total-row">
          <span>Total estimado</span>
          <strong id="cart-total-usd">$0.00 USD</strong>
        </div>
        <div class="cart-actions">
          <button type="button" class="btn-whatsapp full-width" id="whatsapp-action-btn">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
            <span>{html.escape(str(pack["cta_label"]))}</span>
          </button>
          <button type="button" class="btn-secondary full-width" id="clear-cart-btn">Vaciar lista</button>
        </div>
        """
    )

    index_html = f"""<!doctype html>
<html lang="es" class="{default_html_class}">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="demo-version" content="{version}" />
  <meta name="demo-style" content="{html.escape(chosen_style)}" />
  <title>{esc_name} | {esc_city} — {esc_badge}</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%232563EB' stroke-width='2'%3E%3Cpath d='M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z'/%3E%3C/svg%3E" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,700&family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="./styles.css?v={version}" />
  <script>
    (function () {{
      try {{
        var params = new URLSearchParams(window.location.search);
        var qTheme = params.get("theme");
        if (qTheme === "dark" || qTheme === "light") {{
          document.documentElement.classList.remove("dark", "light");
          document.documentElement.classList.add(qTheme);
        }}
      }} catch (e) {{}}
    }})();
  </script>
</head>
<body data-style="{html.escape(chosen_style)}">
  <header class="site-header">
    <div class="container header-inner">
      <div class="brand-lockup">
        <div>
          <strong class="brand-name">{esc_name}</strong>
          <span class="brand-meta">{esc_city} · {esc_badge}</span>
        </div>
      </div>

      <div class="header-actions">
        <button type="button" class="theme-btn" id="theme-toggle" aria-label="Cambiar modo claro u oscuro">
          <svg class="icon-sun" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/></svg>
          <svg class="icon-moon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>
          <span class="theme-label">Tema</span>
        </button>
        <a href="#checkout-panel" class="btn-primary">
          <span>{"Agendar" if is_booking else ("Ver Pedido" if is_order else "Cotizar")}</span>
        </a>
      </div>
    </div>
  </header>

  <main>
    <section class="hero-section">
      <div class="container hero-grid">
        <div class="hero-copy">
          <h1>{esc_title}</h1>
          <p class="hero-sub">{esc_sub}</p>
          <div class="hero-facts">
            <span>{esc_city_full}</span>
            <span>Pago Móvil · Efectivo $ · Zelle · Punto</span>
            <span>{esc_phone}</span>
          </div>
        </div>

        <aside class="hero-info-card">
          <div class="info-card-top">Atención Activa en {esc_city}</div>
          <dl class="info-list">
            <div>
              <dt>Negocio</dt>
              <dd>{esc_name}</dd>
            </div>
            <div>
              <dt>Dirección</dt>
              <dd>{esc_addr}</dd>
            </div>
            <div>
              <dt>WhatsApp</dt>
              <dd>{esc_phone}</dd>
            </div>
            <div>
              <dt>Horario</dt>
              <dd>Lun-Sáb 8:00am - 6:00pm</dd>
            </div>
          </dl>
        </aside>
      </div>
    </section>

    <section class="workspace-section">
      <div class="container workspace-grid">
        <div class="catalog-column">
          <div class="catalog-controls">
            <label class="search-box">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
              <input type="search" id="catalog-search" placeholder="{esc_search_ph}" aria-label="Buscar en el catálogo" />
            </label>
            <div class="category-row" role="tablist" aria-label="Filtrar catálogo">
              {cat_buttons}
            </div>
          </div>

          <div id="catalog-grid" class="catalog-grid"></div>
        </div>

        <aside class="checkout-column" id="checkout-panel">
          <div class="checkout-card">
            {sidebar_panel_html}
          </div>
        </aside>
      </div>
    </section>
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <p class="footer-wordmark">{esc_name}</p>
      <div class="footer-meta">
        {esc_addr} · Arquitectura {esc_style_label} · v{version}
      </div>
    </div>
  </footer>

  <div class="toast" id="demo-toast" role="status" aria-live="polite" hidden></div>

  <script id="site-config" type="application/json">{_safe_json_for_script(config_payload)}</script>
  <script src="./app.js?v={version}"></script>
</body>
</html>
"""

    styles_css = _architecture_css(
        chosen_style,
        str(pack["primary"]),
        str(pack["primary_hover"]),
        lead.vertical == "restaurante",
    )

    app_js = """(function () {
  "use strict";
  var configEl = document.getElementById("site-config");
  if (!configEl) return;
  var cfg = JSON.parse(configEl.textContent || "{}");
  var items = cfg.items || [];
  var activeCategory = "Todos";
  var searchQuery = "";
  var deliveryMode = "Delivery";
  var cart = {};

  var gridEl = document.getElementById("catalog-grid");
  var searchInput = document.getElementById("catalog-search");
  var catButtons = document.querySelectorAll(".cat-pill");
  var themeToggle = document.getElementById("theme-toggle");
  var toastEl = document.getElementById("demo-toast");

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.hidden = false;
    window.clearTimeout(showToast._t);
    showToast._t = window.setTimeout(function () { toastEl.hidden = true; }, 4200);
  }

  if (themeToggle) {
    themeToggle.addEventListener("click", function () {
      var root = document.documentElement;
      var isLight = root.classList.contains("light");
      root.classList.remove("dark", "light");
      root.classList.add(isLight ? "dark" : "light");
    });
  }

  function openWhatsApp(text) {
    if (cfg.whatsappE164) {
      var url = "https://wa.me/" + encodeURIComponent(cfg.whatsappE164) + "?text=" + encodeURIComponent(text);
      window.open(url, "_blank", "noopener,noreferrer");
    } else {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).catch(function () {});
      }
      showToast("Vista previa lista. Agrega un móvil +58 al negocio para abrir WhatsApp directo.");
    }
  }

  function renderBookingSelect() {
    var sel = document.getElementById("booking-service");
    if (!sel) return;
    sel.innerHTML = "";
    items.forEach(function (it) {
      var opt = document.createElement("option");
      opt.value = it.name + " ($" + Number(it.price).toFixed(2) + ")";
      opt.textContent = it.name + " — $" + Number(it.price).toFixed(2);
      sel.appendChild(opt);
    });
  }

  function renderCart() {
    if (cfg.actionMode === "booking") return;
    var listEl = document.getElementById("cart-items");
    var badgeEl = document.getElementById("cart-count-badge");
    var totalEl = document.getElementById("cart-total-usd");
    if (!listEl || !badgeEl || !totalEl) return;

    var ids = Object.keys(cart).filter(function (id) { return cart[id] > 0; });
    var totalCount = 0;
    var totalUsd = 0;
    listEl.innerHTML = "";

    if (!ids.length) {
      var empty = document.createElement("div");
      empty.className = "cart-empty";
      empty.textContent = cfg.actionMode === "order"
        ? "Agrega platos del menú para armar tu pedido."
        : "Agrega artículos del catálogo para cotizar al instante.";
      listEl.appendChild(empty);
      badgeEl.textContent = "0 ítems";
      totalEl.textContent = "$0.00 USD";
      return;
    }

    ids.forEach(function (id) {
      var item = items.find(function (x) { return x.id === id; });
      if (!item) return;
      var qty = cart[id];
      totalCount += qty;
      totalUsd += qty * Number(item.price || 0);

      var row = document.createElement("div");
      row.className = "cart-line";
      var left = document.createElement("div");
      var strong = document.createElement("strong");
      strong.textContent = item.name;
      var small = document.createElement("small");
      small.textContent = qty + " x $" + Number(item.price).toFixed(2) + " = $" + (qty * item.price).toFixed(2);
      left.appendChild(strong);
      left.appendChild(small);

      var controls = document.createElement("div");
      controls.className = "qty-controls";
      var minus = document.createElement("button");
      minus.type = "button";
      minus.className = "qty-btn";
      minus.textContent = "-";
      minus.addEventListener("click", function () {
        cart[id] = Math.max(0, (cart[id] || 0) - 1);
        renderCatalog();
        renderCart();
      });
      var plus = document.createElement("button");
      plus.type = "button";
      plus.className = "qty-btn";
      plus.textContent = "+";
      plus.addEventListener("click", function () {
        cart[id] = (cart[id] || 0) + 1;
        renderCatalog();
        renderCart();
      });
      controls.appendChild(minus);
      controls.appendChild(plus);
      row.appendChild(left);
      row.appendChild(controls);
      listEl.appendChild(row);
    });

    badgeEl.textContent = totalCount + (totalCount === 1 ? " ítem" : " ítems");
    totalEl.textContent = "$" + totalUsd.toFixed(2) + " USD";
  }

  function renderCatalog() {
    if (!gridEl) return;
    var q = searchQuery.trim().toLowerCase();
    var visible = items.filter(function (it) {
      var matchCat = activeCategory === "Todos" || it.category === activeCategory;
      var text = (it.name + " " + (it.desc || "") + " " + (it.sku || "") + " " + it.category).toLowerCase();
      return matchCat && (!q || text.indexOf(q) !== -1);
    });

    gridEl.innerHTML = "";
    visible.forEach(function (it) {
      var card = document.createElement("article");
      card.className = "item-card";

      var body = document.createElement("div");
      var sku = document.createElement("div");
      sku.className = "item-sku";
      sku.textContent = (it.sku || "") + " · " + it.category + (it.badge ? " · " + it.badge : "");
      var h3 = document.createElement("h3");
      h3.className = "item-title";
      h3.textContent = it.name;
      body.appendChild(sku);
      body.appendChild(h3);
      if (it.desc) {
        var p = document.createElement("p");
        p.className = "item-desc";
        p.textContent = it.desc;
        body.appendChild(p);
      }

      var footer = document.createElement("div");
      footer.className = "item-footer";
      var priceEl = document.createElement("div");
      priceEl.className = "item-price";
      priceEl.textContent = "$" + Number(it.price).toFixed(2);

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "add-btn";
      if (cfg.actionMode === "booking") {
        btn.textContent = "Elegir servicio";
        btn.addEventListener("click", function () {
          var sel = document.getElementById("booking-service");
          if (sel) sel.value = it.name + " ($" + Number(it.price).toFixed(2) + ")";
          var panel = document.getElementById("checkout-panel");
          if (panel) panel.scrollIntoView({ behavior: "smooth" });
        });
      } else {
        var count = cart[it.id] || 0;
        btn.textContent = count > 0 ? "+ Agregar (" + count + ")" : "+ Agregar";
        btn.addEventListener("click", function () {
          cart[it.id] = (cart[it.id] || 0) + 1;
          renderCatalog();
          renderCart();
        });
      }

      footer.appendChild(priceEl);
      footer.appendChild(btn);
      card.appendChild(body);
      card.appendChild(footer);
      gridEl.appendChild(card);
    });
  }

  catButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activeCategory = btn.getAttribute("data-cat") || "Todos";
      catButtons.forEach(function (b) { b.classList.remove("is-active"); });
      btn.classList.add("is-active");
      renderCatalog();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", function (e) {
      searchQuery = e.target.value || "";
      renderCatalog();
    });
  }

  document.querySelectorAll(".mode-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      deliveryMode = btn.getAttribute("data-delivery") || "Delivery";
      document.querySelectorAll(".mode-btn").forEach(function (b) { b.classList.remove("is-active"); });
      btn.classList.add("is-active");
    });
  });

  var clearBtn = document.getElementById("clear-cart-btn");
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      cart = {};
      renderCatalog();
      renderCart();
    });
  }

  var bookingForm = document.getElementById("booking-form");
  if (bookingForm) {
    bookingForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var svc = (document.getElementById("booking-service") || {}).value || "";
      var cname = ((document.getElementById("customer-name") || {}).value || "").trim() || "Cliente";
      var day = (document.getElementById("booking-day") || {}).value || "Hoy";
      var slot = (document.getElementById("booking-slot") || {}).value || "";
      var note = ((document.getElementById("customer-note") || {}).value || "").trim();
      var lines = [
        "Hola " + cfg.businessName + ", quiero apartar un turno:",
        "- Servicio: " + svc,
        "- Nombre: " + cname,
        "- Día y horario: " + day + " · " + slot,
      ];
      if (note) lines.push("- Nota: " + note);
      openWhatsApp(lines.join("\\n"));
    });
  }

  var actionBtn = document.getElementById("whatsapp-action-btn");
  if (actionBtn && cfg.actionMode !== "booking") {
    actionBtn.addEventListener("click", function () {
      var ids = Object.keys(cart).filter(function (id) { return cart[id] > 0; });
      if (!ids.length) {
        showToast("Agrega al menos 1 producto antes de enviar por WhatsApp.");
        return;
      }
      var vehicle = ((document.getElementById("vehicle-model") || {}).value || "").trim();
      var cname = ((document.getElementById("customer-name") || {}).value || "").trim() || "Cliente";
      var note = ((document.getElementById("customer-note") || {}).value || "").trim();
      var total = 0;
      var header = cfg.actionMode === "order"
        ? "Hola " + cfg.businessName + ", quiero hacer este pedido (" + deliveryMode + "):"
        : "Hola " + cfg.businessName + ", solicito disponibilidad y cotización de:";
      var lines = [header];
      if (vehicle) lines.push("- Vehículo: " + vehicle);
      ids.forEach(function (id) {
        var it = items.find(function (x) { return x.id === id; });
        if (!it) return;
        var sub = cart[id] * Number(it.price || 0);
        total += sub;
        lines.push("- " + cart[id] + "x " + it.name + " ($" + sub.toFixed(2) + ")");
      });
      lines.push("Total estimado: $" + total.toFixed(2) + " USD");
      lines.push("Nombre: " + cname);
      if (note) lines.push("Nota: " + note);
      openWhatsApp(lines.join("\\n"));
    });
  }

  renderBookingSelect();
  renderCatalog();
  renderCart();
})();
"""

    vercel_json = json.dumps({"cleanUrls": True, "trailingSlash": False}, indent=2)
    (demo_dir / "index.html").write_text(index_html, encoding="utf-8")
    (demo_dir / "styles.css").write_text(styles_css, encoding="utf-8")
    (demo_dir / "app.js").write_text(app_js, encoding="utf-8")
    (demo_dir / "vercel.json").write_text(vercel_json + "\n", encoding="utf-8")
    return demo_dir, chosen_style
