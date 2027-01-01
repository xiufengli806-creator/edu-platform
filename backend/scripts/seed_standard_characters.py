"""标准字表录入与数据修复脚本（直连数据库，幂等可重复执行）

做三件事：
1. 修复孤儿标准字表：把挂在已删除教材上的一年级上册280字，重新挂到现有"1年级上册"教材
2. 生字关联教材：为 textbook_id 为空的生字按 年级+学期 挂到对应语文教材（覆盖率统计依赖此关联）
3. 录入标准字表：一年级下册 / 二年级上册 / 二年级下册（部编版识字表·课文部分，
   语文园地"识字加油站"部分可能不全，可在管理端"标准字表"里追加修正）

用法:
    cd backend && source .venv/bin/activate（或 venv）
    python -m scripts.seed_standard_characters
"""
import asyncio
import sys
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select, update

from app.core.database import AsyncSessionLocal
from app.models.character import GradeCharacter, TextbookStandardCharacter
from app.models.textbook import Textbook

# ============ 部编版识字表（会认字，按单元分组） ============

# 一年级下册
GRADE1_LOWER_STANDARD = {
    "第一单元": "霜吹落降飘游池入姓氏李张古吴赵钱孙周王官清晴眼睛保护害事情请让病相遇喜欢怕言互令动万纯净",
    "第二单元": "吃忘井村叫毛主席乡亲战士面想告诉路京安门广非常壮观接觉再做各种样梦伙伴却趣这太阳道送忙尝香甜温暖该颜因",
    "第三单元": "块捉急直河行死信跟忽喊身只窝孤单种都邻居招呼静乐怎独跳绳讲得羽球戏排篮连运",
    "第四单元": "思床前光疑举望低故夜色胆敢往外勇窗乱偏散原像微端粽节总米间分豆肉带知据念虹座浇提洒挑兴镜拿照千裙",
    "第五单元": "蜻蜓迷藏造蚂蚁食粮蜘蛛网圆严寒酷暑凉晨细朝霞夕杨操场拔拍跑踢铃热闹锻炼体之初性善习教迁贵专幼玉器义",
    "第六单元": "首踪迹浮萍泉流爱柔荷露角珠摇躺晶停机展透翅膀唱朵腰坡沉伸潮湿呢空闷消息搬响",
    "第七单元": "具次丢哪新每平她些仔检查所钟元洗共已经坐装叹决定迟物虎熊通注意遍百舌鬼脸准第猴结掰扛满扔摘捧瓜抱蹦追",
    "第八单元": "棉娘治燕别干然奇颗瓢碧吐啦咕咚熟掉吓鹿逃命象野拦领壁墙蚊咬断您拨甩赶房傻转",
}

# 二年级上册
GRADE2_UPPER_STANDARD = {
    "第一单元": "塘脑袋灰哇教捕迎阿姨龟顶披鼓晒极傍越滴溪奔洋坏淹没冲毁屋猜屑稼植如为旅备纷刺底啪炸离察识粗",
    "第二单元": "滩艘军舰帆稻园孔桥翠队旗铜号领巾梧桐掌枫松柏装桦耐守疆银杉化桂世界雀锦雄鹰翔雁丛深处熊猫朋友季蝴蝶麦苗桑肥农归戴谷粒虽辛苦",
    "第三单元": "曹称员根柱议论重砍线止量玲详幅评奖催脏报另及懒并封削锅朝始刮胡修皂灯哄先闭紧润等吸粘汗额沙乏",
    "第四单元": "楼依尽欲穷层瀑布炉烟遥川南部些巨位每升闪狗够名湾片绕茂盛隐约省央丽华沟产梨香份坡枝搭淡收城市利",
    "第五单元": "沿答渴喝话际哪号堵缝当鹊劝趁将且腊狂吼复哀葫芦藤谢蚜盯邻治怪慢",
    "第六单元": "洪毒蛇兽伤灾难仍退继续认训被恢朱德扁担志伍泽敌陡争仗疼料敬泼族民敲驶容踩铺盆健康寿",
    "第七单元": "宿寺危辰恐惊似庐笼盖苍茫雾淘顽于暗岸街梁甚至切躲唱赶旺旁浑谁轻汽冒烫终",
    "第八单元": "假威转扯嗓派违抗爪趟纳闷受骗借狸酪捡俩拌帮匀嚷瞧便筝鼠折漂扎抓莓幸福吵句",
}

