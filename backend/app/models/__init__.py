"""
Models package
"""
from app.models.base import Base
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.teacher import Teacher
from app.models.parent import Parent
from app.models.class_ import Class, class_students, class_teachers, parent_students
from app.models.question import Question, QuestionTag, QuestionKnowledgePoint
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite
from app.models.textbook import Textbook, Chapter, ExamPoint, ChapterKnowledgePoint, PromptTemplate
from app.models.exam import Exam, ExamQuestion, ExamStatus
from app.models.assignment import Assignment, AssignmentStatus, AssignmentSheet
from app.models.submission import Submission, SubmissionStatus, AnswerItem
from app.models.mistake_record import MistakeRecord
from app.models.explanation import KnowledgeExplanation, ExplanationLearningRecord
from app.models.scraper import ScrapeTask, ScrapeResult, ScraperSite
from app.models.answer_sheet import AnswerSheet, AnswerSheetItem, AnswerSheetStatus
from app.models.ai_assistant import AITask, TaskType, TaskStatus
from app.models.character import GradeCharacter, StudentCharacterRecord, CharacterStory, TextbookStandardCharacter
from app.models.practice import PracticeSession
from app.models.wordcard import WordCardRecord
from app.models.roleplay import RoleplayRecord
from app.models.cognition import AnswerDiagnosis, KnowledgePointMastery
from app.models.calc_session import CalcSession
from app.models.app_version import AppVersion
from app.models.paper_submission import PaperSubmission
from app.models.vocab_book import VocabBook, VocabBookPlan, VocabBookRecord
from app.models.vocab_series import VocabSeriesPlan
from app.models.vocab_catalog import (
    VocabSeriesCatalog, VocabSeriesChapter, VocabEntry, VocabEntryRecord,
)
from app.models.grammar import GrammarTopic, GrammarProgress
from app.models.dictation import DictationSession
from app.models.distill import DistillTask, DistillResult
from app.models.video import VideoCourse, VideoEpisode, VideoSentence, VideoProgress
from app.models.note import Note, NoteAttachment
from app.models.math_thinking import MathThinkingCardCourseVersion, MathThinkingProgress
from app.models.pinyin import (
    PinyinDailyActivity,
    PinyinLessonContent,
    PinyinLessonProgress,
    PinyinMistake,
    PinyinReadingAttempt,
)
from app.models.learning_loop import LearningCheckpoint, LearningLoop

__all__ = [
    "Base",
    "User",
    "UserRole",
    "Student",
    "Teacher",
    "Parent",
    "Class",
    "class_students",
    "class_teachers",
    "parent_students",
    "Question",
    "QuestionTag",
    "QuestionKnowledgePoint",
    "KnowledgePoint",
    "KnowledgePointPrerequisite",
    "Textbook",
    "Chapter",
    "ExamPoint",
    "ChapterKnowledgePoint",
    "PromptTemplate",
    "Exam",
    "ExamQuestion",
    "ExamStatus",
    "Assignment",
    "AssignmentStatus",
    "AssignmentSheet",
    "Submission",
    "SubmissionStatus",
    "AnswerItem",
    "MistakeRecord",
    "KnowledgeExplanation",
    "ExplanationLearningRecord",
    "ScrapeTask",
    "ScrapeResult",
    "ScraperSite",
    "AnswerSheet",
    "AnswerSheetItem",
    "AnswerSheetStatus",
    "AITask",
    "TaskType",
    "TaskStatus",
    "GradeCharacter",
    "StudentCharacterRecord",
    "CharacterStory",
    "TextbookStandardCharacter",
    "AnswerDiagnosis",
    "KnowledgePointMastery",
    "PracticeSession",
    "WordCardRecord",
    "RoleplayRecord",
    "CalcSession",
    "AppVersion",
    "PaperSubmission",
    "VocabBook",
    "VocabBookPlan",
    "VocabBookRecord",
    "VocabSeriesPlan",
    "VocabSeriesCatalog",
    "VocabSeriesChapter",
    "VocabEntry",
    "VocabEntryRecord",
    "GrammarTopic",
    "GrammarProgress",
    "DistillTask",
    "DistillResult",
    "DictationSession",
    "VideoCourse",
    "VideoEpisode",
    "VideoSentence",
    "VideoProgress",
    "Note",
    "NoteAttachment",
    "MathThinkingProgress",
    "MathThinkingCardCourseVersion",
    "PinyinLessonProgress",
    "PinyinMistake",
    "PinyinReadingAttempt",
    "PinyinLessonContent",
    "PinyinDailyActivity",
    "LearningCheckpoint",
    "LearningLoop",
]
