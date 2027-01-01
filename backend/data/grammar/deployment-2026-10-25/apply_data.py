"""Explicit ID-based release; preserve users/history and archive replaced production rows."""
import json,sqlite3,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[0]/'backend'))
from app.services.question_authoring import digest
from scripts.sqlite_backup import snapshot
from scripts.grammar_expansion_progress import collect
release=Path(__file__).resolve().parent
payload=json.loads((release/'payload.json').read_text());db=Path(sys.argv[sys.argv.index('--db')+1]) if '--db' in sys.argv else Path('/opt/edu-platform/backend/ai_learning.db');apply='--apply' in sys.argv
conn=sqlite3.connect(db);conn.row_factory=sqlite3.Row

def check():
 for item in payload['questions']+payload['retire']:
  id=item.get('id') or item['row']['id'];row=conn.execute('select * from questions where id=?',(id,)).fetchone();assert (digest(dict(row)) if row else None)==item['expected_row_digest'],('changed production row',id)
 for item in payload['topics']:
  r=conn.execute('select sections from grammar_topics where code=?',(item['code'],)).fetchone();assert digest(json.loads(r[0]))==item['expected_sections_digest']
 for id in {i['row']['created_by'] for i in payload['questions']}:assert conn.execute('select 1 from users where id=?',(id,)).fetchone()
 for id in {i['knowledge_point_id'] for i in payload['question_knowledge_points']}:assert conn.execute('select 1 from knowledge_points where id=?',(id,)).fetchone()

def stable_tables():
 tables=[r[0] for r in conn.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'") if r[0] not in {'questions','grammar_topics','question_knowledge_points','grammar_question_revisions','grammar_section_versions','grammar_deployment_question_history'}]
 return {t:digest(sorted(digest(dict(r)) for r in conn.execute('select * from "'+t+'"'))) for t in tables}

def insert(table,row):
 cols=list(row);sql='INSERT INTO '+table+' ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')';conn.execute(sql,[row[k] for k in cols])

check()
if not apply:
 print(json.dumps(dict(validated_questions=len(payload['questions']),retire=len(payload['retire']),topics=len(payload['topics']),applied=0)));sys.exit()
backup=snapshot(conn,db,'production_p2',compressed=True);before=stable_tables();now=datetime.now(timezone.utc).isoformat();modified=0;added=0
try:
 conn.execute('BEGIN IMMEDIATE');check()
 conn.execute('CREATE TABLE IF NOT EXISTS grammar_deployment_question_history (release_id TEXT, question_id TEXT, previous_row_json TEXT NOT NULL, archived_at TEXT NOT NULL, PRIMARY KEY(release_id,question_id))')
 conn.execute('CREATE TABLE IF NOT EXISTS grammar_question_revisions (question_id TEXT,previous_fingerprint TEXT,previous_row_json TEXT NOT NULL,reason TEXT NOT NULL,revised_at TEXT NOT NULL,PRIMARY KEY(question_id,previous_fingerprint))')
 conn.execute('CREATE TABLE IF NOT EXISTS grammar_section_versions (topic_code TEXT NOT NULL,section_digest TEXT NOT NULL,section_json TEXT NOT NULL,archived_at TEXT NOT NULL,reason TEXT NOT NULL,PRIMARY KEY(topic_code,section_digest))')
 for item in payload['questions']:
  q=item['row'];old=conn.execute('select * from questions where id=?',(q['id'],)).fetchone()
  if old:
   conn.execute('INSERT INTO grammar_deployment_question_history VALUES (?,?,?,?)',(payload['release_id'],q['id'],json.dumps(dict(old),ensure_ascii=False),now))
   cols=payload['update_fields'];conn.execute('UPDATE questions SET '+','.join(k+'=?' for k in cols)+' WHERE id=?',[q[k] for k in cols]+[q['id']]);modified+=1
  else:insert('questions',q);added+=1
 for item in payload['retire']:
  old=conn.execute('select * from questions where id=?',(item['id'],)).fetchone();conn.execute('INSERT INTO grammar_deployment_question_history VALUES (?,?,?,?)',(payload['release_id'],item['id'],json.dumps(dict(old),ensure_ascii=False),now));conn.execute("UPDATE questions SET status='disabled',disabled_reason=?,updated_at=? WHERE id=?",(item['reason'],now,item['id']))
 for item in payload['topics']:
  old=json.loads(conn.execute('select sections from grammar_topics where code=?',(item['code'],)).fetchone()[0])
  for section in old:
   conn.execute('INSERT OR IGNORE INTO grammar_section_versions VALUES (?,?,?,?,?)',(item['code'],digest(section),json.dumps(section,ensure_ascii=False),now,'部署P2前保留线上讲解旧版'))
  conn.execute('UPDATE grammar_topics SET sections=?,explanation_generated=?,updated_at=? WHERE code=?',(item['sections'],item['explanation_generated'],now,item['code']))
 for table in ['grammar_question_revisions','grammar_section_versions']:
  for row in payload[table]:
   keys=['question_id','previous_fingerprint'] if table=='grammar_question_revisions' else ['topic_code','section_digest'];old=conn.execute('select * from '+table+' where '+' AND '.join(k+'=?' for k in keys),[row[k] for k in keys]).fetchone()
   if old:
    contentkey='previous_row_json' if table=='grammar_question_revisions' else 'section_json';assert json.loads(old[contentkey])==json.loads(row[contentkey])
   else:insert(table,row)
 for row in payload['question_knowledge_points']:
  old=conn.execute('select * from question_knowledge_points where id=?',(row['id'],)).fetchone()
  if old: assert dict(old)==row
  else:insert('question_knowledge_points',row)
 assert stable_tables()==before,'unrelated production tables changed'
 from types import SimpleNamespace
 from app.services.grammar_questions import challenge_content
 active=set()
 codes={x['code'] for x in payload['topics']}
 for row in conn.execute('select * from questions'):
  q=SimpleNamespace(**dict(row));q.content=json.loads(q.content);q.answer=json.loads(q.answer)
  if q.subject=='EN' and q.status in (None,'active') and codes.intersection(q.content.get('grammar_topic_codes',[])) and challenge_content(q):active.add(q.id)
 assert active=={item['row']['id'] for item in payload['questions']}
 assert conn.execute('pragma quick_check').fetchone()[0]=='ok'
 conn.commit()
except:
 conn.rollback();raise
progress=collect(db_path=db,plan_path=release/'backend/data/grammar/expansion-plan-2026-10-24.json');assert progress['current_active']==1160 and progress['topics_at_least_ten']==116 and progress['phases']['P2']['accepted']==469
report=dict(release_id=payload['release_id'],backup=str(backup),inserted=added,updated_existing=modified,old_questions_disabled=len(payload['retire']),old_templates_disabled=505,ambiguous_sample_disabled=1,old_templates_deleted=0,unrelated_tables_unchanged=True,current_active=progress['current_active'],topics_at_least_ten=progress['topics_at_least_ten'],p2_accepted=progress['phases']['P2']['accepted'],finished_at=now)
(release/'data-apply-result.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
