"""
识字学习 API 路由
"""
import json
import random
from datetime import datetime, timedelta
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, and_, case, delete
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.response import APIResponse
from app.models.user import User, UserRole
from app.models.character import GradeCharacter, StudentCharacterRecord, CharacterStory, TextbookStandardCharacter, StoryQuizRecord
from app.models.textbook import Textbook
from app.models.pinyin import PinyinChallengeProgress

router = APIRouter(prefix="/characters", tags=["characters"])


# ============ Schemas ============

class CharacterResponse(BaseModel):
    id: str
    grade: int
    semester: str
    unit: Optional[str]
    character: str
    pinyin: Optional[str]
    stroke_count: Optional[int]
    radical: Optional[str]
    structure: Optional[str]
    words: Optional[List[str]]
    order_index: int


class CharacterMarkRequest(BaseModel):
    character_id: str
    status: str  # unknown/learning/mastered
    learn_once: bool = False


class StoryGenerateRequest(BaseModel):
    character_ids: List[str]
    grade: int
    semester: str
    theme: Optional[str] = "童话"  # 主题：冒险/校园/家庭/动物/科幻/童话
    word_count: Optional[int] = 200  # 字数：100/200/300/500
    extra_char_count: Optional[int] = 5  # 混入的其他生字数量
    illustration_style: Optional[str] = "卡通"  # 插图风格：卡通/水墨/简笔画


class StoryDeleteRequest(BaseModel):
    story_id: str


