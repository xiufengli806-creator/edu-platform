"""Publish the three KET core books from an existing catalog.

Run with the backend Python and wordfreq==3.1.1:
    python scripts/build_ket_core_books.py --db /path/to/ai_learning.db
"""
import argparse
import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from wordfreq import zipf_frequency


BOOKS = ('ket-core-1', 'ket-core-2', 'ket-core-3')
THEMES = (
    ('daily', '日常生活', ('k-person', 'k-home', 'k-work', 'k-lang')),
    ('school', '学校与活动', ('k-school', 'k-free', 'k-media')),
    ('food', '购物与饮食', ('k-shop', 'k-food')),
    ('travel', '出行与地点', ('k-travel', 'k-weather')),
    ('health', '健康与感受', ('k-body',)),
)
IRREGULAR = set(
    'one two said says does done come some love give have were was are who whose what '
    'where there their could would should enough through thought bought brought eight '
    'eye once people friend women woman busy build blood flood great break steak laugh read'.split()
)
FALLBACK_TOPICS = (
    (3, '交通|方位|旅行|机场|车站|天气|方向|地名|地点'),
    (2, '购物|食物|水果|蔬菜|饮料|餐具|货币|价格|服装'),
    (4, '身体|器官|疾病|健康|情绪|感受'),
    (1, '学校|学习|体育|运动|玩具|游戏|音乐|文具|学科'),
)


def insert(db, table, row):
    columns = ','.join(row)
    placeholders = ','.join('?' for _ in row)
    db.execute(f'INSERT INTO {table} ({columns}) VALUES ({placeholders})', tuple(row.values()))


def entries(db, source):
    return db.execute(
        """SELECT e.*, ch.code AS topic FROM vocab_entries e
           JOIN vocab_series_chapters ch ON ch.id=e.chapter_id
           JOIN vocab_series_catalog s ON s.id=ch.series_id
           WHERE s.key=? AND e.status='published'
           ORDER BY ch.sort_order, e.sort_order, e.id""", (source,)
    ).fetchall()


def difficulty(entry):
    word = entry['word'].lower()
    return (len(word) + 5 * (word in IRREGULAR)
            + 2 * bool(re.search(r'tion|sion|ough|eigh|augh|[^aeiou]{4}', word))
            + min(3, len(json.loads(entry['pos_info'] or '[]') or []) - 1))


