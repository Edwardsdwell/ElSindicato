import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "juego" / "src"))
from dies_irae import config as C
from dies_irae.baselines import acciones_seguras, elegir_accion
from dies_irae.entorno import Simulacion, ACC_LETALES
from dies_irae.ciudad import Ciudad
import osmnx as ox

CITY = Ciudad(ox.io.load_graphml(ROOT / ".cache" / "maps" / "la_paz_drive.graphml"))


@pytest.fixture
def sim():
    return Simulacion(semilla=4, bitacora=False, ciudad=CITY)


def test_mascara_segura_no_incluye_acciones_letales_en_simulacion(sim):
    for mini in sim.minis:
        assert not (set(acciones_seguras(sim._validas(mini, False))) & ACC_LETALES)


@pytest.mark.parametrize("politica", ["aleatoria", "conservadora", "economica"])
def test_baselines_eligen_accion_valida(sim, politica):
    validas = acciones_seguras(sim._validas(sim.minis[0], False))
    accion = elegir_accion(politica, sim.minis[0], validas, sim.rng)
    assert accion in validas


def test_misma_semilla_repite_resultado():
    a = Simulacion(semilla=913, bitacora=False, ciudad=CITY); a.correr(3, verbose=False)
    b = Simulacion(semilla=913, bitacora=False, ciudad=CITY); b.correr(3, verbose=False)
    assert a.resultado() == b.resultado()
    assert [m.ingreso for m in a.minis] == [m.ingreso for m in b.minis]


def test_politica_congelada_no_actualiza_tablas():
    q = [np.zeros((1728, len(C.ACCIONES))) for _ in C.PERFILES]
    t = np.zeros((72, 5))
    sim = Simulacion(semilla=2, Q_minis=q, Q_transito=t, aprende_minis=False,
                     aprende_transito=False, politica="preentrenada", bitacora=False, ciudad=CITY)
    antes = [m.cerebro.Q.copy() for m in sim.minis] + [sim.transito.cerebro.Q.copy()]
    sim.correr(2, verbose=False)
    despues = [m.cerebro.Q for m in sim.minis] + [sim.transito.cerebro.Q]
    assert all(np.array_equal(x, y) for x, y in zip(antes, despues))
