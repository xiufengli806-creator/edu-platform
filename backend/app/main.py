import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.middleware import (
    ErrorHandlingMiddleware,
    JsonGZipMiddleware,
    RequestLoggingMiddleware,
    SecurityHeadersMiddleware,
    ErrorResponse,
)
from app.core.response import APIResponse, ErrorCode
from app.api.routers import learning_methods, video_dictation
from app.api.routers import power_up
from app.api.routers import auth, users, classes, questions, exams, assignments, submissions, mistakes, analytics, parent, explanations, scraper, demo_answer, ocr_demo, knowledge_import, ai_assistant, question_generate, portal, characters, pinyin, knowledge_graph, practice, speech, wordcards, roleplay, vocab, vocab_book, vocab_series, math, app_version, reading, paper_submissions, learning_park, grammar, dialogue, distill, dictation, listening, video, answer_check, notes, math_thinking, policy, learning_loops
from app.core.database import engine, AsyncSessionLocal
from sqlalchemy import text

# Configure logging
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    print(f"Starting {settings.APP_NAME}...")
    
    # Create tables if not exist (for SQLite)
    async with engine.begin() as conn:
        # Create knowledge_explanations table
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS knowledge_explanations (
                id VARCHAR(36) PRIMARY KEY,
                knowledge_point_id VARCHAR(36) NOT NULL,
                title VARCHAR(200),
                summary TEXT,
                content TEXT,
                examples TEXT,
                key_points TEXT,
                sections TEXT,
                estimated_time INTEGER DEFAULT 5,
                view_count INTEGER DEFAULT 0,
                question_count INTEGER DEFAULT 0,
                ai_generated INTEGER DEFAULT 0,
                created_by VARCHAR(36),
                created_at VARCHAR(30),
                updated_at VARCHAR(30),
                FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(id) ON DELETE CASCADE,
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
                UNIQUE(knowledge_point_id)
            )
        '''))
        # Create explanation_learning_records table
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS explanation_learning_records (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(36) NOT NULL,
                explanation_id VARCHAR(36) NOT NULL,
                progress INTEGER DEFAULT 0,
                time_spent INTEGER DEFAULT 0,
                last_position INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'not_started',
                completed_at VARCHAR(30),
                created_at VARCHAR(30),
                updated_at VARCHAR(30),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (explanation_id) REFERENCES knowledge_explanations(id) ON DELETE CASCADE,
                UNIQUE(user_id, explanation_id)
            )
        '''))
        # Create indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_kp_exp ON knowledge_explanations(knowledge_point_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_elr_user ON explanation_learning_records(user_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_elr_exp ON explanation_learning_records(explanation_id)'))
        
        # Create scraper tables
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS scrape_tasks (
                id VARCHAR(36) PRIMARY KEY,
                task_type VARCHAR(20) NOT NULL,
                target_url TEXT NOT NULL,
                source_site VARCHAR(100),
                scraper_type VARCHAR(20) DEFAULT 'http',
                status VARCHAR(20) DEFAULT 'pending',
                config TEXT,
                result_count INTEGER DEFAULT 0,
                error_message TEXT,
                created_by VARCHAR(36),
                created_at VARCHAR(30),
                completed_at VARCHAR(30),
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS scrape_results (
                id VARCHAR(36) PRIMARY KEY,
                task_id VARCHAR(36) NOT NULL,
                source_url TEXT,
                raw_content TEXT,
                parsed_data TEXT,
                target_type VARCHAR(20),
                target_id VARCHAR(36),
                ai_confidence DECIMAL(3,2),
                status VARCHAR(20) DEFAULT 'pending',
                review_note TEXT,
                reviewed_by VARCHAR(36),
                reviewed_at VARCHAR(30),
                created_at VARCHAR(30),
                FOREIGN KEY (task_id) REFERENCES scrape_tasks(id) ON DELETE CASCADE,
                FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS scraper_sites (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                domain VARCHAR(100) NOT NULL UNIQUE,
                site_type VARCHAR(20),
                scraper_type VARCHAR(20) DEFAULT 'http',
                config TEXT,
                headers TEXT,
                cookies TEXT,
                enabled INTEGER DEFAULT 1,
                description TEXT,
                last_scraped_at VARCHAR(30),
                created_at VARCHAR(30),
                updated_at VARCHAR(30)
            )
        '''))
        # Create scraper indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_st_type ON scrape_tasks(task_type)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_st_status ON scrape_tasks(status)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_sr_task ON scrape_results(task_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_sr_status ON scrape_results(status)'))
        
        # Create answer sheet tables for demo
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS answer_sheets (
                id VARCHAR(36) PRIMARY KEY,
                exam_id VARCHAR(36) NOT NULL,
                student_id VARCHAR(36),
                image_url TEXT NOT NULL,
                image_path VARCHAR(500),
                ocr_provider VARCHAR(50) DEFAULT 'aliyun',
                ocr_raw_result TEXT,
                ocr_confidence DECIMAL(3,2),
                parsed_answers TEXT,
                total_score DECIMAL(5,1) DEFAULT 0,
                total_questions INTEGER DEFAULT 0,
                correct_count INTEGER DEFAULT 0,
                wrong_count INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'pending',
                error_message TEXT,
                created_at VARCHAR(30),
                processed_at VARCHAR(30),
                FOREIGN KEY (exam_id) REFERENCES exams(id) ON DELETE CASCADE,
                FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE SET NULL
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS answer_sheet_items (
                id VARCHAR(36) PRIMARY KEY,
                answer_sheet_id VARCHAR(36) NOT NULL,
                question_number INTEGER NOT NULL,
                exam_question_id VARCHAR(36),
                student_answer VARCHAR(100),
                correct_answer VARCHAR(100),
                ocr_text TEXT,
                ocr_confidence DECIMAL(3,2),
                is_correct INTEGER DEFAULT 0,
                score DECIMAL(5,1) DEFAULT 0,
                max_score DECIMAL(5,1) DEFAULT 0,
                created_at VARCHAR(30),
                FOREIGN KEY (answer_sheet_id) REFERENCES answer_sheets(id) ON DELETE CASCADE,
                FOREIGN KEY (exam_question_id) REFERENCES exam_questions(id) ON DELETE SET NULL
            )
        '''))
        # Create answer sheet indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_as_exam ON answer_sheets(exam_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_as_student ON answer_sheets(student_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_as_status ON answer_sheets(status)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_asi_sheet ON answer_sheet_items(answer_sheet_id)'))
        
        # Create textbook tables for knowledge point import
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS textbooks (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(100),
                publisher VARCHAR(50),
                subject VARCHAR(20),
                grade INTEGER,
                semester VARCHAR(10),
                version VARCHAR(20),
                isbn VARCHAR(20),
                chapter_count INTEGER DEFAULT 0,
                knowledge_point_count INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'active',
                created_at VARCHAR(30),
                updated_at VARCHAR(30)
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS chapters (
                id VARCHAR(36) PRIMARY KEY,
                textbook_id VARCHAR(36) NOT NULL,
                chapter_code VARCHAR(20),
                title VARCHAR(100),
                parent_id VARCHAR(36),
                level INTEGER DEFAULT 1,
                order_index INTEGER,
                description TEXT,
                teaching_hours INTEGER,
                knowledge_point_count INTEGER DEFAULT 0,
                created_at VARCHAR(30),
                FOREIGN KEY (textbook_id) REFERENCES textbooks(id) ON DELETE CASCADE,
                FOREIGN KEY (parent_id) REFERENCES chapters(id) ON DELETE CASCADE
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS exam_points (
                id VARCHAR(36) PRIMARY KEY,
                knowledge_point_id VARCHAR(36) NOT NULL,
                code VARCHAR(50) UNIQUE,
                name VARCHAR(100),
                description TEXT,
                exam_types TEXT,
                question_types TEXT,
                frequency INTEGER DEFAULT 3,
                difficulty INTEGER DEFAULT 3,
                appear_count INTEGER DEFAULT 0,
                example_question_ids TEXT,
                created_at VARCHAR(30),
                FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(id) ON DELETE CASCADE
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS chapter_knowledge_points (
                id VARCHAR(36) PRIMARY KEY,
                chapter_id VARCHAR(36) NOT NULL,
                knowledge_point_id VARCHAR(36) NOT NULL,
                order_index INTEGER,
                is_core INTEGER DEFAULT 0,
                teaching_hours INTEGER,
                created_at VARCHAR(30),
                FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
                FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(id) ON DELETE CASCADE
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS prompt_templates (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(100),
                category VARCHAR(50),
                description TEXT,
                prompt_content TEXT,
                output_format TEXT,
                use_count INTEGER DEFAULT 0,
                last_used_at VARCHAR(30),
                is_default INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'active',
                created_at VARCHAR(30),
                updated_at VARCHAR(30),
                created_by VARCHAR(36),
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
            )
        '''))
        # Create textbook indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_textbooks_subject ON textbooks(subject)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_chapters_textbook ON chapters(textbook_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_exam_points_kp ON exam_points(knowledge_point_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_ckp_chapter ON chapter_knowledge_points(chapter_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_ckp_kp ON chapter_knowledge_points(knowledge_point_id)'))
        
        # Create AI tasks table
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS ai_tasks (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(36) NOT NULL,
                command TEXT NOT NULL,
                task_type VARCHAR(30) DEFAULT 'custom',
                status VARCHAR(20) DEFAULT 'pending',
                intent_summary TEXT,
                keywords TEXT,
                output_structure VARCHAR(50) DEFAULT '文章',
                file_ids TEXT,
                urls TEXT,
                enable_web_fetch VARCHAR(10) DEFAULT 'false',
                source_content TEXT,
                result_content TEXT,
                error_message TEXT,
                export_format VARCHAR(20),
                export_path VARCHAR(255),
                created_at VARCHAR(30),
                updated_at VARCHAR(30),
                processed_at VARCHAR(30),
                exported_at VARCHAR(30),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        '''))
        # Create AI tasks indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_ai_tasks_user ON ai_tasks(user_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_ai_tasks_status ON ai_tasks(status)'))
        
        # Create character learning tables
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS grade_characters (
                id VARCHAR(36) PRIMARY KEY,
                grade INTEGER NOT NULL,
                semester VARCHAR(10) NOT NULL,
                unit VARCHAR(20),
                character VARCHAR(10) NOT NULL,
                pinyin VARCHAR(20),
                stroke_count INTEGER,
                radical VARCHAR(10),
                structure VARCHAR(20),
                words TEXT,
                order_index INTEGER DEFAULT 0,
                is_required INTEGER DEFAULT 1,
                created_at DATETIME NOT NULL
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS student_character_records (
                id VARCHAR(36) PRIMARY KEY,
                student_id VARCHAR(36) NOT NULL,
                character_id VARCHAR(36) NOT NULL,
                character VARCHAR(10) NOT NULL,
                status VARCHAR(20) DEFAULT 'unknown',
                review_count INTEGER DEFAULT 0,
                correct_count INTEGER DEFAULT 0,
                last_reviewed_at DATETIME,
                mastered_at DATETIME,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL,
                FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (character_id) REFERENCES grade_characters(id) ON DELETE CASCADE
            )
        '''))
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS character_stories (
                id VARCHAR(36) PRIMARY KEY,
                student_id VARCHAR(36) NOT NULL,
                title VARCHAR(100),
                content TEXT NOT NULL,
                characters_used TEXT NOT NULL,
                extra_characters TEXT,
                image_url VARCHAR(500),
                image_svg TEXT,
                grade INTEGER,
                semester VARCHAR(10),
                read_count INTEGER DEFAULT 0,
                is_read INTEGER DEFAULT 0,
                created_at DATETIME NOT NULL,
                FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
            )
        '''))
        # Create character learning indexes
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_gc_grade ON grade_characters(grade, semester)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_gc_unit ON grade_characters(grade, semester, unit)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_scr_student ON student_character_records(student_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_scr_status ON student_character_records(status)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_cs_student ON character_stories(student_id)'))
        
        # ============ 认知诊断功能表 ============
        # AI诊断报告缓存表
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS answer_diagnoses (
                id VARCHAR(36) PRIMARY KEY,
                submission_id VARCHAR(36) NOT NULL,
                question_id VARCHAR(36) NOT NULL,
                student_id VARCHAR(36) NOT NULL,
                confidence VARCHAR(10),
                is_correct INTEGER DEFAULT 0,
                content TEXT,
                created_at DATETIME,
                FOREIGN KEY (submission_id) REFERENCES submissions(id) ON DELETE CASCADE,
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                UNIQUE(submission_id, question_id)
            )
        '''))
        # 学生×知识点掌握状态表
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS kp_mastery (
                id VARCHAR(36) PRIMARY KEY,
                student_id VARCHAR(36) NOT NULL,
                knowledge_point_id VARCHAR(36) NOT NULL,
                status VARCHAR(20) DEFAULT 'blank',
                total_count INTEGER DEFAULT 0,
                correct_count INTEGER DEFAULT 0,
                wrong_count INTEGER DEFAULT 0,
                confident_wrong_count INTEGER DEFAULT 0,
                unsure_count INTEGER DEFAULT 0,
                unknown_count INTEGER DEFAULT 0,
                lucky_guess_count INTEGER DEFAULT 0,
                recent_results TEXT,
                ai_advice TEXT,
                advice_stat_version INTEGER DEFAULT 0,
                created_at DATETIME,
                updated_at DATETIME,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (knowledge_point_id) REFERENCES knowledge_points(id) ON DELETE CASCADE,
                UNIQUE(student_id, knowledge_point_id)
            )
        '''))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_diag_submission ON answer_diagnoses(submission_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_diag_student ON answer_diagnoses(student_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_mastery_student ON kp_mastery(student_id)'))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_mastery_kp ON kp_mastery(knowledge_point_id)'))
        
        # Create app_versions table for version management
        await conn.execute(text('''
            CREATE TABLE IF NOT EXISTS app_versions (
                id VARCHAR(36) PRIMARY KEY,
                version_code INTEGER NOT NULL UNIQUE,
                version_name VARCHAR(50) NOT NULL,
                platform VARCHAR(20) DEFAULT 'android',
                apk_url VARCHAR(500),
                apk_size INTEGER,
                web_bundle_version VARCHAR(50),
                changelog TEXT,
                is_force_update BOOLEAN DEFAULT 0,
                is_published BOOLEAN DEFAULT 0,
                published_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        '''))
        await conn.execute(text('CREATE INDEX IF NOT EXISTS ix_app_versions_code ON app_versions(version_code)'))

        # 阅读闯关模块表（通过 ORM metadata 创建）
        from app.models.base import Base as _Base
        from app.models.reading import ReadingBook as _RB, ReadingBookQuestion as _RBQ, ReadingQuizSession as _RQS, ReadingProgress as _RP
        await conn.run_sync(_Base.metadata.create_all, tables=[_RB.__table__, _RBQ.__table__, _RQS.__table__, _RP.__table__])

        # 数学思维馆账号进度表
        from app.models.math_thinking import MathThinkingCardCourseVersion as _MTCV, MathThinkingProgress as _MTP
        await conn.run_sync(_Base.metadata.create_all, tables=[_MTP.__table__, _MTCV.__table__])
        mtp_cols = {r[1] for r in (await conn.execute(text('PRAGMA table_info(math_thinking_progress)'))).fetchall()}
        if mtp_cols and 'card_course_records' not in mtp_cols:
            await conn.execute(text("ALTER TABLE math_thinking_progress ADD COLUMN card_course_records JSON DEFAULT '{}'"))

        # reading_progress 旧表结构自愈：create_all 不会给已存在的表加列，
        # 模型改版（current_page → scroll_percent/current_section）后需手动补列，否则进度接口 500
        rp_cols = {r[1] for r in (await conn.execute(text('PRAGMA table_info(reading_progress)'))).fetchall()}
        if rp_cols and 'scroll_percent' not in rp_cols:
            await conn.execute(text('ALTER TABLE reading_progress ADD COLUMN scroll_percent INTEGER DEFAULT 0'))
        if rp_cols and 'current_section' not in rp_cols:
            await conn.execute(text('ALTER TABLE reading_progress ADD COLUMN current_section VARCHAR(200)'))

        # 知识乐园模块表（通过 ORM metadata 创建）
        from app.models.learning_park import (
            ParkDomain as _PD, ParkUnit as _PU, ParkUnitQuestion as _PUQ,
            ParkLevel as _PL, ParkLevelSession as _PLS, ParkLearnProgress as _PLP,
        )
        await conn.run_sync(_Base.metadata.create_all, tables=[
            _PD.__table__, _PU.__table__, _PUQ.__table__, _PL.__table__, _PLS.__table__, _PLP.__table__,
        ])

        # 主题词库模块表
        from app.models.vocab_book import VocabBook as _VB, VocabBookPlan as _VBP, VocabBookRecord as _VBR
        await conn.run_sync(_Base.metadata.create_all, tables=[_VB.__table__, _VBP.__table__, _VBR.__table__])

        # 词书（本）级学习计划表
        from app.models.vocab_series import VocabSeriesPlan as _VSP, VocabDictationState as _VDS
        await conn.run_sync(_Base.metadata.create_all, tables=[_VSP.__table__, _VDS.__table__])

        # 通用词书目录/分册/词条/词条记录表（新词书走 normalized 源）
        from app.models.vocab_catalog import (
            VocabSeriesCatalog as _VSC, VocabSeriesChapter as _VSCh,
            VocabEntry as _VE, VocabEntryRecord as _VER,
        )
        await conn.run_sync(_Base.metadata.create_all, tables=[
            _VSC.__table__, _VSCh.__table__, _VE.__table__, _VER.__table__,
        ])

        from app.models.pinyin import PinyinChallengeProgress
        await conn.run_sync(_Base.metadata.create_all, tables=[PinyinChallengeProgress.__table__])

        from app.models.daily_learning import DailyLearningEvent
        await conn.run_sync(_Base.metadata.create_all, tables=[DailyLearningEvent.__table__])

        # 英语听写模块表
        from app.models.dictation import DictationSession as _DS
        await conn.run_sync(_Base.metadata.create_all, tables=[_DS.__table__])

        # 英语听力练习模块表
        from app.models.listening import ListeningSession as _LS
        await conn.run_sync(_Base.metadata.create_all, tables=[_LS.__table__])

        # 记事本模块表（通用记事本，移植自 editbook）
        from app.models.note import Note as _Note, NoteAttachment as _NoteAtt
        await conn.run_sync(_Base.metadata.create_all, tables=[_Note.__table__, _NoteAtt.__table__])

        # 拼音小课堂：课程、进度、错题、跟读评测与每日成长
        from app.models.pinyin import (
            PinyinDailyActivity as _PDA, PinyinLessonContent as _PLC,
            PinyinLessonProgress as _PLP, PinyinMistake as _PM, PinyinReadingAttempt as _PRA,
        )
        await conn.run_sync(_Base.metadata.create_all, tables=[
            _PLP.__table__, _PM.__table__, _PRA.__table__, _PLC.__table__, _PDA.__table__,
        ])
    
    # 已有表加列（SQLite不支持IF NOT EXISTS加列，逐条独立事务容错执行）
    for alter_sql in [
        "ALTER TABLE answer_items ADD COLUMN confidence VARCHAR(10)",
        "ALTER TABLE mistake_records ADD COLUMN confidence VARCHAR(10)",
        "ALTER TABLE mistake_records ADD COLUMN entry_reason VARCHAR(20) DEFAULT 'wrong'",
        "ALTER TABLE kp_prerequisites ADD COLUMN source VARCHAR(10) DEFAULT 'manual'",
        # 记事本：分类与置顶（alembic 011 的启动自愈版，已存在则跳过）
        "ALTER TABLE notes ADD COLUMN category VARCHAR(50)",
        "ALTER TABLE notes ADD COLUMN pinned BOOLEAN NOT NULL DEFAULT 0",
        # 拼音三至五阶段：间隔复习与跟读记录（分项分数列已废弃，F16，仅为历史库兼容保留）
        "ALTER TABLE pinyin_mistakes ADD COLUMN next_review_at DATETIME",
        "ALTER TABLE pinyin_mistakes ADD COLUMN review_level INTEGER DEFAULT 0",
        "ALTER TABLE pinyin_reading_attempts ADD COLUMN initial_score INTEGER DEFAULT 0",
        "ALTER TABLE pinyin_reading_attempts ADD COLUMN final_score INTEGER DEFAULT 0",
        "ALTER TABLE pinyin_reading_attempts ADD COLUMN tone_score INTEGER DEFAULT 0",
        # 考区绑定（学习发展框架 §7）
        "ALTER TABLE students ADD COLUMN region_id VARCHAR(50)",
        "ALTER TABLE students ADD COLUMN region_year_id VARCHAR(20)",
    ]:
        try:
            async with engine.begin() as conn:
                await conn.execute(text(alter_sql))
        except Exception:
            pass  # 列已存在

    # 学习闭环表（卡点 → 练法 → 复测）
    try:
        from app.models.base import Base as _Base
        from app.models.learning_loop import LearningCheckpoint as _LCP, LearningLoop as _LL
        async with engine.begin() as conn:
            await conn.run_sync(_Base.metadata.create_all, tables=[_LCP.__table__, _LL.__table__])
    except Exception as exc:
        logger.warning("learning loop tables ensure failed: %s", exc)

    print("Database tables created/verified.")

    # 词书目录播种：表为空时把存量两本书（powerup/scene）登记进去，
    # 之后书架列表全部走目录表；已有行则跳过（不覆盖内容侧改过的元数据）
    try:
        from app.services.vocab_catalog import seed_catalog
        async with AsyncSessionLocal() as _session:
            seeded = await seed_catalog(_session)
            if seeded:
                print(f"Vocab series catalog seeded: {seeded} legacy entries.")
    except Exception as exc:  # 播种失败不影响服务启动，接口会退回 legacy 兜底
        logger.warning("词书目录播种失败: %s", exc)

    yield
    # Shutdown
    print(f"Shutting down {settings.APP_NAME}...")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add middlewares (order matters: last added is first executed)
