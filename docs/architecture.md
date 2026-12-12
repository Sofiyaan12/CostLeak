# Architecture

Browser (React, TypeScript, ECharts) → local FastAPI → ingestion and schema mapping → full engine or adaptive review → dashboard.

The full engine validates transactions, runs four detectors, reconciles overlapping exposure, generates evidence and investigation cases. Adaptive review profiles source rows, computes eligible summaries and independent screening candidates without fabricating missing fields. The two paths are not yet a single engine. SQLite-backed persistent workflow writes are limited to the demo; adaptive review state is browser-managed. Export review records before closing a session. No remote service is required for analysis.
