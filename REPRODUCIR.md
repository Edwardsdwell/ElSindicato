# Reproducir experimentos

Entorno de referencia: Python 3.13.2; instalar desde la raíz del clon. Las versiones de las
dependencias están fijadas en `requirements-experimentacion.txt`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-experimentacion.txt
```

El repositorio incluye las seis tablas preentrenadas congeladas. Ejecuta 30
semillas para cada política, en el mismo entorno de 365 días:

```powershell
foreach ($politica in @('preentrenada','aleatoria','conservadora','economica')) {
  .\.venv\Scripts\python.exe experimentos\lote.py --semillas 0-29 --dias 365 --dificultad normal --politica $politica --salida "resultados\$politica.csv"
}
```

Cada CSV tiene un JSON adyacente con hashes SHA-256, argumentos, fecha UTC,
Python, versiones instaladas, procesador reportado por el sistema, núcleos
lógicos y duración de la ejecución. El mapa vial se construye con el grafo del
proyecto; la primera ejecución puede requerir Internet para obtener OSM.

Analiza métricas y diferencias pareadas por semilla (bootstrap con 10.000
remuestreos, semilla 2026):

```powershell
.\.venv\Scripts\python.exe experimentos\estadistica.py resultados\preentrenada.csv resultados\aleatoria.csv resultados\conservadora.csv resultados\economica.csv --salida resultados\estadistica --metrica reputacion_final
```

Las tablas y gráficos quedan en `resultados/estadistica/`; los CSV y JSON de
réplicas en `resultados/`. Para los controles automáticos: `python -m pytest`.
