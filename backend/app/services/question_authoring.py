"""命题蓝图、精确知识点映射与入库质量门禁。不把结构校验当作语义审校。"""
import hashlib
import json
import re

from app.services.number_grading import loads_dict, option_list, expected_raw_text
from app.services.question_integrity import audit_question
from app.services.grammar_questions import stem_key

TASKS = ('recognition', 'context_application', 'error_correction', 'transformation')
ALIASES = {'fill': 'fill_blank', 'fill-blank': 'fill_blank', 'blank': 'fill_blank',
           'judge': 'judgment', 'true_false': 'judgment', 'tf': 'judgment',
           'short': 'short_answer', 'qa': 'short_answer', 'multiple_choice': 'choice',
           'single_choice': 'choice', 'select': 'choice'}


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def make_blueprint(points, configs):
    """按知识点及其规则/句型轮换分配题位，题型数量与用户配置一致。"""
    if not points:
        raise ValueError('没有有效知识点')
    rules = {}
    for kp in points:
        items = kp.content_items or []
        if isinstance(items, str):
            items = json.loads(items)
        values = []
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict):
                value = item.get('rule') or item.get('pattern') or item.get('text') or item.get('title')
                if value:
                    values.append(str(value) + ('；' + str(item['usage']) if item.get('usage') else ''))
        rules[kp.id] = list(dict.fromkeys(values)) or [kp.description or kp.name]
    slots = []
    for config in configs:
        for _ in range(config.count):
            i = len(slots)
            kp = points[i % len(points)]
            turn = i // len(points)
            source_rule = rules[kp.id][turn % len(rules[kp.id])]
            # 小批次也须包含不同认知任务；长批次错开规则与任务的周期，
            # 避免某条规则永远只出辨认题。
            task = TASKS[(turn + i % len(points) + turn // max(4, len(rules[kp.id]))) % len(TASKS)]
            if config.type == 'judgment':
                task = ('recognition', 'error_correction')[(turn + i % len(points)) % 2]
            rule_id = digest([kp.id, source_rule])[:20]
            slots.append(dict(blueprint_id=f'Q{i + 1:03}', knowledge_point_id=kp.id,
                              knowledge_point_name=kp.name, source_rule=source_rule, rule_id=rule_id,
                              task_type=task, question_type=config.type, difficulty=config.difficulty,
                              family_id=f'{rule_id}:{task}'))
    return slots


def authoring_contract(blueprint):
    return '\n# 必须执行的命题与审核契约\n' + (
        '按下面每个题位恰好生成一道题，不能合并或重复。knowledge_point_id 必须精确使用题位中的 ID。\n'
        '每题额外输出 blueprint_id、knowledge_point_id、micro_skill（细分技能）、tested_rule（本题具体规则，不能只写知识点大类名）、'
        'task_type、family_id。题型、难度、task_type 和 family_id 必须与题位一致。\n'
        '选择题输出 distractor_diagnostics 对象，以错误选项字母为键，每项包含 misconception_code（明确错因代码）和 explanation（该项为什么错）。'
        '正确选项的理由写 explanation。不要在学生题干里泄漏答案，不把中文翻译当作时态判断的唯一线索。\n'
        'recognition=基础辨认；context_application=情境应用；error_correction=错误辨析；transformation=句型转换。'
        '后两者同样可用选择题交互。不能仅换人名或数字来凑不同题目。\n'
        '每题必须可独立作答、答案唯一且解析完整；方位题给出文字位置线索，时态题给出足够时间或结果语境。'
        '逐项代入复核每个选项，不接受两个语法成立的选项；无法满足题位时返回错误，禁止编造知识点 ID。\n'
        '输出仅为候选草稿，由后端校验后进入待审，生成器不能自称审核通过。\n'
    ) + json.dumps(blueprint, ensure_ascii=False, indent=2)


def resolve_point(data, points):
    labels = data.get('knowledge_point_ids') or data.get('knowledge_tags') or []
    if data.get('knowledge_point_id'):
        labels = [data['knowledge_point_id']]
    if isinstance(labels, str):
        labels = [labels]
    if not labels:
        if len(points) == 1:
            return points[0].id
        raise ValueError('未明确标注主要知识点，不能关联全部所选知识点')
    matched = set()
    for label in labels:
        matches = {kp.id for kp in points if label in (kp.id, kp.code, kp.name)}
        if len(matches) != 1:
            raise ValueError(f'知识点标记不存在或不唯一：{label}')
        matched.update(matches)
    if len(matched) != 1:
        raise ValueError('每题必须且只能有一个主要知识点')
    return matched.pop()


def normalize_candidate(data):
    nested = loads_dict(data.get('content'))
    content = dict(nested)
    for key in ('word_bank', 'images', 'grammar_topic_codes', 'micro_skill', 'tested_rule', 'task_type',
                'family_id', 'blueprint_id', 'distractor_diagnostics'):
        if key in data:
            content[key] = data[key]
    content['text'] = data.get('question_text') or data.get('text') or nested.get('text', '')
    options = data.get('options', nested.get('options'))
    if options:
        values = option_list({'options': options})
        values = [re.sub(rf'^{chr(65+i)}[.、)]\s*', '', str(v).strip()) for i, v in enumerate(values)]
        content['options'] = {chr(65+i): v for i,v in enumerate(values)}
    answer = dict(loads_dict(data.get('answer')))
    if 'correct_answer' in data:
        answer['correct'] = data['correct_answer']
    explanation = data.get('explanation') or data.get('analysis') or answer.get('explanation') or nested.get('explanation')
    answer['explanation'] = explanation
    return ALIASES.get(data.get('question_type'), data.get('question_type')), content, answer, explanation


def quality_errors(qtype, content, answer, explanation, strict=False):
    issues = list(audit_question(qtype, content, answer, explanation))
    if qtype not in {'choice','judgment','fill_blank','short_answer','essay','calculation','geometry'}:
        issues.append('不支持的题型')
    if len(str(explanation or '').strip()) < 15:
        issues.append('解析须解释规则和判定理由，不能少于15字')
    options = option_list(content)
    if options and len({stem_key(v) for v in options}) != len(options):
        issues.append('归一化后选项重复')
    if any(not str(v).strip() for v in options):
        issues.append('存在空选项')
    if content.get('word_bank'):
        bank = content['word_bank']
        if not isinstance(bank, list) or len({stem_key(v) for v in bank}) != len(bank):
            issues.append('词库格式错误或有重复词')
        elif stem_key(expected_raw_text(answer)) not in {stem_key(v) for v in bank}:
            issues.append('词库未包含标准答案')
    if strict:
        if content.get('images') or content.get('audio_text'):
            issues.append('自动命题暂限可独立作答的纯文字题，媒体题须另走素材审核')
        for key in ('micro_skill', 'tested_rule', 'task_type', 'family_id', 'blueprint_id'):
            if not isinstance(content.get(key), str) or not content[key].strip():
                issues.append(f'缺少命题字段 {key}')
        if len(str(content.get('tested_rule', '')).strip()) < 8:
            issues.append('考点过于笼统，请写出具体规则')
        if content.get('task_type') not in TASKS:
            issues.append('认知任务类型无效')
        if qtype == 'choice':
            if len(options) != 4:
                issues.append('自动命题选择题必须有四个选项')
            from app.services.number_grading import resolve_choice_index
            correct = resolve_choice_index(options, expected_raw_text(answer))
            expected_keys = {chr(65+i) for i in range(len(options)) if i != correct}
            diagnoses = content.get('distractor_diagnostics')
            if not isinstance(diagnoses, dict) or set(diagnoses) != expected_keys:
                issues.append('必须逐项标注所有干扰项的错因')
            else:
                for d in diagnoses.values():
                    if not isinstance(d, dict) or not str(d.get('misconception_code','')).strip() or len(str(d.get('explanation','')).strip()) < 8:
                        issues.append('干扰项须有明确错因代码与解释')
                        break
    return list(dict.fromkeys(issues))


def review_fingerprint(question):
    content = {k:v for k,v in loads_dict(question.content).items() if k != 'quality_review'}
    return digest([question.subject, question.grade, question.question_type, question.difficulty,
                   content, loads_dict(question.answer), question.analysis])
