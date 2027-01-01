"""
内容工具三件套（校验器/抽取器/导入器）的验收用例（方案 §7 test_vocab_import_tool）

覆盖：
  - --dry-run 只读，绝不改库
  - 缺确认元数据时 --apply 一律拒绝
  - 幂等：重复导入不产生重复词条
  - 事务：写入中途失败整体回滚（连目录/分册行都不留）
  - 溯源：确认后又改内容 → 哈希漂移，拒绝
  - 冲突：同册同词同义但 source_ref 不同 → 记冲突不写入
  - 校验器：传目录只扫 03-content/04-import，报告按批次各写一份

用例都在 tmp_path 下造一份"词书目录 + 评审稿"，用真实的抽取器与导入器跑，不碰 backend/ai_learning.db。
"""
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import extract_approved_vocab as extractor  # noqa: E402
import import_vocab_series as importer  # noqa: E402
import validate_vocab_content as validator  # noqa: E402
from app.models.base import Base  # noqa: E402
from app.models.vocab_catalog import (  # noqa: E402
    VocabEntry,
    VocabSeriesCatalog,
    VocabSeriesChapter,
)

ENTRIES: List[Dict] = [
    {"word": "hello", "type": "word", "meaning": "你好；喂", "phonetic": "/həˈləʊ/",
     "chapter_code": "t01", "sort_order": 1, "source_ref": "TST:t01:001"},
    {"word": "pen", "type": "word", "meaning": "钢笔", "phonetic": "/pen/",
     "chapter_code": "t01", "sort_order": 2, "source_ref": "TST:t01:002",
     "sentences": [{"en": "This is my pen.", "zh": "这是我的钢笔。"}]},
    {"word": "pencil case", "type": "phrase", "meaning": "铅笔盒", "phonetic": "/ˈpensl keɪs/",
     "chapter_code": "t01", "sort_order": 3, "source_ref": "TST:t01:003"},
]

MANIFEST = {
    "series_key": "testbook",
    "name": "测试词书",
    "source_type": "normalized",
    "cover_theme": "teal",
    "sort_order": 7,
    "status": "draft",
    "content_version": "v0.1",
    "source": {"name": "测试词表（AI 辅助整理稿）", "version": "v0.1-draft", "abbr": "TST"},
    "chapters": [
        {"code": "t01", "name": "第一册", "sort_order": 1, "difficulty": 1,
         "batches": [{"id": "testbook-t01-b01", "word_count": 3}]},
    ],
}


def make_md(book_dir: Path, entries: List[Dict], batch_id: str = "testbook-t01-b01",
            status: str = "approved") -> Path:
    """按内容契约的评审稿格式落一份 .md（文末唯一 json 围栏，哈希留给抽取器补）"""
    md = book_dir / "03-content" / f"testbook-t01-{batch_id.split('-')[-1]}.md"
    head = (
        f"# 测试词书 · 第 1 批（{len(entries)} 词）\n\n"
        f"> 状态: {status}\n"
        f"> 词书: testbook   分册: t01   批次: {batch_id}\n"
        f"> 来源: 测试词表（AI 辅助整理稿）v0.1-draft\n"
        f"> 内容版本: v0.1\n"
        f"> 确认时间: {'2026-01-05T09:00' if status == 'approved' else '待用户确认'}   内容哈希: 待抽取器补\n"
    )
    body = head + "\n## 正文\n\n略。\n\n```json\n" + json.dumps(entries, ensure_ascii=False, indent=2) + "\n```\n"
    md.write_text(body, encoding="utf-8")
    return md


@pytest.fixture
def book(tmp_path: Path):
    book_dir = tmp_path / "02-books" / "testbook"
    (book_dir / "02-plan").mkdir(parents=True)
    (book_dir / "03-content").mkdir()
    (book_dir / "02-plan" / "series-manifest.json").write_text(
        json.dumps(MANIFEST, ensure_ascii=False, indent=2), encoding="utf-8")
    return book_dir


@pytest.fixture
def db_path(tmp_path: Path):
    path = tmp_path / "import_test.db"
    engine = create_engine(f"sqlite:///{path}", future=True)
    Base.metadata.create_all(engine)
    engine.dispose()
    return path


def extract(md: Path, stamp: bool = True) -> Path:
    """跑抽取器（--stamp-hash 等价"人工确认内容不再改动"）"""
    extractor.main([str(md)] + (["--stamp-hash"] if stamp else []))
    artifact = md.parent.parent / "04-import" / "testbook-t01-b01.json"
    assert artifact.exists(), "已确认稿应抽出导入工件"
    return artifact


