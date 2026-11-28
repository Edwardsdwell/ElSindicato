"""Ejecución reproducible de réplicas con políticas congeladas."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import sys
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "juego" / "src"))
from dies_irae import config as C
from dies_irae.entorno import Simulacion
from dies_irae.pipeline import cargar_modelos
from dies_irae.ciudad import Ciudad
import osmnx as ox


def parse_seeds(value: str) -> list[int]:
    result = []
    for part in value.split(","):
        part = part.strip()
        if "-" in part:
            start, end = map(int, part.split("-", 1))
            if end < start:
                raise argparse.ArgumentTypeError("El rango de semillas debe ser ascendente")
            result.extend(range(start, end + 1))
        else:
            result.append(int(part))
    if not result or len(set(result)) != len(result):
        raise argparse.ArgumentTypeError("Indique semillas únicas, por ejemplo 0-29 o 1,3,8")
    return result


def sha256(paths):
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def dependencies():
    import importlib.metadata as md
    result = {}
    for package in ("numpy", "networkx", "osmnx", "matplotlib", "pytest"):
        try:
            result[package] = md.version(package)
        except md.PackageNotFoundError:
            result[package] = None
    return result


def run(args):
    started = time.perf_counter()
    policies = ("preentrenada", "aleatoria", "conservadora", "economica")
    if args.politica not in policies:
        raise ValueError(f"Política debe ser una de: {', '.join(policies)}")
    if args.dificultad not in C.DIFICULTADES:
        raise ValueError("Dificultad debe ser facil, normal o dificil")
    seeds = parse_seeds(args.semillas)
    models = ROOT / "modelosML" / "preentrenados"
    q_minis, q_transito = cargar_modelos()
    graph_cache = ROOT / ".cache" / "maps" / "la_paz_drive.graphml"
    if graph_cache.is_file():
        city = Ciudad(ox.io.load_graphml(graph_cache))
    else:
        city = Ciudad()
        graph_cache.parent.mkdir(parents=True, exist_ok=True)
        ox.io.save_graphml(city.G, graph_cache)
    out = Path(args.salida)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in seeds:
        sim = Simulacion(semilla=seed, modo="simulacion", Q_minis=q_minis,
                         Q_transito=q_transito, aprende_minis=False, aprende_transito=False,
                         eps_minis=args.epsilon_minis, eps_transito=args.epsilon_transito,
                         bitacora=False, ciudad=city, dificultad=args.dificultad, politica=args.politica)
        sim.correr(args.dias, verbose=False)
        res = sim.resultado()
        denominator = max(1, sim.dia)
        rows.append({
            "semilla": seed, "politica": args.politica, "dificultad": args.dificultad,
            "dias": sim.dia, "reputacion_final": res["rep"],
            "ingreso_medio_minibus_dia": sum(m.ingreso for m in sim.minis) / (5 * denominator),
            "faltas_dia": res["faltas"] / denominator,
            "accidentes_dia": sum(m.accidentes for m in sim.minis) / denominator,
            "arrestos_dia": sim.transito.arrestos / denominator,
            "cuotas_pagadas": sim.cuotas_recaudadas, "deuda": sum(m.deuda_sindicato for m in sim.minis),
            "conductores_sobrevivientes": sum(m.estado in ("activo", "prision") for m in sim.minis),
            "meta_colectiva_alcanzada": res["meta_cumplida"],
            "dia_activacion_transito": sim.transito.dia_activacion,
        })
        print(f"política={args.politica} semilla={seed} días={sim.dia}", flush=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    code_files = list((ROOT / "juego" / "src" / "dies_irae").glob("*.py")) + [ROOT / "experimentos" / "lote.py"]
    model_files = list(models.glob("*.npy")) + [models / "metadata.json"]
    metadata = {"fecha_utc": datetime.now(timezone.utc).isoformat(), "python": platform.python_version(),
                "hardware": {"procesador": platform.processor(), "nucleos_logicos": os.cpu_count(),
                             "sistema": platform.platform()},
                "duracion_total_segundos": round(time.perf_counter() - started, 3),
                "dependencias": dependencies(), "hash_codigo_sha256": sha256(code_files),
                "hash_modelos_sha256": sha256(model_files), "argumentos": vars(args),
                "semillas": seeds, "filas": len(rows), "csv": out.name,
                "politicas_congeladas": True}
    out.with_suffix(".json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"CSV={out}\nMETADATOS={out.with_suffix('.json')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--semillas", default="0-29")
    parser.add_argument("--dias", type=int, default=365)
    parser.add_argument("--dificultad", default="normal")
    parser.add_argument("--politica", default="preentrenada")
    parser.add_argument("--epsilon-minis", type=float, default=0.02)
    parser.add_argument("--epsilon-transito", type=float, default=0.0)
    parser.add_argument("--salida", default="resultados/lote.csv")
    args = parser.parse_args()
    if args.dias < 1 or args.epsilon_minis < 0 or args.epsilon_transito < 0:
        parser.error("días debe ser positivo y epsilon no negativo")
    run(args)


if __name__ == "__main__":
    main()