# 二年级下册
GRADE2_LOWER_STANDARD = {
    "第一单元": "莺拂堤柳醉咏妆丝绦裁剪脱袄寻羞遮掩探嫩符解触杜鹃邮递员原叔局堆礼邻居绚丽猬绒寄邓植格引注满休息龄",
    "第二单元": "锋昨冒留弯背洒温暖糕特嘛买粉糖蔗汁菜熬算销劳匹波纹像景恋舍求株拾骑跨",
    "第三单元": "州涌峰耸湾隔峡与陆谊浓齐奋传统贴宵巷祭舟艾堂乞巧郎饼赏菊甲骨类漂珍饰品随损易币财赚赔购贫菠煎腐茄烤鸭肉蛋炒爆炖蒸饺炸酱粥",
    "第四单元": "盒聊坪郁囱般精灵叮咛伞姨弟便教游戏母其案且拼滩堡插凶狠攻获旁轰药合记昆屁股尿净屎幸使劲泡逃撞饱晃烫悠",
    "第五单元": "寓则亡牢圈钻叼坊悔此焦筋疲喘截靠而肃晌悦诲棚驮磨挡伯刨蹄既",
    "第六单元": "晓慈毕竟映绝鹂鸣含岭泊压蝉垂户扑慌辨别忠实导盏稠稀针碰忽宇宙秘密航员必须固舱稳态系浴",
    "第七单元": "似耷咦竖竿舞烦店蹲寂寞罩编织颈袜匆袋卖塘牌坑挺舒集播撒茵灌缺泳愣怜挪仿佛抛纺怎布消失茧",
    "第八单元": "祖掏逗蔷薇逮忆纪必功反复式简便粗糙敬射值熔艰箭庄稼滋腾缸爹裂罕",
}

SEED_PLAN = [
    (1, "下", GRADE1_LOWER_STANDARD),
    (2, "上", GRADE2_UPPER_STANDARD),
    (2, "下", GRADE2_LOWER_STANDARD),
]

# 生字表 semester(upper/lower) -> 教材表 semester(上/下)
SEMESTER_MAP = {"upper": "上", "lower": "下"}


async def get_zh_textbook(db, grade: int, semester: str):
    """按年级+学期取语文教材"""
    result = await db.execute(
        select(Textbook).where(
            Textbook.subject == "ZH",
            Textbook.grade == grade,
            Textbook.semester == semester,
        )
    )
    return result.scalar_one_or_none()


async def fix_orphan_standard_chars(db):
    """把挂在已删除教材上的标准字表，重新挂到现有一年级上册教材"""
    tb = await get_zh_textbook(db, 1, "上")
    if not tb:
        print("⚠️ 未找到 1年级上册 语文教材，跳过孤儿修复")
        return

    # 找出 textbook_id 不在教材表里的标准字
    valid_ids = select(Textbook.id)
    result = await db.execute(
        select(TextbookStandardCharacter.textbook_id)
        .where(~TextbookStandardCharacter.textbook_id.in_(valid_ids))
        .distinct()
    )
    orphan_tb_ids = [row[0] for row in result.all()]
    if not orphan_tb_ids:
        print("✅ 标准字表无孤儿数据")
        return

    updated = await db.execute(
        update(TextbookStandardCharacter)
        .where(TextbookStandardCharacter.textbook_id.in_(orphan_tb_ids))
        .values(textbook_id=tb.id)
    )
    await db.commit()
    print(f"✅ 已把 {updated.rowcount} 条孤儿标准字重新挂到「{tb.name}」")