def count_rows(db_path: Path, model) -> int:
    with Session(create_engine(f"sqlite:///{db_path}", future=True)) as s:
        return s.execute(select(func.count()).select_from(model)).scalar_one()


def entry_map(db_path: Path) -> Dict[str, VocabEntry]:
    with Session(create_engine(f"sqlite:///{db_path}", future=True)) as s:
        return {r.source_ref: r for r in s.execute(select(VocabEntry)).scalars().all()}


def confirm_file(tmp_path: Path, artifact: Path) -> Path:
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    p = tmp_path / "confirm.md"
    p.write_text(
        f"# 确认记录\n\n批次 {payload['batch_id']} 内容已逐词复审通过，哈希 {payload['content_hash']}\n",
        encoding="utf-8")
    return p


def apply_args(artifact: Path, db_path: Path, confirm: Optional[Path] = None) -> List[str]:
    args = [str(artifact), "--db", str(db_path), "--apply",
            "--batch-id", "testbook-t01-b01", "--version", "v0.1"]
    if confirm:
        args += ["--confirm", str(confirm)]
    return args


# ---------------------------------------------------------------- 用例

def test_unapproved_doc_never_reaches_import(book, tmp_path):
    """未确认的稿子抽不出工件 —— 04-import 里根本不会有东西"""
    md = make_md(book, ENTRIES, status="review_pending")
    result = extractor.main([str(md)])
    assert result != 0
    assert not list((book / "04-import").glob("*.json"))


def test_dry_run_touches_nothing(book, db_path):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    code = importer.run([str(artifact), "--db", str(db_path), "--dry-run"])
    assert code == 0
    assert count_rows(db_path, VocabSeriesCatalog) == 0
    assert count_rows(db_path, VocabSeriesChapter) == 0
    assert count_rows(db_path, VocabEntry) == 0
    report = book / "05-qa" / "testbook-t01-b01-dry-run.md"
    assert report.exists(), "干跑要出报告供人工确认"


def test_apply_without_confirm_is_refused(book, db_path):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    code = importer.run([str(artifact), "--db", str(db_path), "--apply",
                         "--batch-id", "testbook-t01-b01"])
    assert code == 1
    assert count_rows(db_path, VocabEntry) == 0


def test_apply_writes_draft_rows_then_idempotent(book, db_path, tmp_path, capsys):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    confirm = confirm_file(tmp_path, artifact)

    assert importer.run(apply_args(artifact, db_path, confirm)) == 0
    assert count_rows(db_path, VocabEntry) == 3
    cat = None
    with Session(create_engine(f"sqlite:///{db_path}", future=True)) as s:
        cat = s.execute(select(VocabSeriesCatalog)).scalar_one()
        entries = entry_map(db_path)
    assert cat.status == "draft", "入库只落 draft，验收后才发布"
    assert cat.source_type == "normalized" and cat.cover_theme == "teal"
    assert entries["TST:t01:003"].type == "phrase"
    assert entries["TST:t01:002"].sentences[0]["en"] == "This is my pen."

    capsys.readouterr()
    assert importer.run(apply_args(artifact, db_path, confirm)) == 0
    assert count_rows(db_path, VocabEntry) == 3, "重复导入不得产生重复词条"
    out = capsys.readouterr().out
    assert "跳过 3" in out


def test_publish_flag_flips_status(book, db_path, tmp_path):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    confirm = confirm_file(tmp_path, artifact)
    assert importer.run(apply_args(artifact, db_path, confirm) + ["--publish"]) == 0
    with Session(create_engine(f"sqlite:///{db_path}", future=True)) as s:
        assert s.execute(select(VocabSeriesCatalog)).scalar_one().status == "published"
        assert s.execute(select(VocabEntry).limit(1)).scalars().first().status == "published"


