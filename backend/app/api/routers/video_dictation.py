"""Video dictation curated against the shared video and subtitle library."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers.video import _episode_thumb
from app.core.database import get_db
from app.core.deps import get_current_student
from app.models.video import VideoCourse, VideoEpisode, VideoSentence

router = APIRouter(
    prefix="/dictation/video",
    tags=["视频听写"],
    dependencies=[Depends(get_current_student)],
)

MUDDY_PUDDLES = "videos/peppa/peppa_Muddy_Puddles_001.mp4"

# Reviews are keyed by the subtitle's position and checked against its English
# text so an edited subtitle cannot silently inherit mismatched annotations.
LESSONS = {
    MUDDY_PUDDLES: {
        8: ("我们能出去玩吗？", [
            ("Can", "auxiliary", "能", "/kæn/"),
            ("we", "pronoun", "我们", "/wiː/"),
            ("go", "verb", "去", "/ɡəʊ/"),
            ("out", "adverb", "到外面", "/aʊt/"),
            ("to", "particle", "和 play 一起表示目的", "/tuː/"),
            ("play", "verb", "玩", "/pleɪ/"),
        ]),
        12: ("佩奇喜欢在泥坑里跳。", [
            ("Peppa", "proper", "佩奇", "/ˈpepə/"),
            ("loves", "verb", "非常喜欢", "/lʌvz/"),
            ("jumping", "verb", "跳", "/ˈdʒʌmpɪŋ/"),
            ("in", "preposition", "在……里", "/ɪn/"),
            ("muddy", "adjective", "泥泞的", "/ˈmʌdi/"),
            ("puddles", "noun", "水坑", "/ˈpʌdəlz/"),
        ]),
        13: ("我喜欢泥坑！", [
            ("I", "pronoun", "我", "/aɪ/"),
            ("love", "verb", "非常喜欢", "/lʌv/"),
            ("muddy", "adjective", "泥泞的", "/ˈmʌdi/"),
            ("puddles", "noun", "水坑", "/ˈpʌdəlz/"),
        ]),
        16: ("对不起，妈妈。", [
            ("Sorry", "interjection", "对不起", "/ˈsɒri/"),
            ("Mummy", "noun", "妈妈", "/ˈmʌmi/"),
        ]),
        22: ("佩奇找到一个小水坑。", [
            ("Peppa", "proper", "佩奇", "/ˈpepə/"),
            ("has", "auxiliary", "和 found 构成现在完成时", "/hæz/"),
            ("found", "verb", "找到", "/faʊnd/"),
            ("a", "article", "一个", "/ə/"),
            ("little", "adjective", "小的", "/ˈlɪtəl/"),
            ("puddle", "noun", "水坑", "/ˈpʌdəl/"),
        ]),
        23: ("乔治找到了一个大水坑。", [
            ("George", "proper", "乔治", "/dʒɔːdʒ/"),
            ("has", "auxiliary", "和 found 构成现在完成时", "/hæz/"),
            ("found", "verb", "找到", "/faʊnd/"),
            ("a", "article", "一个", "/ə/"),
            ("big", "adjective", "大的", "/bɪɡ/"),
            ("puddle", "noun", "水坑", "/ˈpʌdəl/"),
        ]),
        24: ("快看，乔治！", [
            ("Look", "verb", "看", "/lʊk/"),
            ("George", "proper", "乔治", "/dʒɔːdʒ/"),
        ]),
        25: ("这儿有个特别大的水坑。", [
            ("There's", "phrase", "有", "/ðeəz/"),
            ("a", "article", "一个", "/ə/"),
            ("really", "adverb", "非常", "/ˈrɪəli/"),
            ("big", "adjective", "大的", "/bɪɡ/"),
            ("puddle", "noun", "水坑", "/ˈpʌdəl/"),
        ]),
        26: ("乔治想第一个跳进大水坑。", [
            ("George", "proper", "乔治", "/dʒɔːdʒ/"),
            ("wants", "verb", "想要", "/wɒnts/"),
            ("to", "particle", "不定式标记", "/tuː/"),
            ("jump", "verb", "跳", "/dʒʌmp/"),
            ("into", "preposition", "进入", "/ˈɪntuː/"),
            ("the", "article", "特指这个水坑", "/ðə/"),
            ("big", "adjective", "大的", "/bɪɡ/"),
            ("puddle", "noun", "水坑", "/ˈpʌdəl/"),
            ("first", "adverb", "先", "/fɜːst/"),
        ]),
        27: ("等等，乔治！", [
            ("Stop", "verb", "停下", "/stɒp/"),
            ("George", "proper", "乔治", "/dʒɔːdʒ/"),
        ]),
        28: ("我得确认一下你跳进去安不安全。", [
            ("I", "pronoun", "我", "/aɪ/"),
            ("must", "auxiliary", "必须", "/mʌst/"),
            ("check", "verb", "确认", "/tʃek/"),
            ("if", "conjunction", "是否", "/ɪf/"),
            ("it's", "phrase", "它是", "/ɪts/"),
            ("safe", "adjective", "安全的", "/seɪf/"),
            ("for", "preposition", "对……来说", "/fɔː/"),
            ("you", "pronoun", "你", "/juː/"),
        ]),
        30: ("对你来说是安全的。", [
            ("It", "pronoun", "它", "/ɪt/"),
            ("is", "verb", "是", "/ɪz/"),
            ("safe", "adjective", "安全的", "/seɪf/"),
            ("for", "preposition", "对……来说", "/fɔː/"),
            ("you", "pronoun", "你", "/juː/"),
        ]),
        32: ("这只是泥巴。", [
            ("It's", "phrase", "它是", "/ɪts/"),
            ("only", "adverb", "只是", "/ˈəʊnli/"),
            ("mud", "noun", "泥巴", "/mʌd/"),
        ]),
        33: ("佩奇和乔治都喜欢在泥坑里跳。", [
            ("Peppa", "proper", "佩奇", "/ˈpepə/"),
            ("and", "conjunction", "和", "/ænd/"),
            ("George", "proper", "乔治", "/dʒɔːdʒ/"),
            ("love", "verb", "非常喜欢", "/lʌv/"),
            ("jumping", "verb", "跳", "/ˈdʒʌmpɪŋ/"),
            ("in", "preposition", "在……里", "/ɪn/"),
            ("muddy", "adjective", "泥泞的", "/ˈmʌdi/"),
            ("puddles", "noun", "水坑", "/ˈpʌdəlz/"),
        ]),
    },
}
TOKEN = re.compile(r"[a-zA-Z]+(?:['’-][a-zA-Z]+)*")


def normalized_words(text: str) -> list[str]:
    return TOKEN.findall(text.lower().replace("’", "'"))


class SentenceSubmission(BaseModel):
    answers: list[str] = Field(default_factory=list, max_length=100)
    reveal: bool = False


async def annotated_sentences(db: AsyncSession, episode: VideoEpisode):
    annotations = LESSONS[episode.video_path]
    rows = (await db.scalars(
        select(VideoSentence)
        .where(VideoSentence.episode_id == episode.id, VideoSentence.idx.in_(annotations))
        .order_by(VideoSentence.idx)
    )).all()
    for row in rows:
        translation, words = annotations[row.idx]
        if (
            0 <= row.start_ms < row.end_ms
            and normalized_words(row.en or "") == [word.lower() for word, *_ in words]
        ):
            yield row, translation, words


async def lesson_episode(db: AsyncSession, episode_id: str):
    episode = await db.scalar(select(VideoEpisode).where(
        VideoEpisode.id == episode_id,
        VideoEpisode.ready.is_(True),
        VideoEpisode.video_path.in_(LESSONS),
    ))
    if episode is None:
        raise HTTPException(404, "视频练习不存在")
    return episode


@router.get("/lessons")
async def list_lessons(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(
        select(VideoEpisode, VideoCourse.title)
        .join(VideoCourse, VideoCourse.id == VideoEpisode.course_id)
        .where(VideoEpisode.ready.is_(True), VideoEpisode.video_path.in_(LESSONS))
        .order_by(VideoCourse.sort_order, VideoEpisode.season, VideoEpisode.episode_no)
    )).all()
    lessons = []
    for episode, course_title in rows:
        count = len([sentence async for sentence in annotated_sentences(db, episode)])
        if count:
            lessons.append({
                "id": episode.id,
                "title": episode.title,
                "course_title": course_title,
                "cover_url": _episode_thumb(episode.video_path),
                "sentence_count": count,
            })
    return lessons


@router.get("/lessons/{episode_id}")
async def get_lesson(episode_id: str, db: AsyncSession = Depends(get_db)):
    episode = await lesson_episode(db, episode_id)
    return {
        "id": episode.id,
        "title": episode.title,
        "crop_bottom_percent": 16,  # The existing print has burned-in bilingual subtitles.
        "video_url": f"/api/v1/video/episodes/{episode.id}/file",
        "sentences": [
            {
                "idx": row.idx,
                "start_ms": row.start_ms,
                "end_ms": row.end_ms,
                "hint": translation,
                "word_count": len(words),
                "word_lengths": [len(word) for word, *_ in words],
            }
            async for row, translation, words in annotated_sentences(db, episode)
        ],
    }


@router.post("/lessons/{episode_id}/sentences/{idx}/check")
async def check_sentence(
    episode_id: str, idx: int, submission: SentenceSubmission, db: AsyncSession = Depends(get_db),
):
    episode = await lesson_episode(db, episode_id)
    async for row, translation, words in annotated_sentences(db, episode):
        if row.idx != idx:
            continue
        if not submission.reveal and (
            len(submission.answers) != len(words)
            or any(not answer.strip() or len(answer) > 100 for answer in submission.answers)
        ):
            raise HTTPException(422, "请逐词填完后提交")
        review = []
        for index, (word, pos, meaning, phonetic) in enumerate(words):
            answer = "" if submission.reveal else submission.answers[index].strip()
            review.append({
                "word": word, "pos": pos, "meaning": meaning, "phonetic": phonetic, "answer": answer,
                "correct": None if submission.reveal else answer.lower().replace("’", "'").strip(".,!?;:\"“”") == word.lower(),
            })
        status = "revealed" if submission.reveal else (
            "correct" if all(item["correct"] for item in review) else "incorrect"
        )
        return {"status": status, "text": row.en, "translation": translation, "words": review}
    raise HTTPException(404, "句子不存在")
