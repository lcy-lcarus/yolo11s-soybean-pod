# -*- coding: utf-8 -*-
"""Resolve a data.yaml ``path:`` against the repository root.

Ultralytics resolves a *relative* ``path:`` under its global datasets directory
(``~/.config/Ultralytics/datasets`` by default), not under this project.  The
configs in ``configs/`` therefore use repository-relative paths such as
``data/yolo``; this helper writes a sibling YAML with the absolute path into
``.cache/resolved_*.yaml`` and returns it, so the checked-in configs stay
portable across machines.
"""
from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"


def resolve_data_yaml(path: str | Path) -> Path:
    """Return a YAML whose ``path`` is absolute (or the original file)."""
    p = Path(path)
    if not p.is_absolute():
        candidate = (ROOT / p).resolve()
        p = candidate if candidate.exists() else (Path.cwd() / p).resolve()
    if not p.exists():
        return p

    cfg = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    data_dir = cfg.get("path")
    if not data_dir:
        return p

    data_path = Path(str(data_dir))
    if data_path.is_absolute():
        return p

    # Repo-relative path: ``data/yolo`` -> ``<repo>/data/yolo``.
    cfg["path"] = (ROOT / data_path).resolve().as_posix()
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"resolved_{p.stem}.yaml"
    out.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out
