"""
识字学习相关数据模型
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey, Float
from sqlalchemy.orm import relationship

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class GradeCharacter(Base):
    """
    年级生字表 - 存储人教版各年级要求认识的生字
    """
    __tablename__ = "grade_characters"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    grade = Column(Integer, nullable=False)  # 年级: 1-6
    semester = Column(String(10), nullable=False)  # 学期: "upper"(上) / "lower"(下)
    unit = Column(String(20), nullable=True)  # 单元: "第1课" / "识字1" 等
    character = Column(String(10), nullable=False)  # 汉字
    pinyin = Column(String(20), nullable=True)  # 拼音
    stroke_count = Column(Integer, nullable=True)  # 笔画数
    radical = Column(String(10), nullable=True)  # 部首
    structure = Column(String(20), nullable=True)  # 结构: 左右/上下/独体/包围等
    words = Column(Text, nullable=True)  # 组词 (JSON数组)
    meaning = Column(String(200), nullable=True)  # 字义解释（小学生易懂，AI补全）
    example_sentence = Column(Text, nullable=True)  # 造句示例（AI补全）
    order_index = Column(Integer, default=0)  # 在该单元中的顺序
    is_required = Column(Boolean, default=True)  # 是否要求会认 (vs 会写)
    textbook_id = Column(String(36), ForeignKey("textbooks.id"), nullable=True)  # 所属教材
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    textbook = relationship("Textbook", foreign_keys=[textbook_id])


class StudentCharacterRecord(Base):
    """
    学生识字记录 - 记录每个学生对每个生字的掌握情况
    """
    __tablename__ = "student_character_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id"), nullable=False)  # 学生ID
    character_id = Column(String(36), ForeignKey("grade_characters.id"), nullable=False)  # 生字ID
    character = Column(String(10), nullable=False)  # 汉字（冗余存储，方便查询）
    status = Column(String(20), default="unknown")  # unknown/learning/mastered
    review_count = Column(Integer, default=0)  # 复习次数
    correct_count = Column(Integer, default=0)  # 正确次数
    last_reviewed_at = Column(DateTime, nullable=True)  # 最后复习时间
    mastered_at = Column(DateTime, nullable=True)  # 掌握时间
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    character_data = relationship("GradeCharacter", foreign_keys=[character_id])


class TextbookStandardCharacter(Base):
    """
    教材标准字表 - 存储课标要求每本教材应学的全量汉字
    用于对比已导入字数，计算覆盖率，追踪缺字
    """
    __tablename__ = "textbook_standard_characters"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    textbook_id = Column(String(36), ForeignKey("textbooks.id"), nullable=False)  # 所属教材
    character = Column(String(10), nullable=False)  # 汉字
    unit = Column(String(20), nullable=True)  # 单元（如：第1课、识字1）
    order_index = Column(Integer, default=0)  # 在该单元中的顺序
    is_required_write = Column(Boolean, default=False)  # 是否要求会写（vs 仅会认）
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    textbook = relationship("Textbook", foreign_keys=[textbook_id])


class CharacterStory(Base):
    """
    AI生成的识字故事 - 存储为学生生成的趣味故事
    """
    __tablename__ = "character_stories"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    title = Column(String(100), nullable=True)  # 故事标题
    content = Column(Text, nullable=False)  # 故事内容
    characters_used = Column(Text, nullable=False)  # 使用的目标生字 (JSON数组)
    extra_characters = Column(Text, nullable=True)  # 混入的其他生字 (JSON数组)
    image_url = Column(String(500), nullable=True)  # 插图URL
    image_svg = Column(Text, nullable=True)  # 矢量插图SVG
    grade = Column(Integer, nullable=True)  # 适用年级
    semester = Column(String(10), nullable=True)  # 适用学期
    read_count = Column(Integer, default=0)  # 阅读次数
    is_read = Column(Boolean, default=False)  # 是否已读

    # 阅读进度（阅读器按页翻阅，进度按页码百分比计算）
    reading_progress = Column(Integer, default=0)  # 阅读完成度 0-100
    current_page = Column(Integer, default=0)  # 最后阅读的页码（0基）
    total_pages = Column(Integer, default=0)  # 总页数（首次阅读时由前端回写）
    time_spent = Column(Integer, default=0)  # 累计阅读时长（秒）
    completed_at = Column(String(30), nullable=True)  # 读完时间

    # 教师审核
    is_hidden = Column(Boolean, default=False)  # 教师下架标记，学生端不再展示

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    def update_reading(self, page: int, total: int, time_increment: int = 0):
        """更新阅读进度

        Args:
            page: 当前页码（0基）
            total: 总页数
            time_increment: 阅读时长增量（秒）
        """
        self.current_page = max(0, page)
        if total > 0:
            self.total_pages = total
            self.reading_progress = min(100, round((page + 1) / total * 100))
        self.time_spent = (self.time_spent or 0) + max(0, time_increment)

        if self.reading_progress >= 100 and not self.completed_at:
            self.completed_at = datetime.utcnow().isoformat()
            self.is_read = True


class StoryQuizRecord(Base):
    """
    故事读后小测记录 - 记录每次小测的成绩与逐题明细
    题目由前端基于故事生字本地生成，此表仅存结果
    """
    __tablename__ = "story_quiz_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    story_id = Column(String(36), ForeignKey("character_stories.id", ondelete="CASCADE"), nullable=False, index=True)
    total_count = Column(Integer, default=0)  # 题目总数
    correct_count = Column(Integer, default=0)  # 答对数
    details = Column(Text, nullable=True)  # 逐题明细 JSON: [{character, question_type, is_correct}]
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