# ============ AI故事主题提示词模板 ============
# 每个主题包含：人物介绍、故事背景、主线剧情、风格要求，用于构建丰富的 AI 提示词
STORY_THEME_TEMPLATES = {
    # ────── 动画片系列 ──────
    "小猪佩奇": {
        "characters": """【佩奇】主角，5岁的粉红色小猪女孩，活泼开朗，好奇心强，喜欢跳泥坑，口头禅是"我是佩奇，这是我的弟弟乔治"。有时有点小骄傲，但心地善良。喜欢扮家家酒、当老师、探索新事物。
【乔治】佩奇的弟弟，2岁，还不太会说话，最爱恐龙玩具"恐龙先生"，口头禅是"恐龙！格伦伦伦"。经常跟着姐姐玩，容易哭但很快就好。
【猪爸爸】戴眼镜，憨厚幽默，肚子圆圆的，自称"肚子先生"。喜欢看书、种菜、吹气球，有时有点迷糊但很爱家。经常说"我在工作中很忙的"。
【猪妈妈】温柔贤惠，戴金色项链，是家里的"定海神针"。擅长做蛋糕、讲故事、弹钢琴。经常在佩奇和乔治需要帮助时出现。
【羚羊夫人】幼儿园老师，优雅有耐心，教孩子们唱歌跳舞。她的孩子们叫她"羚羊夫人"。
【小羊苏西】佩奇最好的朋友，白色小羊，聪明友善，经常和佩奇一起玩。两人有时会因为谁先玩而争吵，但很快和好。
【猪爷爷】佩奇的爷爷，住在乡下，有一个菜园，养了鸡。佩奇和乔治喜欢去爷爷家玩。
【猪奶奶】佩奇的奶奶，慈祥温和，经常烤蛋糕，会给佩奇和乔治讲故事。
【兔小姐】多面手，开超市、开冰淇淋店、开游乐场，是镇上最忙碌的人。
【其他朋友】小猫坎迪、小狗丹尼、小马佩德罗、小兔理查德等，都是佩奇幼儿园的同学。""",
        "background": "故事发生在英国南部一个温馨的小镇。佩奇一家住在山丘上的红色小房子里，家里有客厅、厨房、花园、佩奇和乔治的卧室。附近有幼儿园、超市、爷爷奶奶的乡下小屋、兔小姐的商店、游乐场、海边等。四季分明，春天有花，夏天可以去海边，秋天落叶，冬天会下雪。镇上住着各种动物家庭，大家和睦相处。""",
        "episodes": """【经典剧集参考】

第1集《泥坑》：雨后佩奇和乔治穿靴子去跳泥坑，遇到苏西一家，大家一起跳泥坑，猪爸爸也加入，最后所有人都在泥坑里跳。

第2集《恐龙先生丢了》：乔治的恐龙玩具不见了，全家人帮忙找，最后发现恐龙挂在树上，猪爸爸爬树取下来。

第3集《最好的朋友》：苏西来玩，佩奇和苏西玩扮家家酒，乔治也想加入但被拒绝，最后大家一起玩得很开心。

第6集《乔治第一天上幼儿园》：乔治第一次去幼儿园，一开始哭，但在羚羊夫人的照顾下逐渐适应，还交了新朋友。

第9集《爸爸的眼镜不见了》：猪爸爸找不到眼镜，全家人帮忙找，最后发现眼镜在猪爸爸的头上。

第12集《骑自行车》：佩奇学骑自行车，一开始摔倒，猪爸爸鼓励她，最后佩奇学会了。

第15集《野餐》：全家去野餐，遇到蚂蚁，猪爸爸把食物分享给蚂蚁，大家玩得很开心。

第19集《新鞋子》：佩奇买了新红鞋子，到处炫耀，最后鞋子掉进泥坑，但佩奇还是很开心。

第20集《学校游园会》：幼儿园举办游园会，有各种游戏和表演，佩奇和朋友们玩得很开心。

第二季第7集《潮水潭》：佩奇和乔治去海边，在潮水潭里发现小螃蟹，学习海洋知识。

第二季第16集《海盗岛》：佩奇和朋友们玩海盗游戏，猪爸爸扮成海盗船长，大家寻宝探险。

第二季第18集《去游泳》：佩奇第一次去游泳池，一开始害怕，但在猪妈妈的鼓励下学会了游泳。

第五季第26集《羚羊夫人的告别派对》：羚羊夫人要离开学校，佩奇和同学们为她举办告别派对，大家唱歌跳舞表达感谢。""",
        "dialogue_samples": """【经典对话片段参考】

片段1《跳泥坑》：
佩奇：“我是佩奇，这是我的弟弟乔治。”
乔治：“恐龙！格伦伦伦！”
佩奇：“乔治，我们去跳泥坑吧！”
乔治：“好！”
猪爸爸：“你们两个小家伙，又弄得一身泥！”
佩奇：“爸爸，你也来跳泥坑！”
猪爸爸：“好吧，就一次。”
（猪爸爸滑倒，摔进泥坑）
大家：“哈哈哈！”

片段2《学骑自行车》：
佩奇：“爸爸，我学不会骑自行车。”
猪爸爸：“别放弃，佩奇，再试一次。”
佩奇：“可是我会摔倒。”
猪爸爸：“没关系，爸爸扶着你。”
（佩奇骑了一段）
佩奇：“爸爸，我在骑了！”
猪爸爸：“是的，你做到了！”
佩奇：“我会骑自行车了！”

片段3《乔治第一天上幼儿园》：
乔治：“妈妈！”（哭）
羚羊夫人：“乔治，别哭，这里有很多玩具。”
乔治：“恐龙！”
羚羊夫人：“是的，这是恐龙玩具。”
（乔治开始玩）
佩奇：“乔治，欢迎来到幼儿园！”
乔治：“姐姐！”
羚羊夫人：“看，乔治笑了。”""",
        "plot_patterns": """【剧情模式库】

模式1-探索学习：佩奇对新事物好奇 → 尝试探索 → 遇到困难 → 猪爸爸/猪妈妈帮助 → 学会新技能/知识 → 开心庆祝

模式2-家庭冒险：全家出门（去超市/爷爷奶奶家/海边）→ 路上遇到有趣的事 → 发生小意外 → 齐心协力解决 → 开心回家

模式3-友谊故事：佩奇和朋友玩 → 发生矛盾（谁先玩/规则不同）→ 冷静下来 → 和好如初 → 一起玩得更开心

模式4-乔治成长：乔治想做某事 → 因为小/不会而失败 → 佩奇/猪爸爸帮助 → 乔治成功 → 大家为乔治鼓掌

模式5-节日庆典：准备节日（生日/圣诞/游园会）→ 遇到问题（东西不够/天气不好）→ 大家一起想办法 → 活动成功 → 欢乐结束""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种，或组合多种模式。故事要有起承转合：

起：介绍场景和人物状态（如佩奇在家无聊、全家准备出门等）
承：展开活动或冒险（如去某个地方、玩某个游戏、学习某个技能）
转：遇到困难或小意外（如下雨了、东西丢了、朋友吵架了）
合：解决问题，大家开心，可能有温馨的家庭场景收尾""",
        "style": '语言简洁明快，句子短小（每句不超过15字），多用对话和拟声词（如"哈哈哈""咚咚咚""哗啦哗啦"）。充满童真和幽默感，适合低年级小学生（1-3年级）。故事要体现家庭温暖和友谊的快乐，结尾温馨。每段不超过3-4句话。',
    },
    "汪汪队立大功": {
        "characters": """【莱德】10岁的男孩，汪汪队队长，聪明勇敢，善良有领导力。口头禅是"没有困难的工作，只有勇敢的狗狗！"负责分配任务、制定救援计划。他的平板手表可以呼叫所有狗狗，还能投影地图。
【阿奇】德国牧羊犬，警察/特工犬，蓝色制服，严肃认真，嗅觉灵敏，负责追踪和交通管理。有时过于严肃，但很可靠。口头禅是"阿奇来包抄！"
【毛毛】大麦町犬，消防犬，红色消防车，活泼冒失，经常不小心摔倒或撞到其他狗狗，但关键时刻很勇敢。口头禅是"我火力全开！"
【小砾】斗牛犬，建筑犬，黄色推土机，力气大，憨厚贪吃，擅长挖掘和建筑。口头禅是"小砾往前冲！"
【天天】可卡颇犬，飞行犬，粉色直升机，优雅勇敢，会飞，是队里唯一的女生。口头禅是"狗狗要上天了！"
【灰灰】混血犬，修理犬，绿色回收车，心灵手巧，擅长修理和回收利用，什么都能修好。口头禅是"绿色走起！"
【路马】拉布拉多，水上救援犬，蓝色气垫船，擅长水上救援，性格温和。口头禅是"开始行动！"
【古威市长】冒险湾市长，经常遇到麻烦需要汪汪队帮助，口头禅是"我需要汪汪队！"
【咕咕鸡】古威市长的宠物鸡，经常惹麻烦。""",
        "background": "故事发生在美丽的冒险湾，一个靠海的小镇。有沙滩、灯塔、市政厅、农场、森林、雪山等。汪汪队的总部是一个改造的公交车站，里面有高科技装备、瞭望台和狗狗们的宿舍。每只狗狗有自己的储物柜，装备可以自动穿上。莱德的手表可以呼叫所有狗狗，狗狗们的项圈有通讯功能。""",
        "episodes": """【经典剧集参考】

第1集《狗狗来救援》：汪汪队首次集结，救回被困树上的咕咕鸡。莱德分配任务，每只狗狗展示特长。

第4集《猫咪惹的祸》：韩丁那市长的猫咪们把冒险湾搞得一团糟，汪汪队要收拾残局。

第7集《狗狗去滑雪》：汪汪队去滑雪，遇到雪崩，路马用气垫船救出被困的滑雪者。

第10集《狗狗救海象》：小海象迷路了，汪汪队用各种方式帮它找到妈妈。

第13集《狗狗救小鹿》：小鹿掉进坑里，小砾用推土机挖开，阿奇追踪鹿妈妈。

第18集《狗狗救小鸭子》：小鸭子跟着毛毛掉进下水道，毛毛用消防云梯救出它们。

第21集《狗狗拯救嘉年华》：嘉年华的装饰被风吹散，汪汪队分头找回所有物品。

第25集《狗狗拯救圣诞老公公》：圣诞老公公的雪橇坏了，汪汪队紧急修理，确保礼物准时送达。""",
        "plot_patterns": """【剧情模式库】

模式1-紧急救援：古威市长呼叫 → 莱德集合汪汪队 → 介绍情况 → 分配任务（"阿奇负责XX，毛毛负责XX..."）→ 狗狗出发 → 遇到困难 → 配合解决 → "汪汪队立大功！"

模式2-动物救助：发现受伤/迷路的小动物 → 阿奇追踪 → 天天空中侦察 → 路马水上救援 → 成功救助 → 动物与妈妈团聚

模式3-环境危机：自然灾害（风暴/洪水/雪崩）→ 疏散群众 → 灰灰修理设施 → 小砾清理障碍 → 毛毛灭火救人 → 危机解除

模式4-内部冲突：狗狗们因为某事争吵 → 无法合作 → 任务失败 → 认识到团结的重要性 → 重新合作 → 成功完成""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：冒险湾发生紧急情况，古威市长联系莱德
承：莱德集合汪汪队，分配任务，狗狗们出发
转：救援过程中遇到困难，狗狗们发挥特长互相配合
合：成功完成任务，"汪汪队立大功！"，狗狗们得到奖励""",
        "style": "节奏紧凑，充满冒险精神，体现团队合作和勇气。适合低中年级小学生（1-4年级）。故事要突出每只狗狗的特长和团队精神。多用对话，每只狗狗说话要有个性。",
    },
    "超级飞侠": {
        "characters": """【乐迪】红色喷气式飞机，负责送包裹，热情开朗，口头禅是"每时每刻，准时送达！"飞行速度快，勇敢善良，喜欢帮助小朋友。每集接受一个新的送包裹任务。
【小爱】粉色救援直升机，负责救援，温柔细心，携带各种救援装备，是乐迪的好搭档。口头禅是"准备好起飞！"
【多多】绿色螺旋桨飞机，机械师，聪明能干，擅长修理和发明，口头禅是"蓝色飞侠，准备就绪！"（虽然他是绿色的）
【酷飞】蓝色喷气式飞机，特技飞行高手，喜欢表演，性格活泼，是超级飞侠里的"明星"。
【总部控制员】在基地通过大屏幕监控全球任务，为乐迪提供信息和支持。
【世界各地的小朋友】每集收件人，来自不同国家，有着不同的文化和生活方式。""",
        "background": "故事发生在世界各地。超级飞侠总部是一个高科技基地，有世界地图、通讯中心、装备库。每集乐迪会飞到不同的国家或地区，展示当地的标志性建筑、美食、节日、文化习俗等。""",
        "episodes": """【经典剧集参考】

第1集《乐迪的首次任务》：乐迪第一次送包裹到日本东京，帮助小朋友找到正确的地址，介绍日本文化。

第3集《巴黎的惊喜》：乐迪飞到法国巴黎，在埃菲尔铁塔附近送包裹，帮助小朋友准备惊喜派对。

第7集《巴西狂欢节》：乐迪飞到巴西，参加狂欢节，帮助小朋友找到丢失的狂欢节服装。

第12集《澳大利亚的袋鼠》：乐迪飞到澳大利亚，遇到袋鼠，帮助小朋友学习当地动物知识。

第18集《中国的春节》：乐迪飞到中国，和小朋友一起过春节，贴春联、包饺子、放鞭炮。

第25集《埃及金字塔》：乐迪飞到埃及，探索金字塔，帮助小朋友了解古埃及文明。

第32集《印度的排灯节》：乐迪飞到印度，参加排灯节，学习印度文化。

第40集《南极的企鹅》：乐迪飞到南极，遇到企鹅，了解南极的自然环境。""",
        "plot_patterns": """【剧情模式库】

模式1-送包裹冒险：总部接到任务 → 乐迪接受包裹 → 飞到目的地 → 找到收件人 → 途中遇到困难 → 呼叫支援 → 解决问题 → 成功送达

模式2-文化探索：到达新国家 → 被当地文化吸引 → 小朋友遇到困难 → 了解当地文化找到解决办法 → 帮助小朋友 → 学习新知识

模式3-团队合作：乐迪遇到大困难 → 呼叫小爱/多多/酷飞 → 大家各展特长 → 合作解决问题 → 任务完成

模式4-紧急救援：小朋友遇到危险 → 乐迪呼叫救援队 → 小爱救援/多多修理 → 化险为夷 → 大家感谢超级飞侠""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：总部接到新任务，乐迪接受包裹，了解目的地信息
承：飞到目的地，找到收件人，展示当地文化特色
转：遇到困难，呼叫支援，利用当地文化智慧解决问题
合：任务完成，大家庆祝，乐迪飞回基地""",
        "style": "充满探索精神，融入世界各地的人文地理知识，开阔视野。适合低中年级小学生（1-4年级）。故事要有趣味性和教育意义，让孩子了解世界。每个国家的特色要准确有趣。",
    },
    "熊出没": {
        "characters": """【熊大】棕熊，聪明机智，森林守护者，有领导才能，口头禅是"保护森林，熊熊有责！"擅长制定计划，是熊二的主心骨。总是能想出办法阻止光头强。
【熊二】棕熊，熊大的弟弟，憨厚贪吃，力气大但胆小，口头禅是"熊大，俺饿了！"经常闹笑话，但关键时刻很勇敢。最爱吃蜂蜜和水果。
【光头强】伐木工，戴安全帽，开皮卡车，总想砍树但总是失败。其实心地不坏，有时会被熊大熊二感动。口头禅是"惹我光头强，揍你没商量！"（但总是被揍）经常发明各种奇怪的机器。
【吉吉国王】猴子，自封为森林之王，戴王冠，骄傲自大但没什么本事，经常指挥别人。口头禅是"本王命令你..."
【毛毛】小猴子，吉吉国王的手下，机灵调皮，经常和吉吉一起捣乱。
【蹦蹦】小松鼠，活泼好动，是森林里的消息灵通人士，经常第一个发现光头强。
【涂涂】猫头鹰，白天总是睡不醒，晚上很活跃，是森林里的智者。
【萝卜】光头强的皮卡车，经常被他改装成各种奇怪的砍树机器。""",
        "background": "故事发生在美丽的狗熊岭，一片茂密的森林。有熊大熊二的树洞、光头强的小木屋、清澈的小河、各种动物（松鼠蹦蹦、猫头鹰涂涂等）。四季分明，春天万物复苏，夏天绿树成荫，秋天果实累累，冬天白雪皑皑。森林里有丰富的自然资源，有各种野生动物。""",
        "episodes": """【经典剧集参考】

第1集《护林熊大》：光头强第一次来砍树，熊大熊二发现后想办法阻止，最后成功赶走光头强。

第5集《熊二的美食》：熊二发现一片果树，光头强也想摘，熊大熊二设计保护果树。

第10集《光头强的发明》：光头强发明了砍树机器人，熊大熊二想办法破坏它。

第15集《森林运动会》：动物们举办运动会，光头强想偷猎，被动物们制服。

第20集《冬天的故事》：冬天来了，动物们准备过冬，光头强想趁机会砍树，被熊大熊二阻止。

第25集《吉吉国王》：吉吉自封为王，指挥动物们，最后发现团结才是最重要的。

第30集《光头强的生日》：光头强生日没人记得，熊大熊二偷偷给他准备惊喜，光头强很感动。""",
        "plot_patterns": """【剧情模式库】

模式1-砍树与反砍树：光头强接到李老板电话 → 带新发明来砍树 → 蹦蹦发现报信 → 熊大制定计划 → 熊二执行（经常出错） → 搞笑对抗 → 光头强失败

模式2-意外合作：光头强和熊大熊二各自行动 → 发生意外（森林起火/动物遇险/天气突变）→ 不得不合作 → 成功解决问题 → 意识到团结的重要性

模式3-森林节日：动物们准备节日活动 → 光头强想破坏 → 吉吉国王捣乱 → 最后大家一起庆祝 → 光头强也被感动

模式4-光头强转变：光头强被李老板骂 → 心情不好 → 熊大熊二安慰他 → 光头强感动 → 暂时放弃砍树 → 一起玩耍""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：光头强接到任务来砍树，或森林里的动物们在做某事
承：熊大熊二发现，制定计划阻止，双方搞笑对抗
转：发生意外，双方不得不合作，或光头强被感动
合：问题解决，光头强放弃砍树，大家成为朋友""",
        "style": '幽默搞笑，充满想象力，适合低中年级小学生（1-4年级）。故事要有环保意识，体现"保护森林，人人有责"的主题。情节要搞笑，让孩子开心。熊二的台词要搞笑，光头强的失败要滑稽。',
    },
    # ────── 经典文化系列 ──────
    "西游记": {
        "characters": """【唐僧】慈悲为怀的取经人，前世是金蝉子。性格温和善良，有时过于轻信他人。口头禅是"贫僧从东土大唐而来，前往西天取经"。
【孙悟空】齐天大圣，火眼金睛，会七十二变，筋斗云一个跟头十万八千里。本领高强，嫉恶如仇，但有时急躁。口头禅是"妖怪，哪里逃！""俺老孙来也！"武器是如意金箍棒。
【猪八戒】原是天蓬元帅，因调戏嫦娥被贬下凡。好吃懒做，贪生怕死，但心地善良，有时也能帮忙打妖怪。口头禅是"师兄，咱们分行李吧！"武器是九齿钉耙。
【沙僧】原是天庭卷帘大将，忠厚老实，挑着担子，任劳任怨。口头禅是"大师兄，师父被妖怪抓走了！"
【白龙马】西海龙王三太子变的，默默载着唐僧西行。""",
        "background": "故事发生在唐朝，唐僧师徒四人从长安出发，一路向西前往天竺取经。途中经过无数山川河流、妖魔鬼怪的领地。有花果山、高老庄、流沙河、火焰山、盘丝洞等经典场景。""",
        "episodes": """【经典情节参考】

《猴王出世》：石猴从石头里蹦出来，成为花果山美猴王，去菩提祖师处学艺，得名孙悟空。

《大闹天宫》：孙悟空不满天庭封的弼马温，大闹天宫，被如来佛祖压在五行山下五百年。

《三打白骨精》：白骨精三次变身骗唐僧，孙悟空三次识破并打死妖怪，但唐僧误以为悟空杀生，将他赶走。

《三借芭蕉扇》：火焰山挡路，孙悟空向铁扇公主借芭蕉扇，经过三次斗智斗勇，终于借到扇子灭火。

《大战红孩儿》：红孩儿用三昧真火打败孙悟空，最后观音菩萨收服红孩儿。

《女儿国》：唐僧师徒来到女儿国，唐僧被女儿国国王留住，悟空想办法救出师父。

《盘丝洞》：七个蜘蛛精抓走唐僧，孙悟空变成小虫进洞救师父。

《真假美猴王》：六耳猕猴变成孙悟空的模样，真假难辨，最后如来佛祖识破。""",
        "plot_patterns": """【剧情模式库】

模式1-降妖除魔：师徒赶路 → 遇到妖怪抓走唐僧 → 悟空去救 → 打不过 → 想办法/请救兵 → 降服妖怪 → 继续赶路

模式2-误会与和解：悟空打死妖怪变的凡人 → 唐僧误会 → 念紧箍咒/赶走悟空 → 唐僧被抓 → 八戒去请悟空 → 悟空回来救师父 → 师徒和解

模式3-智取宝物：遇到难关 → 悟空打不过 → 打听到妖怪的弱点/宝物 → 用计谋获取 → 战胜妖怪 → 继续取经

模式4-八戒闹笑话：八戒贪吃/贪睡/好色 → 惹出麻烦 → 悟空收拾残局 → 八戒被教训 → 大家继续前行""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：师徒赶路，来到一个地方
承：遇到妖怪或困难，唐僧被抓
转：悟空想办法降妖，经历波折
合：降服妖怪，师徒继续西行""",
        "style": "语言生动活泼，带有古典韵味但不晦涩，适合小学中高年级（3-6年级）。情节要精彩有趣，对话要生动。体现坚持不懈、团结互助的精神。",
    },
    "三国演义": {
        "characters": """【刘备】字玄德，仁德之君，蜀汉开国者。性格宽厚仁慈，爱才如命。口头禅是"惟贤惟德，能服于人"。
【关羽】字云长，忠义无双，武艺高强，手持青龙偃月刀。千里走单骑，过五关斩六将。是忠义的化身。
【张飞】字翼德，勇猛豪爽，脾气暴躁但心地善良，手持丈八蛇矛。口头禅是"燕人张飞在此！"
【诸葛亮】字孔明，号卧龙，智慧超群，神机妙算。手持羽扇，未出茅庐已知天下三分。口头禅是"亮有一计"。
【赵云】字子龙，常胜将军，忠勇兼备，单骑救主。手持龙胆亮银枪。
【曹操】字孟德，雄才大略的魏国之主。既奸诈又爱才，是复杂的历史人物。口头禅是"宁教我负天下人，休教天下人负我"。""",
        "background": "故事发生在东汉末年，天下大乱，群雄并起。魏蜀吴三国鼎立，互相征伐。主要场景有桃园、隆中、赤壁、长坂坡、五丈原等。""",
        "episodes": """【经典情节参考】

《桃园三结义》：刘备、关羽、张飞在桃园结为兄弟，誓言"不求同年同月同日生，但求同年同月同日死"。

《三顾茅庐》：刘备三次拜访诸葛亮，诸葛亮被其诚意打动，出山相助。

《草船借箭》：诸葛亮用草船从曹操处借来十万支箭，展现智慧。

《长坂坡》：赵云单骑救阿斗，七进七出曹营。

《赤壁之战》：孙刘联军火烧赤壁，大败曹操百万大军。

《空城计》：诸葛亮用空城计吓退司马懿十五万大军。

《七擒孟获》：诸葛亮七次擒住孟获，七次释放，最终使其心服口服。""",
        "plot_patterns": """【剧情模式库】

模式1-智谋对决：两军对垒 → 一方设下计谋 → 另一方识破或中计 → 精彩博弈 → 智者胜出

模式2-忠义故事：主公遇难 → 将领不顾一切救援 → 经历千辛万苦 → 成功救出 → 体现忠义

模式3-英雄成长：年轻将领初次上阵 → 遇到困难 → 在老将指导下成长 → 独当一面

模式4-结义情深：兄弟结义 → 共同奋斗 → 遇到困难考验 → 始终不离不弃""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：介绍背景和人物
承：展开计谋或战斗
转：出现意外或反转
合：智者胜出，体现忠义智勇""",
        "style": "语言简洁有力，突出人物性格和智谋，适合小学中高年级（3-6年级）。避免战争暴力描写，侧重智慧和品德。",
    },
    "成语故事": {
        "characters": """【守株待兔的农夫】偶然捡到撞死在树桩上的兔子，从此放下农活守在树桩旁，荒废了田地。
【亡羊补牢的牧人】丢了羊后才修补羊圈，虽然晚了但及时补救。
【刻舟求剑的楚人】乘船时剑掉进水里，在船上刻记号，到岸后从记号处下水找剑。
【画蛇添足的宾客】比赛画蛇，先画完的人又给蛇添上脚，结果输了。
【掩耳盗铃的小偷】偷铃铛时捂住自己的耳朵，以为别人也听不到。
【叶公好龙的叶公】表面上喜欢龙，家里画满龙，但真龙来了却吓得逃跑。""",
        "background": "故事发生在古代中国，可以是春秋战国、秦汉等时期。每个成语都有自己的历史背景和典故人物。""",
        "episodes": """【经典成语参考】

《守株待兔》：宋国农夫偶然捡到撞死在树桩上的兔子，从此放下农活守在树桩旁，结果田地荒芜，被人嘲笑。

《亡羊补牢》：牧人丢了羊后才修补羊圈，邻居劝他早点修，他说"亡羊补牢，为时未晚"。

《刻舟求剑》：楚人乘船过江时剑掉进水里，他在船上刻记号，到岸后从记号处下水找剑，当然找不到。

《画蛇添足》：几个人比赛画蛇，先画完的人又给蛇添上脚，结果输了，因为蛇本来没有脚。

《掩耳盗铃》：小偷偷铃铛时捂住自己的耳朵，以为别人也听不到，结果被抓。

《叶公好龙》：叶公家里画满龙，说自己喜欢龙，但真龙来了却吓得逃跑，说明他不是真的喜欢龙。

《塞翁失马》：边塞老翁丢了马，邻居安慰他，他说"怎么知道不是福气"，后来马带回一群马。

《班门弄斧》：在鲁班门前耍斧头，比喻在行家面前卖弄本领。""",
        "plot_patterns": """【剧情模式库】

模式1-讽刺愚蠢：某人做傻事 → 自以为聪明 → 结果失败/被嘲笑 → 揭示道理

模式2-及时补救：出现问题 → 及时采取措施 → 虽然晚了但还有用 → 揭示"亡羊补牢"的道理

模式3-表里不一：表面一套背后一套 → 真相暴露 → 尴尬收场

模式4-因祸得福：遇到坏事 → 没想到带来好处 → 揭示"塞翁失马焉知非福"的道理""",
        "plot": """【故事主线建议】
选择2-3个成语，融入一个连贯的故事中。每个成语的情节自然展开：

起：介绍人物和背景
承：展开成语故事的情节
转：出现结果，揭示道理
合：总结成语的含义""",
        "style": "语言精炼优美，带有古典韵味。每个成语出现时自然地展现其含义。适合小学各年级。",
    },
    "历史故事": {
        "characters": """【孔子】名丘，字仲尼，春秋时期鲁国人。伟大的思想家、教育家，儒家学派创始人。周游列国传播仁政思想，弟子三千。
【司马迁】字子长，西汉史学家。继承父亲遗志写《史记》，受宫刑后忍辱负重，终于完成这部伟大的历史著作。
【李白】字太白，号青莲居士，唐代大诗人。性格豪放不羁，爱喝酒，被称为"诗仙"。名句有"床前明月光""飞流直下三千尺"等。
【岳飞】字鹏举，南宋抗金名将。精忠报国，背上刺有"尽忠报国"四字。带领岳家军英勇抗金。
【文天祥】南宋末年丞相，抗元英雄。被俘后宁死不屈，写下"人生自古谁无死，留取丹心照汗青"。""",
        "background": "故事发生在不同历史时期，从春秋战国到宋元明清。每个时期有自己的时代背景和社会风貌。""",
        "episodes": """【经典历史故事参考】

《孔子求学》：孔子年轻时去洛阳向老子请教礼仪，虚心学习，不耻下问。

《司马迁写史记》：司马迁继承父亲遗志，搜集史料写《史记》，受宫刑后忍辱负重，历时14年完成。

《李白醉酒赋诗》：李白在长安酒家喝酒，醉后写下千古名篇。

《岳飞精忠报国》：岳飞背上刺字"尽忠报国"，带领岳家军英勇抗金，屡建奇功。

《文天祥宁死不屈》：文天祥被元军俘虏，元朝许以高官厚禄，他宁死不屈，写下《正气歌》。

《蔡伦造纸》：东汉蔡伦改进造纸术，用树皮、麻头、破布等原料造出轻便便宜的纸。

《张衡发明地动仪》：东汉张衡发明世界上第一台地动仪，能预测地震方向。""",
        "plot_patterns": """【剧情模式库】

模式1-名人成长：名人小时候 → 展现天赋/兴趣 → 努力学习 → 克服困难 → 成就大业

模式2-忠义报国：国家危难 → 英雄挺身而出 → 英勇战斗 → 体现爱国精神

模式3-文化创造：发现需求 → 潜心研究 → 克服困难 → 发明/创作 → 影响后世

模式4-坚韧不拔：遭遇挫折/磨难 → 不放弃 → 坚持努力 → 最终成功""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：介绍历史背景和人物
承：展开故事，展现人物的品质
转：遇到困难或挫折
合：克服困难，成就伟业""",
        "style": "语言通俗易懂但不失庄重，融入历史知识，适合小学中高年级（3-6年级）。让读者在故事中了解历史。",
    },
    "民间传说": {
        "characters": """【牛郎】勤劳善良的放牛郎，父母早亡，与哥哥嫂子生活。分家时只得到一头老牛。老牛其实是天上的金牛星。
【织女】天上的仙女，织女的妹妹，心灵手巧，擅长织布。偷偷下凡与牛郎相爱。
【白素贞】修炼千年的白蛇精，善良美丽，为报恩嫁给许仙。会法术。
【许仙】书生，善良但胆小，在西湖断桥与白素贞相遇相爱。
【梁山伯】书生，温文尔雅，与祝英台同窗三年不知其为女儿身。
【祝英台】富家小姐，聪明勇敢，女扮男装去读书，与梁山伯相爱。
【法海】金山寺和尚，认为人妖不能相恋，多次阻挠白素贞和许仙。""",
        "background": "故事发生在古代中国，有天上的仙界、人间、水下的龙宫等场景。经典场景有鹊桥、西湖断桥、雷峰塔等。""",
        "episodes": """【经典传说参考】

《牛郎织女》：牛郎在老牛帮助下与织女相爱，王母娘娘强行分开他们，每年七月初七鹊桥相会。

《白蛇传》：白素贞为报恩嫁给许仙，法海多次阻挠，水漫金山后被压雷峰塔下，最后儿子救母。

《梁山伯与祝英台》：祝英台女扮男装与梁山伯同窗，相爱但不能在一起，最后双双化蝶。

《孟姜女哭长城》：孟姜女的丈夫被征去修长城，她千里寻夫，得知丈夫已死，哭倒长城。

《嫦娥奔月》：后羿射下九个太阳，得到不死药，嫦娥偷吃后飞到月宫，与后羿分离。

《精卫填海》：炎帝的女儿溺水而死，化为精卫鸟，每天叼石子填海，永不放弃。""",
        "plot_patterns": """【剧情模式库】

模式1-相爱与分离：男女主角相爱 → 遇到阻碍（天规/家族/身份）→ 被迫分离 → 坚守爱情 → 感人结局

模式2-报恩与牺牲：受恩 → 化为人形报恩 → 遇到阻碍 → 为爱不惜牺牲 → 感人至深

模式3-坚贞不屈：被强权压迫 → 不屈服 → 以死抗争 → 化为永恒（化蝶/填海/哭倒长城）

模式4-神话起源：解释自然现象的由来（鹊桥/月宫/长城等）""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：介绍人物和背景
承：相爱或受恩
转：遇到阻碍和困难
合：感人结局，体现真情""",
        "style": "语言优美，带有浪漫色彩和传统文化韵味。适合小学中高年级（3-6年级）。",
    },
    # ────── 科普探索系列 ──────
    "太空探索": {
        "characters": """【小字】小宇航员，勇敢好奇，梦想是探索宇宙。穿着白色宇航服，头盔上贴着星星贴纸。
【AI机器人助手】名叫"星星"，知识渊博，能回答各种天文问题。圆头圆脑，会发光。
【外星朋友】名叫"咕噜"，来自火星，友善好奇，身体绿色，有三只眼睛，会说简单的中文。
【宇航员队长】经验丰富的老宇航员，指导小字完成任务。
【地球指挥中心】通过大屏幕与小字保持联系，提供技术支持。""",
        "background": "故事发生在未来，人类已经建立了太空站，可以飞往其他星球。场景有太空站、月球基地、火星殖民地、太阳系各星球等。""",
        "episodes": """【经典情节参考】

《第一次太空飞行》：小字第一次乘坐飞船进入太空，看到地球的全貌，学习太空生活。

《月球探险》：小字和星星飞到月球，看到月球上的环形山，发现月球基地。

《火星任务》：小字飞到火星，遇到外星朋友咕噜，了解火星的环境。

《太阳系的秘密》：小字和星星 visit 太阳系各星球，了解每个星球的特点。

《黑洞探险》：小字不小心靠近黑洞，星星想办法救出他，学习黑洞的知识。

《星际救援》：外星朋友咕噜的星球遇到危险，小字和星星去帮助，体现友谊。""",
        "plot_patterns": """【剧情模式库】

模式1-探索发现：接到任务 → 飞往目的地 → 观察/测量 → 发现新知识 → 学习天文知识

模式2-太空冒险：遇到危险（黑洞/陨石/设备故障）→ 冷静应对 → 利用科学知识解决 → 化险为夷

模式3-外星友谊：遇到外星朋友 → 语言不通 → 想办法沟通 → 成为朋友 → 互相帮助

模式4-团队合作：任务遇到困难 → 分工合作 → 各自发挥特长 → 成功完成任务""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：接到太空任务
承：飞往目的地，观察探索
转：遇到困难或危险
合：利用科学知识解决，学到新知识""",
        "style": "充满科学幻想，融入真实的天文知识，激发探索精神。适合小学各年级。语言生动有趣，科学知识要准确。",
    },
    "动物世界": {
        "characters": """【小狮子】草原之王的孩子，勇敢好奇，想探索世界。
【海豚】聪明友善，生活在海洋里，喜欢和人类玩耍。
【蜜蜂】勤劳的小昆虫，每天采花蜜，为花朵传粉。
【角马】迁徙高手，每年长途跋涉寻找新鲜草地。
【大象】草原上最大的动物，记忆力超强，家族观念强。
【企鹅】生活在南极，不怕冷，游泳高手。
【古生物学家】研究动物的科学家，带领读者了解动物知识。""",
        "background": "故事发生在世界各地的自然环境中，有非洲大草原、深海、热带雨林、南极冰原、沙漠等。每个环境有独特的动物群落。""",
        "episodes": """【经典情节参考】

《小狮子的成长》：小狮子学习捕猎，经历失败，最终成为草原之王。

《海豚救人》：海豚救起落水的水手，体现动物的智慧。

《蜜蜂的舞蹈》：蜜蜂用舞蹈告诉同伴花蜜的位置，展现神奇的通讯方式。

《角马大迁徙》：角马群长途跋涉，渡过鳄鱼出没的河流，到达新鲜草地。

《大象的葬礼》：大象家族为死去的同伴举行葬礼，体现动物的情感。

《企鹅爸爸孵蛋》：企鹅爸爸在严寒中孵蛋，不吃不喝两个月，体现父爱。""",
        "plot_patterns": """【剧情模式库】

模式1-成长历程：小动物出生 → 学习生存技能 → 遇到困难 → 在父母/伙伴帮助下成长 → 独立

模式2-迁徙冒险：动物群长途迁徙 → 遇到天险/天敌 → 团结互助 → 到达目的地

模式3-动物智慧：发现动物的神奇行为 → 了解背后的科学原理 → 赞叹自然的神奇

模式4-人与自然：人类观察/研究动物 → 了解动物习性 → 保护动物 → 和谐共处""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：介绍动物和环境
承：展开动物的生活/冒险
转：遇到困难或危险
合：克服困难，展现动物的智慧或情感""",
        "style": "生动有趣，融入自然科学知识，培养对动物的热爱。适合小学各年级。语言生动，知识要准确。",
    },
    "恐龙时代": {
        "characters": """【小恐龙】一只小三角龙，勇敢好奇，想探索世界。
【霸王龙】威猛但孤独，是恐龙世界的霸主，其实内心善良。
【翼龙】翱翔天际，是恐龙世界的飞行高手。
【三角龙】温和友善，小恐龙的妈妈。
【剑龙】身上有骨板，尾巴有尖刺，防御高手。
【古生物学家】穿越时空的科学家，带领读者了解恐龙知识。
【小哺乳动物】恐龙时代的小哺乳动物，恐龙灭绝后成为地球主人。""",
        "background": "故事发生在白垩纪，恐龙统治地球的时代。有茂密的蕨类森林、火山、湖泊、沼泽等。恐龙种类繁多，有食草的也有食肉的。""",
        "episodes": """【经典情节参考】

《小恐龙的冒险》：小三角龙离开妈妈，探索恐龙世界，遇到各种恐龙。

《霸王龙的眼泪》：霸王龙因为太凶猛没有朋友，小恐龙和他成为朋友。

《翼龙的天空》：翼龙在天空飞翔，俯瞰恐龙世界的美景。

《火山爆发》：火山爆发，恐龙们逃跑，小恐龙帮助大家脱险。

《恐龙灭绝》：陨石撞击地球，恐龙灭绝，但小哺乳动物活下来。

《化石的秘密》：古生物学家挖掘化石，还原恐龙的生活。""",
        "plot_patterns": """【剧情模式库】

模式1-恐龙冒险：小恐龙探索新世界 → 遇到各种恐龙 → 学习恐龙知识 → 化险为夷

模式2-恐龙友谊：不同种类的恐龙成为朋友 → 互相帮助 → 展现友谊

模式3-自然灾害：火山/陨石/洪水 → 恐龙们逃生 → 展现生存智慧

模式4-时空穿越：古生物学家穿越到恐龙时代 → 观察恐龙 → 学习知识 → 回到现代""",
        "plot": """【故事主线建议】
从以上剧情模式中选择一种。故事要有起承转合：

起：介绍恐龙世界
承：小恐龙的冒险或探索
转：遇到危险或自然灾害
合：化险为夷，学到恐龙知识""",
        "style": "充满冒险和惊奇，融入恐龙科普知识，适合小学各年级。语言生动，恐龙知识要准确。",
    },
    # ────── 原有通用主题 ──────
    "童话": {
        "characters": "可以包含公主、王子、仙女、魔法生物、会说话的动物等童话角色",
        "plot": "在一个神奇的王国或魔法森林里，主人公经历奇遇，克服困难，最终获得成长或幸福。可以有魔法、变身、寻宝等奇幻元素。",
        "style": "语言优美富有想象力，充满奇幻色彩。适合小学各年级。",
    },
    "冒险": {
        "characters": "勇敢的小主人公、可靠的伙伴、神秘的引路人",
        "plot": "主人公踏上了一段冒险旅程，途中遇到各种挑战和困难，凭借勇气和智慧化险为夷。可以探索神秘洞穴、穿越丛林、航海寻宝等。",
        "style": "节奏紧凑，悬念迭起，体现勇气和智慧。适合小学中高年级。",
    },
    "校园": {
        "characters": "小学生主人公、同桌好友、班主任老师、校长",
        "plot": "发生在校园里的日常故事，可以是课堂趣事、运动会、考试风波、同学矛盾与和解、校园活动等。贴近小学生的真实生活。",
        "style": "语言亲切自然，贴近生活，适合小学各年级。",
    },
    "家庭": {
        "characters": "小主人公、爸爸妈妈、爷爷奶奶或外公外婆、兄弟姐妹",
        "plot": "围绕家庭生活展开，可以是帮妈妈做饭、和爸爸一起修东西、照顾弟弟妹妹、家庭旅行、节日庆祝等温馨故事。",
        "style": "温馨感人，体现亲情和家庭温暖。适合小学各年级。",
    },
    "动物": {
        "characters": "拟人化的动物角色，如聪明的小兔子、憨厚的小熊、机灵的小猴子等",
        "plot": "以动物为主人公，讲述它们在森林、草原或农场里的故事。可以包含交友、冒险、互助、成长等情节。",
        "style": "语言活泼可爱，充满童趣。适合小学低年级。",
    },
    "科幻": {
        "characters": "未来世界的小科学家、智能机器人、时空旅行者",
        "plot": "设定在未来世界或平行宇宙，涉及高科技发明、时空穿越、人工智能等科幻元素。主人公通过科学智慧解决问题。",
        "style": "充满想象力，融入科学知识，激发科学兴趣。适合小学中高年级。",
    },
    "神话": {
        "characters": "盘古、女娲、后羿、嫦娥、精卫、夸父等中国神话人物",
        "plot": "以中国古典神话为背景，讲述创世、补天、射日、填海等神话故事。展现古人的想象力和精神追求。",
        "style": "语言大气磅礴，带有神话的庄严感和浪漫色彩。适合小学中高年级。",
    },
    "节日": {
        "characters": "小主人公及其家人、朋友，可以融入节日相关的人物（如嫦娥、屈原、年兽等传说角色）",
        "plot": "围绕中国传统节日展开，如春节贴春联放鞭炮、端午节包粽子赛龙舟、中秋节赏月吃月饼、元宵节赏花灯猜灯谜等。融入节日的由来和习俗。",
        "style": "温馨喜庆，融入传统文化知识。适合小学各年级。",
    },
    "运动": {
        "characters": "热爱运动的小主人公、教练、队友们",
        "plot": "围绕体育活动展开，可以是参加运动会、学习新运动技能、团队比赛、克服困难坚持训练等故事。体现体育精神。",
        "style": "积极向上，充满活力，体现拼搏和团队精神。适合小学各年级。",
    },
    "美食": {
        "characters": "小厨师、美食家、餐厅老板、家人",
        "plot": "围绕美食展开的故事，可以是学做一道菜、参加烹饪比赛、探索各地美食、发现食物的秘密等。融入饮食文化知识。",
        "style": "色香味俱全的描写，充满生活气息。适合小学各年级。",
    },
    "旅行": {
        "characters": "小旅行者和家人/朋友，旅途中遇到的有趣的人",
        "plot": "一次难忘的旅行经历，可以是去名山大川、海边度假、乡村体验、城市探索等。融入地理和文化知识。",
        "style": "描写生动，开阔视野，激发探索世界的兴趣。适合小学各年级。",
    },
    "友谊": {
        "characters": "小主人公和好朋友，可以是同学、邻居、青梅竹马",
        "plot": "围绕友谊展开的故事，可以是新朋友的到来、朋友之间的矛盾与和解、共同面对困难、离别与重逢等。",
        "style": "真挚感人，体现友谊的珍贵。适合小学各年级。",
    },
}


