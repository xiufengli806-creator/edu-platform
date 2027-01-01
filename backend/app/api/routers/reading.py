"""
阅读闯关 API 路由
- 书库列表/详情/上传
- 按章节 AI 出题 + 闯关会话
- 提交判分与掌握度统计
"""
import os
import re
import random
import uuid
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Body
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_admin
from app.models.user import User
from app.models.student import Student
from app.models.question import Question
from app.models.reading import ReadingBook, ReadingBookQuestion, ReadingQuizSession, ReadingProgress
from app.schemas.reading import (
    ReadingBookListItem,
    ReadingBookDetail,
    ReadingQuizCreateRequest,
    ReadingQuizCreateResponse,
    ReadingQuestionPayload,
    ReadingQuizSubmitRequest,
    ReadingQuizSubmitResponse,
    ReadingBookStatsResponse,
)

router = APIRouter(prefix="/reading", tags=["阅读闯关"])

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "uploads", "reading")
FILES_DIR = os.path.join(UPLOAD_DIR, "files")  # epub/pdf 二进制文件存储

SUPPORTED_FORMATS = {".md", ".txt", ".epub", ".pdf"}
FORMAT_CONTENT_TYPES = {
    ".epub": "application/epub+zip",
    ".pdf": "application/pdf",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}


def _extract_epub_title(epub_bytes: bytes) -> str:
    """从 EPUB 的 OPF 元数据中提取书名"""
    try:
        with zipfile.ZipFile(__import__('io').BytesIO(epub_bytes)) as zf:
            # 找 container.xml -> rootfile -> OPF
            container = zf.read("META-INF/container.xml").decode("utf-8")
            root = ET.fromstring(container)
            ns = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
            rootfile = root.find(".//c:rootfile", ns)
            if rootfile is None:
                return ""
            opf_path = rootfile.get("full-path", "")
            opf_xml = zf.read(opf_path).decode("utf-8")
            opf_root = ET.fromstring(opf_xml)
            # 遍历命名空间找 dc:title
            for elem in opf_root.iter():
                if elem.tag.endswith("}title") or elem.tag == "title":
                    return (elem.text or "").strip()
    except Exception:
        pass
    return ""


def _extract_txt_title(txt: str, fallback: str) -> str:
    """从 txt 首行非空内容提取标题"""
    for line in txt.splitlines()[:10]:
        line = line.strip()
        if line and len(line) >= 2:
            return line[:100]
    return fallback


# ============ Markdown 工具 ============

HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$")


def parse_toc(content_md: str) -> List[Dict[str, Any]]:
    """解析 ##/### 标题生成目录，anchor 用 sec-{序号} 与前端渲染顺序保持一致"""
    toc = []
    idx = 0
    in_code_block = False
    for line in content_md.splitlines():
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue
        m = HEADING_RE.match(line)
        if m:
            idx += 1
            toc.append({
                "title": m.group(2).strip(),
                "level": len(m.group(1)),
                "anchor": f"sec-{idx}",
            })
    return toc


def split_sections(content_md: str) -> List[Dict[str, str]]:
    """按 ## 二级标题切分文档，返回 [{title, content}]

    首个 ## 之前的内容归入「开篇」章节。
    """
    sections: List[Dict[str, str]] = []
    current_title = "开篇"
    current_lines: List[str] = []
    in_code_block = False
    for line in content_md.splitlines():
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            current_lines.append(line)
            continue
        if not in_code_block and re.match(r"^##\s+", line):
            if current_lines:
                sections.append({"title": current_title, "content": "\n".join(current_lines).strip()})
            current_title = re.sub(r"^##\s+", "", line).strip()
            current_lines = [line]
        else:
            current_lines.append(line)
    if current_lines:
        sections.append({"title": current_title, "content": "\n".join(current_lines).strip()})
    return [s for s in sections if len(s["content"].strip()) > 50]


def count_words(content_md: str) -> int:
    return len(re.sub(r"\s+", "", content_md))


