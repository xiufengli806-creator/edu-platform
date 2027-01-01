"""
视频跟读模块数据模型
- VideoCourse: 课程/系列（小猪佩奇 / Wow! / Guess How Much I Love You）
- VideoEpisode: 剧集（一集视频，含转码后的 mp4 存储路径）
- VideoSentence: 逐句字幕（带起止毫秒时间戳，驱动"按句播放"）
- VideoProgress: 学生×剧集的句级学习进度（驱动 已学完/学习中/未学习 筛选）
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Boolean, UniqueConstraint
from sqlalchemy.dialects.sqlite import JSON

from app.models.base import Base


def generate_uuid():
    return str(uuid.uuid4())


class VideoCourse(Base):
    """视频课程（一个系列一条记录）

    series: peppa / wow / ghml（系列标识，用于分组与封面占位）
    status: updating(更新中) / completed(已完结)
    """
    __tablename__ = "video_courses"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(200), nullable=False, index=True)
    series = Column(String(50), nullable=False, index=True)  # peppa/wow/ghml
    cover_path = Column(String(500), nullable=True)  # 封面图（uploads/videos/covers/xxx.jpg）
    description = Column(String(500), nullable=True)
    category = Column(String(50), default="hot")  # 启蒙绘本/热门动画/口语交际 等归类
    status = Column(String(20), default="updating")  # updating/completed
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VideoCourse {self.id} {self.title}>"


class VideoEpisode(Base):
    """视频剧集（一集）

    season: 季号（一课程下多季，集序在该季内从 1 开始；同系列不同季可复用集序）
    video_path: 相对 uploads 根的视频路径，如 videos/wow/001.mp4
    ready: 校对完成后置 True，未 ready 的剧集不对学生展示
    """
    __tablename__ = "video_episodes"
    __table_args__ = (
        UniqueConstraint("course_id", "season", "episode_no", name="uq_video_episodes_course_season_no"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    course_id = Column(String(36), ForeignKey("video_courses.id", ondelete="CASCADE"), nullable=False, index=True)
    season = Column(Integer, default=1, nullable=False, index=True)  # 季号（默认 1，兼容单季系列）
    episode_no = Column(Integer, default=1)  # 集序（季内序号）
    title = Column(String(200), nullable=False)
    video_path = Column(String(500), nullable=False)  # 转码后 mp4 存储路径（相对 uploads）
    duration_ms = Column(Integer, default=0)
    sentence_count = Column(Integer, default=0)
    ready = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VideoEpisode {self.id} course={self.course_id} s{self.season} no={self.episode_no}>"


class VideoSentence(Base):
    """逐句字幕（按句播放的最小单位）

    idx: 句序号（0-based，与前端卡片序号一致）
    start_ms / end_ms: 该句在视频中的起止时间（毫秒），驱动 seek 与句末暂停
    """
    __tablename__ = "video_sentences"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    episode_id = Column(String(36), ForeignKey("video_episodes.id", ondelete="CASCADE"), nullable=False, index=True)
    idx = Column(Integer, nullable=False)
    start_ms = Column(Integer, default=0)
    end_ms = Column(Integer, default=0)
    en = Column(String(500), default="")
    zh = Column(String(500), default="")

    def __repr__(self):
        return f"<VideoSentence {self.episode_id}#{self.idx} {self.en[:20]}>"


class VideoProgress(Base):
    """学生对某剧集的学习进度（句级）

    last_sentence_idx: 上次停留的句子序号（续读定位）
    sentence_states: {"0": {"listened": true, "best_score": 82}, ...}
      - listened: 该句是否完整播放过
      - best_score: 该句 AI 跟读历史最高分（0-100，未跟读则无此键）
    """
    __tablename__ = "video_progress"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    student_id = Column(String(36), ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    episode_id = Column(String(36), ForeignKey("video_episodes.id", ondelete="CASCADE"), nullable=False, index=True)
    last_sentence_idx = Column(Integer, default=0)
    sentence_states = Column(JSON, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<VideoProgress student={self.student_id} episode={self.episode_id} @{self.last_sentence_idx}>"