def select_words(old, full):
    groups = {code: index for index, (_, _, codes) in enumerate(THEMES) for code in codes}
    full_by_word = {}
    for entry in full:
        full_by_word.setdefault(entry['normalized_word'], entry)
    selected = defaultdict(list)
    candidates = defaultdict(list)
    old_words = {entry['normalized_word'] for entry in old}
    for entry in old:
        source = full_by_word.get(entry['normalized_word'])
        if source is not None:
            topic = groups[source['topic']]
        else:
            clues = ' '.join(json.loads(entry['tags'] or '[]') or []) + ' ' + (entry['meaning'] or '')
            topic = next((index for index, pattern in FALLBACK_TOPICS if re.search(pattern, clues)), 0)
        selected[topic].append((entry, True))

    def frequency(entry):
        return zipf_frequency(entry['word'].lower(), 'en')

    for word, entry in full_by_word.items():
        if (word not in old_words and entry['type'] == 'word'
                and re.fullmatch(r"[a-z]+(?:[-'][a-z]+)*", entry['word'].lower())
                and all(entry[field] for field in ('meaning', 'phonetic', 'sentences'))):
            candidates[groups[entry['topic']]].append((entry, False))
    for pool in candidates.values():
        pool.sort(key=lambda item: (-frequency(item[0]), item[0]['normalized_word']))

    # Align chapter boundaries with six-word study/print batches.
    # The only short batch is the final one in level 3.
    for topic in range(len(THEMES)):
        remainder = 2 if topic == len(THEMES) - 1 else 0
        count = (remainder - len(selected[topic])) % 6
        selected[topic].extend(candidates[topic][:count])
        del candidates[topic][:count]
    while sum(map(len, selected.values())) < 800:
        topic = max(
            (i for i in range(len(THEMES)) if len(candidates[i]) >= 6),
            key=lambda i: frequency(candidates[i][0][0]),
        )
        selected[topic].extend(candidates[topic][:6])
        del candidates[topic][:6]

    books = [[], [], []]
    for topic in range(len(THEMES)):
        words = sorted(selected[topic], key=lambda item: (
            difficulty(item[0]) - 1.4 * frequency(item[0]), item[0]['normalized_word'],
        ))
        groups_of_six = len(words) // 6
        first = 6 * ((groups_of_six + 1) // 3)
        second = first + 6 * ((groups_of_six + 1) // 3)
        for book, level_words in zip(books, (words[:first], words[first:second], words[second:])):
            if not level_words:
                raise ValueError(f'主题 {THEMES[topic][1]} 的词条不足')
            # Deal easier and harder words across the days, then use a stable
            # order within each group so learners do not see a difficulty ladder.
            ranked = sorted(level_words, key=lambda item: difficulty(item[0]))
            days, short = divmod(len(ranked), 6)
            final = []
            if short:
                final = [ranked.pop(2 * len(ranked) // 3), ranked.pop(len(ranked) // 3)]
            batches = [ranked[day::days] for day in range(days)]
            if final:
                batches.append(final)
            ordered = []
            for batch in batches:
                ordered.extend(sorted(batch, key=lambda item: hashlib.sha256(
                    item[0]['normalized_word'].encode()).digest()))
            book.append(ordered)
    return books


def publish(db):
    db.row_factory = sqlite3.Row
    db.execute('BEGIN IMMEDIATE')
    existing = db.execute("SELECT key FROM vocab_series_catalog WHERE key IN (?, ?, ?)", BOOKS).fetchall()
    if len(existing) == len(BOOKS):
        return
    if existing:
        raise ValueError('已有部分 KET 核心词书，请检查数据库')
    previous = db.execute("SELECT * FROM vocab_series_catalog WHERE key='ket-frequency'").fetchone()
    old = entries(db, 'ket-frequency')
    if not previous or len(old) != 500 or len({e['normalized_word'] for e in old}) != 500:
        raise ValueError('迁移需要现有的 500 词 KET 高频词书')
    books = select_words(old, entries(db, 'ket'))
    words = [entry['normalized_word'] for book in books for theme in book for entry, _ in theme]
    if len(words) != 800 or len(set(words)) != 800:
        raise ValueError('KET 核心词书必须包含 800 个不重复词条')

    template = dict(db.execute(
        'SELECT * FROM vocab_series_chapters WHERE id=?', (old[0]['chapter_id'],)
    ).fetchone())
    for level, (key, themes) in enumerate(zip(BOOKS, books), 1):
        book = dict(previous)
        book.update(id=str(uuid4()), key=key, name=f'KET 核心词汇 {level} 级',
                    description='按主题学习，每天 6 词。', sort_order=-100 + level,
                    cover_theme=('green', 'amber', 'blue')[level - 1], content_version='v3.0')
        insert(db, 'vocab_series_catalog', book)
        for position, ((code, name, _), words) in enumerate(zip(THEMES, themes), 1):
            chapter = dict(template, id=str(uuid4()), series_id=book['id'], code=code,
                           name=name, sort_order=position, source_ref=f'{key}:{code}', difficulty=level)
            insert(db, 'vocab_series_chapters', chapter)
            for order, (entry, from_old) in enumerate(words, 1):
                if from_old:
                    db.execute('UPDATE vocab_entries SET chapter_id=?, sort_order=?, difficulty=? WHERE id=?',
                               (chapter['id'], order, level, entry['id']))
                else:
                    row = dict(entry)
                    row.pop('topic')
                    row.update(id=str(uuid4()), chapter_id=chapter['id'], sort_order=order,
                               difficulty=level, source_ref=f'{key}:{entry["normalized_word"]}',
                               content_version='v3.0', batch_id=f'{key}:{code}')
                    insert(db, 'vocab_entries', row)

    db.execute("UPDATE vocab_series_catalog SET status='archived' WHERE id=?", (previous['id'],))
    print('KET 核心词汇各级词数', [sum(map(len, book)) for book in books])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    path = parser.parse_args().db.resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + '?mode=rw', uri=True)) as connection, connection:
        connection.execute('PRAGMA foreign_keys=ON')
        publish(connection)
