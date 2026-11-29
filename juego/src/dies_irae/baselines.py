"""Políticas de referencia auditables que respetan la máscara del entorno."""
from __future__ import annotations

import numpy as np

from . import config as C


def elegir_accion(politica: str, mini, validas, rng: np.random.Generator) -> int:
    """Selecciona una acción válida.

    ``aleatoria``: muestrea uniformemente todas las acciones de la máscara.
    ``conservadora``: recarga con combustible bajo cuando la máscara lo permite;
    en otro caso prioriza cumplir ruta, obedecer normas, respetar semáforos,
    ceder el paso y conducir normal, en ese orden; evita toda acción criminal.
    ``economica``: maximiza una proxy explícita de pasajeros por combustible,
    resta riesgo y coste directo, reposta bajo el 45 % y excluye acciones letales.
    La máscara del entorno siempre tiene precedencia, incluso para combustible
    agotado, persecución, prisión y acciones letales.
    """
    validas = list(validas)
    if not validas:
        raise ValueError("La máscara de seguridad no contiene acciones")
    if politica == "aleatoria":
        return int(rng.choice(validas))
    if politica == "conservadora":
        recarga = C.INDICE_ACCION["cargar_combustible"]
        if recarga in validas and mini.combustible <= 0.10 * 80:
            return recarga
        prioridades = ("cumplir_ruta", "obedecer_normas", "respetar_semaforos",
                       "ceder_paso", "conducir_normal", "cargar_combustible", "terminar_turno")
        for nombre in prioridades:
            idx = C.INDICE_ACCION[nombre]
            if idx in validas:
                return idx
        return min(validas, key=lambda i: (C.ACCIONES[i].riesgo, C.ACCIONES[i].penalizacion, i))
    if politica == "economica":
        no_letales = [i for i in validas if i not in {
            C.INDICE_ACCION["estrellar_unidad"], C.INDICE_ACCION["atropellar_pasajero"]
        }]
        validas = no_letales or validas
        recarga = C.INDICE_ACCION["cargar_combustible"]
        if recarga in validas and mini.combustible <= 0.45 * 80:
            return recarga
        def puntaje(i):
            accion = C.ACCIONES[i]
            # Captación proporcional a velocidad^0.6 y atractivo; consumo aproximado
            # proporcional a velocidad. Las penalizaciones están en unidades de
            # índice de decisión y se declaran como parte de esta heurística.
            if accion.velocidad <= 0:
                return (-accion.costo / 100.0, -i)
            captacion = accion.velocidad ** 0.6 * max(0.1, 1 + accion.atractivo) ** 0.6
            combustible = accion.velocidad * (1 + 0.12 * max(0.0, accion.velocidad - 1.0))
            indice = (captacion / combustible - 20 * max(0.0, accion.riesgo)
                      + 2 * max(0.0, -accion.riesgo) - 0.25 * accion.buscado
                      - accion.costo / 100.0)
            return (indice, -i)
        return max(validas, key=puntaje)
    raise ValueError(f"Política desconocida: {politica}")


def acciones_seguras(validas, modo="simulacion") -> list[int]:
    """Máscara de evaluación: respeta la validez del entorno y excluye acciones letales."""
    from .entorno import ACC_LETALES
    validas = list(validas)
    seguras = [i for i in validas if i not in ACC_LETALES] if modo == "simulacion" else validas
    return seguras or validas
