"""Identify notebook cells on Clew's recorded path to an output file."""

from __future__ import annotations

import json
from pathlib import Path


def trace_file(path: str | Path) -> dict:
    """Return the recorded cells and files behind the current version of path."""
    from scitex_clew import get_db, hash_file, prune

    target = str(Path(path).resolve(strict=True))
    graph = prune(target)
    current_hash = hash_file(target)
    recorded_hash = graph.file_hashes.get(target)
    # Clew releases before full SHA-256 storage recorded the first 32 digits.
    if not graph.runs or recorded_hash not in (current_hash, current_hash[:32]):
        raise ValueError("No Clew run produced the current contents of this file.")

    db = get_db()
    cells = []
    other_runs = []
    for session_id in graph.runs:
        run = db.get_run(session_id)
        payload = run.get("metadata") if run else None
        try:
            metadata = json.loads(payload) if isinstance(payload, str) else payload
        except ValueError:
            metadata = None
        notebook = metadata.get("notebook_path") if isinstance(metadata, dict) else None
        if not notebook or metadata.get("cell_index") is None:
            other_runs.append(session_id)
            continue
        cells.append(
            {
                "notebook": notebook,
                "execution_count": metadata.get("execution_count"),
                "cell_index": metadata["cell_index"],
                "cell_id": metadata.get("cell_id"),
                "session_id": session_id,
                "status": run.get("status"),
                "reads": graph.run_inputs.get(session_id, []),
                "writes": graph.run_outputs.get(session_id, []),
            }
        )
    if not cells:
        raise ValueError(
            "Clew found provenance for this file, but no recorded notebook cells."
        )
    return {"file": target, "cells": cells, "other_runs": other_runs}