def test_republish_after_draft_apply_promotes_skipped_rows(book, db_path, tmp_path):
    """先 draft 入库，验收后重跑 --apply --publish：内容未变会整批走「跳过」，
    但词条必须一并升为 published，不能只翻目录与分册。"""
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    confirm = confirm_file(tmp_path, artifact)

    assert importer.run(apply_args(artifact, db_path, confirm)) == 0
    assert {e.status for e in entry_map(db_path).values()} == {"draft"}

    # 内容一字未动，第二次导入全部命中跳过分支
    assert importer.run(apply_args(artifact, db_path, confirm) + ["--publish"]) == 0
    assert count_rows(db_path, VocabEntry) == 3, "发布重跑不得产生重复词条"
    with Session(create_engine(f"sqlite:///{db_path}", future=True)) as s:
        assert s.execute(select(VocabSeriesCatalog)).scalar_one().status == "published"
        assert s.execute(select(VocabSeriesChapter)).scalar_one().status == "published"
    assert {e.status for e in entry_map(db_path).values()} == {"published"}, \
        "跳过分支也要跟随 --publish 提升状态，否则书架有书而词条仍是 draft"


def test_content_drift_after_confirm_is_refused(book, db_path, tmp_path, capsys):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    assert importer.run(apply_args(artifact, db_path, confirm_file(tmp_path, artifact))) == 0

    drifted = [dict(ENTRIES[0]), ENTRIES[1], ENTRIES[2]]
    drifted[0]["meaning"] = "你好（改了释义）"
    make_md(book, drifted)  # 确认后又动了内容（哈希仍是旧值）

    capsys.readouterr()
    assert importer.run([str(artifact), "--db", str(db_path), "--dry-run"]) == 1
    assert "哈希漂移" in capsys.readouterr().out
    assert entry_map(db_path)["TST:t01:001"].meaning == "你好；喂", "漂移内容不得覆盖已入库数据"


def test_reextract_without_restamping_refused(book, db_path):
    """改了内容但不重新补哈希（= 没重新确认）→ 抽取器直接拒绝，工件根本出不来"""
    md = make_md(book, ENTRIES)
    extract(md)
    changed = [dict(ENTRIES[0], meaning="你好呀"), ENTRIES[1], ENTRIES[2]]
    make_md(book, changed)
    assert extractor.main([str(md)]) == 1
    assert count_rows(db_path, VocabEntry) == 0


def test_write_failure_rolls_back_whole_batch(book, db_path, tmp_path, monkeypatch):
    """apply_plan 抛错 → 连本次新建的目录/分册行一起回滚（单事务）"""
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    confirm = confirm_file(tmp_path, artifact)

    def boom(*args, **kwargs):
        raise RuntimeError("模拟写入中断")

    monkeypatch.setattr(importer, "apply_plan", boom)
    assert importer.run(apply_args(artifact, db_path, confirm)) == 1
    assert count_rows(db_path, VocabSeriesCatalog) == 0
    assert count_rows(db_path, VocabSeriesChapter) == 0
    assert count_rows(db_path, VocabEntry) == 0


def test_same_word_other_source_ref_counts_as_conflict(book, db_path, tmp_path, capsys):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    assert importer.run(apply_args(artifact, db_path, confirm_file(tmp_path, artifact))) == 0

    # 换 source_ref 再塞一次同一个 hello/word —— 身份键撞车，只能人工裁决
    second = [dict(ENTRIES[0], sort_order=4, source_ref="TST:t01:004")]
    md2 = make_md(book, second, batch_id="testbook-t01-b02")
    assert extractor.main([str(md2), "--stamp-hash"]) == 0
    art2 = md2.parent.parent / "04-import" / "testbook-t01-b02.json"
    capsys.readouterr()
    assert importer.run([str(art2), "--db", str(db_path), "--dry-run"]) == 1
    assert "冲突 1" in capsys.readouterr().out
    assert count_rows(db_path, VocabEntry) == 3, "冲突项不写入"


def test_missing_entry_in_batch_marks_archived_not_deleted(book, db_path, tmp_path, capsys):
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    assert importer.run(apply_args(artifact, db_path, confirm_file(tmp_path, artifact))) == 0

    trimmed = ENTRIES[:2]
    make_md(book, trimmed)
    art2 = extract(md)  # 重新确认 + 重新抽取同一批次
    capsys.readouterr()
    assert importer.run(apply_args(art2, db_path, confirm_file(tmp_path, art2))) == 0
    out = capsys.readouterr().out
    assert "删除 1" in out
    rows = entry_map(db_path)
    assert rows["TST:t01:003"].status == "archived", "消失的词条只做 archived，不物理删除"
    assert len(rows) == 3


# ---------------------------------------------------------------- 校验器：目录扫描与报告落地