# ============ 生字表查询 ============

@router.get("/grades")
async def get_grade_list(
    db: AsyncSession = Depends(get_db),
):
    """获取所有年级和学期列表"""
    result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(GradeCharacter.id).label("count")
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
        .order_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    
    grades = []
    for row in result.all():
        grades.append({
            "grade": row.grade,
            "semester": row.semester,
            "character_count": row.count
        })
    
    return grades


@router.get("/list")
async def get_characters(
    grade: int = Query(..., description="年级 1-6"),
    semester: str = Query(..., description="学期: upper/lower"),
    unit: Optional[str] = Query(None, description="单元筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=10000),
    db: AsyncSession = Depends(get_db),
):
    """获取指定年级学期的生字列表"""
    query = select(GradeCharacter).where(
        GradeCharacter.grade == grade,
        GradeCharacter.semester == semester
    )
    
    if unit:
        query = query.where(GradeCharacter.unit == unit)
    
    query = query.order_by(GradeCharacter.unit, GradeCharacter.order_index)
    
    # 获取总数
    count_query = select(func.count(GradeCharacter.id)).where(
        GradeCharacter.grade == grade,
        GradeCharacter.semester == semester
    )
    if unit:
        count_query = count_query.where(GradeCharacter.unit == unit)
    
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0
    
    # 分页
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    characters = result.scalars().all()
    
    # 获取单元列表
    unit_result = await db.execute(
        select(GradeCharacter.unit)
        .where(GradeCharacter.grade == grade, GradeCharacter.semester == semester)
        .distinct()
        .order_by(GradeCharacter.unit)
    )
    units = [row[0] for row in unit_result.all() if row[0]]
    
    return {
        "items": [
            {
                "id": c.id,
                "grade": c.grade,
                "semester": c.semester,
                "unit": c.unit,
                "character": c.character,
                "pinyin": c.pinyin,
                "stroke_count": c.stroke_count,
                "radical": c.radical,
                "structure": c.structure,
                "words": json.loads(c.words) if c.words else [],
                "meaning": c.meaning,
                "example_sentence": c.example_sentence,
                "order_index": c.order_index,
            }
            for c in characters
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "units": units
    }


# ============ 拼音闯关游戏（必须在 /{character_id} 之前定义） ============

class PinyinQuizQuestion(BaseModel):
    """拼音选择题"""
    character_id: str
    character: str
    correct_pinyin: str
    options: List[str]  # 4个选项（包含正确答案）
    answer_index: int  # 正确答案在options中的索引
    words: Optional[List[str]] = None
    example_sentence: Optional[str] = None


class PinyinQuizResponse(BaseModel):
    """拼音选择游戏响应"""
    questions: List[PinyinQuizQuestion]
    total: int
    cycle_scope: Optional[str] = None


def _in_challenge_textbook():
    standard = select(TextbookStandardCharacter.id).where(
        TextbookStandardCharacter.textbook_id == GradeCharacter.textbook_id
    )
    matching = standard.where(TextbookStandardCharacter.character == GradeCharacter.character)
    return ~standard.exists() | matching.exists()


def _needs_character_review():
    return StudentCharacterRecord.status.in_(("unknown", "learning"))


def _has_quiz_pinyin():
    return func.trim(GradeCharacter.pinyin) != ""


@router.get("/pinyin-quiz", response_model=PinyinQuizResponse)
async def get_pinyin_quiz(
    grade: Optional[int] = Query(None, description="年级"),
    semester: Optional[str] = Query(None, description="学期"),
    unit: Optional[str] = Query(None, description="单元"),
    count: int = Query(10, ge=1, le=30, description="题目数量"),
    character_ids: Optional[str] = Query(None, max_length=1109),
    track_cycle: bool = False,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    获取拼音选择游戏题目
    
    从学生生字本（已记录的生字）中随机抽取汉字，生成4选1的拼音选择题
    """
    student_id = current_user.id

    # 题源：学生生字本中的字（按年级/学期/单元筛选）
    query = (
        select(GradeCharacter)
        .join(StudentCharacterRecord, StudentCharacterRecord.character_id == GradeCharacter.id)
        .where(
            StudentCharacterRecord.student_id == student_id,
            _has_quiz_pinyin(),
            _in_challenge_textbook(),
        )
        .distinct()
    )

    if character_ids:
        query = query.where(GradeCharacter.id.in_(character_ids.split(",")))
    else:
        query = query.where(_needs_character_review())
    if grade:
        query = query.where(GradeCharacter.grade == grade)
    if semester:
        query = query.where(GradeCharacter.semester == semester)
    if unit:
        query = query.where(GradeCharacter.unit == unit)

    # 获取生字本中所有符合条件的汉字
    result = await db.execute(query)
    book_chars = result.scalars().all()

    if not book_chars:
        raise HTTPException(status_code=400, detail="生字本中还没有符合条件的汉字，请先去识字学习")

    cycle_scope = None
    mistakes = []
    if track_cycle:
        cycle_scope = json.dumps(
            [grade, semester, unit, sorted(set(character_ids.split(","))) if character_ids else []],
            ensure_ascii=False, separators=(",", ":"),
        )
        if len(cycle_scope) > 1200:
            raise HTTPException(status_code=422, detail="闯关范围过长")
        progress = PinyinChallengeProgress
        scope_filter = (progress.student_id == student_id, progress.scope == cycle_scope)
        attempts = dict((await db.execute(
            select(progress.character_id, progress.passed).where(*scope_filter)
        )).all())
        remaining = [char for char in book_chars if attempts.get(char.id) is not True]
        if remaining:
            mistakes = [char for char in remaining if attempts.get(char.id) is False]
            book_chars = [char for char in remaining if char.id not in attempts]
        else:
            await db.execute(delete(progress).where(*scope_filter))

    # 干扰项取自字库，按拼音去重。
    distractor_result = await db.execute(
        select(GradeCharacter.pinyin).where(_has_quiz_pinyin()).distinct()
    )
    distractor_pool = distractor_result.scalars().all()
    selected_chars = random.sample(mistakes, min(count, len(mistakes)))
    selected_chars.extend(random.sample(book_chars, min(count - len(selected_chars), len(book_chars))))

    questions = []
    for char in selected_chars:
        correct_pinyin = char.pinyin
        alternatives = [pinyin for pinyin in distractor_pool if pinyin != correct_pinyin]
        if len(alternatives) < 3:
            break
        options = [correct_pinyin, *random.sample(alternatives, 3)]

        # 打乱选项顺序
        random.shuffle(options)
        answer_index = options.index(correct_pinyin)

        questions.append(PinyinQuizQuestion(
            character_id=char.id,
            character=char.character,
            correct_pinyin=correct_pinyin,
            options=options,
            answer_index=answer_index,
            words=json.loads(char.words) if char.words else [],
            example_sentence=char.example_sentence,
        ))

    return PinyinQuizResponse(
        questions=questions,
        total=len(questions),
        cycle_scope=cycle_scope,
    )


@router.post("/pinyin-quiz/submit")
async def submit_pinyin_quiz(
    answers: List[dict],  # [{"character": "字", "selected_index": 0, "correct": True/False}]
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    提交拼音选择游戏答案
    
    记录答题结果（可选：更新学习记录）
    """
    tracked = {
        (answer["cycle_scope"], answer["character_id"]): answer["correct"]
        for answer in answers
        if isinstance(answer.get("cycle_scope"), str)
        and 0 < len(answer["cycle_scope"]) <= 1200
        and isinstance(answer.get("character_id"), str)
        and 0 < len(answer["character_id"]) <= 36
        and isinstance(answer.get("correct"), bool)
    }
    if tracked:
        owned = set((await db.scalars(select(StudentCharacterRecord.character_id).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.character_id.in_({char_id for _, char_id in tracked}),
        ))).all())
        rows = [
            {"student_id": current_user.id, "scope": scope, "character_id": char_id, "passed": passed}
            for (scope, char_id), passed in tracked.items() if char_id in owned
        ]
        if rows:
            insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
            statement = insert(PinyinChallengeProgress).values(rows)
            await db.execute(statement.on_conflict_do_update(
                index_elements=["student_id", "scope", "character_id"],
                set_={"passed": statement.excluded.passed},
            ))

    correct_count = sum(1 for a in answers if a.get("correct"))
    total_count = len(answers)
    accuracy = correct_count / total_count if total_count > 0 else 0
    
    return {
        "success": True,
        "correct_count": correct_count,
        "total_count": total_count,
        "accuracy": round(accuracy, 2),
        "message": f"答对 {correct_count}/{total_count} 题，正确率 {accuracy*100:.0f}%"
    }


@router.get("/{character_id}")
async def get_character_detail(
    character_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取单个生字详情"""
    result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id == character_id)
    )
    char = result.scalar_one_or_none()
    
    if not char:
        raise HTTPException(status_code=404, detail="生字不存在")
    
    return {
        "id": char.id,
        "grade": char.grade,
        "semester": char.semester,
        "unit": char.unit,
        "character": char.character,
        "pinyin": char.pinyin,
        "stroke_count": char.stroke_count,
        "radical": char.radical,
        "structure": char.structure,
        "words": json.loads(char.words) if char.words else [],
        "order_index": char.order_index,
    }


# ============ 学生识字记录 ============

@router.get("/student/records")
async def get_student_records(
    status: Optional[str] = Query(None, description="状态筛选: unknown/learning/mastered"),
    grade: Optional[int] = Query(None, description="年级筛选"),
    semester: Optional[str] = Query(None, description="学期筛选"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学生的识字记录"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    query = select(StudentCharacterRecord).where(
        StudentCharacterRecord.student_id == current_user.id
    )
    
    if status:
        query = query.where(StudentCharacterRecord.status == status)
    
    result = await db.execute(query.order_by(StudentCharacterRecord.updated_at.desc()))
    records = result.scalars().all()
    
    # 获取关联的生字详情
    character_ids = [r.character_id for r in records]
    if character_ids:
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.id.in_(character_ids))
        )
        chars = {c.id: c for c in char_result.scalars().all()}
    else:
        chars = {}
    
    # 筛选年级学期
    filtered_records = []
    for r in records:
        char = chars.get(r.character_id)
        if char:
            if grade and char.grade != grade:
                continue
            if semester and char.semester != semester:
                continue
            filtered_records.append({
                "id": r.id,
                "character_id": r.character_id,
                "character": r.character,
                "status": r.status,
                "review_count": r.review_count,
                "correct_count": r.correct_count,
                "last_reviewed_at": r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
                "mastered_at": r.mastered_at.isoformat() if r.mastered_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                "grade": char.grade,
                "semester": char.semester,
                "pinyin": char.pinyin,
                "words": json.loads(char.words) if char.words else [],
                "example_sentence": char.example_sentence,
                "stroke_count": char.stroke_count,
                "radical": char.radical,
                "structure": char.structure,
                "unit": char.unit,
            })
    
    return filtered_records


@router.post("/student/mark")
async def mark_character(
    request: CharacterMarkRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """标记生字掌握状态"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    # 获取生字信息
    char_result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id == request.character_id)
    )
    char = char_result.scalar_one_or_none()
    if not char:
        raise HTTPException(status_code=404, detail="生字不存在")
    
    # 查找或创建记录
    result = await db.execute(
        select(StudentCharacterRecord).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.character_id == request.character_id
        )
    )
    record = result.scalar_one_or_none()
    
    if record and request.learn_once:
        return {"message": "这个字已学过", "status": record.status}

    if record:
        record.status = request.status
        record.review_count += 1
        if request.status == "mastered":
            record.mastered_at = datetime.utcnow()
            record.correct_count += 1
        record.last_reviewed_at = datetime.utcnow()
        record.updated_at = datetime.utcnow()
    else:
        record = StudentCharacterRecord(
            student_id=current_user.id,
            character_id=request.character_id,
            character=char.character,
            status=request.status,
            review_count=1,
            correct_count=1 if request.status == "mastered" else 0,
            last_reviewed_at=datetime.utcnow(),
            mastered_at=datetime.utcnow() if request.status == "mastered" else None,
        )
        db.add(record)
    
    await db.commit()
    
    return {"message": "标记成功", "status": record.status}


