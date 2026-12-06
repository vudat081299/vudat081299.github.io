#!/bin/sh
set -eu

superset db upgrade

superset fab create-admin \
  --username "${SUPERSET_ADMIN_USER:-admin}" \
  --firstname "EPL" \
  --lastname "Admin" \
  --email "${SUPERSET_ADMIN_EMAIL:-admin@local.dev}" \
  --password "${SUPERSET_ADMIN_PASS}" || true

superset init

# Load every version-controlled dashboard bundle (bi/superset/<area>/<bundle>/metadata.yaml).
# Datasets, charts and dashboards are overwritten from Git on every start; the database entry is created once.
python3 - "${SUPERSET_ADMIN_USER:-admin}" /app/bi_exports/*/*/metadata.yaml <<'EOF' || echo "WARN: dashboard bundle import failed" >&2
import sys
from pathlib import Path

import yaml
from flask import g
from superset.app import create_app

with create_app().app_context():
    from superset import security_manager
    from superset.commands.chart.importers.v1 import ImportChartsCommand
    from superset.commands.dashboard.importers.v1 import ImportDashboardsCommand
    from superset.commands.dataset.importers.v1 import ImportDatasetsCommand

    g.user = security_manager.find_user(username=sys.argv[1])
    for root in (Path(m).parent for m in sys.argv[2:] if Path(m).is_file()):
        contents = {str(p.relative_to(root)): p.read_text(encoding="utf-8") for p in root.rglob("*.yaml")}
        meta = yaml.safe_load(contents["metadata.yaml"])
        # The dashboard importer never overwrites its charts and datasets, so import each level itself.
        for command, model in ((ImportDatasetsCommand, "SqlaTable"), (ImportChartsCommand, "Slice"),
                               (ImportDashboardsCommand, "Dashboard")):
            contents["metadata.yaml"] = yaml.safe_dump({**meta, "type": model})
            command(contents, overwrite=True).run()
        print(f"imported dashboard bundle {root}")
EOF

exec gunicorn \
  --bind "0.0.0.0:8088" \
  --workers 2 \
  --threads 4 \
  --timeout 120 \
  "superset.app:create_app()"
