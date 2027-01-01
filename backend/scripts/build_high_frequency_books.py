"""生成独立高频词书草稿。构建依赖：wordfreq==3.1.1；不写数据库。"""
import sqlite3,json,re,copy,hashlib
from pathlib import Path
from wordfreq import zipf_frequency
root=Path(__file__).resolve().parents[2]; db=sqlite3.connect(root/'backend/ai_learning.db');db.row_factory=sqlite3.Row
if (root/'docs/vocab-series/02-books/high-frequency/publication.json').exists():
 raise SystemExit('本系列已发布；请建立新版本，不覆盖已确认工件。')
fields=('phonics','pos_info','phrases','sentences','word_family','confusion_pairs','word_parts','tags');pool={}
for r in db.execute("select e.*,s.key as origin from vocab_entries e join vocab_series_chapters ch on ch.id=e.chapter_id join vocab_series_catalog s on s.id=ch.series_id where s.key in ('primary','junior','ket') and e.status='published' and e.type='word'"):
 d=dict(r);w=d['word'].strip().lower()
 if not re.fullmatch('[a-z]{2,9}',w):continue
 for k in fields:d[k]=json.loads(d[k]) if isinstance(d[k],str) else d[k]
 if not all(d.get(k) for k in ('phonetic','meaning','pos_info','phrases','sentences')):continue
 if not all(s.get('en') and s.get('zh') for s in d['sentences']):continue
 f=zipf_frequency(w,'en')
 if f<4:continue
 q=len(d['pos_info'])*2+min(len(d['phrases']),4)+min(len(d['sentences']),4)
 if w not in pool or q>pool[w]['quality']:pool[w]=dict(d,freq=f,quality=q)
irregular=set('one two said says does done come some love give have were was are who whose what where there their could would should enough through thought bought brought eight eye once people friend women woman busy build blood flood great break steak laugh read'.split())
def ease(w):return len(w)+6*(w in irregular)+2*bool(re.search('tion|sion|ough|eigh|augh|[^aeiou]{4}',w))+max(0,len(re.findall('[aeiouy]+',w))-1)
exclude=set('tax law thus due data media social staff code report service press total within among rather whether however though least cause single local actually cent risk link port fuel boss fight wife market price course term post main order field series race land'.split())
preferred=set('cat dog fish bird rabbit horse sheep cow pig duck hen pet apple banana orange pear lemon peach grape fruit bread milk egg rice meat soup cake cheese water juice tea food meal lunch dinner breakfast salt sugar sweet potato tomato carrot onion bean pea salad hungry thirsty kitchen plate cup glass bowl spoon fork knife cook wash clean eat drink home house room bed desk chair table door window floor wall garden tree flower grass leaf sun moon star sky rain snow wind cloud hot cold warm cool wet dry red blue green yellow black white pink brown grey purple colour school teacher student class lesson book pen pencil paper ruler bag read write draw spell learn study play game ball toy doll kite bike boat bus car train plane ride drive walk run jump swim sing song music dance happy sad angry tired sick ill well good bad nice kind big small tall short long new old young fast slow easy hard family mother father sister brother baby child friend boy girl man woman people person head hair eye ear nose mouth tooth teeth hand arm leg foot feet face body shirt dress skirt coat shoe sock hat wear shop buy money day week month year today night morning evening time clock watch hour minute second monday tuesday friday saturday sunday summer winter spring autumn park beach sea river hill mountain farm zoo animal bear lion tiger monkey elephant school help need want like love get take give put make come go see look hear listen say tell ask answer open close sit stand sleep wake stop start bring carry find keep leave turn use can must should will may before after under over near far left right between behind inside outside always often never again together'.split())
for w in exclude:pool.pop(w,None)
rank=sorted(pool,key=lambda w:(-(pool[w]['freq']-.07*ease(w)+.8*(w in preferred)),w))[:500]
assert len(rank)==500,(len(rank),len(pool))
first=sorted(rank,key=lambda w:(ease(w),-pool[w]['freq'],w))[:150];remaining=set(rank)-set(first)
second=sorted(remaining,key=lambda w:(-(pool[w]['freq']-.08*ease(w)),w))[:150]
third=sorted(remaining-set(second),key=lambda w:(ease(w),-pool[w]['freq'],w))
books=[('frequency-start','高频词·轻松起步',first,'green'),('frequency-daily','高频词·日常表达',second,'amber'),('frequency-reading','高频词·阅读常用',third,'blue')];audit=[]
for bi,(key,name,words,theme) in enumerate(books):
 base=root/'docs/vocab-series/02-books'/key
 for sub in ('02-plan','03-content','04-import','05-qa'):(base/sub).mkdir(parents=True,exist_ok=True)
 chapters=[]
 for start in range(0,len(words),25):
  code=f'unit-{start//25+1:02}';batch=f'{key}-{code}-v1';entries=[]
  for n,w in enumerate(words[start:start+25],1):
   src=pool[w];e={k:copy.deepcopy(src[k]) for k in ('word','type','phonetic','meaning','memory_tip')+fields}
   e.update(chapter_code=code,sort_order=n,source_ref=f'HF:{key}:{w}',difficulty=bi+1);e['tags']=list(dict.fromkeys((e['tags'] or [])+['高频优先']));entries.append(e)
   audit.append(dict(book=name,word=w,zipf=src['freq'],spelling_score=ease(w),source_series=src['origin'],source_entry_id=src['id']))
  block=json.dumps(entries,ensure_ascii=False,indent=2);digest=hashlib.sha256(block.encode()).hexdigest();md=f'{batch}.md';fence=chr(96)*3
  (base/'03-content'/md).write_text(f'# {name} · 第{start//25+1}组\n\n> 状态: draft\n> 词书: {key}  分册: {code}  批次: {batch}\n> 内容版本: v1.0\n\n每组25词。按通用英语词频和拼写难度筛选，完整复用已有词条；未逐词进行人工审定。\n\n{fence}json\n{block}\n{fence}\n')
  payload=dict(series_key=key,chapter_code=code,batch_id=batch,content_version='v1.0',approved_at='pending',content_hash=digest,source_file=md,entries=entries)
  (base/'04-import'/f'{batch}.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
  chapters.append(dict(code=code,name=f'第{start//25+1}组 · {len(entries)}词',sort_order=start//25+1,difficulty=bi+1,word_count=len(entries)))
 manifest=dict(series_key=key,name=name,description='优先学习日常常用、用途广的英语词汇，每组25词。',icon='📗',cover_theme=theme,sort_order=10+bi,source_type='normalized',content_version='v1.0',source=dict(name='现有词书完整词条＋wordfreq通用英语词频筛选',version='v1.0'),chapters=chapters)
 (base/'02-plan'/'series-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
base=root/'docs/vocab-series/02-books/high-frequency/02-plan';base.mkdir(parents=True,exist_ok=True)
(base/'selection-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
(base/'wordlist.md').write_text('# 高频词500词清单\n\n'+'\n\n'.join('## '+name+'（'+str(len(words))+'词）\n\n'+', '.join(words) for _,name,words,_ in books))
print('candidates',len(pool),'selected',len(audit),'unique',len({x['word'] for x in audit}));print((base/'wordlist.md').read_text()[:2100])