async def fix_orphan_grade_chars(db):
    """处理挂在已删除教材上的生字（学期格式也异常）：无学习记录则删除"""
    from app.models.character import StudentCharacterRecord

    result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.semester.notin_(["upper", "lower"]))
    )
    bad_chars = list(result.scalars().all())
    if not bad_chars:
        print("✅ 生字表无异常学期记录")
        return

    for c in bad_chars:
        ref = await db.execute(
            select(StudentCharacterRecord).where(
                StudentCharacterRecord.character_id == c.id
            ).limit(1)
        )
        if ref.scalar_one_or_none():
            # 有学习记录：只修正学期格式，保留数据
            c.semester = "upper" if c.semester == "上" else "lower"
            print(f"   ↻ 保留并修正学期：{c.character}")
        else:
            await db.delete(c)
            print(f"   ✗ 删除无引用的异常生字：{c.character}")
    await db.commit()


async def link_grade_chars_to_textbooks(db):
    """把 textbook_id 为空的生字挂到对应语文教材（覆盖率统计依赖）"""
    result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.textbook_id.is_(None))
    )
    unlinked = list(result.scalars().all())
    if not unlinked:
        print("✅ 所有生字均已关联教材")
        return

    tb_cache = {}
    linked = 0
    for c in unlinked:
        sem = SEMESTER_MAP.get(c.semester)
        if not sem:
            continue
        key = (c.grade, sem)
        if key not in tb_cache:
            tb_cache[key] = await get_zh_textbook(db, c.grade, sem)
        tb = tb_cache[key]
        if tb:
            c.textbook_id = tb.id
            linked += 1
    await db.commit()
    print(f"✅ 已把 {linked} 个生字关联到对应教材")


async def seed_standard_tables(db):
    """录入三册标准字表（已有数据的教材跳过，保证幂等）"""
    for grade, semester, units in SEED_PLAN:
        tb = await get_zh_textbook(db, grade, semester)
        label = f"{grade}年级{semester}册"
        if not tb:
            print(f"⚠️ 未找到 {label} 语文教材，跳过")
            continue

        existing = await db.execute(
            select(TextbookStandardCharacter).where(
                TextbookStandardCharacter.textbook_id == tb.id
            ).limit(1)
        )
        if existing.scalar_one_or_none():
            print(f"⏭  {label} 已有标准字表，跳过")
            continue

        seen = set()
        order = 0
        created = 0
        for unit, chars in units.items():
            for ch in chars.strip():
                if ch in seen:
                    continue
                seen.add(ch)
                db.add(TextbookStandardCharacter(
                    id=str(uuid.uuid4()),
                    textbook_id=tb.id,
                    character=ch,
                    unit=unit,
                    order_index=order,
                    is_required_write=False,
                    created_at=datetime.utcnow(),
                ))
                order += 1
                created += 1
        await db.commit()
        print(f"✅ {label} 标准字表已录入 {created} 字")


async def report_coverage(db):
    """输出各教材覆盖情况"""
    result = await db.execute(
        select(Textbook).where(Textbook.subject == "ZH").order_by(Textbook.grade, Textbook.semester)
    )
    print("\n===== 覆盖情况 =====")
    for tb in result.scalars().all():
        std = await db.execute(
            select(TextbookStandardCharacter.character).where(
                TextbookStandardCharacter.textbook_id == tb.id
            )
        )
        std_set = {row[0] for row in std.all()}
        if not std_set:
            continue
        imported = await db.execute(
            select(GradeCharacter.character).where(GradeCharacter.textbook_id == tb.id)
        )
        imported_set = {row[0] for row in imported.all()}
        matched = std_set & imported_set
        print(f"{tb.name}: 标准{len(std_set)}字 / 已导入{len(imported_set)}字 / 命中{len(matched)}字 / 缺{len(std_set - imported_set)}字")


async def main():
    async with AsyncSessionLocal() as db:
        print("== 第1步：修复孤儿标准字表 ==")
        await fix_orphan_standard_chars(db)
        print("\n== 第2步：处理异常生字 ==")
        await fix_orphan_grade_chars(db)
        print("\n== 第3步：生字关联教材 ==")
        await link_grade_chars_to_textbooks(db)
        print("\n== 第4步：录入三册标准字表 ==")
        await seed_standard_tables(db)
        await report_coverage(db)


if __name__ == "__main__":
    asyncio.run(main())
