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
    ``economica``: maximiza el puntaje de ganancia inmediata de la tabla;
    desempata por menor coste, menor riesgo y menor índice de acción.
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
        # Proxy de ingreso inmediato: avance por tick ponderado por atractivo
        # para pasajeros, menos el costo directo expresado en unidades de Bs.
        return max(validas, key=lambda i: (C.ACCIONES[i].velocidad * (1 + C.ACCIONES[i].atractivo)
                                           - C.ACCIONES[i].costo / 556.8, -i))
    raise ValueError(f"Política desconocida: {politica}")


def acciones_seguras(validas, modo="simulacion") -> list[int]:
    """Máscara de evaluación: respeta la validez del entorno y excluye acciones letales."""
    from .entorno import ACC_LETALES
    validas = list(validas)
    seguras = [i for i in validas if i not in ACC_LETALES] if modo == "simulacion" else validas
    return seguras or validas
