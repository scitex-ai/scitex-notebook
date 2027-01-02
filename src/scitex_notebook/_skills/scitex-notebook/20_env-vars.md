---
description: |
  [TOPIC] Environment variables
  [DETAILS] Notebook tracking, configuration and the Clew store.
tags: [scitex-notebook-env-vars]
---

# Environment variables

| Variable | Purpose |
|---|---|
| `SCITEX_NOTEBOOK_PATH` | Path of the notebook for a dedicated Jupyter kernel. Set it before loading the extension when notebook-path discovery is unavailable. |
| `SCITEX_NOTEBOOK_CONFIG` | Notebook configuration path used by the SciTeX configuration chain. |
| `SCITEX_STORE_DSN` | Clew store connection used by the kernel and the trace command. Set the same value in both environments when configuring the store explicitly. |