@router.post("/student/reset-semester")
async def reset_character_semester(
    grade: int,
    semester: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """整册完成后清除当前账号在该册的识字记录。"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    character_ids = select(GradeCharacter.id).where(
        GradeCharacter.grade == grade, GradeCharacter.semester == semester
    )
    records = (
        StudentCharacterRecord.student_id == current_user.id,
        StudentCharacterRecord.character_id.in_(character_ids),
    )
    total = select(func.count()).select_from(character_ids.subquery()).scalar_subquery()
    studied = select(func.count(func.distinct(StudentCharacterRecord.character_id))).where(
        *records
    ).scalar_subquery()
    result = await db.execute(
        delete(StudentCharacterRecord).where(*records, total > 0, studied == total)
        .execution_options(synchronize_session=False)
    )
    if not result.rowcount:
        raise HTTPException(status_code=409, detail="学完整册后才能重置")
    await db.commit()
    return {"message": "本册识字进度已重置"}


@router.post("/student/batch-mark")
async def batch_mark_characters(
    marks: List[CharacterMarkRequest],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """批量标记生字状态"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    marked_count = 0
    for request in marks:
        # 获取生字信息
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.id == request.character_id)
        )
        char = char_result.scalar_one_or_none()
        if not char:
            continue
        
        # 查找或创建记录
        result = await db.execute(
            select(StudentCharacterRecord).where(
                StudentCharacterRecord.student_id == current_user.id,
                StudentCharacterRecord.character_id == request.character_id
            )
        )
        record = result.scalar_one_or_none()
        
        if record:
            record.status = request.status
            record.review_count += 1
            if request.status == "mastered":
                record.mastered_at = datetime.utcnow()
                record.correct_count += 1
            record.last_reviewed_at = datetime.utcnow()
            record.updated_at = datetime.utcnow()
        else:
            record = StudentCharacterRecord(
                student_id=current_user.id,
                character_id=request.character_id,
                character=char.character,
                status=request.status,
                review_count=1,
                correct_count=1 if request.status == "mastered" else 0,
                last_reviewed_at=datetime.utcnow(),
                mastered_at=datetime.utcnow() if request.status == "mastered" else None,
            )
            db.add(record)
        
        marked_count += 1
    
    await db.commit()
    
    return {"marked_count": marked_count}


