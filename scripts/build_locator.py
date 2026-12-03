"""Render "you are here" maps: the compact architecture diagram with one or
more components highlighted. Output: images/generated/map-<name>.svg

Highlight uses a thick border, a filled box and a ▶ marker, so it does not
depend on colour (see images/src/_style.txt).
"""
from pathlib import Path

import graphviz

NODES = {  # id: label
    "apps": "Applications",
    "ext": "Extensions",
    "ui": "Shell UI\\n(GJS + St)",
    "mutter": "Mutter",
    "clutter": "Clutter + Cogl",
    "kms": "DRM/KMS",
    "input": "libinput",
    "logind": "logind",
}
VARIANTS = {  # file name -> highlighted node ids
    "mutter": {"mutter"},
    "shell": {"ui"},
    "frame": {"mutter", "clutter", "kms"},
    "input": {"input", "mutter"},
    "extensions": {"ext"},
}


def dot(highlight):
    def node(i):
        on = i in highlight
        label = ("▶ " if on else "") + NODES[i]
        extra = ('fillcolor="#312e81", color="#a5b4fc", penwidth=4' if on
                 else 'fillcolor="#1e293b", color="#94a3b8", penwidth=1.3')
        return f'    {i} [label="{label}", {extra}];'

    n = {i: node(i) for i in NODES}
    return f'''digraph map {{
  graph [bgcolor=transparent, rankdir=TB, compound=true, nodesep=0.35, ranksep=0.45, pad=0.15,
         fontname="Cantarell,Helvetica,Arial", fontsize=20, fontcolor="#e2e8f0"];
  node  [shape=box, style="rounded,filled", fontcolor="#e2e8f0",
         fontname="Cantarell,Helvetica,Arial", fontsize=22, margin="0.25,0.14"];
  edge  [color="#cbd5e1", penwidth=1.6, fontcolor="#e2e8f0",
         fontname="Cantarell,Helvetica,Arial", fontsize=18, arrowsize=0.8];

  subgraph cluster_clients {{
    label="Clients"; style="rounded,dashed"; color="#cbd5e1"; penwidth=1.6; fontcolor="#e2e8f0";
{n["apps"]}
  }}
  subgraph cluster_shell {{
    label="gnome-shell process"; style="rounded"; color="#7dd3fc"; penwidth=2; fontcolor="#7dd3fc";
{n["ext"]}
{n["ui"]}
{n["mutter"]}
{n["clutter"]}
    ext -> ui -> mutter -> clutter;
  }}
  subgraph cluster_sys {{
    label="Kernel and system"; style="rounded,dashed"; color="#cbd5e1"; penwidth=1.6; fontcolor="#e2e8f0";
{n["kms"]}
{n["input"]}
{n["logind"]}
    {{rank=same; kms; input; logind}}
  }}
  apps -> mutter [label=" Wayland"];
  clutter -> kms;
  mutter -> input [dir=back];
  mutter -> logind;
}}
'''


def build(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for name, hl in VARIANTS.items():
        graphviz.Source(dot(hl), format="svg").render(
            filename=f"map-{name}", directory=str(out), cleanup=True)
        print(f"rendered map-{name}")