# CORS middleware must be added LAST so it executes FIRST
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
# JSON 压缩放在最外层：等业务中间件拼完响应体再压，错误响应也一并压掉（SSE 不走这里）
app.add_middleware(JsonGZipMiddleware, minimum_size=1024)


# Exception handlers for standardized error responses
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions with standardized response"""
    error_code = ErrorCode.RES_NOT_FOUND if exc.status_code == 404 else ErrorCode.VAL_INVALID_INPUT
    if exc.status_code == 401:
        error_code = ErrorCode.AUTH_TOKEN_INVALID
    elif exc.status_code == 403:
        error_code = ErrorCode.AUTHZ_FORBIDDEN
    
    return JSONResponse(
        status_code=exc.status_code,
        content=APIResponse.error(
            code=error_code,
            message=str(exc.detail),
        ),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with standardized response"""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"],
        })
    
    return JSONResponse(
        status_code=422,
        content=APIResponse.error(
            code=ErrorCode.VAL_INVALID_INPUT,
            message="Validation error",
            details={"errors": errors},
        ),
    )

# Include routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(classes.router, prefix="/api/v1")
app.include_router(questions.router, prefix="/api/v1")
app.include_router(questions.knowledge_router, prefix="/api/v1")
app.include_router(exams.router, prefix="/api/v1")
app.include_router(assignments.router, prefix="/api/v1")
app.include_router(submissions.router, prefix="/api/v1")
app.include_router(mistakes.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(policy.router, prefix="/api/v1")
app.include_router(learning_loops.router, prefix="/api/v1")
app.include_router(learning_methods.router, prefix="/api/v1")
app.include_router(parent.router, prefix="/api/v1")
app.include_router(explanations.router, prefix="/api/v1")
app.include_router(scraper.router, prefix="/api/v1")
app.include_router(demo_answer.router, prefix="/api/v1")
app.include_router(ocr_demo.router, prefix="/api/v1")
app.include_router(knowledge_import.router, prefix="/api/v1")
app.include_router(ai_assistant.router, prefix="/api/v1")
app.include_router(question_generate.router, prefix="/api/v1")
app.include_router(portal.router, prefix="/api/v1")
app.include_router(characters.router, prefix="/api/v1")
app.include_router(pinyin.router, prefix="/api/v1")
app.include_router(knowledge_graph.router, prefix="/api/v1")
app.include_router(practice.router, prefix="/api/v1")
app.include_router(power_up.router, prefix="/api/v1")
app.include_router(speech.router, prefix="/api/v1")
app.include_router(wordcards.router, prefix="/api/v1")
app.include_router(roleplay.router, prefix="/api/v1")
app.include_router(vocab.router, prefix="/api/v1")
app.include_router(vocab_book.router, prefix="/api/v1")
app.include_router(vocab_series.router, prefix="/api/v1")
app.include_router(math.router, prefix="/api/v1")
app.include_router(math_thinking.router, prefix="/api/v1")
app.include_router(app_version.router, prefix="/api/v1")
app.include_router(learning_park.router, prefix="/api/v1")
app.include_router(reading.router, prefix="/api/v1")
app.include_router(grammar.router, prefix="/api/v1")
app.include_router(dialogue.router, prefix="/api/v1")
app.include_router(paper_submissions.router, prefix="/api/v1")
app.include_router(distill.router, prefix="/api/v1")
app.include_router(dictation.router, prefix="/api/v1")
app.include_router(video_dictation.router, prefix="/api/v1")
app.include_router(listening.router, prefix="/api/v1")
app.include_router(video.router, prefix="/api/v1")
# 记事本（通用记事本，移植自 editbook）
app.include_router(notes.router, prefix="/api/v1")
# 单题即时判分（只读不落库，复用整卷同一判分函数）
app.include_router(answer_check.router, prefix="/api/v1")

# 挂载上传文件静态服务（本地开发用，生产环境由 nginx 直接服务）
_uploads_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")
if os.path.isdir(_uploads_dir):
    app.mount("/uploads", StaticFiles(directory=_uploads_dir), name="uploads")


@app.get("/")
async def root():
    """Root endpoint"""
    return APIResponse.success(
        data={
            "name": settings.APP_NAME,
            "version": settings.VERSION,
            "docs": "/docs",
        },
        message=f"Welcome to {settings.APP_NAME}",
    )


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return APIResponse.success(
        data={"status": "healthy"},
        message="Service is running",
    )