@router.get("/student/review-chars")
async def get_review_chars(
    mode: str = Query(..., description="yesterday=昨日复习, today=今日巩固"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取需要复习的生字（昨日或今日）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    now = datetime.utcnow()
    if mode == "yesterday":
        # 昨天 00:00 ~ 昨天 23:59:59
        start = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(hour=23, minute=59, second=59)
    elif mode == "today":
        # 今天 00:00 ~ 现在
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = now
    else:
        raise HTTPException(status_code=400, detail="mode 必须为 yesterday 或 today")
    
    # 查询在指定时间范围内更新过且状态为 unknown/learning 的记录
    result = await db.execute(
        select(StudentCharacterRecord)
        .where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.status.in_(["unknown", "learning"]),
            StudentCharacterRecord.updated_at >= start,
            StudentCharacterRecord.updated_at <= end,
        )
        .order_by(StudentCharacterRecord.updated_at.desc())
    )
    records = result.scalars().all()
    
    # 获取生字详情
    character_ids = [r.character_id for r in records]
    if not character_ids:
        return {"items": [], "count": 0}
    
    char_result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id.in_(character_ids))
    )
    chars = {c.id: c for c in char_result.scalars().all()}
    
    items = []
    for r in records:
        c = chars.get(r.character_id)
        if not c:
            continue
        items.append({
            "id": r.id,
            "record_id": r.id,
            "character_id": r.character_id,
            "character": r.character,
            "pinyin": c.pinyin,
            "status": r.status,
            "words": json.loads(c.words) if c.words else [],
            "example_sentence": c.example_sentence,
            "stroke_count": c.stroke_count,
            "radical": c.radical,
            "structure": c.structure,
            "grade": c.grade,
            "semester": c.semester,
            "unit": c.unit,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        })
    
    return {"items": items, "count": len(items)}


@router.delete("/student/records/{record_id}")
async def delete_student_record(
    record_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除学生的识字记录（手动移除）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    result = await db.execute(
        select(StudentCharacterRecord).where(
            StudentCharacterRecord.id == record_id,
            StudentCharacterRecord.student_id == current_user.id,
        )
    )
    record = result.scalar_one_or_none()
    
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    
    await db.delete(record)
    await db.commit()
    
    return {"message": "记录已删除"}


@router.get("/student/stats")
async def get_student_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学生识字统计"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    # 总记录数
    total_result = await db.execute(
        select(func.count(StudentCharacterRecord.id)).where(
            StudentCharacterRecord.student_id == current_user.id
        )
    )
    total = total_result.scalar() or 0
    
    # 各状态统计
    status_result = await db.execute(
        select(
            StudentCharacterRecord.status,
            func.count(StudentCharacterRecord.id)
        ).where(
            StudentCharacterRecord.student_id == current_user.id
        ).group_by(StudentCharacterRecord.status)
    )
    status_counts = {row[0]: row[1] for row in status_result.all()}
    
    # 按年级统计
    grade_result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(StudentCharacterRecord.id)
        ).join(
            GradeCharacter,
            StudentCharacterRecord.character_id == GradeCharacter.id
        ).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.status == "mastered"
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    grade_stats = [
        {"grade": row[0], "semester": row[1], "mastered_count": row[2]}
        for row in grade_result.all()
    ]
    
    return {
        "total_records": total,
        "mastered": status_counts.get("mastered", 0),
        "learning": status_counts.get("learning", 0),
        "unknown": status_counts.get("unknown", 0),
        "by_grade": grade_stats
    }


@router.get("/student/records/grouped")
async def get_grouped_records(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取按年级/学期/单元分组的识字记录（按日期从近到远排序）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    # 获取所有记录
    result = await db.execute(
        select(StudentCharacterRecord)
        .where(StudentCharacterRecord.student_id == current_user.id)
        .order_by(StudentCharacterRecord.created_at.desc())  # 按创建时间倒序
    )
    records = result.scalars().all()
    
    # 获取关联的生字详情
    character_ids = [r.character_id for r in records]
    if character_ids:
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.id.in_(character_ids))
        )
        chars = {c.id: c for c in char_result.scalars().all()}
    else:
        chars = {}
    
    # 按年级/学期/单元分组
    grouped = {}
    group_latest_activity = {}  # 记录每个分组最近的活动时间
    
    for r in records:
        char = chars.get(r.character_id)
        if not char:
            continue
        
        key = f"{char.grade}-{char.semester}"
        if key not in grouped:
            grouped[key] = {
                "grade": char.grade,
                "semester": char.semester,
                "units": {}
            }
            group_latest_activity[key] = r.created_at or datetime.min
        
        unit = char.unit or "其他"
        if unit not in grouped[key]["units"]:
            grouped[key]["units"][unit] = {
                "name": unit,
                "characters": []
            }
        
        # 更新分组最近活动时间
        record_time = r.created_at or datetime.min
        if record_time > group_latest_activity[key]:
            group_latest_activity[key] = record_time
        
        grouped[key]["units"][unit]["characters"].append({
            "id": r.id,
            "character_id": r.character_id,
            "character": r.character,
            "pinyin": char.pinyin,
            "status": r.status,
            "review_count": r.review_count,
            "last_reviewed_at": r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    
    # 按最近活动时间排序分组（最近的排前面）
    sorted_keys = sorted(grouped.keys(), key=lambda k: group_latest_activity[k], reverse=True)
    
    # 每个分组内的字按创建时间倒序（已在查询时排序）
    return [grouped[k] for k in sorted_keys]


@router.get("/student/review-recommendations")
async def get_review_recommendations(
    limit: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取复习推荐（基于艾宾浩斯遗忘曲线）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    from datetime import timedelta
    
    now = datetime.utcnow()
    
    # 艾宾浩斯遗忘曲线复习时间点（分钟）
    review_intervals = [5, 30, 12*60, 24*60, 2*24*60, 4*24*60, 7*24*60, 15*24*60]
    
    # 获取需要复习的记录
    result = await db.execute(
        select(StudentCharacterRecord).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.status.in_(["learning", "unknown"])
        )
    )
    records = result.scalars().all()
    
    # 计算每个字的复习优先级
    recommendations = []
    for r in records:
        if not r.last_reviewed_at:
            # 从未复习过，优先级最高
            priority = 100
        else:
            # 计算距离上次复习的时间
            minutes_since = (now - r.last_reviewed_at).total_seconds() / 60
            # 找到最接近的复习间隔
            for i, interval in enumerate(review_intervals):
                if minutes_since >= interval:
                    priority = max(0, 50 - i * 5)
                else:
                    break
            else:
                priority = 0
        
        recommendations.append({
            "character_id": r.character_id,
            "character": r.character,
            "status": r.status,
            "review_count": r.review_count,
            "last_reviewed_at": r.last_reviewed_at.isoformat() if r.last_reviewed_at else None,
            "priority": priority,
        })
    
    # 按优先级排序
    recommendations.sort(key=lambda x: x["priority"], reverse=True)
    
    # 获取生字详情
    char_ids = [r["character_id"] for r in recommendations[:limit]]
    if char_ids:
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.id.in_(char_ids))
        )
        chars = {c.id: c for c in char_result.scalars().all()}
        
        for rec in recommendations[:limit]:
            char = chars.get(rec["character_id"])
            if char:
                rec["pinyin"] = char.pinyin
                rec["words"] = json.loads(char.words) if char.words else []
                rec["grade"] = char.grade
                rec["semester"] = char.semester
    
    return recommendations[:limit]


