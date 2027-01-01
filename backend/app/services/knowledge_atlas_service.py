"""Live atlas projection. Navigation metadata is separate from learner state."""
import json
import re
import hashlib
from pathlib import Path
from typing import Optional

from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_point import KnowledgePoint
from app.models.explanation import KnowledgeExplanation
from app.models.question import Question, QuestionKnowledgePoint
from app.models.student import Student
from app.models.cognition import KnowledgePointMastery
from app.models.submission import AnswerItem, Submission

DATA = Path(__file__).resolve().parents[2] / 'data' / 'knowledge-atlas'
PRACTICE_TYPES = ('choice', 'judgment', 'fill_blank')
PERFORMANCE_SOURCES = (
    'atlas:zh-performance-review', 'atlas:zh-oral-performance-review',
    'atlas:ma-construction-review', 'atlas:ma-exam-counterpart',
    'atlas:en-capability-practice', 'atlas:en-oral-performance-review',
)
SENIOR_LEVELS = frozenset({
    '必修上', '必修下', '选择性必修上', '选择性必修中', '选择性必修下',
    # 苏教高中数学候选模块（短码，不超过 level 字段宽度）
    '必修一', '必修二', '选必一', '选必二',
})


def point_stage(kp, actual_grade) -> str:
    """Senior points stay on the module name. Primary never includes grade 7+."""
    level = kp.level or ''
    code = kp.code or ''
    if (
        code.startswith(('ZH-S-', 'MA-S-'))
        or level in SENIOR_LEVELS
        or any(token in level for token in ('高一', '高二', '高三'))
    ):
        return 'senior'
    if kp.subject == 'EN' and code.startswith(('EN-J-CUR-', 'EN-S-CUR-')):
        return 'junior' if code.startswith('EN-J-CUR-') else 'senior'
    if code.startswith(('ZH-J-', 'MA-J-')) or (isinstance(actual_grade, int) and actual_grade >= 7):
        return 'junior'
    return 'primary'


def edition_stage(definition: dict) -> str:
    """Primary stays grades 1–6. Explicit stage wins; a bare grade>=7 is junior."""
    explicit = definition.get('stage')
    if explicit in ('primary', 'junior', 'senior'):
        return explicit
    grade = definition.get('grade')
    if isinstance(grade, int) and grade >= 7:
        return 'junior'
    return 'primary'


def load_metadata():
    taxonomy = json.loads((DATA / 'taxonomy.json').read_text())
    catalog = json.loads((DATA / 'catalog.json').read_text())
    authored_file = DATA / 'authored-resources.json'
    if authored_file.is_file():
        catalog['entries'].extend(json.loads(authored_file.read_text()).get('entries', []))
    reviews = json.loads((DATA / 'reviews.json').read_text())
    catalog['node_reviews'] = reviews.get('node_reviews', {})
    editions_file = DATA / 'editions.json'
    catalog['editions'] = json.loads(editions_file.read_text())['editions'] if editions_file.is_file() else []
    # 默认南京辅考区教材档案；辽源主路径见 regional-profile-jilin-liaoyuan.json
    regional_file = DATA / 'regional-profile.json'
    catalog['regional_profile'] = json.loads(regional_file.read_text()) if regional_file.is_file() else {}
    catalog['regional_profiles_by_id'] = {}
    for path in DATA.glob('regional-profile*.json'):
        try:
            rp = json.loads(path.read_text())
            rid = rp.get('region_id') or path.stem
            catalog['regional_profiles_by_id'][rid] = rp
            # policy_region_id 如 cn-jl-liaoyuan 也可索引
            prid = rp.get('policy_region_id')
            if prid:
                catalog['regional_profiles_by_id'][prid] = rp
        except Exception:
            pass
    bridges_file = DATA / 'standard-bridges.json'
    bridges_raw = json.loads(bridges_file.read_text()) if bridges_file.is_file() else {}
    catalog['standard_bridges'] = bridges_raw.get('subjects', {})
    catalog['senior_standard_bridges'] = ((bridges_raw.get('senior') or {}).get('bridges') or {})
    project_root = DATA.parents[2]
    relations = []
    for relation in reviews['relations']:
        evidence_files = relation.get('evidence_files', [])
        if not evidence_files:
            continue
        evidence_valid = True
        for reference in evidence_files:
            path = (project_root / reference['path']).resolve()
            if not path.is_relative_to(project_root) or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != reference['sha256']:
                evidence_valid = False
                break
        if evidence_valid:
            relations.append(relation)
    catalog['reviewed_relations'] = relations
    return taxonomy, catalog


