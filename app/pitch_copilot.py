"""Human-in-the-loop WhatsApp outreach builder, role classifier & pitch brief exporter."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.models import (
    ContactRole,
    Lead,
    PitchBundle,
    ReplyAnalyzeResponse,
)
from app.phone_ve import build_whatsapp_link, strip_accents

_ROLE_LABELS_ES: dict[ContactRole, str] = {
    "DUENO": "Dueño / Decisor",
    "ENCARGADO": "Encargado / Administrador",
    "EMPLEADO": "Empleado / Atención al Público",
    "DESCONOCIDO": "Por Confirmar",
}

_EMPLOYED_CUES = (
    "no soy el dueno",
    "no soy dueno",
    "no soy la duena",
    "yo solo trabajo",
    "solo trabajo aqui",
    "atiendo aqui",
    "soy vendedor",
    "soy vendedora",
    "en caja",
    "cajero",
    "cajera",
    "recepcion",
    "secretaria",
    "consultarle al jefe",
    "preguntarle al jefe",
    "decirle al jefe",
    "le digo al dueno",
    "paso al dueno",
    "con el patron",
    "no decido",
    "no tengo autorizacion",
    "no manejo eso",
)

_MANAGER_CUES = (
    "soy el encargado",
    "soy la encargada",
    "encargado",
    "encargada",
    "gerente",
    "administrador",
    "administradora",
    "supervisor",
    "supervisora",
    "manejo las redes",
    "community",
    "marketing",
    "pasamelo para revisarlo",
    "pasamelo para verlo",
    "yo lo reviso",
    "enviamelo para evaluarlo",
    "pasamelo",
)

_OWNER_CUES = (
    "soy el dueno",
    "soy la duena",
    "propietario",
    "propietaria",
    "mi negocio",
    "mi local",
    "mi ferreteria",
    "mi restaurante",
    "mi barberia",
    "mi tienda",
    "cuanto cuesta",
    "que precio",
    "precio",
    "cuanto sale",
    "cuanto vale",
    "como pagamos",
    "aceptas pago movil",
    "me interesa",
    "pasame el link",
    "pasame el enlace",
    "quiero ver",
    "que incluye",
    "podemos hablar",
)


def _vertical_hook_es(lead: Lead) -> str:
    if lead.vertical == "autopartes":
        return (
            "un buscador web donde el cliente elige su marca/año de vehículo "
            "y pide la cotización del repuesto directo a este WhatsApp"
        )
    if lead.vertical == "ferreteria":
        return (
            "un catálogo web donde sus clientes arman su lista de materiales "
            "y les envían la cotización lista a este WhatsApp"
        )
    if lead.vertical == "restaurante":
        return (
            "un menú digital donde ven los platos y combos y les mandan "
            "el pedido armado directo a este WhatsApp"
        )
    if lead.vertical == "servicios":
        return (
            "una página con sus servicios, precios y agenda rápida de citas "
            "directo a este WhatsApp"
        )
    return (
        "un catálogo web rápido donde el cliente ve lo disponible y escribe "
        "directo a este WhatsApp"
    )


def generate_initial_pitch(lead: Lead, offer_price_usd: int = 35) -> PitchBundle:
    """Draft concise, natural Venezuelan-Spanish outreach messages for human review."""
    city_short = lead.city_label.split(",")[0].strip()
    hook = _vertical_hook_es(lead)

    photo_pitch = (
        f"Hola, buenas. Vi a *{lead.name}* en {city_short} y noté que todavía "
        "no tienen página web. "
        f"Sin compromiso les armé un borrador visual de {hook}. "
        "¿Me permiten enviarles el enlace para que la prueben desde el teléfono?"
    )

    if lead.vercel_url:
        link_pitch = (
            f"Buenas tardes, equipo de *{lead.name}* ({city_short}). "
            f"Aquí tienen la muestra interactiva que les comentaba: {lead.vercel_url}\n\n"
            "Pueden probar los botones y el envío a WhatsApp. Si les gusta cómo queda con "
            f"sus productos reales, se las dejo publicada por pago único de ${offer_price_usd} "
            "(sin mensualidades)."
        )
    else:
        link_pitch = (
            f"Buenas, equipo de *{lead.name}* ({city_short}). "
            f"Les preparé una muestra funcional de {hook}. "
            f"Se la entrego en 24-48h con su nombre y teléfono por pago único promocional "
            f"de ${offer_price_usd} (Pago Móvil, efectivo $ o Zelle). ¿Se las envío?"
        )

    return PitchBundle(
        recommended_with_photo_es=photo_pitch,
        direct_link_pitch_es=link_pitch,
        whatsapp_photo_url=build_whatsapp_link(lead.whatsapp_e164, photo_pitch),
        whatsapp_link_url=build_whatsapp_link(lead.whatsapp_e164, link_pitch),
        offer_price_usd=offer_price_usd,
    )


def _detect_role(clean_text: str) -> tuple[ContactRole, float]:
    for cue in _EMPLOYED_CUES:
        if cue in clean_text:
            return "EMPLEADO", 0.91

    for cue in _MANAGER_CUES:
        if cue in clean_text:
            return "ENCARGADO", 0.88

    for cue in _OWNER_CUES:
        if cue in clean_text:
            return "DUENO", 0.86

    return "DESCONOCIDO", 0.55


def _detect_objection(clean_text: str, offer_price_usd: int) -> tuple[str | None, str]:
    price_words = ("caro", "mucho", "presupuesto", "ahorita no", "luego", "costoso")
    if any(w in clean_text for w in price_words):
        return (
            "objecion_precio",
            f"Si lo prefieren, pueden apartar con 50% al confirmar los cambios y 50% al "
            f"verla en línea; con 2 clientes nuevos se paga sola (${offer_price_usd} pago único).",
        )
    if any(w in clean_text for w in ("instagram", "tiktok", "facebook", "redes")):
        return (
            "ya_tiene_redes",
            "Instagram ayuda a mostrar fotos, pero en un enlace web el cliente ve precios "
            "y arma su pedido en 10 segundos sin estar preguntando uno por uno.",
        )
    if any(w in clean_text for w in ("mensual", "mensualidad", "despues", "cobran")):
        return (
            "miedo_mensualidad",
            f"No hay mensualidades ocultas ni comisiones por venta: son ${offer_price_usd} "
            "una sola vez y les queda funcionando.",
        )
    return None, ""


def analyze_whatsapp_reply(
    lead: Lead,
    reply_text: str,
    offer_price_usd: int = 35,
) -> ReplyAnalyzeResponse:
    """Classify responder role (Dueño/Encargado/Empleado) and draft a natural reply."""
    clean = strip_accents(reply_text).lower()
    role, confidence = _detect_role(clean)
    objection, objection_counter = _detect_objection(clean, offer_price_usd)

    demo_ref = lead.vercel_url or "[pega aquí tu enlace Vercel o adjunta la captura desktop]"
    city_short = lead.city_label.split(",")[0].strip()

    if role == "DUENO":
        reply = (
            f"Excelente, qué gusto saludarle. Aquí tiene la muestra para "
            f"*{lead.name}*: {demo_ref}\n\n"
            "La ajusto con sus artículos, precios y horarios reales y queda publicada "
            f"en 24-48 horas por pago único de ${offer_price_usd} (sin mensualidades, "
            "acepto Pago Móvil, efectivo $ o Zelle). "
            "Primero la ve lista y funcionando antes de pagar el cierre. ¿Qué le parece?"
        )
        tip = (
            "Estás hablando con el decisor. Envía link + captura, enfatiza pago único "
            "sin mensualidades y entrega previa."
        )
        next_step = "Adjunta preview_desktop.png junto al enlace Vercel y cierra entrega."

    elif role == "ENCARGADO":
        reply = (
            f"Perfecto, gracias por atenderme. Te dejo la prueba pensada para "
            f"*{lead.name}* ({city_short}): {demo_ref}\n\n"
            "Para mostrarla a gerencia o al dueño, el resumen rápido es: catálogo y "
            f"pedidos directo a WhatsApp en 48h por ${offer_price_usd} pago único "
            "(sin cuotas). Dime qué te gustaría ajustar primero."
        )
        tip = (
            "El encargado suele querer lucirse con mejoras prácticas sin complicarse. "
            "Dale un resumen fácil de reenviar."
        )
        next_step = (
            "Envía la captura móvil (preview_mobile.png) para que pueda reenviarla en un clic."
        )

    elif role == "EMPLEADO":
        reply = (
            "Muchas gracias por responder tan rápido. ¿Será que le puedes hacer llegar "
            "esta imagen previa y el enlace al encargado o al dueño de "
            f"*{lead.name}*? {demo_ref}\n\n"
            "Es una web rápida que ya dejé armada de muestra para recibir pedidos y "
            "cotizaciones ordenadas por WhatsApp. Si prefieres me dejas el horario en que "
            "suele estar o su número directo. Gracias de antemano."
        )
        tip = (
            "Quien atiende no decide la compra; pedirle con tacto que reenvíe la foto "
            "al dueño funciona mejor que insistirle precios."
        )
        next_step = (
            "Adjunta preview_desktop.png con una frase corta para que la reenvíe."
        )

    else:
        reply = (
            f"¡Hola! Te escribo brevemente sobre *{lead.name}* en {city_short}. "
            f"Les preparé una vista previa de {_vertical_hook_es(lead)}: {demo_ref}\n\n"
            "¿Eres quien maneja las redes o compras del local para enviarte la captura?"
        )
        tip = (
            "Respuesta corta/ambigua: aporta valor mostrando la demo y pregunta "
            "suavemente quién decide."
        )
        next_step = "Cuando responda, vuelve a pegarlo aquí para ajustar el tono exacto."

    if objection_counter and objection:
        reply = f"{reply}\n\nNota: {objection_counter}"

    return ReplyAnalyzeResponse(
        lead_id=lead.id,
        detected_role=role,
        confidence=confidence,
        role_label_es=_ROLE_LABELS_ES[role],
        detected_objection=objection,
        objection_counter_es=objection_counter,
        recommended_reply_es=reply,
        strategy_tip_es=tip,
        next_step_es=next_step,
        whatsapp_reply_url=build_whatsapp_link(lead.whatsapp_e164, reply),
    )


def export_pitch_brief(
    lead: Lead,
    output_path: Path,
    offer_price_usd: int = 35,
    extra_notes: str = "",
) -> Path:
    """Export lead context + demo URLs to data/agency_pitch_brief.json for Antigravity review."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pitches = generate_initial_pitch(lead, offer_price_usd=offer_price_usd)
    payload: dict[str, Any] = {
        "exported_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "offer_price_usd": offer_price_usd,
        "lead": lead.model_dump(),
        "draft_pitches": pitches.model_dump(),
        "extra_notes": extra_notes,
        "instructions_for_antigravity": (
            "Analiza este negocio venezolano, revisa su rubro y rol detectado, y sugiere "
            "mejoras al catálogo del demo o un cierre personalizado para WhatsApp."
        ),
    }
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path
