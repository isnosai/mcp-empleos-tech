"""Arma lo necesario para que la persona postule ella misma, sin inventar nada."""

from __future__ import annotations

from typing import Any

from .fuentes import Vacante
from .indice import encaje
from .textos import requisitos_de

GUIA_AGENTE = [
    "No postules por la persona ni llenes el formulario: dale el enlace y que ella envíe la postulación en el portal de la empresa.",
    "No inventes experiencia, cifras, títulos ni fechas. Si algo del formulario o de los requisitos no está en lo que la persona te contó, pregúntaselo.",
    "Escribe la carta o el mensaje en el idioma de la vacante ({idioma}). Corto: 120 a 200 palabras, tres párrafos (por qué esta empresa, dos logros medibles que conecten con los requisitos, cierre).",
    "Para adaptar el CV, reordena y reformula lo que ya está; no agregues habilidades que la persona no tenga.",
    "Si la vacante pide inglés y la persona no lo ha mencionado, pregunta su nivel antes de escribir en inglés.",
    "Cuando la persona diga que ya postuló, sugiérele guardar la fecha y el enlace para hacer seguimiento en una o dos semanas.",
]


def preparar(v: Vacante, habilidades: list[str] | None, preguntas: list[dict] | None, error_preguntas: str | None,
            anos_persona: int | None = None) -> dict[str, Any]:
    idioma = {"es": "español", "en": "inglés"}.get(v.idioma, "el de la vacante")
    res: dict[str, Any] = {
        "vacante": v.resumen(),
        "postular_en": v.url_postular,
        "requisitos_detectados": requisitos_de(v.descripcion),
        "idioma_de_la_vacante": v.idioma,
        "pide_ingles": v.pide_ingles,
        "anos_experiencia_minimos": v.anos_experiencia,
        "guia_para_el_agente": [g.format(idioma=idioma) for g in GUIA_AGENTE],
    }
    if not v.descripcion:
        res["requisitos_detectados"] = ("No tengo el texto de la vacante (en modo instantánea no se guardan descripciones): "
                                        "los requisitos están en el enlace de la vacante.")
    if habilidades:
        res["encaje"] = encaje(v, habilidades, anos_persona)
    if preguntas is not None:
        res["preguntas_del_formulario"] = preguntas
        res["preguntas_obligatorias"] = sum(1 for p in preguntas if p.get("obligatoria"))
    else:
        res["preguntas_del_formulario"] = (
            "Este portal no publica las preguntas por API: aparecen al abrir el enlace de postulación."
            if v.ats != "greenhouse" else f"No pude leer las preguntas ({error_preguntas}); aparecen al abrir el enlace."
        )
    avisos = []
    if v.contratista:
        avisos.append("El texto menciona contratista o prestación de servicios: en Colombia eso suele significar que la persona paga su seguridad social y no recibe prestaciones. Vale la pena preguntarlo antes de negociar.")
    if v.relevancia == "latam_remoto":
        avisos.append("La vacante es remota para LATAM y no nombra Colombia: confirma en el portal que contratan desde Colombia.")
    if v.dias is not None and v.dias > 60:
        avisos.append(f"Lleva {v.dias} días publicada: puede estar por cerrar o ya cubierta.")
    if avisos:
        res["avisos"] = avisos
    return res