def add_noise_files(book: Path) -> None:
    """真实词书目录里除评审稿外还有 README、来源清单和历史报告"""
    (book / "README.md").write_text("# 测试词书\n\n说明文档，没有机读数据块。\n", encoding="utf-8")
    (book / "01-source").mkdir(exist_ok=True)
    (book / "01-source" / "测试词书-基础词表清单.md").write_text("# 清单\n\n- hello\n", encoding="utf-8")
    (book / "05-qa").mkdir(exist_ok=True)
    (book / "05-qa" / "上一轮报告.md").write_text("# 报告\n\n上一轮结论。\n", encoding="utf-8")


def test_validator_dir_scans_only_workspace_files(book, monkeypatch, capsys):
    """整本书目录一起扫：非机读稿不该报一堆假 P0，也不该把自家报告再读一遍"""
    add_noise_files(book)
    md = make_md(book, ENTRIES)

    mds, js = validator.collect_inputs([str(book)])
    assert mds == [md] and js == []

    monkeypatch.setattr(sys, "argv", ["validate_vocab_content.py", str(book)])
    assert validator.main() == 0
    out = capsys.readouterr().out
    assert "文件 1 份 · 词条 3 条" in out and "P0=0" in out


def test_validator_rejects_dir_without_workspace(tmp_path):
    """目录下没有评审稿：明确报用法错误，而不是安静地输出“0 份 · 通过”"""
    empty = tmp_path / "02-books" / "nobody"
    empty.mkdir(parents=True)
    (empty / "README.md").write_text("# 只有说明\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        validator.collect_inputs([str(empty)])
    assert exc.value.code == 2


def test_validator_counts_mirror_artifact_once(book, monkeypatch, capsys):
    """入库后再整本复校：04-import 的工件是评审稿的镜像，同批只计一次

    两处都算会把同一批词条数翻倍，并让跨文件检查报出“词条身份重复/sort_order
    重复”的假 P1，导致已经入库的批次永远校不过。
    """
    md = make_md(book, ENTRIES)
    artifact = extract(md)
    capsys.readouterr()

    mds, js = validator.collect_inputs([str(book)])
    assert len(mds) == 1 and js == [artifact]

    monkeypatch.setattr(sys, "argv", ["validate_vocab_content.py", str(book)])
    assert validator.main() == 0
    out = capsys.readouterr().out
    assert "文件 1 份 · 词条 3 条" in out and "跳过 1 份" in out and "P1=0" in out

    monkeypatch.setattr(sys, "argv", ["validate_vocab_content.py", str(artifact)])
    assert validator.main() == 0, "单独校工件时不该误报缺管理字段"
    assert "文件 1 份 · 词条 3 条" in capsys.readouterr().out


def test_validator_writes_one_report_per_batch(book, monkeypatch, capsys):
    """跨批次跑一次要给每批各留一份报告，且各批只记自己的问题"""
    manifest = json.loads(json.dumps(MANIFEST))
    manifest["chapters"][0]["batches"].append({"id": "testbook-t01-b02", "word_count": 2})
    manifest["chapters"][0]["word_count"] = 5
    (book / "02-plan" / "series-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    md1 = make_md(book, ENTRIES)
    second = [
        {"word": "cat", "type": "word", "meaning": "猫", "phonetic": "/kæt/",
         "chapter_code": "t01", "sort_order": 4, "source_ref": "TST:t01:004"},
        {"word": "dog", "type": "word", "meaning": "", "phonetic": "/dɒɡ/",
         "chapter_code": "t01", "sort_order": 5, "source_ref": "TST:t01:005"},
    ]
    md2 = make_md(book, second, batch_id="testbook-t01-b02")

    monkeypatch.setattr(sys, "argv", ["validate_vocab_content.py", str(book), "--report"])
    assert validator.main() == 1, "第二批空释义属 P1，整体不通过"
    capsys.readouterr()

    reports = sorted(p.name for p in (book / "05-qa").glob("*-validate.md"))
    assert reports == ["testbook-t01-b01-validate.md", "testbook-t01-b02-validate.md"]
    text1 = (book / "05-qa" / "testbook-t01-b01-validate.md").read_text(encoding="utf-8")
    text2 = (book / "05-qa" / "testbook-t01-b02-validate.md").read_text(encoding="utf-8")
    assert md2.name in text2 and "必填字段 meaning" in text2
    assert md1.name not in text2, "b01 的结论不该抄进 b02 的报告"
    assert "✅ 自动项通过" in text1 and "❌" not in text1