async def get_atlas(db: AsyncSession, subject: str, user_id: str, grade: Optional[int] = None,
                    include_mastery: bool = False, stage: str = 'primary',
                    region_id: Optional[str] = None):
    taxonomy, catalog = load_metadata()
    requested_stage = stage if stage in ('primary', 'junior', 'senior') else 'primary'
    # 按学生考区切换教材档案（辽源主 / 南京辅）；未匹配则保留默认南京档案
    if region_id:
        by_id = catalog.get('regional_profiles_by_id') or {}
        picked = by_id.get(region_id)
        if picked:
            catalog['regional_profile'] = picked
    if requested_stage != 'primary':
        include_mastery = False
    # Codes are deployment-independent; never trust a local snapshot UUID to
    # select content from a different environment.
    metadata = {e['code']: e for e in catalog['entries'] if e['subject'] == subject and e['code']}
    query = select(KnowledgePoint, KnowledgeExplanation).outerjoin(
        KnowledgeExplanation, KnowledgeExplanation.knowledge_point_id == KnowledgePoint.id
    ).where(KnowledgePoint.subject == subject)
    rows = (await db.execute(query)).all()
    question_counts = dict((await db.execute(
        select(QuestionKnowledgePoint.knowledge_point_id, func.count(func.distinct(Question.id)))
        .join(Question, Question.id == QuestionKnowledgePoint.question_id)
        .join(KnowledgePoint, KnowledgePoint.id == QuestionKnowledgePoint.knowledge_point_id)
        .where(KnowledgePoint.subject == subject,
               Question.question_type.in_(PRACTICE_TYPES),
               or_(Question.status.is_(None), Question.status == 'active'))
        .group_by(QuestionKnowledgePoint.knowledge_point_id)
    )).all())
    performance_counts = {}
    if subject in {"ZH", "MA", "EN"}:
        performance_counts = dict((await db.execute(
            select(QuestionKnowledgePoint.knowledge_point_id, func.count(func.distinct(Question.id)))
            .join(Question, Question.id == QuestionKnowledgePoint.question_id)
            .join(KnowledgePoint, KnowledgePoint.id == QuestionKnowledgePoint.knowledge_point_id)
            .where(
                KnowledgePoint.subject == subject,
                QuestionKnowledgePoint.is_primary.is_(True),
                Question.question_type == "essay",
                Question.source.in_(PERFORMANCE_SOURCES),
                Question.status == "active",
            )
            .group_by(QuestionKnowledgePoint.knowledge_point_id)
        )).all())
    masteries = {}
    performance_progress = {}
    mastery_available = False
    if include_mastery:
        student = (await db.execute(select(Student).where(Student.user_id == user_id))).scalar_one_or_none()
        if student:
            mastery_available = True
            masteries = {m.knowledge_point_id: m for m in (await db.execute(
                select(KnowledgePointMastery).join(KnowledgePoint,
                    KnowledgePoint.id == KnowledgePointMastery.knowledge_point_id)
                .where(KnowledgePointMastery.student_id == student.id, KnowledgePoint.subject == subject)
            )).scalars()}
            if performance_counts:
                submissions = (await db.execute(
                    select(QuestionKnowledgePoint.knowledge_point_id, Submission, AnswerItem.question_id)
                    .join(AnswerItem, AnswerItem.question_id == QuestionKnowledgePoint.question_id)
                    .join(Submission, Submission.id == AnswerItem.submission_id)
                    .join(Question, Question.id == AnswerItem.question_id)
                    .where(
                        Submission.student_id == student.id,
                        Submission.status.in_(('submitted', 'graded')),
                        QuestionKnowledgePoint.is_primary.is_(True),
                        QuestionKnowledgePoint.knowledge_point_id.in_(performance_counts),
                        Question.source.in_(PERFORMANCE_SOURCES),
                        Question.question_type == 'essay',
                        Question.status == 'active',
                    )
                    .order_by(Submission.submitted_at.desc(), Submission.id.desc())
                )).all()
                for kp_id, submission, question_id in submissions:
                    answer = next((a for a in submission.answers or [] if a.get('question_id') == question_id), {})
                    revision = answer.get('essay_revision') or {}
                    status = 'submitted'
                    if revision.get('text'):
                        status = 'revision_reviewed' if revision.get('feedback') else 'revision_submitted'
                    elif submission.teacher_comment:
                        status = 'feedback_received'
                    performance_progress.setdefault(kp_id, {'status': status, 'submission_id': submission.id})
    nodes = []
    for kp, explanation in rows:
        meta = metadata.get(kp.code)
        # If name/volume changed, the old classification must not masquerade
        # as a reviewed mapping for the new content.
        meta_valid = bool(meta and meta['name'] == kp.name and meta['level'] == kp.level and meta['unit'] == kp.unit)
        meta = meta if meta_valid else None
        match = re.fullmatch(r'([一二三四五六七八九])年([上下])', kp.level or '')
        actual_grade = (meta or {}).get('grade')
        if actual_grade is None:
            actual_grade = '一二三四五六七八九'.index(match[1]) + 1 if match else kp.grade
        stage_of_point = point_stage(kp, actual_grade)
        if subject == 'EN':
            if kp.curriculum != 'national_english_curriculum' or stage_of_point != requested_stage:
                continue
        elif requested_stage == 'senior':
            level_text = kp.level or ''
            if stage_of_point != 'senior' or any(token in level_text for token in ('高一', '高二', '高三')):
                continue
            if level_text not in SENIOR_LEVELS:
                continue
        elif requested_stage == 'primary':
            if stage_of_point != 'primary':
                continue
            if isinstance(actual_grade, int) and actual_grade >= 7:
                continue
        elif requested_stage == 'junior' and not (isinstance(actual_grade, int) and 7 <= actual_grade <= 9):
            continue
        if grade is not None and actual_grade != grade:
            continue
        content_available = bool(explanation and (
            (explanation.content or '').strip() or explanation.sections
        ))
        mastery = masteries.get(kp.id)
        node_review = catalog.get('node_reviews', {}).get(kp.code, {})
        review_fingerprint = node_review.get('fingerprint', {})
        if review_fingerprint != {'name': kp.name, 'level': kp.level, 'unit': kp.unit}:
            node_review = {}
        content_review_valid = bool(explanation and node_review.get('content_sha256') ==
                                    hashlib.sha256((explanation.content or '').encode()).hexdigest())
        node = dict(id=kp.id, code=kp.code, subject=kp.subject, name=kp.name, curriculum=kp.curriculum,
            grade=actual_grade, level=kp.level, term=(meta or {}).get('term') or (match[2] if match else None), unit=kp.unit, unit_title=(meta or {}).get('unit_title'),
            strand=(meta or {}).get('strand', 'unclassified'),
            classification_status=(meta or {}).get('classification_status', 'pending'),
            content_review=node_review.get('content_review', 'pending') if content_review_valid else (meta or {}).get('content_review', 'pending'),
            content_warning=node_review.get('content_warning') if content_review_valid else None,
            content_source=node_review.get('content_source') if content_review_valid else None,
            source_status=(meta or {}).get('source_status', 'pending_review'),
            source_refs=(meta or {}).get('source_refs', []),
            curriculum_warning=node_review.get('reason') if node_review.get('curriculum_review') in ('conflict', 'historical_replaced') else None,
            curriculum_warning_label='新版已替换' if node_review.get('curriculum_review') == 'historical_replaced' else None,
            curriculum_source_url=node_review.get('curriculum_source_url'),
            description=(explanation.summary if explanation and explanation.summary else kp.description),
            explanation_id=explanation.id if content_available else None,
            content_status='available_pending_review' if content_available else 'missing',
            performance_task_count=performance_counts.get(kp.id, 0),
            practice_count=question_counts.get(kp.id, 0) if content_available else 0)
        if include_mastery and mastery_available:
            node['mastery_status'] = mastery.status if mastery and mastery.total_count > 0 else 'untested'
            if kp.id in performance_progress:
                node['performance_progress'] = performance_progress[kp.id]
        nodes.append(node)
    nodes.sort(key=lambda n: (n['grade'] or 99, n['level'] or '', n['unit'] or '', n['name']))
    code_to_id = {n['code']: n['id'] for n in nodes if n['code']}
    edges = []
    nodes_by_code = {n['code']: n for n in nodes}
    live_points = {kp.code: (kp, explanation) for kp, explanation in rows if kp.code}
    directory_bindings = {
        binding['code']: binding
        for edition in catalog.get('editions', []) if edition.get('status') == 'directory_available'
        for entry in edition.get('entries', [])
        if (binding := entry.get('binding'))
    }
    valid_codes = {
        node['code'] for node in nodes
        if (reference := metadata.get(node['code']) or directory_bindings.get(node['code']))
        and all(reference.get(field) == node[field] for field in ('name', 'level', 'unit'))
    }
    for r in catalog['reviewed_relations']:
        if r.get('review_status') != 'approved' or not r.get('evidence'): continue
        if r['source_code'] == r['target_code'] or r.get('type') not in ('prerequisite', 'progression', 'supports', 'contrast'): continue
        if r['source_code'] not in valid_codes or r['target_code'] not in valid_codes:
            # The stage-specific graph keeps its original node set. A reviewed
            # cross-stage prerequisite points to the earlier explanation.
            source = live_points.get(r['source_code'])
            target = live_points.get(r['target_code'])
            target_node = nodes_by_code.get(r['target_code'])
            if r['type'] == 'prerequisite' and source and target and target_node:
                source_kp, explanation = source
                target_kp, _ = target
                source_meta = metadata.get(source_kp.code) or directory_bindings.get(source_kp.code)
                target_meta = metadata.get(target_kp.code) or directory_bindings.get(target_kp.code)
                if (
                    source_meta and target_meta and explanation and explanation.content
                    and point_stage(source_kp, source_kp.grade) != point_stage(target_kp, target_kp.grade)
                    and all(
                        all(ref.get(field) == getattr(kp, field) for field in ('name', 'level', 'unit'))
                        for ref, kp in ((source_meta, source_kp), (target_meta, target_kp))
                    )
                ):
                    target_node.setdefault('cross_stage_prerequisites', []).append({
                        'name': source_kp.name,
                        'level': source_kp.level,
                        'explanation_id': explanation.id,
                        'evidence': r['evidence'],
                    })
            continue
        edges.append(dict(source=code_to_id[r['source_code']],target=code_to_id[r['target_code']],
                          type=r['type'],evidence=r['evidence']))
    editions = []
    for definition in catalog.get('editions', []):
        if definition['subject'] != subject:
            continue
        if edition_stage(definition) != requested_stage:
            continue
        if grade is not None and definition.get('grade') not in (None, grade):
            continue
        edition = {k: v for k, v in definition.items() if k != 'entries'}
        entries = []
        for source_entry in definition.get('entries', []):
            entry = {k: v for k, v in source_entry.items() if k not in ('binding', 'resource_candidates')}
            binding = source_entry.get('binding') or {}
            bound = next((n for n in nodes if n['code'] == binding.get('code') and
                          n['name'] == binding.get('name') and n['level'] == binding.get('level') and
                          n['unit'] == binding.get('unit')), None)
            entry['knowledge_point_id'] = bound['id'] if bound else None
            entry['binding_status'] = 'bound_pending_content_review' if bound else 'unbound'
            # A unit can reuse several historical concepts without treating any
            # one concept (or its mastery) as coverage of the whole unit.
            entry['resource_candidates'] = []
            for candidate in source_entry.get('resource_candidates', []):
                fingerprint = candidate.get('binding') or {}
                node = next((n for n in nodes if all(n.get(k) == fingerprint.get(k)
                            for k in ('code', 'name', 'level', 'unit')) and fingerprint.get('code')), None)
                if node:
                    entry['resource_candidates'].append(dict(
                        knowledge_point_id=node['id'], review_status=candidate['review_status'],
                        scope_note=candidate['scope_note']))
            entries.append(entry)
        edition['entries'] = entries
        editions.append(edition)
    regional = catalog.get('regional_profile', {})
    if requested_stage == 'primary':
        curriculum_profile = regional.get('subjects', {}).get(subject)
        profile_stage = regional.get('scope')
    else:
        stage_block = (regional.get('other_stages') or {}).get(requested_stage) or {}
        curriculum_profile = (stage_block.get('subjects') or {}).get(subject)
        profile_stage = requested_stage
    if curriculum_profile:
        curriculum_profile = dict(curriculum_profile, region_name=regional.get('region_name'), stage=profile_stage)
    if requested_stage == 'senior':
        registered = (catalog.get('senior_standard_bridges') or {}).get(subject) or {}
        topics = []
        for topic in registered.get('topics') or []:
            if not isinstance(topic, dict) or not topic.get('pdf_page') or not topic.get('printed_page'):
                continue
            topics.append({k: v for k, v in topic.items() if k not in ('knowledge_point_id', 'mastery_status', 'grade')})
        standard_bridge = dict(registered)
        standard_bridge['stage'] = 'senior'
        standard_bridge['status'] = 'researching' if not topics else registered.get('status', 'researching')
        standard_bridge['topics'] = topics
        standard_bridge.setdefault('scope', 'selected_standard_themes')
        standard_bridge.setdefault('note', '尚未核读普通高中课程标准正文页，不编造初中到高中的主题。')
    elif requested_stage in ('primary', 'junior'):
        standard_bridge = catalog.get('standard_bridges', {}).get(subject)
    else:
        standard_bridge = None
    return dict(schema_version=1,subject=subject,subject_name=taxonomy['subjects'][subject]['name'],
        strands=taxonomy['subjects'][subject]['strands'],nodes=nodes,edges=edges,
        mastery_available=mastery_available, editions=editions, curriculum_profile=curriculum_profile,
        standard_bridge=standard_bridge,
        review_note='目录取自当前系统；主线分类、来源对应和正文质量逐项校审中。仅显示有证据且审核通过的关系。',
        summary=dict(points=len(nodes),with_explanation=sum(bool(n['explanation_id']) for n in nodes),
                     with_practice=sum(n['practice_count'] > 0 for n in nodes),reviewed_edges=len(edges)))
