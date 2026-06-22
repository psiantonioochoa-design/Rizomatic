# Rhizomatic Analysis

Herramienta ligera para crear mapas rizomaticos desde textos. Toma fragmentos,
extrae terminos relevantes, calcula co-ocurrencias, detecta comunidades y
exporta una red explorable en HTML.

El enfoque no busca una jerarquia unica. Sirve para observar conexiones,
vecindades conceptuales, intensidades, derivas y zonas de cruce entre temas.

## Que genera

- `nodes.csv`: terminos con frecuencia, grado, fuerza y comunidad.
- `edges.csv`: conexiones entre terminos por co-ocurrencia.
- `communities.csv`: grupos conceptuales detectados por propagacion de etiquetas.
- `summary.md`: resumen rapido de conectores, terminos frecuentes y comunidades.
- `rhizome_map.html`: mapa autocontenido para explorar en el navegador.

## Uso rapido

Requiere Python 3.10 o superior. No usa dependencias externas.

```bash
python3 rhizome.py examples/textos.csv --text-column texto --id-column id -o results
```

Abre despues:

```bash
open results/rhizome_map.html
```

En Linux:

```bash
xdg-open results/rhizome_map.html
```

## Entrada

Puedes usar `.csv`, `.txt` o `.md`.

Para CSV, incluye una columna de texto:

```csv
id,texto
1,"El archivo conecta memoria, cuerpo y territorio."
2,"La comunidad crea rutas de cuidado y aprendizaje."
```

Para TXT o Markdown, separa fragmentos con una linea en blanco.

## Opciones utiles

```bash
python3 rhizome.py data.csv \
  --text-column texto \
  --id-column id \
  --min-count 2 \
  --window 8 \
  --max-terms 160 \
  --min-edge-weight 1 \
  -o results
```

- `--min-count`: minimo de apariciones para incluir un termino.
- `--window`: distancia maxima entre palabras para contar co-ocurrencia.
- `--max-terms`: limite de terminos en la red. Usa `0` para no limitar.
- `--min-edge-weight`: filtra conexiones debiles.
- `--stopwords`: archivo `.txt` con palabras a ignorar, una por linea.

## Como leer el mapa

- `frequency`: cuantas veces aparece un termino.
- `degree`: con cuantos terminos se conecta.
- `strength`: intensidad total de sus conexiones.
- `community`: zona conceptual detectada por patrones de conexion.

Los nodos con mucha fuerza suelen ser buenos puntos de entrada. Las conexiones
de alto peso muestran vecindades conceptuales recurrentes. Las comunidades no
son categorias cerradas: son agrupaciones provisorias para explorar.

## Ejemplo incluido

```bash
python3 rhizome.py examples/textos.csv --text-column texto --id-column id -o example_results
```

## Licencia

MIT. Puedes adaptar el codigo, citarlo o mezclarlo con otros flujos de analisis.