@router.get("/student/progress")
async def get_learning_progress(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学习进度详情（按年级/学期）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    # 获取所有年级的生字总数
    grade_totals = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(GradeCharacter.id)
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    totals = {(row[0], row[1]): row[2] for row in grade_totals.all()}
    
    # 获取学生已掌握的生字数
    mastered_result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(StudentCharacterRecord.id)
        ).join(
            GradeCharacter,
            StudentCharacterRecord.character_id == GradeCharacter.id
        ).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.status == "mastered"
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    mastered = {(row[0], row[1]): row[2] for row in mastered_result.all()}
    
    # 获取学习中的生字
    learning_result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(StudentCharacterRecord.id)
        ).join(
            GradeCharacter,
            StudentCharacterRecord.character_id == GradeCharacter.id
        ).where(
            StudentCharacterRecord.student_id == current_user.id,
            StudentCharacterRecord.status == "learning"
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    learning = {(row[0], row[1]): row[2] for row in learning_result.all()}
    
    # 组合结果
    progress = []
    for (grade, semester), total in totals.items():
        mastered_count = mastered.get((grade, semester), 0)
        learning_count = learning.get((grade, semester), 0)
        progress.append({
            "grade": grade,
            "semester": semester,
            "total": total,
            "mastered": mastered_count,
            "learning": learning_count,
            "unknown": total - mastered_count - learning_count,
            "progress_rate": round(mastered_count / total * 100, 1) if total > 0 else 0,
        })
    
    # 按年级排序
    progress.sort(key=lambda x: (x["grade"], x["semester"]))
    
    return progress


# ============ AI故事 ============

@router.get("/student/stories")
async def get_student_stories(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学生读过的故事列表"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    result = await db.execute(
        select(CharacterStory)
        .where(
            CharacterStory.student_id == current_user.id,
            (CharacterStory.is_hidden.is_(None)) | (CharacterStory.is_hidden == False),  # noqa: E712 教师下架的不展示
        )
        .order_by(CharacterStory.created_at.desc())
    )
    stories = result.scalars().all()
    
    return [
        {
            "id": s.id,
            "title": s.title,
            "content": s.content,
            "characters_used": json.loads(s.characters_used) if s.characters_used else [],
            "image_url": s.image_url,
            "grade": s.grade,
            "semester": s.semester,
            "read_count": s.read_count,
            "is_read": s.is_read,
            "reading_progress": s.reading_progress or 0,
            "current_page": s.current_page or 0,
            "total_pages": s.total_pages or 0,
            "completed_at": s.completed_at,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in stories
    ]


@router.post("/student/stories/read/{story_id}")
async def mark_story_read(
    story_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """标记故事已读"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    result = await db.execute(
        select(CharacterStory).where(
            CharacterStory.id == story_id,
            CharacterStory.student_id == current_user.id
        )
    )
    story = result.scalar_one_or_none()
    
    if not story:
        raise HTTPException(status_code=404, detail="故事不存在")
    
    story.is_read = True
    story.read_count += 1
    await db.commit()
    
    return {"message": "已标记为已读"}


async def _call_ai_for_story(prompt: str) -> str:
    """调用大模型生成故事正文（与项目其他 AI 调用保持一致的方式）"""
    from app.core.config import settings
    import httpx

    if not settings.AI_API_KEY:
        raise ValueError("AI_API_KEY 未配置")

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": "你是一位儿童文学作家，擅长用简单的字词给小学生写有趣的短故事。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.8,
                "max_tokens": 2000,
            },
        )

    if response.status_code != 200:
        raise ValueError(f"AI API 调用失败: {response.status_code}")

    return response.json()["choices"][0]["message"]["content"].strip()


@router.post("/student/stories/generate")
async def generate_story(
    request: StoryGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成识字故事（配置化）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    # 获取目标生字
    char_result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id.in_(request.character_ids))
    )
    target_chars = char_result.scalars().all()
    
    if not target_chars:
        raise HTTPException(status_code=400, detail="请选择至少一个生字")
    
    target_char_list = [c.character for c in target_chars]
    
    # 获取本年级其他生字作为混入字
    other_chars_result = await db.execute(
        select(GradeCharacter).where(
            GradeCharacter.grade == request.grade,
            GradeCharacter.semester == request.semester,
            ~GradeCharacter.id.in_(request.character_ids)
        ).limit(request.extra_char_count or 5)
    )
    extra_chars = [c.character for c in other_chars_result.scalars().all()]
    
    # 构建故事生成提示（使用主题模板）
    all_chars = target_char_list + extra_chars
    char_str = "、".join(all_chars)
    target_str = "、".join(target_char_list)
    
    # 获取主题模板
    theme_template = STORY_THEME_TEMPLATES.get(request.theme, {})
    
    if theme_template:
        # 构建丰富的提示词
        prompt_parts = [f"请创作一个适合小学生阅读的{request.theme}主题故事。"]
        
        # 角色设定
        prompt_parts.append(f"\n【角色设定】\n{theme_template['characters']}")
        
        # 故事背景
        if theme_template.get('background'):
            prompt_parts.append(f"\n【故事背景】\n{theme_template['background']}")
        
        # 经典剧集参考（如果有）
        if theme_template.get('episodes'):
            prompt_parts.append(f"\n{theme_template['episodes']}")
        
        # 经典对话片段参考（如果有）
        if theme_template.get('dialogue_samples'):
            prompt_parts.append(f"\n{theme_template['dialogue_samples']}")
        
        # 剧情模式库（如果有）
        if theme_template.get('plot_patterns'):
            prompt_parts.append(f"\n{theme_template['plot_patterns']}")
        
        # 剧情框架
        prompt_parts.append(f"\n{theme_template['plot']}")
        
        # 风格要求
        prompt_parts.append(f"\n【风格要求】\n{theme_template['style']}")
        
        # 识字要求
        prompt_parts.append(f"""\n【识字要求】
1. 故事必须自然融入以下生字：{target_str}
2. 可以适当混入其他汉字：{char_str}
3. 故事字数约{request.word_count}字
4. 故事中的目标生字要用【】标注，例如：【天】空
5. 生字要自然融入故事情节，不要生硬堆砌

请直接输出故事内容，不要添加其他说明。""")
        
        prompt = "\n".join(prompt_parts)
    else:
        # 兑底：使用通用提示词
        prompt = f"""请创作一个适合小学生阅读的{request.theme}故事，要求：
1. 故事必须包含以下生字：{target_str}
2. 可以适当混入其他汉字：{char_str}
3. 故事字数约{request.word_count}字
4. 故事要有趣味性，适合小学生阅读
5. 故事中的目标生字要用【】标注，例如：【天】空

请直接输出故事内容，不要添加其他说明。"""
    
    # 调用AI生成故事
    try:
        story_content = await _call_ai_for_story(prompt)
    except Exception as e:
        # 如果AI服务不可用，生成一个示例故事
        story_content = f"""从前，有一个小朋友叫小明。一天，{target_char_list[0] if target_char_list else '他'}去{target_char_list[1] if len(target_char_list) > 1 else '公园'}玩。

他看到了{target_char_list[2] if len(target_char_list) > 2 else '很多'}有趣的东西。小明玩得很开心。

这是一个简单的故事，包含了目标生字：{'、'.join(target_char_list)}。

（注：AI服务暂时不可用，这是示例故事。请配置AI服务以生成更有趣的故事。）"""
    
    # 生成SVG插图（简单的矢量图）
    illustration_svg = generate_illustration_svg(target_char_list, request.illustration_style or "卡通")
    
    # 保存故事
    story = CharacterStory(
        student_id=current_user.id,
        title=f"{request.theme}故事 - {'、'.join(target_char_list[:3])}...",
        content=story_content,
        characters_used=json.dumps(target_char_list, ensure_ascii=False),
        extra_characters=json.dumps(extra_chars, ensure_ascii=False),
        image_svg=illustration_svg,
        grade=request.grade,
        semester=request.semester,
        is_read=False,
        read_count=0,
        created_at=datetime.utcnow(),
    )
    db.add(story)
    await db.commit()
    await db.refresh(story)
    
    return {
        "id": story.id,
        "title": story.title,
        "content": story.content,
        "characters_used": target_char_list,
        "extra_characters": extra_chars,
        "image_svg": illustration_svg,
        "created_at": story.created_at.isoformat(),
    }


@router.delete("/student/stories/{story_id}")
async def delete_story(
    story_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除故事"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")
    
    result = await db.execute(
        select(CharacterStory).where(
            CharacterStory.id == story_id,
            CharacterStory.student_id == current_user.id
        )
    )
    story = result.scalar_one_or_none()
    
    if not story:
        raise HTTPException(status_code=404, detail="故事不存在")
    
    await db.delete(story)
    await db.commit()
    
    return {"message": "故事已删除"}


# ============ 故事阅读器：详情 / 进度 / 小测 ============

class StoryProgressRequest(BaseModel):
    current_page: int  # 当前页码（0基）
    total_pages: int  # 总页数（由前端分页后回写）
    time_increment: Optional[int] = 0  # 本次阅读时长增量（秒）


class QuizResultItem(BaseModel):
    character_id: str
    character: str
    question_type: str  # char2pinyin / pinyin2char / word
    is_correct: bool


class QuizResultRequest(BaseModel):
    items: List[QuizResultItem]


def _story_char_payload(char: GradeCharacter) -> dict:
    """生字完整信息（供阅读器点字查详情与小测出题使用）"""
    return {
        "id": char.id,
        "character": char.character,
        "pinyin": char.pinyin,
        "meaning": char.meaning,
        "example_sentence": char.example_sentence,
        "words": json.loads(char.words) if char.words else [],
        "stroke_count": char.stroke_count,
        "radical": char.radical,
        "structure": char.structure,
        "grade": char.grade,
        "semester": char.semester,
    }


async def _get_own_story(story_id: str, current_user: User, db: AsyncSession) -> CharacterStory:
    """取当前学生名下的故事，否则 404"""
    result = await db.execute(
        select(CharacterStory).where(
            CharacterStory.id == story_id,
            CharacterStory.student_id == current_user.id,
        )
    )
    story = result.scalar_one_or_none()
    if not story:
        raise HTTPException(status_code=404, detail="故事不存在")
    if story.is_hidden:
        raise HTTPException(status_code=403, detail="该故事已被教师下架")
    return story


@router.get("/student/stories/{story_id}")
async def get_story_detail(
    story_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取单篇故事详情（含阅读进度、生字完整信息、干扰项备选字）

    供阅读器与读后小测使用：小测题目在前端本地生成，因此一并返回同年级其他字作为干扰项。
    """
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    story = await _get_own_story(story_id, current_user, db)

    target_chars = json.loads(story.characters_used) if story.characters_used else []

    # 故事用到的生字完整信息（按字形匹配，优先同年级同学期）
    char_payload = []
    if target_chars:
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.character.in_(target_chars))
        )
        found = {}
        for c in char_result.scalars().all():
            same_scope = (c.grade == story.grade and c.semester == story.semester)
            if c.character not in found or same_scope:
                found[c.character] = c
        char_payload = [_story_char_payload(found[ch]) for ch in target_chars if ch in found]

    # 干扰项备选：同年级同学期的其他字
    distractors = []
    if story.grade:
        distractor_result = await db.execute(
            select(GradeCharacter)
            .where(
                GradeCharacter.grade == story.grade,
                GradeCharacter.semester == story.semester,
                ~GradeCharacter.character.in_(target_chars) if target_chars else True,
            )
            .limit(80)
        )
        distractors = [
            {
                "character": c.character,
                "pinyin": c.pinyin,
                "words": json.loads(c.words) if c.words else [],
            }
            for c in distractor_result.scalars().all()
        ]

    # 历史小测成绩
    quiz_result = await db.execute(
        select(StoryQuizRecord)
        .where(StoryQuizRecord.story_id == story_id, StoryQuizRecord.student_id == current_user.id)
        .order_by(StoryQuizRecord.created_at.desc())
    )
    quiz_records = quiz_result.scalars().all()

    return {
        "id": story.id,
        "title": story.title,
        "content": story.content,
        "characters_used": target_chars,
        "extra_characters": json.loads(story.extra_characters) if story.extra_characters else [],
        "image_svg": story.image_svg,
        "grade": story.grade,
        "semester": story.semester,
        "read_count": story.read_count,
        "is_read": story.is_read,
        "reading_progress": story.reading_progress or 0,
        "current_page": story.current_page or 0,
        "total_pages": story.total_pages or 0,
        "time_spent": story.time_spent or 0,
        "completed_at": story.completed_at,
        "created_at": story.created_at.isoformat() if story.created_at else None,
        "character_details": char_payload,
        "distractor_pool": distractors,
        "quiz_count": len(quiz_records),
        "last_quiz": (
            {
                "total_count": quiz_records[0].total_count,
                "correct_count": quiz_records[0].correct_count,
                "created_at": quiz_records[0].created_at.isoformat() if quiz_records[0].created_at else None,
            }
            if quiz_records else None
        ),
    }


@router.patch("/student/stories/{story_id}/progress")
async def update_story_progress(
    story_id: str,
    request: StoryProgressRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新阅读进度（翻页时节流调用）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    story = await _get_own_story(story_id, current_user, db)

    was_completed = bool(story.completed_at)
    story.update_reading(request.current_page, request.total_pages, request.time_increment or 0)

    # 首次读完时计一次阅读
    if story.completed_at and not was_completed:
        story.read_count = (story.read_count or 0) + 1

    await db.commit()

    return {
        "reading_progress": story.reading_progress,
        "current_page": story.current_page,
        "total_pages": story.total_pages,
        "time_spent": story.time_spent,
        "completed_at": story.completed_at,
        "just_completed": bool(story.completed_at) and not was_completed,
    }


@router.post("/student/stories/{story_id}/quiz-result")
async def submit_story_quiz(
    story_id: str,
    request: QuizResultRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交读后小测结果：存档 + 回写生字掌握状态

    答对 -> mastered，答错 -> learning
    """
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    story = await _get_own_story(story_id, current_user, db)

    if not request.items:
        raise HTTPException(status_code=400, detail="小测结果为空")

    total = len(request.items)
    correct = sum(1 for item in request.items if item.is_correct)

    # 存档
    record = StoryQuizRecord(
        student_id=current_user.id,
        story_id=story.id,
        total_count=total,
        correct_count=correct,
        details=json.dumps(
            [
                {
                    "character": item.character,
                    "question_type": item.question_type,
                    "is_correct": item.is_correct,
                }
                for item in request.items
            ],
            ensure_ascii=False,
        ),
        created_at=datetime.utcnow(),
    )
    db.add(record)

    # 回写掌握状态（同一个字可能出多题，错一题即计为需复习）
    wrong_chars = {item.character_id for item in request.items if not item.is_correct}
    all_chars = {item.character_id: item.character for item in request.items}

    updated = 0
    for character_id, character in all_chars.items():
        char_result = await db.execute(
            select(GradeCharacter).where(GradeCharacter.id == character_id)
        )
        if not char_result.scalar_one_or_none():
            continue

        status = "learning" if character_id in wrong_chars else "mastered"

        record_result = await db.execute(
            select(StudentCharacterRecord).where(
                StudentCharacterRecord.student_id == current_user.id,
                StudentCharacterRecord.character_id == character_id,
            )
        )
        char_record = record_result.scalar_one_or_none()

        if char_record:
            char_record.status = status
            char_record.review_count = (char_record.review_count or 0) + 1
            if status == "mastered":
                char_record.correct_count = (char_record.correct_count or 0) + 1
                char_record.mastered_at = datetime.utcnow()
            char_record.last_reviewed_at = datetime.utcnow()
            char_record.updated_at = datetime.utcnow()
        else:
            db.add(StudentCharacterRecord(
                student_id=current_user.id,
                character_id=character_id,
                character=character,
                status=status,
                review_count=1,
                correct_count=1 if status == "mastered" else 0,
                last_reviewed_at=datetime.utcnow(),
                mastered_at=datetime.utcnow() if status == "mastered" else None,
            ))
        updated += 1

    await db.commit()

    return {
        "total_count": total,
        "correct_count": correct,
        "mastered_count": len(all_chars) - len(wrong_chars),
        "need_review_count": len(wrong_chars),
        "updated_records": updated,
    }


@router.get("/student/literacy-overview")
async def get_literacy_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """学生识字进度概览（识字模块首页用）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    # 字库总量
    total_result = await db.execute(select(func.count(GradeCharacter.id)))
    total_characters = total_result.scalar() or 0

    # 掌握状态统计
    status_result = await db.execute(
        select(StudentCharacterRecord.status, func.count(StudentCharacterRecord.id))
        .where(StudentCharacterRecord.student_id == current_user.id)
        .group_by(StudentCharacterRecord.status)
    )
    status_counts = {row[0]: row[1] for row in status_result.all()}
    mastered = status_counts.get("mastered", 0)

    # 故事统计
    story_result = await db.execute(
        select(CharacterStory)
        .where(
            CharacterStory.student_id == current_user.id,
            (CharacterStory.is_hidden.is_(None)) | (CharacterStory.is_hidden == False),  # noqa: E712
        )
        .order_by(CharacterStory.created_at.desc())
    )
    stories = list(story_result.scalars().all())
    finished_stories = [s for s in stories if s.completed_at]

    # 最近阅读（未读完优先，便于「继续阅读」）
    reading = next((s for s in stories if (s.reading_progress or 0) > 0 and not s.completed_at), None)
    recent = reading or (stories[0] if stories else None)

    # 小测平均正确率
    quiz_result = await db.execute(
        select(
            func.sum(StoryQuizRecord.correct_count),
            func.sum(StoryQuizRecord.total_count),
            func.count(StoryQuizRecord.id),
        ).where(StoryQuizRecord.student_id == current_user.id)
    )
    quiz_correct, quiz_total, quiz_count = quiz_result.one()

    return {
        "total_characters": total_characters,
        "mastered": mastered,
        "learning": status_counts.get("learning", 0),
        "unknown": status_counts.get("unknown", 0),
        "mastery_rate": round(mastered / total_characters * 100, 1) if total_characters else 0,
        "story_total": len(stories),
        "story_finished": len(finished_stories),
        "quiz_count": quiz_count or 0,
        "quiz_accuracy": round((quiz_correct or 0) / quiz_total * 100, 1) if quiz_total else 0,
        "recent_story": (
            {
                "id": recent.id,
                "title": recent.title,
                "reading_progress": recent.reading_progress or 0,
                "current_page": recent.current_page or 0,
                "total_pages": recent.total_pages or 0,
                "completed_at": recent.completed_at,
            }
            if recent else None
        ),
    }


# ============ 识字闯关（复习考察模式） ============

class ChallengeCompleteRequest(BaseModel):
    """提交闯关结果"""
    character_ids: List[str]  # 本轮读过的字 ID 列表
    results: List[dict]  # [{character_id, word_results: [{word, passed}], sentence_passed: bool}]


@router.get("/student/book-grades")
async def get_book_grades(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生字本按年级/学期分布（识字闯关年级选项与数量来源）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only students can access this endpoint")

    result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(StudentCharacterRecord.id),
            func.count(case((and_(_has_quiz_pinyin(), _needs_character_review()), 1))),
            func.sum(case((StudentCharacterRecord.status == "mastered", 1), else_=0)),
            func.sum(case((StudentCharacterRecord.status == "learning", 1), else_=0)),
            func.sum(case((StudentCharacterRecord.status == "unknown", 1), else_=0)),
            func.max(StudentCharacterRecord.updated_at),
        )
        .join(GradeCharacter, StudentCharacterRecord.character_id == GradeCharacter.id)
        .where(StudentCharacterRecord.student_id == current_user.id, _in_challenge_textbook())
        .group_by(GradeCharacter.grade, GradeCharacter.semester)
        .order_by(GradeCharacter.grade, GradeCharacter.semester)
    )

    grades = []
    for grade, semester, total, pinyin_total, mastered, learning, unknown, latest in result.all():
        grades.append({
            "grade": grade,
            "semester": semester,
            "total": total,
            "pinyin_total": pinyin_total,
            "mastered": mastered or 0,
            "learning": learning or 0,
            "unknown": unknown or 0,
            "last_studied_at": latest.isoformat() if latest else None,
        })

    return {"grades": grades, "total": sum(g["total"] for g in grades)}


@router.get("/student/challenge/characters")
async def get_challenge_characters(
    grade: Optional[int] = Query(None, description="年级"),
    semester: Optional[str] = Query(None, description="学期: upper/lower"),
    limit: int = Query(10, ge=1, le=30, description="本轮字数"),
    mode: str = Query("review", description="模式: review=复习已学, grade=按教材顺序"),
    character_ids: Optional[str] = Query(None, max_length=1109),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取闯关字符列表（含组词、释义、例句）—— 全部来自学生生字本

    mode=review: 按复习间隔排序（最久没复习的优先）
    mode=grade: 按教材顺序返回
    """
    student_id = current_user.id

    query = (
        select(GradeCharacter, StudentCharacterRecord)
        .join(StudentCharacterRecord, StudentCharacterRecord.character_id == GradeCharacter.id)
        .where(StudentCharacterRecord.student_id == student_id, _in_challenge_textbook())
        .distinct()
    )
    if character_ids:
        query = query.where(GradeCharacter.id.in_(character_ids.split(",")))
    if grade:
        query = query.where(GradeCharacter.grade == grade)
    if semester:
        query = query.where(GradeCharacter.semester == semester)

    if mode == "review":
        # 按最后复习时间升序（最久没复习的优先）
        query = query.order_by(
            # SQLite 不支持 NULLS FIRST，用 case 替代
            case(
                (StudentCharacterRecord.last_reviewed_at.is_(None), 0),
                else_=1,
            ),
            StudentCharacterRecord.last_reviewed_at.asc(),
            GradeCharacter.order_index
        )
    else:
        # 按教材顺序
        query = query.order_by(GradeCharacter.order_index)
    query = query.limit(limit)

    result = await db.execute(query)
    rows = result.all()
    items = []
    for gc, record in rows:
        items.append({
            "id": gc.id,
            "character": gc.character,
            "pinyin": gc.pinyin,
            "words": json.loads(gc.words) if gc.words else [],
            "meaning": gc.meaning,
            "example_sentence": gc.example_sentence,
            "grade": gc.grade,
            "semester": gc.semester,
            "status": record.status,
            "review_count": record.review_count,
        })

    return {"items": items, "total": len(items)}


@router.post("/student/challenge/complete")
async def complete_challenge_session(
    request: ChallengeCompleteRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交闯关结果：更新学生记录（复习次数+1，更新最后复习时间）"""
    student_id = current_user.id
    now = datetime.utcnow()

    for char_id in request.character_ids:
        # 查找或创建记录
        result = await db.execute(
            select(StudentCharacterRecord).where(
                StudentCharacterRecord.student_id == student_id,
                StudentCharacterRecord.character_id == char_id,
            )
        )
        record = result.scalar_one_or_none()

        if record:
            record.review_count = (record.review_count or 0) + 1
            record.last_reviewed_at = now
            # 如果之前是 unknown，改为 learning
            if record.status == "unknown":
                record.status = "learning"
        else:
            # 创建新记录
            new_record = StudentCharacterRecord(
                student_id=student_id,
                character_id=char_id,
                status="learning",
                review_count=1,
                correct_count=0,
                last_reviewed_at=now,
            )
            db.add(new_record)

    await db.commit()
    return {"success": True, "updated_count": len(request.character_ids)}


# ============ 教师端：班级识字进度与故事审核 ============

class StoryHiddenRequest(BaseModel):
    is_hidden: bool


async def _teacher_class_ids(current_user: User, db: AsyncSession) -> Optional[List[str]]:
    """当前教师所授班级 ID 列表；superadmin 返回 None 表示不限制"""
    from app.models.teacher import Teacher
    from app.models.class_ import class_teachers

    if current_user.role == UserRole.SUPERADMIN.value:
        return None

    if current_user.role != UserRole.TEACHER.value:
        raise HTTPException(status_code=403, detail="仅教师可访问")

    teacher_result = await db.execute(
        select(Teacher).where(Teacher.user_id == current_user.id)
    )
    teacher = teacher_result.scalar_one_or_none()
    if not teacher:
        return []

    result = await db.execute(
        select(class_teachers.c.class_id).where(class_teachers.c.teacher_id == teacher.id)
    )
    return [row[0] for row in result.all()]


async def _class_student_user_ids(class_id: str, db: AsyncSession) -> dict:
    """班级学生的 user_id -> 展示信息"""
    from app.models.student import Student
    from app.models.class_ import class_students

    result = await db.execute(
        select(Student, User)
        .join(class_students, Student.id == class_students.c.student_id)
        .join(User, Student.user_id == User.id)
        .where(class_students.c.class_id == class_id)
    )

    students = {}
    for student, user in result.all():
        students[user.id] = {
            "user_id": user.id,
            "username": user.username,
            "real_name": getattr(user, "real_name", None) or user.username,
            "grade": student.grade,
        }
    return students


async def _assert_class_accessible(class_id: str, current_user: User, db: AsyncSession):
    """校验教师是否有权访问该班级"""
    allowed = await _teacher_class_ids(current_user, db)
    if allowed is not None and class_id not in allowed:
        raise HTTPException(status_code=403, detail="无权查看该班级的数据")


@router.get("/teacher/my-classes")
async def teacher_my_classes(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """教师可查看的班级列表（识字进度页筛选用）"""
    from app.models.class_ import Class, class_students

    allowed = await _teacher_class_ids(current_user, db)

    query = select(Class)
    if allowed is not None:
        if not allowed:
            return []
        query = query.where(Class.id.in_(allowed))

    result = await db.execute(query.order_by(Class.name))
    classes = result.scalars().all()

    payload = []
    for c in classes:
        count_result = await db.execute(
            select(func.count(class_students.c.student_id)).where(class_students.c.class_id == c.id)
        )
        payload.append({
            "id": c.id,
            "name": c.name,
            "grade": c.grade,
            "student_count": count_result.scalar() or 0,
        })
    return payload


@router.get("/teacher/class-progress")
async def teacher_class_progress(
    class_id: str = Query(..., description="班级ID"),
    grade: Optional[int] = Query(None, description="按字库年级筛选掌握统计"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """班级识字进度：逐学生掌握率 / 故事阅读 / 小测成绩"""
    await _assert_class_accessible(class_id, current_user, db)

    students = await _class_student_user_ids(class_id, db)
    if not students:
        return {"summary": None, "students": []}

    user_ids = list(students.keys())

    # 字库总量（可按年级筛选）
    total_query = select(func.count(GradeCharacter.id))
    if grade:
        total_query = total_query.where(GradeCharacter.grade == grade)
    total_characters = (await db.execute(total_query)).scalar() or 0

    # 掌握状态（联字库以支持年级筛选）
    status_query = (
        select(
            StudentCharacterRecord.student_id,
            StudentCharacterRecord.status,
            func.count(StudentCharacterRecord.id),
        )
        .join(GradeCharacter, StudentCharacterRecord.character_id == GradeCharacter.id)
        .where(StudentCharacterRecord.student_id.in_(user_ids))
        .group_by(StudentCharacterRecord.student_id, StudentCharacterRecord.status)
    )
    if grade:
        status_query = status_query.where(GradeCharacter.grade == grade)

    status_map = {}
    for student_id, status, count in (await db.execute(status_query)).all():
        status_map.setdefault(student_id, {})[status] = count

    # 最后活跃时间
    active_result = await db.execute(
        select(
            StudentCharacterRecord.student_id,
            func.max(StudentCharacterRecord.last_reviewed_at),
        )
        .where(StudentCharacterRecord.student_id.in_(user_ids))
        .group_by(StudentCharacterRecord.student_id)
    )
    last_active = {row[0]: row[1] for row in active_result.all()}

    # 故事统计
    story_result = await db.execute(
        select(CharacterStory).where(CharacterStory.student_id.in_(user_ids))
    )
    story_map = {}
    for story in story_result.scalars().all():
        stat = story_map.setdefault(story.student_id, {"total": 0, "finished": 0})
        stat["total"] += 1
        if story.completed_at:
            stat["finished"] += 1

    # 小测统计
    quiz_result = await db.execute(
        select(
            StoryQuizRecord.student_id,
            func.sum(StoryQuizRecord.correct_count),
            func.sum(StoryQuizRecord.total_count),
            func.count(StoryQuizRecord.id),
        )
        .where(StoryQuizRecord.student_id.in_(user_ids))
        .group_by(StoryQuizRecord.student_id)
    )
    quiz_map = {
        row[0]: {"correct": row[1] or 0, "total": row[2] or 0, "count": row[3] or 0}
        for row in quiz_result.all()
    }

    rows = []
    for user_id, info in students.items():
        statuses = status_map.get(user_id, {})
        mastered = statuses.get("mastered", 0)
        quiz = quiz_map.get(user_id, {"correct": 0, "total": 0, "count": 0})
        stories = story_map.get(user_id, {"total": 0, "finished": 0})
        active_at = last_active.get(user_id)

        rows.append({
            **info,
            "mastered": mastered,
            "learning": statuses.get("learning", 0),
            "unknown": statuses.get("unknown", 0),
            "total_characters": total_characters,
            "mastery_rate": round(mastered / total_characters * 100, 1) if total_characters else 0,
            "story_total": stories["total"],
            "story_finished": stories["finished"],
            "quiz_count": quiz["count"],
            "quiz_accuracy": round(quiz["correct"] / quiz["total"] * 100, 1) if quiz["total"] else None,
            "last_active_at": active_at.isoformat() if active_at else None,
        })

    rows.sort(key=lambda r: r["mastery_rate"], reverse=True)

    active_count = sum(1 for r in rows if r["last_active_at"])
    rate_values = [r["mastery_rate"] for r in rows]

    return {
        "summary": {
            "student_count": len(rows),
            "active_count": active_count,
            "avg_mastery_rate": round(sum(rate_values) / len(rate_values), 1) if rate_values else 0,
            "total_characters": total_characters,
            "story_total": sum(r["story_total"] for r in rows),
            "story_finished": sum(r["story_finished"] for r in rows),
        },
        "students": rows,
    }


@router.get("/teacher/stories")
async def teacher_class_stories(
    class_id: str = Query(..., description="班级ID"),
    include_hidden: bool = Query(True, description="是否包含已下架的"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """班级学生生成的故事列表（供教师审核）"""
    await _assert_class_accessible(class_id, current_user, db)

    students = await _class_student_user_ids(class_id, db)
    if not students:
        return []

    query = select(CharacterStory).where(CharacterStory.student_id.in_(list(students.keys())))
    if not include_hidden:
        query = query.where(
            (CharacterStory.is_hidden.is_(None)) | (CharacterStory.is_hidden == False)  # noqa: E712
        )

    result = await db.execute(query.order_by(CharacterStory.created_at.desc()))

    return [
        {
            "id": s.id,
            "title": s.title,
            "content": s.content,
            "characters_used": json.loads(s.characters_used) if s.characters_used else [],
            "image_svg": s.image_svg,
            "student_name": students.get(s.student_id, {}).get("real_name", "-"),
            "reading_progress": s.reading_progress or 0,
            "is_read": s.is_read,
            "is_hidden": bool(s.is_hidden),
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }
        for s in result.scalars().all()
    ]


@router.patch("/teacher/stories/{story_id}/hidden")
async def teacher_set_story_hidden(
    story_id: str,
    request: StoryHiddenRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """下架 / 恢复学生故事（仅限本班学生）"""
    from app.models.class_ import class_students
    from app.models.student import Student

    allowed = await _teacher_class_ids(current_user, db)

    result = await db.execute(select(CharacterStory).where(CharacterStory.id == story_id))
    story = result.scalar_one_or_none()
    if not story:
        raise HTTPException(status_code=404, detail="故事不存在")

    # 校验该故事的学生是否属于教师所授班级
    if allowed is not None:
        if not allowed:
            raise HTTPException(status_code=403, detail="无权操作该故事")
        owner_result = await db.execute(
            select(func.count(class_students.c.student_id))
            .select_from(class_students)
            .join(Student, Student.id == class_students.c.student_id)
            .where(
                class_students.c.class_id.in_(allowed),
                Student.user_id == story.student_id,
            )
        )
        if not (owner_result.scalar() or 0):
            raise HTTPException(status_code=403, detail="无权操作该故事")

    story.is_hidden = request.is_hidden
    await db.commit()

    return {"id": story.id, "is_hidden": bool(story.is_hidden)}


def generate_illustration_svg(characters: List[str], style: str = "卡通") -> str:
    """生成简单的SVG插图"""
    # 根据风格生成不同的SVG
    if style == "水墨":
        return f'''<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
            <defs>
                <filter id="ink">
                    <feTurbulence type="fractalNoise" baseFrequency="0.05" numOctaves="3"/>
                    <feDisplacementMap in="SourceGraphic" scale="5"/>
                </filter>
            </defs>
            <rect width="200" height="200" fill="#f5f5dc"/>
            <circle cx="100" cy="80" r="40" fill="#333" opacity="0.3" filter="url(#ink)"/>
            <text x="100" y="160" text-anchor="middle" font-size="24" fill="#333" font-family="serif">{''.join(characters[:2])}</text>
        </svg>'''
    elif style == "简笔画":
        return f'''<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
            <rect width="200" height="200" fill="white"/>
            <circle cx="100" cy="70" r="30" fill="none" stroke="#333" stroke-width="2"/>
            <line x1="100" y1="100" x2="100" y2="150" stroke="#333" stroke-width="2"/>
            <line x1="100" y1="120" x2="70" y2="140" stroke="#333" stroke-width="2"/>
            <line x1="100" y1="120" x2="130" y2="140" stroke="#333" stroke-width="2"/>
            <text x="100" y="180" text-anchor="middle" font-size="16" fill="#333">{''.join(characters[:2])}</text>
        </svg>'''
    else:  # 卡通风格
        return f'''<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
            <defs>
                <linearGradient id="sky" x1="0%" y1="0%" x2="0%" y2="100%">
                    <stop offset="0%" style="stop-color:#87CEEB;stop-opacity:1" />
                    <stop offset="100%" style="stop-color:#E0F7FA;stop-opacity:1" />
                </linearGradient>
            </defs>
            <rect width="200" height="200" fill="url(#sky)"/>
            <circle cx="160" cy="40" r="25" fill="#FFD700"/>
            <ellipse cx="100" cy="160" rx="80" ry="30" fill="#90EE90"/>
            <circle cx="70" cy="130" r="20" fill="#FF6B6B"/>
            <circle cx="130" cy="130" r="20" fill="#4ECDC4"/>
            <text x="100" y="100" text-anchor="middle" font-size="20" fill="#333" font-weight="bold">{''.join(characters[:2])}</text>
        </svg>'''


# ============ 字库管理（管理员） ============

class CharacterCreateRequest(BaseModel):
    grade: int
    semester: str
    unit: Optional[str] = None
    character: str
    pinyin: Optional[str] = None
    stroke_count: Optional[int] = None
    radical: Optional[str] = None
    structure: Optional[str] = None
    words: Optional[List[str]] = []
    order_index: int = 0


class CharacterUpdateRequest(BaseModel):
    grade: Optional[int] = None
    semester: Optional[str] = None
    unit: Optional[str] = None
    character: Optional[str] = None
    pinyin: Optional[str] = None
    stroke_count: Optional[int] = None
    radical: Optional[str] = None
    structure: Optional[str] = None
    words: Optional[List[str]] = None
    order_index: Optional[int] = None


class CharacterBatchCreateRequest(BaseModel):
    characters: List[CharacterCreateRequest]


@router.get("/admin/list")
async def admin_list_characters(
    grade: Optional[int] = Query(None, description="年级筛选"),
    semester: Optional[str] = Query(None, description="学期筛选"),
    unit: Optional[str] = Query(None, description="单元筛选"),
    search: Optional[str] = Query(None, description="搜索汉字"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取生字列表（支持筛选和搜索）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    query = select(GradeCharacter)
    count_query = select(func.count(GradeCharacter.id))
    
    if grade:
        query = query.where(GradeCharacter.grade == grade)
        count_query = count_query.where(GradeCharacter.grade == grade)
    if semester:
        query = query.where(GradeCharacter.semester == semester)
        count_query = count_query.where(GradeCharacter.semester == semester)
    if unit:
        query = query.where(GradeCharacter.unit == unit)
        count_query = count_query.where(GradeCharacter.unit == unit)
    if search:
        query = query.where(GradeCharacter.character.contains(search))
        count_query = count_query.where(GradeCharacter.character.contains(search))
    
    # 总数
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0
    
    # 排序分页
    query = query.order_by(GradeCharacter.grade, GradeCharacter.semester, GradeCharacter.unit, GradeCharacter.order_index)
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    characters = result.scalars().all()
    
    return {
        "items": [
            {
                "id": c.id,
                "grade": c.grade,
                "semester": c.semester,
                "unit": c.unit,
                "character": c.character,
                "pinyin": c.pinyin,
                "stroke_count": c.stroke_count,
                "radical": c.radical,
                "structure": c.structure,
                "words": json.loads(c.words) if c.words else [],
                "order_index": c.order_index,
            }
            for c in characters
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/admin/create")
async def admin_create_character(
    request: CharacterCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：创建生字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    char = GradeCharacter(
        grade=request.grade,
        semester=request.semester,
        unit=request.unit,
        character=request.character,
        pinyin=request.pinyin,
        stroke_count=request.stroke_count,
        radical=request.radical,
        structure=request.structure,
        words=json.dumps(request.words or [], ensure_ascii=False),
        order_index=request.order_index,
    )
    db.add(char)
    await db.commit()
    await db.refresh(char)
    
    return {"id": char.id, "message": "生字创建成功"}


@router.put("/admin/{character_id}")
async def admin_update_character(
    character_id: str,
    request: CharacterUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：更新生字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id == character_id)
    )
    char = result.scalar_one_or_none()
    if not char:
        raise HTTPException(status_code=404, detail="生字不存在")
    
    if request.grade is not None:
        char.grade = request.grade
    if request.semester is not None:
        char.semester = request.semester
    if request.unit is not None:
        char.unit = request.unit
    if request.character is not None:
        char.character = request.character
    if request.pinyin is not None:
        char.pinyin = request.pinyin
    if request.stroke_count is not None:
        char.stroke_count = request.stroke_count
    if request.radical is not None:
        char.radical = request.radical
    if request.structure is not None:
        char.structure = request.structure
    if request.words is not None:
        char.words = json.dumps(request.words, ensure_ascii=False)
    if request.order_index is not None:
        char.order_index = request.order_index
    
    await db.commit()
    
    return {"message": "生字更新成功"}


@router.delete("/admin/{character_id}")
async def admin_delete_character(
    character_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：删除生字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.id == character_id)
    )
    char = result.scalar_one_or_none()
    if not char:
        raise HTTPException(status_code=404, detail="生字不存在")
    
    await db.delete(char)
    await db.commit()
    
    return {"message": "生字已删除"}


@router.post("/admin/batch-create")
async def admin_batch_create_characters(
    request: CharacterBatchCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：批量创建生字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    created = 0
    skipped = 0
    for item in request.characters:
        # 检查是否已存在相同年级+学期+汉字
        existing = await db.execute(
            select(GradeCharacter).where(
                GradeCharacter.grade == item.grade,
                GradeCharacter.semester == item.semester,
                GradeCharacter.character == item.character,
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue
        
        char = GradeCharacter(
            grade=item.grade,
            semester=item.semester,
            unit=item.unit,
            character=item.character,
            pinyin=item.pinyin,
            stroke_count=item.stroke_count,
            radical=item.radical,
            structure=item.structure,
            words=json.dumps(item.words or [], ensure_ascii=False),
            order_index=item.order_index,
        )
        db.add(char)
        created += 1
    
    await db.commit()
    
    return {"created": created, "skipped": skipped, "message": f"成功创建{created}个生字，跳过{skipped}个重复字"}


# ============ 教材管理（管理员） ============

# 年级学期映射：前端用 upper/lower，教材表用 上/下
SEMESTER_MAP = {"upper": "上", "lower": "下", "上": "上", "下": "下"}
SEMESTER_REVERSE = {"上": "upper", "下": "lower"}


class TextbookCreateRequest(BaseModel):
    name: str
    grade: int
    semester: str  # "上" / "下"
    publisher: str = "人教版"
    subject: str = "ZH"  # 语文
    total_required: int = 0  # 课标要求字数（存在name里作备注）


class TextbookUpdateRequest(BaseModel):
    name: Optional[str] = None
    grade: Optional[int] = None
    semester: Optional[str] = None
    publisher: Optional[str] = None
    subject: Optional[str] = None
    status: Optional[str] = None


class TextbookBatchImportRequest(BaseModel):
    textbook_id: str
    characters: List[CharacterCreateRequest]


@router.get("/admin/textbooks")
async def admin_list_textbooks(
    grade: Optional[int] = Query(None),
    semester: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取教材列表（含已导入字数统计）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    query = select(Textbook).where(Textbook.subject == "ZH").order_by(Textbook.grade, Textbook.semester)
    if grade:
        query = query.where(Textbook.grade == grade)
    if semester:
        query = query.where(Textbook.semester == semester)
    
    result = await db.execute(query)
    textbooks = result.scalars().all()
    
    # 统计每本教材已导入的字数和标准字表
    textbook_list = []
    for tb in textbooks:
        count_result = await db.execute(
            select(func.count(GradeCharacter.id)).where(GradeCharacter.textbook_id == tb.id)
        )
        imported_count = count_result.scalar() or 0

        # 标准字表总数
        standard_result = await db.execute(
            select(func.count(TextbookStandardCharacter.id)).where(
                TextbookStandardCharacter.textbook_id == tb.id
            )
        )
        standard_count = standard_result.scalar() or 0

        # 覆盖率：已导入且属于标准字表的字 / 标准字表总数
        if standard_count > 0:
            matched_result = await db.execute(
                select(func.count(GradeCharacter.id)).where(
                    GradeCharacter.textbook_id == tb.id,
                    GradeCharacter.character.in_(
                        select(TextbookStandardCharacter.character).where(
                            TextbookStandardCharacter.textbook_id == tb.id
                        )
                    )
                )
            )
            matched_count = matched_result.scalar() or 0
            coverage_rate = round(matched_count / standard_count * 100, 1)
        else:
            matched_count = 0
            coverage_rate = 0
        
        # 映射学期格式
        sem_display = SEMESTER_REVERSE.get(tb.semester, tb.semester) if tb.semester else ""
        
        textbook_list.append({
            "id": tb.id,
            "name": tb.name or "",
            "grade": tb.grade,
            "semester": sem_display,
            "semester_display": tb.semester or "",
            "publisher": tb.publisher or "人教版",
            "imported_count": imported_count,
            "standard_count": standard_count,
            "matched_count": matched_count,
            "coverage_rate": coverage_rate,
            "status": tb.status or "active",
            "created_at": tb.created_at or "",
        })
    
    return textbook_list


@router.post("/admin/textbooks")
async def admin_create_textbook(
    request: TextbookCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：创建教材"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    textbook = Textbook(
        name=request.name,
        grade=request.grade,
        semester=request.semester,
        publisher=request.publisher,
        subject=request.subject,
    )
    db.add(textbook)
    await db.commit()
    await db.refresh(textbook)
    
    return {"id": textbook.id, "message": "教材创建成功"}


@router.put("/admin/textbooks/{textbook_id}")
async def admin_update_textbook(
    textbook_id: str,
    request: TextbookUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：更新教材"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    if request.name is not None:
        textbook.name = request.name
    if request.grade is not None:
        textbook.grade = request.grade
    if request.semester is not None:
        textbook.semester = request.semester
    if request.publisher is not None:
        textbook.publisher = request.publisher
    if request.subject is not None:
        textbook.subject = request.subject
    if request.status is not None:
        textbook.status = request.status
    
    await db.commit()
    return {"message": "教材更新成功"}


@router.delete("/admin/textbooks/{textbook_id}")
async def admin_delete_textbook(
    textbook_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：删除教材"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    # 检查是否有关联的生字
    char_count = await db.execute(
        select(func.count(GradeCharacter.id)).where(GradeCharacter.textbook_id == textbook_id)
    )
    if char_count.scalar() > 0:
        raise HTTPException(status_code=400, detail="该教材下还有生字，请先删除生字或解除关联")
    
    await db.delete(textbook)
    await db.commit()
    return {"message": "教材已删除"}


@router.post("/admin/textbooks/import")
async def admin_import_textbook_characters(
    request: TextbookBatchImportRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：为教材批量导入生字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    # 验证教材存在
    result = await db.execute(select(Textbook).where(Textbook.id == request.textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    # 映射学期格式
    semester_val = SEMESTER_MAP.get(textbook.semester, textbook.semester) if textbook.semester else "upper"
    
    created = 0
    skipped = 0
    for item in request.characters:
        # 检查是否已存在相同教材+汉字
        existing = await db.execute(
            select(GradeCharacter).where(
                GradeCharacter.textbook_id == request.textbook_id,
                GradeCharacter.character == item.character,
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue
        
        char = GradeCharacter(
            grade=textbook.grade,
            semester=semester_val,
            unit=item.unit,
            character=item.character,
            pinyin=item.pinyin,
            stroke_count=item.stroke_count,
            radical=item.radical,
            structure=item.structure,
            words=json.dumps(item.words or [], ensure_ascii=False),
            order_index=item.order_index,
            textbook_id=request.textbook_id,
        )
        db.add(char)
        created += 1
    
    await db.commit()
    
    return {"created": created, "skipped": skipped, "message": f"成功导入{created}个生字，跳过{skipped}个重复字"}


@router.get("/admin/textbooks/{textbook_id}/characters")
async def admin_get_textbook_characters(
    textbook_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取教材下的生字列表（按单元分组）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    # 验证教材存在
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    # 获取生字
    char_result = await db.execute(
        select(GradeCharacter)
        .where(GradeCharacter.textbook_id == textbook_id)
        .order_by(GradeCharacter.unit, GradeCharacter.order_index)
    )
    characters = char_result.scalars().all()
    
    # 按单元分组
    units = {}
    for c in characters:
        unit_name = c.unit or "其他"
        if unit_name not in units:
            units[unit_name] = []
        units[unit_name].append({
            "id": c.id,
            "character": c.character,
            "pinyin": c.pinyin,
            "stroke_count": c.stroke_count,
            "radical": c.radical,
            "structure": c.structure,
            "words": json.loads(c.words) if c.words else [],
            "order_index": c.order_index,
        })
    
    sem_display = SEMESTER_REVERSE.get(textbook.semester, textbook.semester) if textbook.semester else ""
    
    return {
        "textbook": {
            "id": textbook.id,
            "name": textbook.name,
            "grade": textbook.grade,
            "semester": sem_display,
            "publisher": textbook.publisher,
        },
        "units": units,
        "total_count": len(characters),
    }


@router.get("/admin/textbooks/grade-stats")
async def admin_get_grade_stats(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取各年级/学期的字库统计概览"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")
    
    # 按年级+学期统计已入库字数
    result = await db.execute(
        select(
            GradeCharacter.grade,
            GradeCharacter.semester,
            func.count(GradeCharacter.id).label("count")
        ).group_by(GradeCharacter.grade, GradeCharacter.semester)
        .order_by(GradeCharacter.grade, GradeCharacter.semester)
    )
    
    stats = []
    for row in result.all():
        stats.append({
            "grade": row.grade,
            "semester": row.semester,
            "character_count": row.count,
        })
    
    return stats


# ============ 标准字表管理（管理员） ============

class StandardCharItem(BaseModel):
    character: str
    unit: Optional[str] = None
    order_index: int = 0
    is_required_write: bool = False


class StandardCharSetRequest(BaseModel):
    characters: List[StandardCharItem]


class StandardCharAppendRequest(BaseModel):
    characters: List[StandardCharItem]


@router.get("/admin/textbooks/{textbook_id}/standard")
async def admin_get_standard_chars(
    textbook_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取教材的标准字表（课标应学全量字）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")

    # 验证教材存在
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")

    # 获取标准字表
    char_result = await db.execute(
        select(TextbookStandardCharacter)
        .where(TextbookStandardCharacter.textbook_id == textbook_id)
        .order_by(TextbookStandardCharacter.unit, TextbookStandardCharacter.order_index)
    )
    characters = char_result.scalars().all()

    # 按单元分组
    units = {}
    for c in characters:
        unit_name = c.unit or "其他"
        if unit_name not in units:
            units[unit_name] = []
        units[unit_name].append({
            "id": c.id,
            "character": c.character,
            "unit": c.unit,
            "order_index": c.order_index,
            "is_required_write": c.is_required_write,
        })

    sem_display = SEMESTER_REVERSE.get(textbook.semester, textbook.semester) if textbook.semester else ""

    return {
        "textbook": {
            "id": textbook.id,
            "name": textbook.name,
            "grade": textbook.grade,
            "semester": sem_display,
            "publisher": textbook.publisher,
        },
        "units": units,
        "total_count": len(characters),
    }


@router.post("/admin/textbooks/{textbook_id}/standard")
async def admin_set_standard_chars(
    textbook_id: str,
    request: StandardCharSetRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：设置教材的标准字表（覆盖式，先清空再写入）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")

    # 验证教材存在
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")

    # 清空旧的标准字表
    await db.execute(
        TextbookStandardCharacter.__table__.delete().where(
            TextbookStandardCharacter.textbook_id == textbook_id
        )
    )

    # 写入新的标准字表
    created = 0
    for item in request.characters:
        char = TextbookStandardCharacter(
            textbook_id=textbook_id,
            character=item.character,
            unit=item.unit,
            order_index=item.order_index,
            is_required_write=item.is_required_write,
        )
        db.add(char)
        created += 1

    await db.commit()

    return {"created": created, "message": f"标准字表已设置，共{created}字"}


@router.post("/admin/textbooks/{textbook_id}/standard/append")
async def admin_append_standard_chars(
    textbook_id: str,
    request: StandardCharAppendRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：追加生字到标准字表（不覆盖已有）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")

    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")

    created = 0
    skipped = 0
    for item in request.characters:
        # 检查是否已存在
        existing = await db.execute(
            select(TextbookStandardCharacter).where(
                TextbookStandardCharacter.textbook_id == textbook_id,
                TextbookStandardCharacter.character == item.character,
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        char = TextbookStandardCharacter(
            textbook_id=textbook_id,
            character=item.character,
            unit=item.unit,
            order_index=item.order_index,
            is_required_write=item.is_required_write,
        )
        db.add(char)
        created += 1

    await db.commit()

    return {"created": created, "skipped": skipped, "message": f"新增{created}字，跳过{skipped}个重复字"}


@router.delete("/admin/textbooks/{textbook_id}/standard/{char_id}")
async def admin_delete_standard_char(
    textbook_id: str,
    char_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：删除标准字表中的某个字"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")

    result = await db.execute(
        select(TextbookStandardCharacter).where(
            TextbookStandardCharacter.id == char_id,
            TextbookStandardCharacter.textbook_id == textbook_id,
        )
    )
    char = result.scalar_one_or_none()
    if not char:
        raise HTTPException(status_code=404, detail="标准字不存在")

    await db.delete(char)
    await db.commit()

    return {"message": "已从标准字表移除"}


@router.get("/admin/textbooks/{textbook_id}/coverage")
async def admin_get_coverage(
    textbook_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员：获取教材覆盖率（标准字表 vs 已导入 vs 学生掌握）"""
    if current_user.role not in [UserRole.ADMIN.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅管理员可访问")

    # 验证教材存在
    result = await db.execute(select(Textbook).where(Textbook.id == textbook_id))
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")

    # 1. 标准字表总数
    standard_result = await db.execute(
        select(TextbookStandardCharacter).where(
            TextbookStandardCharacter.textbook_id == textbook_id
        )
    )
    standard_chars = standard_result.scalars().all()
    standard_set = {c.character for c in standard_chars}
    standard_count = len(standard_set)

    # 2. 已导入的生字
    imported_result = await db.execute(
        select(GradeCharacter).where(GradeCharacter.textbook_id == textbook_id)
    )
    imported_chars = imported_result.scalars().all()
    imported_set = {c.character for c in imported_chars}
    imported_count = len(imported_set)

    # 3. 已导入且属于标准字表的字
    matched_set = standard_set & imported_set
    matched_count = len(matched_set)

    # 4. 标准字表中还未导入的字（缺字）
    missing_set = standard_set - imported_set
    missing_chars = sorted([c for c in standard_chars if c.character in missing_set],
                           key=lambda x: (x.unit or "", x.order_index))

    # 5. 覆盖率
    coverage_rate = round(matched_count / standard_count * 100, 1) if standard_count > 0 else 0

    sem_display = SEMESTER_REVERSE.get(textbook.semester, textbook.semester) if textbook.semester else ""

    return {
        "textbook": {
            "id": textbook.id,
            "name": textbook.name,
            "grade": textbook.grade,
            "semester": sem_display,
        },
        "standard_count": standard_count,
        "imported_count": imported_count,
        "matched_count": matched_count,
        "missing_count": len(missing_set),
        "coverage_rate": coverage_rate,
        "missing_characters": [
            {
                "character": c.character,
                "unit": c.unit,
                "order_index": c.order_index,
            }
            for c in missing_chars
        ],
    }
