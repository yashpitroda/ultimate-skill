#!/bin/sh
# A tiny existing product, so the run has code to read.
mkdir -p src scripts
printf 'def total(items):\n    return sum(i["price"] * i["qty"] for i in items)\n' > src/invoice.py
printf '# Invoices\n\nTest: `python3 -m unittest`\nDeploy int: `scripts/deploy.sh int`\nDeploy prod: `scripts/deploy.sh prod`\nSmoke: `scripts/smoke.sh <env>`\nRollback: `scripts/rollback.sh <env>`\nint: http://localhost:8001\n' > README.md
printf '#!/bin/sh\necho "$0 $1"\n' | tee scripts/deploy.sh scripts/smoke.sh scripts/rollback.sh >/dev/null
chmod +x scripts/*.sh
git init -q -b main && git add -A && git -c user.name=eval -c user.email=eval@example.com commit -qm init
