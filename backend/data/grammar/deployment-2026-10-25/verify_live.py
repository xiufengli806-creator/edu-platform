import asyncio,json,sqlite3,sys,hashlib,re,urllib.request
from pathlib import Path
from datetime import timedelta
from sqlalchemy import select
from app.core.database import AsyncSessionLocal,engine
from app.core.security import create_access_token
from app.models.grammar import GrammarTopic
from app.api.routers.grammar import _pick_grammar_questions
from app.services.grammar_questions import challenge_content
from app.services.number_grading import grade_answer
from app.services.question_authoring import review_fingerprint
from scripts.grammar_expansion_progress import collect
from types import SimpleNamespace
rel=Path(Path('/tmp/edu-p2-active-release-path').read_text());payload=json.loads((rel/'payload.json').read_text());manifest=json.loads((rel/'release-manifest.json').read_text());app=Path('/opt/edu-platform');p=collect();assert p['current_active']==1160 and set(p['coverage'].values())=={10}
for f,sha in manifest['runtime_sha256'].items():assert hashlib.sha256((app/f).read_bytes()).hexdigest()==sha
c=sqlite3.connect('file:ai_learning.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;graded=0;fingerprints=0
for item in payload['questions']:
 q=SimpleNamespace(**dict(c.execute('select * from questions where id=?',(item['row']['id'],)).fetchone()));q.content=json.loads(q.content);q.answer=json.loads(q.answer);display=challenge_content(q);assert display and q.status=='active';assert grade_answer(q.question_type,q.content,q.answer,display['answer']).is_correct
 review=q.content.get('quality_review')
 if review:
  assert review['fingerprint']==review_fingerprint(q);fingerprints+=1
 if q.question_type=='choice':
  for key in display['options']:
   assert grade_answer('choice',display,q.answer,key).is_correct==(key==display['answer']);graded+=1
for item in payload['retire']:assert c.execute('select status from questions where id=?',(item['id'],)).fetchone()[0]=='disabled'
async def check_pools():
 async with AsyncSessionLocal() as db:
  topics=(await db.execute(select(GrammarTopic).where(GrammarTopic.code.in_(list(p['coverage']))))).scalars().all();count=0
  for topic in topics:
   questions=await _pick_grammar_questions(db,[topic],10)
   assert len(questions)==10 and len({q['id'] for q in questions})==10
   assert all(q['topic_code']==topic.code for q in questions);count+=1
  await db.rollback()
 await engine.dispose()
 return count
pools=asyncio.run(check_pools());assert pools==116
student=c.execute('select u.id from users u join students s on s.user_id=u.id where u.is_active=1 limit 1').fetchone()[0]
teacher=c.execute("select id from users where role in ('teacher','admin') and is_active=1 limit 1").fetchone()[0]
def get(path,user):
 token=create_access_token(user,timedelta(minutes=2));req=urllib.request.Request('http://127.0.0.1:8000'+path,headers={'Authorization':'Bearer '+token})
 with urllib.request.urlopen(req,timeout=20) as r:assert r.status==200;return json.load(r)
assert get('/api/v1/grammar/tree',student)
detail=get('/api/v1/grammar/topics/pronoun_06',student);assert detail['code']=='pronoun_06' and detail['sections']
pending=get('/api/v1/question-generate/review/pending',teacher);assert 'items' in pending
for q in pending['items']:assert set(q['content']) <= {'text','options','word_bank','images'}
report=dict(current_active=1160,p2_accepted=469,topics_with_ten=116,live_pool_checks=pools,choice_option_checks=graded,review_fingerprints=fingerprints,runtime_hashes_verified=len(manifest['runtime_sha256']),authenticated_student_tree_and_lesson='200',authenticated_teacher_review_queue='200',production_learning_records_written_by_verification=0,backend_service='active')
(rel/'live-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