def mastery_level_of(rate_percent: int) -> str:
    if rate_percent >= 85:
        return "精通"
    if rate_percent >= 60:
        return "熟练"
    return "入门"


# ============ 书库接口 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")
    return student


async def _latest_mastery_map(db: AsyncSession, student_id: Optional[str], book_ids: List[str]) -> Dict[str, Dict[str, Any]]:
    """每本书最近一次已提交会话的掌握度"""
    if not student_id or not book_ids:
        return {}
    result = await db.execute(
        select(ReadingQuizSession)
        .where(
            ReadingQuizSession.student_id == student_id,
            ReadingQuizSession.book_id.in_(book_ids),
            ReadingQuizSession.status == "submitted",
        )
        .order_by(ReadingQuizSession.submitted_at.desc())
    )
    sessions = result.scalars().all()
    out: Dict[str, Dict[str, Any]] = {}
    quiz_counts: Dict[str, int] = {}
    for s in sessions:
        quiz_counts[s.book_id] = quiz_counts.get(s.book_id, 0) + 1
        if s.book_id not in out and s.total_count:
            out[s.book_id] = {
                "mastery": round(s.correct_count / s.total_count * 100),
                "section_stats": s.section_stats or {},
            }
    return {bid: {**out.get(bid, {}), "quiz_count": quiz_counts.get(bid, 0)} for bid in book_ids}


