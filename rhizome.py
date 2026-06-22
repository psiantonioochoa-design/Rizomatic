#!/usr/bin/env python3
"""
Rhizomatic text analysis without external dependencies.

The script turns a collection of text fragments into a non-hierarchical
co-occurrence network of concepts. It exports nodes, edges, communities,
a short summary, and a self-contained HTML map.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


TOKEN_RE = re.compile(
    r"[A-Za-z0-9_\-\u00c0-\u017f]{3,}",
    flags=re.UNICODE,
)

DEFAULT_STOPWORDS = {
    "a",
    "al",
    "algo",
    "algunas",
    "algunos",
    "ante",
    "antes",
    "aqui",
    "aqu\u00ed",
    "asi",
    "as\u00ed",
    "cada",
    "como",
    "c\u00f3mo",
    "con",
    "contra",
    "cual",
    "cu\u00e1l",
    "cuando",
    "cu\u00e1ndo",
    "de",
    "del",
    "desde",
    "donde",
    "d\u00f3nde",
    "dos",
    "el",
    "\u00e9l",
    "ella",
    "ellas",
    "ellos",
    "en",
    "entre",
    "era",
    "eran",
    "eres",
    "es",
    "esa",
    "ese",
    "eso",
    "esta",
    "est\u00e1",
    "estan",
    "est\u00e1n",
    "estar",
    "este",
    "esto",
    "estos",
    "fue",
    "han",
    "hay",
    "la",
    "las",
    "le",
    "les",
    "lo",
    "los",
    "mas",
    "m\u00e1s",
    "me",
    "mi",
    "m\u00ed",
    "mis",
    "muy",
    "no",
    "nos",
    "nosotras",
    "nosotros",
    "o",
    "para",
    "pero",
    "por",
    "porque",
    "que",
    "qu\u00e9",
    "se",
    "ser",
    "si",
    "s\u00ed",
    "sin",
    "sobre",
    "son",
    "su",
    "sus",
    "tambien",
    "tambi\u00e9n",
    "te",
    "tener",
    "tiene",
    "tu",
    "t\u00fa",
    "tus",
    "un",
    "una",
    "uno",
    "unos",
    "y",
    "ya",
    "yo",
    "the",
    "and",
    "for",
    "from",
    "that",
    "this",
    "with",
    "you",
    "your",
    "are",
    "was",
    "were",
    "not",
    "but",
    "can",
    "have",
    "has",
    "had",
}


@dataclass(frozen=True)
class Document:
    doc_id: str
    text: str
    metadata: dict[str, str]


def normalize_token(token: str) -> str:
    return token.lower().strip("_-")


def tokenize(text: str, stopwords: set[str], min_length: int) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(text):
        token = normalize_token(match.group(0))
        if len(token) < min_length:
            continue
        if token in stopwords:
            continue
        if token.isdigit():
            continue
        tokens.append(token)
    return tokens


def split_text_file(text: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    return parts or [text.strip()]


def choose_text_column(fieldnames: list[str]) -> str:
    candidates = [
        "text",
        "texto",
        "content",
        "contenido",
        "body",
        "fragmento",
        "transcript",
        "nota",
        "notes",
    ]
    lowered = {field.lower(): field for field in fieldnames}
    for candidate in candidates:
        if candidate in lowered:
            return lowered[candidate]
    return fieldnames[0]


def load_documents(
    input_path: Path,
    text_column: str | None,
    id_column: str | None,
) -> list[Document]:
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError("The CSV file does not have a header row.")
            text_key = text_column or choose_text_column(reader.fieldnames)
            if text_key not in reader.fieldnames:
                raise ValueError(f"Column '{text_key}' was not found in the CSV.")
            if id_column and id_column not in reader.fieldnames:
                raise ValueError(f"Column '{id_column}' was not found in the CSV.")

            docs: list[Document] = []
            for index, row in enumerate(reader, start=1):
                text = (row.get(text_key) or "").strip()
                if not text:
                    continue
                doc_id = row.get(id_column or "") or row.get("id") or str(index)
                metadata = {key: value for key, value in row.items() if key != text_key}
                docs.append(Document(str(doc_id), text, metadata))
            return docs

    if suffix in {".txt", ".md"}:
        raw = input_path.read_text(encoding="utf-8")
        parts = split_text_file(raw)
        return [
            Document(f"fragment_{index}", part, {})
            for index, part in enumerate(parts, start=1)
        ]

    raise ValueError("Use a .csv, .txt, or .md input file.")


def load_stopwords(path: Path | None) -> set[str]:
    stopwords = set(DEFAULT_STOPWORDS)
    if path:
        extra = path.read_text(encoding="utf-8").splitlines()
        stopwords.update(
            normalize_token(line)
            for line in extra
            if line.strip() and not line.strip().startswith("#")
        )
    return stopwords


def top_terms(term_frequency: Counter[str], min_count: int, max_terms: int) -> set[str]:
    allowed = [
        (term, count)
        for term, count in term_frequency.items()
        if count >= min_count
    ]
    allowed.sort(key=lambda item: (-item[1], item[0]))
    if max_terms > 0:
        allowed = allowed[:max_terms]
    return {term for term, _count in allowed}


def update_edges_from_window(
    tokens: list[str],
    kept_terms: set[str],
    window_size: int,
    doc_id: str,
    edge_weights: Counter[tuple[str, str]],
    edge_docs: dict[tuple[str, str], set[str]],
) -> None:
    filtered = [token for token in tokens if token in kept_terms]
    for index, source in enumerate(filtered):
        end = min(index + window_size + 1, len(filtered))
        for target in filtered[index + 1 : end]:
            if source == target:
                continue
            edge = tuple(sorted((source, target)))
            edge_weights[edge] += 1
            edge_docs[edge].add(doc_id)


def build_network(
    docs: list[Document],
    stopwords: set[str],
    min_count: int,
    min_length: int,
    max_terms: int,
    window_size: int,
    min_edge_weight: int,
) -> tuple[list[dict], list[dict], dict[str, list[str]]]:
    doc_tokens: dict[str, list[str]] = {}
    term_frequency: Counter[str] = Counter()
    doc_frequency: Counter[str] = Counter()

    for doc in docs:
        tokens = tokenize(doc.text, stopwords, min_length)
        doc_tokens[doc.doc_id] = tokens
        term_frequency.update(tokens)
        doc_frequency.update(set(tokens))

    kept_terms = top_terms(term_frequency, min_count, max_terms)
    edge_weights: Counter[tuple[str, str]] = Counter()
    edge_docs: dict[tuple[str, str], set[str]] = defaultdict(set)

    for doc in docs:
        update_edges_from_window(
            doc_tokens[doc.doc_id],
            kept_terms,
            window_size,
            doc.doc_id,
            edge_weights,
            edge_docs,
        )

    filtered_edges = {
        edge: weight
        for edge, weight in edge_weights.items()
        if weight >= min_edge_weight
    }

    degree: Counter[str] = Counter()
    strength: Counter[str] = Counter()
    for (source, target), weight in filtered_edges.items():
        degree[source] += 1
        degree[target] += 1
        strength[source] += weight
        strength[target] += weight

    nodes = []
    for term in sorted(kept_terms, key=lambda item: (-term_frequency[item], item)):
        nodes.append(
            {
                "id": term,
                "label": term,
                "frequency": term_frequency[term],
                "document_count": doc_frequency[term],
                "degree": degree[term],
                "strength": strength[term],
            }
        )

    edges = []
    for (source, target), weight in sorted(
        filtered_edges.items(),
        key=lambda item: (-item[1], item[0][0], item[0][1]),
    ):
        docs_for_edge = sorted(edge_docs[(source, target)])
        edges.append(
            {
                "source": source,
                "target": target,
                "weight": weight,
                "document_count": len(docs_for_edge),
                "documents": ";".join(docs_for_edge[:12]),
            }
        )

    adjacency: dict[str, list[str]] = {node["id"]: [] for node in nodes}
    for edge in edges:
        adjacency[edge["source"]].append(edge["target"])
        adjacency[edge["target"]].append(edge["source"])

    return nodes, edges, adjacency


def weighted_adjacency(nodes: list[dict], edges: list[dict]) -> dict[str, dict[str, int]]:
    adjacency: dict[str, dict[str, int]] = {node["id"]: {} for node in nodes}
    for edge in edges:
        source = edge["source"]
        target = edge["target"]
        weight = int(edge["weight"])
        adjacency[source][target] = weight
        adjacency[target][source] = weight
    return adjacency


def detect_communities(nodes: list[dict], edges: list[dict]) -> dict[str, int]:
    adjacency = weighted_adjacency(nodes, edges)
    strength = {node["id"]: node["strength"] for node in nodes}
    labels = {node["id"]: node["id"] for node in nodes}
    order = sorted(labels, key=lambda term: (-strength.get(term, 0), term))

    for _iteration in range(50):
        changed = False
        for node in order:
            scores: Counter[str] = Counter()
            for neighbor, weight in adjacency[node].items():
                scores[labels[neighbor]] += weight
            if not scores:
                continue
            best_score = max(scores.values())
            winners = sorted(label for label, score in scores.items() if score == best_score)
            best_label = winners[0]
            if labels[node] != best_label:
                labels[node] = best_label
                changed = True
        if not changed:
            break

    grouped: dict[str, list[str]] = defaultdict(list)
    for node, label in labels.items():
        grouped[label].append(node)

    ordered_groups = sorted(
        grouped.values(),
        key=lambda group: (-len(group), min(group)),
    )
    community_ids: dict[str, int] = {}
    for community_id, group in enumerate(ordered_groups, start=1):
        for node in group:
            community_ids[node] = community_id
    return community_ids


def connected_components(nodes: list[dict], edges: list[dict]) -> list[list[str]]:
    adjacency = {node["id"]: set() for node in nodes}
    for edge in edges:
        adjacency[edge["source"]].add(edge["target"])
        adjacency[edge["target"]].add(edge["source"])

    seen: set[str] = set()
    components: list[list[str]] = []
    for node in sorted(adjacency):
        if node in seen:
            continue
        stack = [node]
        component: list[str] = []
        seen.add(node)
        while stack:
            current = stack.pop()
            component.append(current)
            for neighbor in sorted(adjacency[current]):
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        components.append(sorted(component))
    components.sort(key=lambda group: (-len(group), group[0]))
    return components


def enrich_nodes_with_communities(nodes: list[dict], community_ids: dict[str, int]) -> None:
    for node in nodes:
        node["community"] = community_ids.get(node["id"], 0)


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def community_rows(nodes: list[dict]) -> list[dict]:
    grouped: dict[int, list[dict]] = defaultdict(list)
    for node in nodes:
        grouped[int(node.get("community", 0))].append(node)

    rows = []
    for community_id, group in sorted(grouped.items()):
        terms = sorted(group, key=lambda node: (-node["strength"], -node["frequency"], node["id"]))
        rows.append(
            {
                "community": community_id,
                "size": len(group),
                "total_strength": sum(int(node["strength"]) for node in group),
                "top_terms": ", ".join(node["id"] for node in terms[:20]),
            }
        )
    rows.sort(key=lambda row: (-row["size"], row["community"]))
    return rows


def write_summary(
    path: Path,
    docs: list[Document],
    nodes: list[dict],
    edges: list[dict],
    communities: list[dict],
    components: list[list[str]],
    args: argparse.Namespace,
) -> None:
    possible_edges = max(len(nodes) * (len(nodes) - 1) / 2, 1)
    density = len(edges) / possible_edges
    strongest = sorted(nodes, key=lambda node: (-node["strength"], -node["frequency"], node["id"]))
    frequent = sorted(nodes, key=lambda node: (-node["frequency"], node["id"]))

    lines = [
        "# Rhizomatic analysis summary",
        "",
        f"- Documents: {len(docs)}",
        f"- Terms: {len(nodes)}",
        f"- Edges: {len(edges)}",
        f"- Communities: {len(communities)}",
        f"- Connected components: {len(components)}",
        f"- Graph density: {density:.4f}",
        f"- Window size: {args.window}",
        f"- Minimum term count: {args.min_count}",
        f"- Minimum edge weight: {args.min_edge_weight}",
        "",
        "## Strongest connectors",
        "",
    ]
    for node in strongest[:15]:
        lines.append(
            f"- {node['id']}: strength={node['strength']}, "
            f"degree={node['degree']}, frequency={node['frequency']}"
        )

    lines.extend(["", "## Most frequent terms", ""])
    for node in frequent[:15]:
        lines.append(
            f"- {node['id']}: frequency={node['frequency']}, "
            f"documents={node['document_count']}"
        )

    lines.extend(["", "## Communities", ""])
    for row in communities:
        lines.append(
            f"- Community {row['community']} ({row['size']} terms): {row['top_terms']}"
        )

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def scale(value: float, in_min: float, in_max: float, out_min: float, out_max: float) -> float:
    if in_max <= in_min:
        return (out_min + out_max) / 2
    ratio = (value - in_min) / (in_max - in_min)
    return out_min + ratio * (out_max - out_min)


def write_html(path: Path, nodes: list[dict], edges: list[dict], title: str) -> None:
    max_frequency = max((node["frequency"] for node in nodes), default=1)
    max_weight = max((edge["weight"] for edge in edges), default=1)
    html_nodes = []
    for index, node in enumerate(nodes):
        angle = (2 * math.pi * index) / max(len(nodes), 1)
        html_nodes.append(
            {
                **node,
                "radius": scale(math.sqrt(node["frequency"]), 1, math.sqrt(max_frequency), 5, 22),
                "x": 500 + 280 * math.cos(angle),
                "y": 360 + 260 * math.sin(angle),
            }
        )

    payload = {
        "nodes": html_nodes,
        "edges": edges,
        "maxWeight": max_weight,
        "title": title,
    }
    data = json.dumps(payload, ensure_ascii=False)
    escaped_title = html.escape(title)
    template = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{escaped_title}</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f6f2;
      --ink: #191a1c;
      --muted: #666a73;
      --line: #d7d2c8;
      --panel: #ffffff;
      --accent: #136f63;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 16px 20px;
      border-bottom: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.84);
      position: sticky;
      top: 0;
      z-index: 2;
      backdrop-filter: blur(12px);
    }}
    h1 {{
      font-size: 18px;
      line-height: 1.2;
      margin: 0;
      font-weight: 750;
    }}
    .controls {{
      display: flex;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    label {{
      color: var(--muted);
      font-size: 13px;
      display: inline-flex;
      align-items: center;
      gap: 7px;
    }}
    input[type="search"] {{
      width: min(280px, 48vw);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 9px 10px;
      font: inherit;
      background: var(--panel);
      color: var(--ink);
    }}
    input[type="range"] {{ width: 140px; }}
    main {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 300px;
      min-height: calc(100vh - 68px);
    }}
    canvas {{
      display: block;
      width: 100%;
      height: calc(100vh - 68px);
      background: var(--bg);
      cursor: grab;
    }}
    aside {{
      border-left: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.74);
      padding: 18px;
      overflow: auto;
      max-height: calc(100vh - 68px);
    }}
    .metric {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      padding: 10px 0;
      border-bottom: 1px solid var(--line);
      font-size: 14px;
    }}
    .metric span:first-child {{ color: var(--muted); }}
    .term-list {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 14px;
    }}
    button {{
      border: 1px solid var(--line);
      border-radius: 999px;
      background: var(--panel);
      color: var(--ink);
      padding: 7px 10px;
      font: inherit;
      font-size: 12px;
      cursor: pointer;
    }}
    button:hover {{ border-color: var(--accent); }}
    .hint {{
      margin-top: 18px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.5;
    }}
    @media (max-width: 840px) {{
      header {{ align-items: flex-start; flex-direction: column; }}
      main {{ grid-template-columns: 1fr; }}
      canvas {{ height: 62vh; }}
      aside {{
        border-left: 0;
        border-top: 1px solid var(--line);
        max-height: none;
      }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>{escaped_title}</h1>
    <div class="controls">
      <input id="search" type="search" placeholder="Buscar termino" />
      <label>Peso minimo <input id="weight" type="range" min="1" max="{max_weight}" value="1" /></label>
      <button id="reset" type="button">Reiniciar</button>
    </div>
  </header>
  <main>
    <canvas id="map"></canvas>
    <aside>
      <div class="metric"><span>Terminos</span><strong id="nodeCount"></strong></div>
      <div class="metric"><span>Conexiones visibles</span><strong id="edgeCount"></strong></div>
      <div class="metric"><span>Comunidades</span><strong id="communityCount"></strong></div>
      <div class="metric"><span>Seleccion</span><strong id="selection">-</strong></div>
      <div class="term-list" id="terms"></div>
      <p class="hint">Arrastra un nodo para explorar. Usa la busqueda para iluminar conceptos y el control de peso para despejar conexiones debiles.</p>
    </aside>
  </main>
  <script>
    const graph = {data};
    const canvas = document.getElementById("map");
    const ctx = canvas.getContext("2d");
    const search = document.getElementById("search");
    const weight = document.getElementById("weight");
    const reset = document.getElementById("reset");
    const nodeCount = document.getElementById("nodeCount");
    const edgeCount = document.getElementById("edgeCount");
    const communityCount = document.getElementById("communityCount");
    const selection = document.getElementById("selection");
    const terms = document.getElementById("terms");

    const palette = [
      "#136f63", "#c44536", "#26547c", "#9b5de5", "#f4a261",
      "#2a9d8f", "#d62828", "#577590", "#6d597a", "#0081a7"
    ];
    const nodeById = new Map(graph.nodes.map(node => [node.id, node]));
    let visibleEdges = graph.edges.slice();
    let hover = null;
    let dragged = null;
    let pointer = {{x: 0, y: 0}};

    for (const node of graph.nodes) {{
      node.vx = 0;
      node.vy = 0;
      node.baseX = node.x;
      node.baseY = node.y;
    }}

    function resize() {{
      const rect = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.max(320, Math.floor(rect.width * dpr));
      canvas.height = Math.max(320, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }}

    function resetLayout() {{
      const rect = canvas.getBoundingClientRect();
      const centerX = rect.width / 2;
      const centerY = rect.height / 2;
      const radius = Math.max(120, Math.min(rect.width, rect.height) * 0.38);
      graph.nodes.forEach((node, index) => {{
        const angle = (Math.PI * 2 * index) / Math.max(graph.nodes.length, 1);
        node.x = centerX + radius * Math.cos(angle);
        node.y = centerY + radius * Math.sin(angle);
        node.vx = 0;
        node.vy = 0;
      }});
    }}

    function updateVisibleEdges() {{
      const minWeight = Number(weight.value || 1);
      visibleEdges = graph.edges.filter(edge => edge.weight >= minWeight);
      edgeCount.textContent = String(visibleEdges.length);
    }}

    function applyForces() {{
      const rect = canvas.getBoundingClientRect();
      const centerX = rect.width / 2;
      const centerY = rect.height / 2;

      for (let i = 0; i < graph.nodes.length; i++) {{
        const a = graph.nodes[i];
        for (let j = i + 1; j < graph.nodes.length; j++) {{
          const b = graph.nodes[j];
          const dx = a.x - b.x;
          const dy = a.y - b.y;
          const distanceSq = Math.max(dx * dx + dy * dy, 80);
          const force = 900 / distanceSq;
          const distance = Math.sqrt(distanceSq);
          const fx = (dx / distance) * force;
          const fy = (dy / distance) * force;
          a.vx += fx;
          a.vy += fy;
          b.vx -= fx;
          b.vy -= fy;
        }}
      }}

      for (const edge of visibleEdges) {{
        const source = nodeById.get(edge.source);
        const target = nodeById.get(edge.target);
        if (!source || !target) continue;
        const dx = target.x - source.x;
        const dy = target.y - source.y;
        const distance = Math.max(Math.sqrt(dx * dx + dy * dy), 1);
        const desired = 96 + Math.max(0, 14 - edge.weight);
        const force = (distance - desired) * 0.0008 * Math.sqrt(edge.weight);
        const fx = dx * force;
        const fy = dy * force;
        source.vx += fx;
        source.vy += fy;
        target.vx -= fx;
        target.vy -= fy;
      }}

      for (const node of graph.nodes) {{
        if (node === dragged) continue;
        node.vx += (centerX - node.x) * 0.0008;
        node.vy += (centerY - node.y) * 0.0008;
        node.vx *= 0.82;
        node.vy *= 0.82;
        node.x += node.vx;
        node.y += node.vy;
      }}
    }}

    function draw() {{
      const rect = canvas.getBoundingClientRect();
      ctx.clearRect(0, 0, rect.width, rect.height);
      const query = search.value.trim().toLowerCase();

      for (const edge of visibleEdges) {{
        const source = nodeById.get(edge.source);
        const target = nodeById.get(edge.target);
        if (!source || !target) continue;
        const active = hover && (hover.id === source.id || hover.id === target.id);
        ctx.beginPath();
        ctx.moveTo(source.x, source.y);
        ctx.lineTo(target.x, target.y);
        ctx.lineWidth = Math.min(7, 0.6 + Math.sqrt(edge.weight));
        ctx.strokeStyle = active ? "rgba(19, 111, 99, 0.62)" : "rgba(55, 58, 64, 0.16)";
        ctx.stroke();
      }}

      for (const node of graph.nodes) {{
        const matches = query && node.id.includes(query);
        const related = hover && visibleEdges.some(edge =>
          (edge.source === hover.id && edge.target === node.id) ||
          (edge.target === hover.id && edge.source === node.id)
        );
        const color = palette[(node.community - 1 + palette.length) % palette.length];
        ctx.beginPath();
        ctx.arc(node.x, node.y, node.radius + (matches ? 5 : 0), 0, Math.PI * 2);
        ctx.fillStyle = matches || node === hover || related ? color : color + "cc";
        ctx.fill();
        ctx.lineWidth = node === hover ? 3 : 1;
        ctx.strokeStyle = matches ? "#191a1c" : "rgba(255,255,255,0.92)";
        ctx.stroke();

        if (node.radius > 10 || matches || node === hover) {{
          ctx.font = `${{matches ? 700 : 600}} 12px system-ui, sans-serif`;
          ctx.fillStyle = "#191a1c";
          ctx.textAlign = "center";
          ctx.fillText(node.label, node.x, node.y - node.radius - 8);
        }}
      }}
    }}

    function tick() {{
      applyForces();
      draw();
      requestAnimationFrame(tick);
    }}

    function nodeAt(x, y) {{
      let found = null;
      for (const node of graph.nodes) {{
        const dx = x - node.x;
        const dy = y - node.y;
        if (Math.sqrt(dx * dx + dy * dy) <= node.radius + 7) found = node;
      }}
      return found;
    }}

    function updateSelection(node) {{
      if (!node) {{
        selection.textContent = "-";
        return;
      }}
      selection.textContent = `${{node.label}} · f=${{node.frequency}} · k=${{node.degree}}`;
    }}

    canvas.addEventListener("pointermove", event => {{
      const rect = canvas.getBoundingClientRect();
      pointer = {{x: event.clientX - rect.left, y: event.clientY - rect.top}};
      if (dragged) {{
        dragged.x = pointer.x;
        dragged.y = pointer.y;
        dragged.vx = 0;
        dragged.vy = 0;
      }}
      hover = nodeAt(pointer.x, pointer.y);
      updateSelection(hover);
    }});
    canvas.addEventListener("pointerdown", event => {{
      const rect = canvas.getBoundingClientRect();
      dragged = nodeAt(event.clientX - rect.left, event.clientY - rect.top);
      canvas.setPointerCapture(event.pointerId);
    }});
    canvas.addEventListener("pointerup", event => {{
      dragged = null;
      canvas.releasePointerCapture(event.pointerId);
    }});
    canvas.addEventListener("pointerleave", () => {{
      hover = null;
      dragged = null;
      updateSelection(null);
    }});

    search.addEventListener("input", draw);
    weight.addEventListener("input", () => {{
      updateVisibleEdges();
      draw();
    }});
    reset.addEventListener("click", resetLayout);
    window.addEventListener("resize", () => {{
      resize();
      resetLayout();
    }});

    nodeCount.textContent = String(graph.nodes.length);
    communityCount.textContent = String(new Set(graph.nodes.map(node => node.community)).size);
    terms.innerHTML = graph.nodes
      .slice()
      .sort((a, b) => b.strength - a.strength || b.frequency - a.frequency || a.id.localeCompare(b.id))
      .slice(0, 28)
      .map(node => `<button type="button" data-term="${{node.id}}">${{node.label}}</button>`)
      .join("");
    terms.addEventListener("click", event => {{
      const term = event.target.dataset.term;
      if (term) {{
        search.value = term;
        draw();
      }}
    }});

    resize();
    resetLayout();
    updateVisibleEdges();
    tick();
  </script>
</body>
</html>
"""
    path.write_text(template, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a rhizomatic concept network from text fragments.",
    )
    parser.add_argument("input", type=Path, help="CSV, TXT, or Markdown input file.")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("rhizome_output"),
        help="Output directory.",
    )
    parser.add_argument(
        "--text-column",
        default=None,
        help="CSV column containing the text. Auto-detected when omitted.",
    )
    parser.add_argument(
        "--id-column",
        default=None,
        help="Optional CSV column with document ids.",
    )
    parser.add_argument(
        "--stopwords",
        type=Path,
        default=None,
        help="Optional newline-separated stopword file.",
    )
    parser.add_argument(
        "--min-count",
        type=int,
        default=2,
        help="Minimum total occurrences for a term to enter the graph.",
    )
    parser.add_argument(
        "--min-length",
        type=int,
        default=3,
        help="Minimum token length.",
    )
    parser.add_argument(
        "--max-terms",
        type=int,
        default=160,
        help="Maximum number of terms. Use 0 for no cap.",
    )
    parser.add_argument(
        "--window",
        type=int,
        default=8,
        help="Sliding co-occurrence window in tokens.",
    )
    parser.add_argument(
        "--min-edge-weight",
        type=int,
        default=1,
        help="Minimum co-occurrence weight for exported edges.",
    )
    parser.add_argument(
        "--title",
        default="Mapa rizomatico",
        help="Title for the HTML map.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=7,
        help="Random seed reserved for reproducible extensions.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    random.seed(args.seed)

    docs = load_documents(args.input, args.text_column, args.id_column)
    if not docs:
        raise SystemExit("No text fragments were found.")

    stopwords = load_stopwords(args.stopwords)
    nodes, edges, _adjacency = build_network(
        docs=docs,
        stopwords=stopwords,
        min_count=args.min_count,
        min_length=args.min_length,
        max_terms=args.max_terms,
        window_size=args.window,
        min_edge_weight=args.min_edge_weight,
    )
    if not nodes:
        raise SystemExit(
            "No terms passed the filters. Try lowering --min-count or --min-length."
        )
    community_ids = detect_communities(nodes, edges)
    enrich_nodes_with_communities(nodes, community_ids)
    communities = community_rows(nodes)
    components = connected_components(nodes, edges)

    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(
        args.output / "nodes.csv",
        nodes,
        ["id", "label", "community", "frequency", "document_count", "degree", "strength"],
    )
    write_csv(
        args.output / "edges.csv",
        edges,
        ["source", "target", "weight", "document_count", "documents"],
    )
    write_csv(
        args.output / "communities.csv",
        communities,
        ["community", "size", "total_strength", "top_terms"],
    )
    write_summary(
        args.output / "summary.md",
        docs,
        nodes,
        edges,
        communities,
        components,
        args,
    )
    write_html(args.output / "rhizome_map.html", nodes, edges, args.title)

    print(f"Documents: {len(docs)}")
    print(f"Terms: {len(nodes)}")
    print(f"Edges: {len(edges)}")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
