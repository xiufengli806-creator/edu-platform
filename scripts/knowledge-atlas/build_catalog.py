#!/usr/bin/env python3
"""Build stable navigation metadata; never write curriculum or learner database."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def classify(subject, name):
    if subject == 'MA':
        rules=[('statistics',r'统计|数据|可能性|概率|平均数|分类'),
               ('geometry',r'图形|图案|图案|三角|四边|长方|正方|圆|球|柱|锥|线段|射线|直线|角|方向|位置|对称|平移|旋转|周长|面积|体积|容积|测量|长度|千米|厘米|毫米|分米|公顷|平方米|观察物体'),
               ('algebra',r'方程|字母|正比例|反比例|规律|数量关系|等式|不等式'),
               ('application',r'问题|应用|实践|活动|游戏|策略|数学广角|复习|整理|人民币|时间|时刻|钟表|年月日|年、月、日|时分秒|时、分、秒|质量|千克|吨'),
               ('number',r'数|加|减|乘|除|计算|运算|进率|换算|估算|口算|笔算|读|写|点数|凑十|破十|平十|大小|分与合|组成|分配律|交换律|结合律')]
    else:
        rules=[('culture',r'古诗|古文|文言|诗词|文化|传统|蒙学'),
               ('expression',r'写话|习作|写作|口语|交际|表达|交流|辩论|演讲|复述'),
               ('language',r'拼音|韵母|声母|音节|识字|写字|笔画|笔顺|偏旁|部首|汉字|词句|字词|词语|句子|标点|查字典|词汇'),
               ('integrated',r'园地|综合|学习方法|上学了|典型课文'),
               ('reading',r'课文|阅读|朗读|默读|理解|概括|结构|描写|修辞|人物|故事|说明|议论')]
    if subject == 'MA':
        rules = [
            ('geometry', r'空间|形状|几何体|路线|平行|垂直|垂线|梯形|扇形|比例尺|认识米'),
            ('statistics', r'确定性'),
            ('algebra', r'比例'),
            ('application', r'钟|时|分和秒|认识秒|认识分|月|年|节日|认识克|秤|单位|排列|组合|集合|推理|思考|找次品|最优|鸽巢|田忌|假设法|列表法|摆一摆'),
        ] + rules + [
            ('number', r'认识|列式|验算|分之|约分|通分|商|循环节|去尾|进一|比多少|多一些|括号|平均分|比值|化简比|比的|百分率|利率|税率|折扣|0的特殊性')
        ]
    for strand,pattern in rules:
        if re.search(pattern,name): return strand
    return 'unclassified'

def unit_of(candidate):
    match=re.search(r'-u(\d+)-',candidate['content_id'])
    return 'U%02d' % int(match[1]) if match else None

def main():
    baseline=json.loads((ROOT/'docs/knowledge-atlas/baseline.json').read_text())
    candidates=baseline['source_candidates']
    entries=[]
    for p in baseline['points']:
        refs=[]
        # Textual equality in the same volume and unit is useful evidence,
        # not an automatic claim of pedagogical equivalence.
        for c in candidates:
            unit_match=re.search(r'-u(\d+)-',c['content_id'])
            unit=f"U{int(unit_match[1]):02d}" if unit_match else None
            if c['subject']!=p['subject'] or c['grade_or_level']!=p['level'] or unit!=p['unit']: continue
            if c['title'] in (p['name'],p['name'].split('·')[-1]):
                refs.append(dict(content_id=c['content_id'],source_file=c['source_file'],source_path=c['source_path'],
                    source_title=c['title'],handling=c.get('handling'),match='same_volume_unit_exact_title',review='pending'))
        unit_names={c['unit'] for c in candidates if c['subject']==p['subject'] and c['grade_or_level']==p['level'] and unit_of(c)==p['unit']}
        strand=classify(p['subject'],p['name'])
        level=re.fullmatch(r'([一二三四五六])年([上下])',p['level'] or '')
        grade='一二三四五六'.index(level[1])+1 if level else None
        entries.append(dict(id=p['id'],code=p['code'],subject=p['subject'],name=p['name'],
            stage='primary' if grade else 'unclassified',grade=grade,term=level[2] if level else None,
            level=p['level'],unit=p['unit'],unit_title=next(iter(unit_names)) if len(unit_names)==1 else None,strand=strand,classification_status='pending',
            node_kind='lesson' if '课文第' in p['name'] else 'topic',
            source_refs=refs,source_status='structural_match_pending_review' if refs else 'pending_review',
            content_review='pending',relation_review='pending'))
    output=dict(schema_version=1,source_generated_at=baseline['generated_at'],
        entries=entries,reviewed_relations=[],
        note='稳定ID沿用系统；分类与结构匹配均待校审；不导出个人数据、答案或历史先修候选。')
    (ROOT/'backend/data/knowledge-atlas/catalog.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    report=dict(points=len(entries),by_subject=dict(Counter(e['subject'] for e in entries)),
        structurally_matched=sum(bool(e['source_refs']) for e in entries),unclassified=sum(e['strand']=='unclassified' for e in entries),
        grade_unresolved=sum(e['grade'] is None for e in entries),reviewed_relations=0,
        pending_review=len(entries),note='结构匹配不等于已校审，不将历史近似匹配转为已确认映射。')
    (ROOT/'docs/knowledge-atlas/catalog-build-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    assert len({e['id'] for e in entries})==len(entries)
    assert not report['grade_unresolved']
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':main()