@router.get("/books", response_model=List[ReadingBookListItem])
async def list_books(
    category: Optional[str] = None,
    subject: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """书库列表（含当前学生掌握度）"""
    query = select(ReadingBook)
    if category:
        query = query.where(ReadingBook.category == category)
    if subject:
        query = query.where(ReadingBook.subject == subject)
    query = query.order_by(ReadingBook.created_at.asc())
    books = list((await db.execute(query)).scalars().all())
    if not books:
        return []

    book_ids = [b.id for b in books]

    # 学生掌握度（非学生角色不查）
    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    mastery_map = await _latest_mastery_map(db, student.id if student else None, book_ids)

    # 已生成题目数
    qcount_result = await db.execute(
        select(ReadingBookQuestion.book_id, func.count(ReadingBookQuestion.id))
        .where(ReadingBookQuestion.book_id.in_(book_ids))
        .group_by(ReadingBookQuestion.book_id)
    )
    qcount_map = dict(qcount_result.all())

    items = []
    for b in books:
        info = mastery_map.get(b.id, {})
        items.append(ReadingBookListItem(
            id=b.id,
            title=b.title,
            category=b.category,
            subject=b.subject,
            book_format=b.book_format or "md",
            word_count=b.word_count or 0,
            toc=b.toc,
            mastery=info.get("mastery"),
            quiz_count=info.get("quiz_count", 0),
            question_count=qcount_map.get(b.id, 0),
            created_at=b.created_at.isoformat() if b.created_at else "",
        ))
    return items


@router.get("/books/{book_id}", response_model=ReadingBookDetail)
async def get_book(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """书籍详情（完整 md + 目录）"""
    book = (await db.execute(select(ReadingBook).where(ReadingBook.id == book_id))).scalar_one_or_none()
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    mastery_map = await _latest_mastery_map(db, student.id if student else None, [book.id])
    return ReadingBookDetail(
        id=book.id,
        title=book.title,
        category=book.category,
        subject=book.subject,
        book_format=book.book_format or "md",
        word_count=book.word_count or 0,
        content_md=book.content_md,
        toc=book.toc,
        mastery=mastery_map.get(book.id, {}).get("mastery"),
        created_at=book.created_at.isoformat() if book.created_at else "",
    )


@router.post("/books/upload")
async def upload_book(
    file: UploadFile = File(...),
    category: str = Form("extra"),
    subject: str = Form("ZH"),
    admin_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """管理员上传文档入库（支持 md/txt/epub/pdf）"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="缺少文件名")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in SUPPORTED_FORMATS:
        raise HTTPException(status_code=400, detail=f"不支持的格式: {ext}，仅支持 {', '.join(SUPPORTED_FORMATS)}")

    raw = await file.read()
    book_format = ext.lstrip(".")  # md/txt/epub/pdf

    # 确定标题
    if book_format == "md":
        try:
            content_md = raw.decode("utf-8")
        except UnicodeDecodeError:
            content_md = raw.decode("gbk", errors="ignore")
        title_match = re.search(r"^#\s+(.+?)\s*$", content_md, re.MULTILINE)
        title = title_match.group(1).strip() if title_match else os.path.splitext(file.filename)[0]
        content_text = content_md
    elif book_format == "txt":
        try:
            content_md = raw.decode("utf-8")
        except UnicodeDecodeError:
            content_md = raw.decode("gbk", errors="ignore")
        title = _extract_txt_title(content_md, os.path.splitext(file.filename)[0])
        content_text = content_md
    elif book_format == "epub":
        content_md = None
        title = _extract_epub_title(raw) or os.path.splitext(file.filename)[0]
        content_text = ""
    else:  # pdf
        content_md = None
        title = os.path.splitext(file.filename)[0]
        content_text = ""

    # 留档文件
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    save_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:8]}_{file.filename}"
    save_path = os.path.join(UPLOAD_DIR, save_name)
    with open(save_path, "wb") as f:
        f.write(raw)

    # epub/pdf 额外存一份到 files 目录（用于下载）
    file_path = None
    if book_format in ("epub", "pdf"):
        os.makedirs(FILES_DIR, exist_ok=True)
        file_path = save_path  # 直接引用留档文件

    # 同名（source_path 相同）覆盖
    existing = (await db.execute(
        select(ReadingBook).where(ReadingBook.source_path == save_path)
    )).scalar_one_or_none()
    book = existing or ReadingBook(source_path=save_path)
    book.title = title
    book.category = category if category in ("curriculum", "extra") else "extra"
    book.subject = subject
    book.book_format = book_format
    book.file_path = file_path
    book.content_md = content_md
    book.toc = parse_toc(content_md) if content_md else None
    book.word_count = count_words(content_text) if content_text else 0
    db.add(book)
    await db.commit()
    await db.refresh(book)
    return {"id": book.id, "title": book.title, "book_format": book_format, "word_count": book.word_count, "toc_count": len(book.toc or [])}


@router.get("/books/{book_id}/file")
async def download_book_file(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """下载书籍二进制文件（epub/pdf）"""
    book = (await db.execute(select(ReadingBook).where(ReadingBook.id == book_id))).scalar_one_or_none()
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    if not book.file_path or not os.path.isfile(book.file_path):
        raise HTTPException(status_code=404, detail="文件不存在")
    ext = os.path.splitext(book.file_path)[1].lower()
    content_type = FORMAT_CONTENT_TYPES.get(ext, "application/octet-stream")
    return FileResponse(
        path=book.file_path,
        media_type=content_type,
        filename=os.path.basename(book.file_path),
    )


# ============ AI 出题 ============

def _build_reading_prompt(book_title: str, section_title: str, section_md: str, count: int) -> str:
    return f"""请根据下面这本书《{book_title}》中「{section_title}」章节的内容，出 {count} 道阅读理解测试题，用于检验小学生对内容的掌握情况。

【出题要求】
1. 题型混合：选择题(choice)、判断题(judgment)、填空题(fill_blank)，选择题至少占一半。
2. 所有题目的答案必须能在原文中找到依据，不要出超纲或有争议的问题。
3. 语言通俗，适合小学生阅读。
4. 选择题必须有4个选项，正确选项位置随机分布。
5. 填空题给出包含 ____ 的句子，并提供 word_bank（4个候选词，必须包含正确答案）。
6. 判断题的正确答案只能是"对"或"错"。

【输出格式】严格输出 JSON，不要输出其他内容：
```json
{{"questions": [
  {{"question_type": "choice", "question_text": "题干", "options": ["选项1", "选项2", "选项3", "选项4"], "correct_answer": "A", "explanation": "解析", "difficulty": 2}},
  {{"question_type": "judgment", "question_text": "判断陈述", "correct_answer": "对", "explanation": "解析", "difficulty": 2}},
  {{"question_type": "fill_blank", "question_text": "含____的句子", "word_bank": ["词1", "词2", "词3", "词4"], "correct_answer": "词1", "explanation": "解析", "difficulty": 2}}
]}}
```

【章节原文】
{section_md[:4000]}
"""


async def _generate_section_questions(
    db: AsyncSession,
    book: ReadingBook,
    section: Dict[str, str],
    count: int,
    created_by: str,
) -> List[Question]:
    """对单个章节调用 AI 出题并入库（含书籍关联）"""
    from app.api.routers.question_generate import _call_ai_for_questions

    prompt = _build_reading_prompt(book.title, section["title"], section["content"], count)
    try:
        ai_questions = await _call_ai_for_questions(prompt, count)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI出题失败：{e}")

    created: List[Question] = []
    type_alias = {"judge": "judgment", "fill": "fill_blank", "multiple_choice": "choice", "single_choice": "choice"}
    for q_data in ai_questions:
        try:
            q_type = type_alias.get(q_data.get("question_type", ""), q_data.get("question_type", ""))
            if q_type not in ("choice", "judgment", "fill_blank"):
                continue
            content: Dict[str, Any] = {"text": q_data.get("question_text", "")}
            if q_type == "choice":
                options = q_data.get("options") or []
                if len(options) < 2:
                    continue
                content["options"] = options
            if q_type == "fill_blank":
                word_bank = q_data.get("word_bank") or []
                if word_bank:
                    content["word_bank"] = word_bank
            correct = q_data.get("correct_answer", "")
            if not content["text"] or not correct:
                continue
            question = Question(
                subject=book.subject or "ZH",
                question_type=q_type,
                difficulty=int(q_data.get("difficulty", 2)),
                content=content,
                answer={"correct": str(correct)},
                analysis=q_data.get("explanation", ""),
                source="reading_generate",
                created_by=created_by,
            )
            db.add(question)
            await db.flush()
            db.add(ReadingBookQuestion(book_id=book.id, question_id=question.id, section_title=section["title"]))
            created.append(question)
        except Exception:
            continue
    if created:
        await db.commit()
    return created


async def _question_payload(db: AsyncSession, question: Question, section_map: Dict[str, str]) -> ReadingQuestionPayload:
    return ReadingQuestionPayload(
        id=question.id,
        question_type=question.question_type,
        content=question.content or {},
        section_title=section_map.get(question.id),
    )


@router.post("/books/{book_id}/quiz", response_model=ReadingQuizCreateResponse)
async def create_quiz(
    book_id: str,
    req: ReadingQuizCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建阅读闯关会话：优先抽已有题，不足时按章节 AI 补题"""
    student = await _get_student(current_user, db)
    book = (await db.execute(select(ReadingBook).where(ReadingBook.id == book_id))).scalar_one_or_none()
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    if book.book_format not in ("md", "txt") or not book.content_md:
        raise HTTPException(status_code=400, detail="该格式不支持闯关出题")

    # 已做过的题（本书历史会话）
    done_result = await db.execute(
        select(ReadingQuizSession.question_ids).where(
            ReadingQuizSession.student_id == student.id,
            ReadingQuizSession.book_id == book.id,
        )
    )
    done_ids = set()
    for (ids,) in done_result.all():
        done_ids.update(ids or [])

    # 题库已有题
    link_query = (
        select(ReadingBookQuestion, Question)
        .join(Question, Question.id == ReadingBookQuestion.question_id)
        .where(ReadingBookQuestion.book_id == book.id)
    )
    if req.section_title:
        link_query = link_query.where(ReadingBookQuestion.section_title == req.section_title)
    rows = (await db.execute(link_query)).all()

    section_map: Dict[str, str] = {}
    pool: List[Question] = []
    for link, q in rows:
        if q.id in done_ids:
            continue
        pool.append(q)
        section_map[q.id] = link.section_title

    picked = pool[:req.question_count]
    random.shuffle(picked)

    # 不足时 AI 补题
    need = req.question_count - len(picked)
    if need > 0:
        sections = split_sections(book.content_md)
        if req.section_title:
            sections = [s for s in sections if s["title"] == req.section_title] or sections
        if not sections:
            raise HTTPException(status_code=400, detail="该文档无法切分出有效章节")
        # 优先挑题量少/未覆盖的章节
        covered = {r.section_title for r, _ in rows}
        candidates = [s for s in sections if s["title"] not in covered] or sections
        section = random.choice(candidates)
        new_qs = await _generate_section_questions(db, book, section, need, current_user.id)
        for q in new_qs:
            section_map[q.id] = section["title"]
        picked.extend(new_qs[:need])

    if not picked:
        raise HTTPException(status_code=502, detail="未能生成题目，请稍后重试")

    random.shuffle(picked)
    session = ReadingQuizSession(
        student_id=student.id,
        book_id=book.id,
        question_ids=[q.id for q in picked],
        status="in_progress",
        total_count=len(picked),
    )
    db.add(session)
    await db.commit()

    return ReadingQuizCreateResponse(
        session_id=session.id,
        book_id=book.id,
        book_title=book.title,
        questions=[await _question_payload(db, q, section_map) for q in picked],
    )


# ============ 提交判分 ============

def _judge_answer(question: Question, student_answer: str) -> int:
    """复用随手练判分规则"""
    from app.api.routers.practice import _judge_answer as practice_judge
    return practice_judge(question, student_answer)


@router.post("/quiz/{session_id}/submit", response_model=ReadingQuizSubmitResponse)
async def submit_quiz(
    session_id: str,
    req: ReadingQuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交闯关答案：判分 + 分章节统计"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ReadingQuizSession).where(
            ReadingQuizSession.id == session_id,
            ReadingQuizSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="闯关会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="该闯关已提交过")
    if not req.answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    q_map = {q.id: q for q in (await db.execute(
        select(Question).where(Question.id.in_(session.question_ids or []))
    )).scalars().all()}

    # 题目章节归属
    link_map = dict((await db.execute(
        select(ReadingBookQuestion.question_id, ReadingBookQuestion.section_title)
        .where(ReadingBookQuestion.question_id.in_(session.question_ids or []))
    )).all())

    details = []
    correct_count = 0
    section_acc: Dict[str, Dict[str, int]] = {}
    for item in req.answers:
        question = q_map.get(item.question_id)
        if not question:
            continue
        is_correct = _judge_answer(question, item.answer)
        correct_count += is_correct
        section = link_map.get(question.id) or "未分章"
        acc = section_acc.setdefault(section, {"total": 0, "correct": 0})
        acc["total"] += 1
        acc["correct"] += is_correct
        details.append({
            "question_id": question.id,
            "question_text": (question.content or {}).get("text", ""),
            "question_type": question.question_type,
            "options": (question.content or {}).get("options"),
            "student_answer": item.answer,
            "correct_answer": str((question.answer or {}).get("correct", "")),
            "analysis": question.analysis or "",
            "section_title": section,
            "is_correct": is_correct,
        })

    section_stats = {
        title: {**acc, "rate": round(acc["correct"] / acc["total"], 2) if acc["total"] else 0}
        for title, acc in section_acc.items()
    }
    total = len(details)
    mastery = round(correct_count / total * 100) if total else 0

    session.details = details
    session.correct_count = correct_count
    session.total_count = total
    session.section_stats = section_stats
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    await db.commit()

    return ReadingQuizSubmitResponse(
        session_id=session.id,
        total_count=total,
        correct_count=correct_count,
        mastery=mastery,
        mastery_level=mastery_level_of(mastery),
        details=details,
        section_stats=section_stats,
    )


@router.get("/quiz/{session_id}", response_model=ReadingQuizSubmitResponse)
async def get_quiz_result(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查询已提交闯关的结果（刷新结果页用）"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ReadingQuizSession).where(
            ReadingQuizSession.id == session_id,
            ReadingQuizSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session or session.status != "submitted":
        raise HTTPException(status_code=404, detail="闯关结果不存在")
    total = session.total_count or 0
    mastery = round(session.correct_count / total * 100) if total else 0
    return ReadingQuizSubmitResponse(
        session_id=session.id,
        total_count=total,
        correct_count=session.correct_count or 0,
        mastery=mastery,
        mastery_level=mastery_level_of(mastery),
        details=session.details or [],
        section_stats=session.section_stats or {},
    )


@router.get("/books/{book_id}/stats", response_model=ReadingBookStatsResponse)
async def get_book_stats(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """某本书的掌握度统计（最近一次闯关）"""
    student = await _get_student(current_user, db)
    info = (await _latest_mastery_map(db, student.id, [book_id])).get(book_id, {})
    mastery = info.get("mastery")
    return ReadingBookStatsResponse(
        book_id=book_id,
        mastery=mastery,
        mastery_level=mastery_level_of(mastery) if mastery is not None else None,
        quiz_count=info.get("quiz_count", 0),
        section_stats=info.get("section_stats", {}),
    )


# ============ 阅读进度 ============

@router.get("/books/{book_id}/progress")
async def get_reading_progress(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取某本书的阅读进度"""
    student = await _get_student(current_user, db)
    progress = (await db.execute(
        select(ReadingProgress).where(
            ReadingProgress.student_id == student.id,
            ReadingProgress.book_id == book_id,
        )
    )).scalar_one_or_none()
    if not progress:
        return {"scroll_percent": 0, "current_section": None}
    return {"scroll_percent": progress.scroll_percent, "current_section": progress.current_section}


class ReadingProgressUpdate(BaseModel):
    scroll_percent: int = Field(0, ge=0, le=100)
    current_section: Optional[str] = None


@router.put("/books/{book_id}/progress")
async def update_reading_progress(
    book_id: str,
    data: ReadingProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新阅读进度"""
    student = await _get_student(current_user, db)
    progress = (await db.execute(
        select(ReadingProgress).where(
            ReadingProgress.student_id == student.id,
            ReadingProgress.book_id == book_id,
        )
    )).scalar_one_or_none()
    if not progress:
        progress = ReadingProgress(student_id=student.id, book_id=book_id)
        db.add(progress)
    progress.scroll_percent = max(0, min(100, data.scroll_percent))
    progress.current_section = data.current_section
    await db.commit()
    return {"scroll_percent": progress.scroll_percent, "current_section": progress.current_section}


# ============ MD 转 EPUB 导出 ============

EXPORT_DIR = os.path.join(UPLOAD_DIR, "exports")  # 导出的 EPUB 临时存储


@router.get("/books/{book_id}/export-epub")
async def export_epub(
    book_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """将 MD 格式的书籍转换为 EPUB 并下载"""
    book = (await db.execute(select(ReadingBook).where(ReadingBook.id == book_id))).scalar_one_or_none()
    if not book:
        raise HTTPException(status_code=404, detail="书籍不存在")
    if book.book_format not in ("md", "txt") or not book.content_md:
        raise HTTPException(status_code=400, detail="该书籍格式不支持导出 EPUB，仅支持 MD/TXT 格式")

    try:
        # 导入 md2epub 转换函数
        import sys
        scripts_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        from md2epub import parse_document, build_epub

        # 准备输出目录
        os.makedirs(EXPORT_DIR, exist_ok=True)
        output_path = os.path.join(EXPORT_DIR, f"{book_id}.epub")

        # 解析 MD 文档
        doc = parse_document(book.content_md)
        if not doc['title']:
            doc['title'] = book.title

        # 构建 EPUB
        build_epub(doc, "AI学习平台", output_path, intros=None)

        # 返回文件
        return FileResponse(
            path=output_path,
            media_type="application/epub+zip",
            filename=f"{book.title}.epub",
        )
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"EPUB 转换模块未安装: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"EPUB 转换失败: {e}")
