"""Resumen descriptivo y contrastes pareados por semilla para los CSV de lote."""
import argparse
import csv
from itertools import combinations
from pathlib import Path

import numpy as np


def number(value):
    if str(value).lower() == "true": return 1.0
    if str(value).lower() == "false": return 0.0
    return float(value)


def analizar(paths, salida, metrica="reputacion_final", remuestreos=10_000, semilla=2026):
    rows = []
    for path in paths:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            rows.extend(csv.DictReader(f))
    metrics = ([metrica] if metrica != "todas" else
               [k for k in rows[0] if k not in ("semilla", "politica", "dificultad") and
                k != "dias" and rows[0][k] not in ("", "None")])
    politicas = sorted({r["politica"] for r in rows})
    out = Path(salida); out.mkdir(parents=True, exist_ok=True)
    resumen, contrasts = [], []
    rng = np.random.default_rng(semilla)
    for metric in metrics:
        grupos = {p: {int(r["semilla"]): number(r[metric]) for r in rows if r["politica"] == p and
                      r[metric] not in ("", "None")} for p in politicas}
        if not any(grupos.values()):
            continue
        for politica, values in grupos.items():
            if not values:
                continue
            x = np.array(list(values.values()), dtype=float)
            resumen.append({"politica": politica, "metrica": metric, "n": len(x),
                            "media": x.mean(), "desviacion": x.std(ddof=1) if len(x) > 1 else 0.0,
                            "mediana": np.median(x)})
        for pa, pb in combinations(politicas, 2):
            common = sorted(set(grupos[pa]) & set(grupos[pb]))
            if not common:
                continue
            d = np.array([grupos[pa][s] - grupos[pb][s] for s in common])
            boot = np.mean(d[rng.integers(0, len(d), size=(remuestreos, len(d)))], axis=1)
            low, high = np.quantile(boot, [0.025, 0.975])
            contrasts.append({"politica_a": pa, "politica_b": pb, "metrica": metric,
                              "n_pareado": len(d), "media_diferencia_a_menos_b": d.mean(),
                              "ic95_inferior": low, "ic95_superior": high,
                              "semilla_bootstrap": semilla, "remuestreos": remuestreos})
    with (out / "resumen_politicas.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(resumen[0])); w.writeheader(); w.writerows(resumen)
    with (out / "contrastes_pareados.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(contrasts[0]) if contrasts else
                           ["politica_a", "politica_b", "metrica", "n_pareado", "media_diferencia_a_menos_b", "ic95_inferior", "ic95_superior", "semilla_bootstrap", "remuestreos"])
        w.writeheader(); w.writerows(contrasts)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 5))
    plot_metric = "reputacion_final" if metrica == "todas" else metrica
    plot_groups = {p: {int(r["semilla"]): number(r[plot_metric]) for r in rows if r["politica"] == p} for p in politicas}
    ax.boxplot([[v for v in values.values()] for _, values in sorted(plot_groups.items())],
               tick_labels=[p for p in sorted(plot_groups)])
    ax.set_ylabel(plot_metric); ax.set_title("Distribución por política y réplica")
    fig.tight_layout(); fig.savefig(out / "distribuciones.png", dpi=160); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, max(4, .45 * len(contrasts))))
    if contrasts:
        y = np.arange(len(contrasts)); means = [c["media_diferencia_a_menos_b"] for c in contrasts]
        lo = [c["ic95_inferior"] for c in contrasts]; hi = [c["ic95_superior"] for c in contrasts]
        ax.errorbar(means, y, xerr=[np.array(means)-lo, np.array(hi)-means], fmt="o", capsize=4)
        ax.set_yticks(y, [f'{c["politica_a"]} − {c["politica_b"]} (n={c["n_pareado"]})' for c in contrasts])
    ax.axvline(0, color="black", linewidth=1); ax.set_xlabel(f"Diferencia pareada en {metrica} (IC bootstrap 95%)")
    fig.tight_layout(); fig.savefig(out / "diferencias_pareadas.png", dpi=160); plt.close(fig)
    return resumen, contrasts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", nargs="+", help="Uno o más CSV de experimentos")
    p.add_argument("--salida", default="resultados/estadistica")
    p.add_argument("--metrica", default="todas", help="Métrica única o 'todas'")
    p.add_argument("--remuestreos", type=int, default=10_000)
    p.add_argument("--semilla-bootstrap", type=int, default=2026)
    a = p.parse_args(); analizar(a.csv, a.salida, a.metrica, a.remuestreos, a.semilla_bootstrap)


if __name__ == "__main__":
    main()
