#!/bin/bash
set -Eeuo pipefail
APP=/opt/edu-platform
REL="$APP/deployments/grammar-p2-20261025-$(date +%H%M%S)"
mkdir -p "$REL"
printf '%s' "$REL" > /tmp/edu-p2-active-release-path
printf '0f2f582ad13d4ab440d44d275f14a8aea6ab252407870134a4ddfeb942d88352  /tmp/edu-p2-release-final.tgz\n' | sha256sum -c -
tar xzf /tmp/edu-p2-release-final.tgz -C "$REL"
cd "$APP"
backend/venv/bin/python "$REL/apply_data.py"
backend/venv/bin/python - "$REL" <<'PY'
import json,sys,tarfile
from pathlib import Path
release=Path(sys.argv[1]);m=json.loads((release/'release-manifest.json').read_text());files=m['backend_sources']+m['frontend_sources']
with tarfile.open(release/'rollback-code.tar','w') as t:
 for f in files:
  if Path(f).is_file():t.add(f,arcname=f)
print('rollback code saved')
PY
CHANGED=0
FRONT_SWAPPED=0
rollback() {
 code=$?
 trap - ERR
 if [ "$CHANGED" = 1 ]; then
  systemctl stop edu-backend || true
  cd "$APP"
  backend/venv/bin/python - "$REL/rollback.db" <<'PY'
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as src,sqlite3.connect('/opt/edu-platform/backend/ai_learning.db') as dst:src.backup(dst)
print('database rollback restored')
PY
  tar xf "$REL/rollback-code.tar" -C "$APP"
  if [ "$FRONT_SWAPPED" = 1 ]; then
   mv "$APP/frontend/dist" "$REL/failed-dist"
   mv "$REL/rollback-dist" "$APP/frontend/dist"
  fi
  systemctl start edu-backend || true
 fi
 echo "Deployment failed; rollback attempted; release $REL"
 exit "$code"
}
trap rollback ERR
systemctl stop edu-backend
backend/venv/bin/python - "$REL/rollback.db" <<'PY'
import sqlite3,sys
with sqlite3.connect('file:backend/ai_learning.db?mode=ro',uri=True) as src,sqlite3.connect(sys.argv[1]) as dst:
 src.backup(dst)
 assert dst.execute('pragma quick_check').fetchone()[0]=='ok'
print('production rollback database saved')
PY
CHANGED=1
backend/venv/bin/python "$REL/apply_data.py" --apply
backend/venv/bin/python - "$REL" <<'PY'
import sys,json,shutil,hashlib
from pathlib import Path
release=Path(sys.argv[1]);app=Path('/opt/edu-platform');m=json.loads((release/'release-manifest.json').read_text())
for f in m['backend_sources']+m['frontend_sources']:
 dest=app/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(release/f,dest)
 assert hashlib.sha256(dest.read_bytes()).hexdigest()==m['runtime_sha256'][f]
for d in ['backend/scripts','backend/data/grammar']:shutil.copytree(release/d,app/d,dirs_exist_ok=True)
print('runtime source hashes verified')
PY
cd "$APP/backend"
PYTHONDONTWRITEBYTECODE=1 venv/bin/python -c 'import app.main; print("application imports passed")'
cd "$APP"
mv "$APP/frontend/dist" "$REL/rollback-dist"
mv "$REL/frontend/dist" "$APP/frontend/dist"
FRONT_SWAPPED=1
nginx -t
systemctl start edu-backend
READY=0
for i in $(seq 1 40); do
 if curl -fsS --max-time 2 http://127.0.0.1:8000/docs >/dev/null 2>&1; then READY=1; break; fi
 sleep 1
done
if [ "$READY" != 1 ]; then echo 'backend readiness failed'; false; fi
systemctl reload nginx
curl -fsS --max-time 10 http://127.0.0.1/ >/dev/null
systemctl is-active edu-backend
CHANGED=0
trap - ERR
printf 'activated %s\n' "$REL"
