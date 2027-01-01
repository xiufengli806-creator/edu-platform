#!/usr/bin/env python3
"""
PU0 知识点重构脚本
基于知识清单_PU0.docx 的内容，重建数据库中的 PU0 英语知识点
"""
import sqlite3
import json
import uuid
from datetime import datetime

DB_PATH = 'backend/ai_learning.db'

def new_id():
    return str(uuid.uuid4()).upper().replace('-', '')[:8]

def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

# ============================================================
# 知识清单_PU0.docx 结构化数据
# ============================================================

UNITS = {
    'U01': {
        'title': 'Friends and family',
        'title_zh': '朋友和家人',
        'vocabulary': [
            {
                'name': 'U1·Vocabulary 1 核心词汇',
                'words': [
                    {'word': 'family', 'meaning': '家庭'},
                    {'word': 'boy', 'meaning': '男孩'},
                    {'word': 'girl', 'meaning': '女孩'},
                    {'word': 'man', 'meaning': '男人'},
                    {'word': 'woman', 'meaning': '女人'},
                ]
            },
            {
                'name': 'U1·Vocabulary 2 家庭成员',
                'words': [
                    {'word': 'mum', 'meaning': '妈妈'},
                    {'word': 'dad', 'meaning': '爸爸'},
                    {'word': 'brother', 'meaning': '兄；弟'},
                    {'word': 'sister', 'meaning': '姐；妹'},
                    {'word': 'pet', 'meaning': '宠物'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U1·核心短语', 'items': [
                {'text': 'a man with a book', 'meaning': '一个拿着书的男人'},
                {'text': 'a woman with a boy', 'meaning': '一个带男孩的女人'},
                {'text': 'a boy with a boat', 'meaning': '一个拿着船的男孩'},
                {'text': 'a girl with crayons', 'meaning': '一个拿着蜡笔的女孩'},
                {'text': 'family tree', 'meaning': '家庭树'},
                {'text': 'a happy family', 'meaning': '一个快乐的家庭'},
            ]},
        ],
        'grammar': [
            {'name': 'U1·this/these 指示代词', 'items': [
                {'text': 'This is a boy.', 'meaning': '这是一个男孩。'},
                {'text': 'These are boys.', 'meaning': '这些是男孩们。'},
                {'text': 'This is my sister.', 'meaning': '这是我的姐妹。'},
                {'text': 'These are my sisters.', 'meaning': '这些是我的姐妹们。'},
            ]},
            {'name': 'U1·How old 询问年龄', 'items': [
                {'text': 'How old are you?', 'meaning': '你多大了？'},
                {'text': "I'm five. = I'm five years old.", 'meaning': '我5岁了。'},
                {'text': 'How old is he?', 'meaning': '他几岁了？'},
                {'text': 'He is five.', 'meaning': '他5岁了。'},
                {'text': "I'm five, too.", 'meaning': '我也5岁了。'},
            ]},
        ],
        'pattern': [
            {'name': 'U1·介绍与问候', 'items': [
                {'text': 'Hello. / Hi!', 'meaning': '你好！/ 嗨！'},
                {"text": "I'm Jenny. = My name is Jenny.", 'meaning': '我叫Jenny。'},
                {"text": "What's your name?", 'meaning': '你的名字是什么？'},
                {'text': 'My name is Anna.', 'meaning': '我叫Anna。'},
                {'text': 'We are twins.', 'meaning': '我们是双胞胎。'},
                {'text': 'Look at this boy/girl.', 'meaning': '看这个男孩/女孩。'},
                {'text': 'Is this your brother?', 'meaning': '他是你的哥哥/弟弟吗？'},
                {'text': 'Yes, he is. / No, he isn\'t.', 'meaning': '是的，他是。/ 不，他不是。'},
                {'text': 'Is this your sister?', 'meaning': '她是你的姐姐/妹妹吗？'},
                {'text': 'Yes, she is. / No, she isn\'t.', 'meaning': '是的，她是。/ 不，她不是。'},
                {"text": "Who's the girl?", 'meaning': '这个女孩是谁？'},
                {"text": "She's my friend.", 'meaning': '她是我的朋友。'},
            ]},
        ],
        'phonics': [
            {'name': 'U1·Phonics 语音 c/m/b', 'items': [
                {'text': 'c: mum, menu, cafe, cat', 'meaning': 'c 发音'},
                {'text': 'm: Matt, mother, menu', 'meaning': 'm 发音'},
                {'text': 'b: brother, book, blue', 'meaning': 'b 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U1·Literature 文学', 'items': [
                {'text': 'brother, sister, dad, grandma, grandpa', 'meaning': '家庭成员词汇'},
            ]},
        ],
    },
    'U02': {
        'title': 'At school',
        'title_zh': '在学校',
        'vocabulary': [
            {
                'name': 'U2·Vocabulary 1 学校词汇',
                'words': [
                    {'word': 'classroom', 'meaning': '教室'},
                    {'word': 'playground', 'meaning': '操场'},
                    {'word': 'bag', 'meaning': '书包'},
                    {'word': 'pencil', 'meaning': '铅笔'},
                    {'word': 'teacher', 'meaning': '老师'},
                ]
            },
            {
                'name': 'U2·Vocabulary 2 教室物品',
                'words': [
                    {'word': 'board', 'meaning': '黑板'},
                    {'word': 'bookcase', 'meaning': '书柜'},
                    {'word': 'chair', 'meaning': '椅子'},
                    {'word': 'cupboard', 'meaning': '柜子'},
                    {'word': 'table', 'meaning': '桌子'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U2·方位短语', 'items': [
                {'text': 'in the box', 'meaning': '在盒子里'},
                {'text': 'under the box', 'meaning': '在盒子下面'},
                {'text': 'on the bag', 'meaning': '在书包上面'},
                {'text': 'in the bag', 'meaning': '在书包里'},
            ]},
        ],
        'grammar': [
            {'name': 'U2·名词单复数', 'items': [
                {'text': 'book → books', 'meaning': '书（复数）'},
                {'text': 'crayon → crayons', 'meaning': '蜡笔（复数）'},
                {'text': 'bus → buses', 'meaning': '公交车（复数）'},
                {'text': 'bird → birds', 'meaning': '鸟（复数）'},
                {'text': 'pencil → pencils', 'meaning': '铅笔（复数）'},
                {'text': 'bag → bags', 'meaning': '书包（复数）'},
            ]},
            {'name': 'U2·人称代词', 'items': [
                {'text': 'your', 'meaning': '你的/你们的'},
                {'text': 'our', 'meaning': '我们的'},
                {'text': 'my', 'meaning': '我的'},
            ]},
            {'name': 'U2·方位介词', 'items': [
                {'text': 'in', 'meaning': '在...里面'},
                {'text': 'on', 'meaning': '在...上面'},
                {'text': 'under', 'meaning': '在...下面'},
            ]},
        ],
        'pattern': [
            {'name': 'U2·询问物品与位置', 'items': [
                {'text': 'What are they?', 'meaning': '它们是什么？'},
                {'text': 'Are they books?', 'meaning': '它们是书吗？'},
                {"text": "They're pencils.", 'meaning': '它们是铅笔。'},
                {"text": "Where's my ...?", 'meaning': '我的...去哪里了？'},
                {'text': 'Is it under the book?', 'meaning': '它在书下面吗？'},
                {'text': 'Is it on the table?', 'meaning': '它在桌子上吗？'},
                {'text': 'Is it on the bookcase?', 'meaning': '它在书柜上吗？'},
                {'text': 'Is it under the chair?', 'meaning': '它在椅子下面吗？'},
                {'text': 'Yes, it is. / No, it isn\'t.', 'meaning': '是的，在。/ 不，不在。'},
                {'text': "This is our new school.", 'meaning': '这是我们的新学校。'},
                {'text': 'This is your classroom.', 'meaning': '这是你的教室。'},
                {'text': "Who's that woman?", 'meaning': '那个女人是谁？'},
                {"text": "She's your teacher.", 'meaning': '她是你的老师。'},
            ]},
        ],
        'phonics': [
            {'name': 'U2·Phonics 语音 b', 'items': [
                {'text': 'b: boy, bird, boat, book, bag, bus', 'meaning': 'b 发音'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U2·Cross-curricular 颜色混合', 'items': [
                {'text': 'Blue and red make purple.', 'meaning': '蓝色和红色混合成紫色。'},
                {'text': 'Yellow and blue make green.', 'meaning': '黄色和蓝色混合成绿色。'},
                {'text': 'Red and yellow make orange.', 'meaning': '红色和黄色混合成橙色。'},
            ]},
        ],
    },
    'U03': {
        'title': 'Food shopping',
        'title_zh': '食品采购',
        'vocabulary': [
            {
                'name': 'U3·Vocabulary 1 水果词汇',
                'words': [
                    {'word': 'apple', 'meaning': '苹果'},
                    {'word': 'banana', 'meaning': '香蕉'},
                    {'word': 'grape', 'meaning': '葡萄'},
                    {'word': 'orange', 'meaning': '橙子'},
                    {'word': 'watermelon', 'meaning': '西瓜'},
                ]
            },
            {
                'name': 'U3·Vocabulary 2 食物词汇',
                'words': [
                    {'word': 'beans', 'meaning': '豆子'},
                    {'word': 'burger', 'meaning': '汉堡'},
                    {'word': 'rice', 'meaning': '米饭'},
                    {'word': 'carrot', 'meaning': '胡萝卜'},
                    {'word': 'egg', 'meaning': '鸡蛋'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U3·核心短语', 'items': [
                {'text': 'six yellow bananas', 'meaning': '6个黄色的香蕉'},
                {'text': 'in the blue box', 'meaning': '在蓝色的箱子里'},
                {'text': 'green grapes', 'meaning': '绿葡萄'},
                {'text': 'red grapes', 'meaning': '红葡萄'},
                {'text': 'There is a green watermelon.', 'meaning': '有一个绿色的西瓜。'},
                {'text': 'There is a blue box.', 'meaning': '有一个蓝色的盒子。'},
            ]},
        ],
        'grammar': [
            {'name': 'U3·There is/are 存在句', 'items': [
                {'text': 'There is a green watermelon.', 'meaning': '有一个绿色的西瓜。'},
                {'text': 'There are six bananas.', 'meaning': '有六个香蕉。'},
                {'text': 'There are three oranges.', 'meaning': '有三个橙子。'},
            ]},
            {'name': 'U3·How many 数量询问', 'items': [
                {'text': 'How many eggs are there?', 'meaning': '有多少个鸡蛋？'},
                {'text': 'There are three.', 'meaning': '有3个。'},
                {'text': 'How many grapes are there?', 'meaning': '有多少个葡萄？'},
                {'text': 'There are a lot.', 'meaning': '有许多。'},
                {'text': 'How many fish are there?', 'meaning': '有多少条鱼？'},
                {'text': 'There are three fish.', 'meaning': '有3条鱼。'},
            ]},
            {'name': 'U3·名词复数规则', 'items': [
                {'text': 'girl → girls, boy → boys', 'meaning': '规则复数加s'},
                {'text': 'burger → burgers, carrot → carrots', 'meaning': '规则复数加s'},
                {'text': 'grape → grapes, egg → eggs', 'meaning': '规则复数加s'},
                {'text': 'fish → fish', 'meaning': '鱼（单复数同形）'},
                {'text': 'rice', 'meaning': '米饭（不可数名词，无复数）'},
            ]},
        ],
        'pattern': [
            {'name': 'U3·食物与数量句型', 'items': [
                {'text': 'Where are they?', 'meaning': '它们在哪？'},
                {"text": "They're your favourite.", 'meaning': '它们是你最爱的。'},
                {'text': "They're under the green apples.", 'meaning': '它们在绿苹果下面。'},
            ]},
        ],
        'phonics': [
            {'name': 'U3·Phonics 语音 c', 'items': [
                {'text': 'c: cat, carrot, crayon', 'meaning': 'c 发音'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U3·Cross-curricular 食物来源', 'items': [
                {'text': 'Apples come from plants.', 'meaning': '苹果来自植物。'},
                {'text': 'Carrots are plants, too.', 'meaning': '胡萝卜也是植物。'},
                {'text': 'Eggs come from chicken.', 'meaning': '鸡蛋来自于鸡。'},
                {'text': 'Milk come from cows.', 'meaning': '牛奶来自奶牛。'},
                {'text': 'They come from plants/animals.', 'meaning': '它们来自植物/动物。'},
            ]},
        ],
    },
    'U04': {
        'title': 'At home',
        'title_zh': '在家里',
        'vocabulary': [
            {
                'name': 'U4·Vocabulary 1 房间物品',
                'words': [
                    {'word': 'bed', 'meaning': '床'},
                    {'word': 'clock', 'meaning': '钟表'},
                    {'word': 'computer', 'meaning': '电脑'},
                    {'word': 'lamp', 'meaning': '台灯'},
                    {'word': 'mirror', 'meaning': '镜子'},
                ]
            },
            {
                'name': 'U4·Vocabulary 2 房间名称',
                'words': [
                    {'word': 'bathroom', 'meaning': '浴室；卫生间'},
                    {'word': 'bedroom', 'meaning': '卧室'},
                    {'word': 'garden', 'meaning': '花园'},
                    {'word': 'kitchen', 'meaning': '厨房'},
                    {'word': 'living room', 'meaning': '客厅'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U4·have got 短语', 'items': [
                {'text': "I've got a lot of crayons.", 'meaning': '我有许多蜡笔。'},
                {"text": "I haven't got a lot of crayons.", 'meaning': '我没有许多蜡笔。'},
                {'text': "We've got some rice.", 'meaning': '我们有一些米。'},
                {"text": "We haven't got any green beans.", 'meaning': '我们没有豆角。'},
            ]},
        ],
        'grammar': [
            {'name': 'U4·have got/has got 拥有', 'items': [
                {'text': "I have got = I've got", 'meaning': '我有'},
                {'text': "you have got = you've got", 'meaning': '你有'},
                {'text': '肯定句：have got some...', 'meaning': '有一些...'},
                {'text': '否定句：haven\'t got any...', 'meaning': '没有任何...'},
                {'text': '疑问句：Have you got...?', 'meaning': '你有...吗？'},
                {'text': 'Yes, I have. / No, I haven\'t.', 'meaning': '是的，我有。/ 不，我没有。'},
            ]},
            {'name': 'U4·some/any 用法', 'items': [
                {'text': "We've got some rice.", 'meaning': '我们有一些米。（肯定用some）'},
                {"text": "We haven't got any green beans.", 'meaning': '我们没有豆角。（否定用any）'},
                {'text': 'Have we got any eggs?', 'meaning': '我们有鸡蛋吗？（疑问用any）'},
            ]},
        ],
        'pattern': [
            {'name': 'U4·房间与拥有句型', 'items': [
                {'text': 'This is my room.', 'meaning': '这是我的房间。'},
                {'text': 'Is that a crayon?', 'meaning': '那是一支蜡笔吗？'},
                {'text': 'How many books are there?', 'meaning': '那有多少本书？'},
                {'text': 'There are a lot.', 'meaning': '有许多。'},
                {'text': 'Come and see my house.', 'meaning': '来看看我的家吧。'},
                {"text": "It's under my purple mirror.", 'meaning': '它在我紫色的镜子下面。'},
                {'text': 'How many books have you got?', 'meaning': '你有多少本书？'},
                {"text": "I've got a lot.", 'meaning': '我有许多。'},
                {'text': 'Have you got a lot of crayons?', 'meaning': '你有许多蜡笔吗？'},
                {'text': "There are some green beans in the garden.", 'meaning': '花园里有一些豆角。'},
            ]},
        ],
        'phonics': [
            {'name': 'U4·Phonics 语音 c', 'items': [
                {'text': 'c: cat, crayon, carrot, clock, computer', 'meaning': 'c 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U4·Literature 文学', 'items': [
                {'text': 'a magic fish', 'meaning': '一条神奇的鱼'},
                {'text': 'a big house', 'meaning': '一个大房子'},
                {'text': 'a lot of food', 'meaning': '很多食物'},
                {'text': 'king and queen', 'meaning': '国王和王后'},
                {'text': 'We want a big house with a lot of rooms.', 'meaning': '我们想要一栋有很多房间的房子。'},
                {"text": "We've got a lot of food.", 'meaning': '我们有了许多食物。'},
                {'text': 'We want to be queen and king.', 'meaning': '我们想要成为国王和王后。'},
                {"text": "I'm very angry.", 'meaning': '我非常的生气。'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U4·Cross-curricular 形状', 'items': [
                {'text': 'My mirror is a circle.', 'meaning': '我的镜子是一个圆形。'},
                {'text': 'My bookcase is a square.', 'meaning': '我的书柜是一个正方形。'},
                {'text': 'My lamp is a triangle.', 'meaning': '我的台灯是一个三角形。'},
                {'text': 'My computer is a rectangle.', 'meaning': '我的电脑是一个长方形。'},
            ]},
        ],
    },
    'U05': {
        'title': 'My body',
        'title_zh': '我的身体',
        'vocabulary': [
            {
                'name': 'U5·Vocabulary 1 身体部位',
                'words': [
                    {'word': 'hair', 'meaning': '头发'},
                    {'word': 'eye', 'meaning': '眼睛'},
                    {'word': 'leg', 'meaning': '腿'},
                    {'word': 'mouth', 'meaning': '嘴巴'},
                    {'word': 'ear', 'meaning': '耳朵'},
                ]
            },
            {
                'name': 'U5·Vocabulary 2 描述词汇',
                'words': [
                    {'word': 'beautiful', 'meaning': '漂亮的'},
                    {'word': 'big', 'meaning': '大的'},
                    {'word': 'long', 'meaning': '长的'},
                    {'word': 'short', 'meaning': '短的'},
                    {'word': 'small', 'meaning': '小的'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U5·外貌描述短语', 'items': [
                {"text": "He's got black hair.", 'meaning': '他有黑色的头发。'},
                {"text": "She's got brown eyes.", 'meaning': '她有棕色的眼睛。'},
                {"text": "I've got two eyes.", 'meaning': '我有两只眼睛。'},
                {"text": "I've got two legs.", 'meaning': '我有两条腿。'},
                {"text": "I've got brown hair.", 'meaning': '我有棕色的头发。'},
                {"text": "I've got two ears.", 'meaning': '我有两个耳朵。'},
                {"text": "I've got a red mouth.", 'meaning': '我有一个红色的嘴巴。'},
            ]},
        ],
        'grammar': [
            {'name': 'U5·has got/hasn\'t got 外貌描述', 'items': [
                {"text": "He's got black hair. = He has got black hair.", 'meaning': '他有黑色的头发。'},
                {"text": "Has he got brown eyes?", 'meaning': '他有棕色的眼睛吗？'},
                {"text": "Has she got green eyes?", 'meaning': '她有绿色的眼睛吗？'},
                {"text": "She hasn't got a small purple boat.", 'meaning': '她没有一个紫色的小船。'},
                {"text": "She has got a small green boat.", 'meaning': '她有一个绿色的小船。'},
                {"text": "He hasn't got a big yellow bus.", 'meaning': '他没有一个黄色的大的巴士。'},
                {"text": "He has got a small red bus.", 'meaning': '他有一个小的红色的巴士。'},
            ]},
        ],
        'pattern': [
            {'name': 'U5·身体与外貌句型', 'items': [
                {"text": "Who's this?", 'meaning': '这是谁？'},
                {"text": "He's my dad.", 'meaning': '他是我爸爸。'},
                {"text": "She's my mum.", 'meaning': '她是我妈妈。'},
                {"text": "He's got black hair.", 'meaning': '他有黑色的头发。'},
                {"text": "Has he got brown eyes?", 'meaning': '他有棕色的眼睛吗？'},
                {"text": "Has she got green eyes?", 'meaning': '她有绿色的眼睛吗？'},
                {"text": "I've got two eyes.", 'meaning': '我有两只眼睛。'},
                {"text": "You've got blue hair.", 'meaning': '你有蓝头发。'},
                {"text": "He's got two small books.", 'meaning': '他有两本小小的书。'},
                {"text": "Has he got a box of crayons?", 'meaning': '他有一盒蜡笔吗？'},
                {"text": "He's got a lot of pencils.", 'meaning': '他有许多铅笔。'},
                {"text": "He hasn't got an apple.", 'meaning': '他没有一个苹果。'},
            ]},
        ],
        'phonics': [
            {'name': 'U5·Phonics 语音 l/c/b', 'items': [
                {'text': 'l: banana, bed, legs', 'meaning': 'l 发音'},
                {'text': 'c: computer, clock, lamp', 'meaning': 'c 发音'},
                {'text': 'b: bed, banana', 'meaning': 'b 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U5·Literature 日常习惯', 'items': [
                {'text': 'I wash my face.', 'meaning': '我洗我的脸。'},
                {'text': 'I brush my teeth.', 'meaning': '我刷我的牙齿。'},
                {'text': 'I wash my hands.', 'meaning': '我洗我的手。'},
                {'text': "What's your best friend's name?", 'meaning': '你最好的朋友的名字是什么？'},
                {"text": "It's a lovely picture.", 'meaning': '它是一张可爱的照片。'},
                {"text": "Lucy's a dog.", 'meaning': 'Lucy是一只狗狗。'},
                {"text": "She's my pet dog.", 'meaning': '她是我的宠物狗。'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U5·Cross-curricular 外貌描述', 'items': [
                {'text': '长头发 / 短头发', 'meaning': 'long hair / short hair'},
                {'text': '蓝色眼睛 / 棕色眼睛', 'meaning': 'blue eyes / brown eyes'},
                {'text': '一个大嘴巴 / 一个小嘴巴', 'meaning': 'a big mouth / a small mouth'},
            ]},
        ],
    },
    'U06': {
        'title': 'My toys',
        'title_zh': '我的玩具',
        'vocabulary': [
            {
                'name': 'U6·Vocabulary 1 玩具词汇',
                'words': [
                    {'word': 'board game', 'meaning': '桌游'},
                    {'word': 'camera', 'meaning': '照相机'},
                    {'word': 'doll', 'meaning': '洋娃娃'},
                    {'word': 'teddy', 'meaning': '泰迪熊'},
                    {'word': 'train', 'meaning': '火车'},
                ]
            },
            {
                'name': 'U6·Vocabulary 2 玩具与运动',
                'words': [
                    {'word': 'ball', 'meaning': '球'},
                    {'word': 'plane', 'meaning': '飞机'},
                    {'word': 'bike', 'meaning': '自行车'},
                    {'word': 'balloon', 'meaning': '气球'},
                    {'word': 'car', 'meaning': '汽车'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U6·玩具短语', 'items': [
                {'text': 'on the chair', 'meaning': '在椅子上'},
                {'text': 'my favorite toy', 'meaning': '我最爱的玩具'},
                {"text": "I've got a new train.", 'meaning': '我有一个新的火车。'},
                {"text": "It's long and it's got four boxes.", 'meaning': '它很长，有4个盒子。'},
                {'text': 'My camera is my favourite toy.', 'meaning': '我的照相机是我最爱的玩具。'},
            ]},
        ],
        'grammar': [
            {'name': 'U6·Do you like 喜好表达', 'items': [
                {'text': 'Do you like...?', 'meaning': '你喜欢...吗？'},
                {'text': 'I like...', 'meaning': '我喜欢...'},
                {"text": "I don't like...", 'meaning': '我不喜欢...'},
                {'text': "Yes, it's nice.", 'meaning': '是的，它很不错。'},
            ]},
        ],
        'pattern': [
            {'name': 'U6·玩具与喜好句型', 'items': [
                {'text': 'Do you like my new train?', 'meaning': '你喜欢我的新火车吗？'},
                {"text": "Yes, it's nice.", 'meaning': '是的，它很不错。'},
                {'text': 'I love my camera.', 'meaning': '我喜欢我的照相机。'},
                {'text': 'Do you like board games?', 'meaning': '你喜欢桌游吗？'},
                {"text": "Let's play.", 'meaning': '让我们玩吧！'},
                {'text': 'I like burgers.', 'meaning': '我喜欢汉堡包。'},
                {"text": "I don't like eggs.", 'meaning': '我不喜欢鸡蛋。'},
                {'text': 'I like grapes.', 'meaning': '我喜欢葡萄。'},
                {"text": "I don't like beans.", 'meaning': '我不喜欢豆子。'},
                {"text": "What's your favourite fruit?", 'meaning': '你最喜欢的水果是什么？'},
                {'text': 'I like apples.', 'meaning': '我喜欢苹果。'},
                {'text': 'Do you like apples?', 'meaning': '你喜欢苹果吗？'},
                {'text': 'Do you like bananas?', 'meaning': '你喜欢香蕉吗？'},
            ]},
        ],
        'phonics': [
            {'name': 'U6·Phonics 语音 t', 'items': [
                {'text': 't: table, teddy, toy, train', 'meaning': 't 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U6·Literature Teddy故事', 'items': [
                {'text': 'Look at Teddy.', 'meaning': '看泰迪。'},
                {"text": "He's old.", 'meaning': '他很旧了。'},
                {"text": "He's only got one ear.", 'meaning': '他只有一只耳朵。'},
                {'text': 'a lot of new toys', 'meaning': '许多新玩具'},
                {'text': 'a new bike', 'meaning': '一个新的自行车'},
                {'text': 'a new doll', 'meaning': '一个新的洋娃娃'},
                {'text': 'a new board game', 'meaning': '一个新桌游'},
                {"text": "Where's Teddy?", 'meaning': '泰迪去哪儿了？'},
                {"text": "I don't know.", 'meaning': '我不知道。'},
                {'text': 'Poor Teddy.', 'meaning': '可怜的泰迪'},
                {"text": "Here's Teddy.", 'meaning': '泰迪在这儿呢！'},
                {'text': 'I love Teddy.', 'meaning': '我爱泰迪。'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U6·Cross-curricular 材料', 'items': [
                {'text': 'My doll is made of fabric.', 'meaning': '我的娃娃是由织物做的。'},
                {'text': 'My bike is made of metal.', 'meaning': '我的自行车是由金属做的。'},
                {'text': 'My plane is made of paper.', 'meaning': '我的飞机是由纸做的。'},
                {'text': 'My ball is made of plastic.', 'meaning': '我的球是由塑料做的。'},
            ]},
        ],
    },
    'U07': {
        'title': 'Free Time',
        'title_zh': '休闲时光',
        'vocabulary': [
            {
                'name': 'U7·Vocabulary 1 动作词汇',
                'words': [
                    {'word': 'climb', 'meaning': '爬'},
                    {'word': 'jump', 'meaning': '跳'},
                    {'word': 'run', 'meaning': '跑'},
                    {'word': 'swim', 'meaning': '游泳'},
                    {'word': 'walk', 'meaning': '走路'},
                ]
            },
            {
                'name': 'U7·Vocabulary 2 活动短语',
                'words': [
                    {'word': 'catch a ball', 'meaning': '接球'},
                    {'word': 'fly a plane', 'meaning': '飞飞机'},
                    {'word': 'play basketball', 'meaning': '打篮球'},
                    {'word': 'play football', 'meaning': '踢足球'},
                    {'word': 'play the piano', 'meaning': '弹钢琴'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U7·运动短语', 'items': [
                {'text': 'sports class', 'meaning': '运动课'},
                {'text': 'come on', 'meaning': '加油'},
                {"text": "Don't stop.", 'meaning': '不要停。'},
                {"text": "It's your turn.", 'meaning': '轮到你了。'},
                {'text': 'Very nice.', 'meaning': '非常棒！'},
            ]},
        ],
        'grammar': [
            {'name': 'U7·can 能力表达', 'items': [
                {'text': 'Can you swim?', 'meaning': '你会游泳吗？'},
                {'text': 'Yes, I can. / No, I can\'t.', 'meaning': '是的，我会。/ 不，我不会。'},
                {'text': 'You can climb.', 'meaning': '你会爬。'},
                {'text': 'You can jump.', 'meaning': '你会跳。'},
                {'text': 'I can walk.', 'meaning': '我会走路。'},
            ]},
            {'name': 'U7·现在进行时', 'items': [
                {"text": "What are you doing?", 'meaning': '你在干什么？'},
                {"text": "I'm ...ing.", 'meaning': '我在...'},
                {"text": "I'm playing the piano.", 'meaning': '我在弹钢琴。'},
                {"text": "I'm playing with a ball.", 'meaning': '我在玩球。'},
                {"text": "I'm flying my plane.", 'meaning': '我在飞我的飞机。'},
                {"text": "I'm running.", 'meaning': '我在跑步。'},
                {"text": "I'm singing and playing the piano.", 'meaning': '我在边弹钢琴边唱歌。'},
            ]},
        ],
        'pattern': [
            {'name': 'U7·运动与能力句型', 'items': [
                {'text': 'I love sports.', 'meaning': '我喜欢运动。'},
                {'text': 'You can climb.', 'meaning': '你会爬。'},
                {'text': 'You can jump.', 'meaning': '你会跳。'},
                {'text': 'Can you swim?', 'meaning': '你会游泳吗？'},
                {'text': 'Yes, I can. / No, I can\'t.', 'meaning': '是的，我会。/ 不，我不会。'},
                {'text': 'I can walk.', 'meaning': '我会走路。'},
                {"text": "It's sports day.", 'meaning': '今天是运动日。'},
                {"text": "What are you doing?", 'meaning': '你在干什么？'},
                {"text": "I'm playing the piano.", 'meaning': '我在弹钢琴。'},
                {"text": "I'm playing with a ball.", 'meaning': '我在玩球。'},
                {"text": "I'm flying my plane.", 'meaning': '我在飞我的飞机。'},
                {"text": "I'm running.", 'meaning': '我在跑步。'},
                {"text": "I'm singing and playing the piano.", 'meaning': '我在边弹钢琴边唱歌。'},
            ]},
        ],
        'phonics': [
            {'name': 'U7·Phonics 语音 p/f', 'items': [
                {'text': 'p: pencil, piano', 'meaning': 'p 发音'},
                {'text': 'f: fly, plane, five, football', 'meaning': 'f 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U7·Literature Elephant故事', 'items': [
                {'text': 'Elephant is the king of the animals.', 'meaning': '大象是动物中的国王。'},
                {"text": "You don't like water.", 'meaning': '你不喜欢水。'},
                {"text": "You can't swim.", 'meaning': '你不会游泳。'},
                {'text': 'I can swim.', 'meaning': '我会游泳。'},
                {'text': 'I can sing.', 'meaning': '我会唱歌。'},
                {'text': 'I can jump.', 'meaning': '我会跳舞。'},
                {"text": "I'm winning!", 'meaning': '我要赢啦！'},
                {'text': 'Look at me!', 'meaning': '看我！'},
                {"text": "I'm jumping!", 'meaning': '我在跳呢！'},
                {'text': 'You are the queen of the river.', 'meaning': '你就是这条河的女王啦！'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U7·Cross-curricular 情绪', 'items': [
                {"text": "I'm happy.", 'meaning': '我很快乐。'},
                {"text": "I'm tired.", 'meaning': '我很累。'},
                {"text": "I'm sad.", 'meaning': '我很难过。'},
                {"text": "I'm surprised.", 'meaning': '我很惊讶。'},
                {"text": "I'm excited.", 'meaning': '我很兴奋。'},
                {"text": "I'm angry.", 'meaning': '我很生气。'},
                {"text": "I'm scared.", 'meaning': '我很害怕。'},
                {"text": "I'm worried.", 'meaning': '我很担心。'},
            ]},
        ],
    },
    'U08': {
        'title': 'We are having fun',
        'title_zh': '开心玩乐',
        'vocabulary': [
            {
                'name': 'U8·Vocabulary 1 活动词汇',
                'words': [
                    {'word': 'clean', 'meaning': '打扫'},
                    {'word': 'drink', 'meaning': '喝'},
                    {'word': 'eat', 'meaning': '吃'},
                    {'word': 'sleep', 'meaning': '睡觉'},
                    {'word': 'take a photo', 'meaning': '拍照'},
                ]
            },
            {
                'name': 'U8·Vocabulary 2 自然词汇',
                'words': [
                    {'word': 'beach', 'meaning': '沙滩'},
                    {'word': 'flower', 'meaning': '花'},
                    {'word': 'sea', 'meaning': '大海'},
                    {'word': 'sun', 'meaning': '太阳'},
                    {'word': 'tree', 'meaning': '树'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U8·现在进行短语', 'items': [
                {'text': "I'm eating in the living room.", 'meaning': '我在客厅吃东西呢。'},
                {"text": "I'm cleaning the kitchen.", 'meaning': '我在打扫厨房。'},
                {"text": "I'm drinking the orange juice.", 'meaning': '我在喝橙汁。'},
                {"text": "I'm taking a photo of Cameron.", 'meaning': '我在给Cameron拍照呢。'},
                {"text": "Here's a photo.", 'meaning': '这有一张照片。'},
            ]},
        ],
        'grammar': [
            {'name': 'U8·现在进行时 I\'m...ing', 'items': [
                {"text": "I'm eating in the living room.", 'meaning': '我在客厅吃东西呢。'},
                {"text": "I'm cleaning the kitchen.", 'meaning': '我在打扫厨房。'},
                {"text": "I'm drinking the orange juice.", 'meaning': '我在喝橙汁。'},
                {"text": "I'm taking a photo.", 'meaning': '我在拍照。'},
                {"text": "My mum isn't eating grapes.", 'meaning': '我妈妈没有在吃葡萄。'},
                {"text": "She's eating watermelon.", 'meaning': '她在吃西瓜。'},
                {"text": "He isn't drinking the orange juice.", 'meaning': '他没有在喝橙汁。'},
            ]},
            {'name': 'U8·What...doing 询问活动', 'items': [
                {"text": "What are they doing?", 'meaning': '他们在干什么？'},
                {"text": "What's she doing?", 'meaning': '她在干什么？'},
                {"text": "What's he doing?", 'meaning': '他在干什么？'},
                {"text": "What are you doing?", 'meaning': '你在干什么？'},
                {"text": "What's the bird doing?", 'meaning': '这只鸟在干什么？'},
            ]},
        ],
        'pattern': [
            {'name': 'U8·活动描述句型', 'items': [
                {"text": "I'm eating in the living room.", 'meaning': '我在客厅吃东西呢。'},
                {"text": "I'm cleaning the kitchen.", 'meaning': '我在打扫厨房。'},
                {"text": "I'm drinking the orange juice.", 'meaning': '我在喝橙汁。'},
                {"text": "I'm taking a photo of Cameron.", 'meaning': '我在给Cameron拍照呢。'},
                {"text": "Here's a photo.", 'meaning': '这有一张照片。'},
                {"text": "What are they doing?", 'meaning': '他们在干什么？'},
                {"text": "They're sitting on the garden.", 'meaning': '他们正坐在椅子上。'},
                {"text": "My mum isn't eating grapes.", 'meaning': '我妈妈没有在吃葡萄。'},
                {"text": "She's eating watermelon.", 'meaning': '她在吃西瓜。'},
                {"text": "He isn't drinking the orange juice.", 'meaning': '他没有在喝橙汁。'},
                {"text": "What's she doing?", 'meaning': '她在干什么？'},
                {"text": "She's cleaning her bike.", 'meaning': '她在打扫她的自行车。'},
                {"text": "What's he doing?", 'meaning': '他在干什么？'},
                {"text": "He's catching a ball.", 'meaning': '他在接球。'},
                {"text": "What are they doing?", 'meaning': '他们在干什么？'},
                {"text": "They're sleeping.", 'meaning': '他们在睡觉。'},
                {"text": "What's the bird doing?", 'meaning': '这只鸟在干什么？'},
                {"text": "It's eating grapes.", 'meaning': '它在吃葡萄。'},
                {"text": "What are you doing?", 'meaning': '你在干什么？'},
                {"text": "I'm walking on the beach.", 'meaning': '我在沙滩上散步。'},
            ]},
        ],
        'phonics': [
            {'name': 'U8·Phonics 语音 t/s/b', 'items': [
                {'text': 't: boat, bird, train, tree', 'meaning': 't 发音'},
                {'text': 's: swim, sleep', 'meaning': 's 发音'},
                {'text': 'b: boat, bird', 'meaning': 'b 发音'},
            ]},
        ],
        'literature': [
            {'name': 'U8·Literature 海滩清理故事', 'items': [
                {'text': 'Look at the beach.', 'meaning': '看这个沙滩。'},
                {'text': 'Please help me.', 'meaning': '请帮帮我。'},
                {'text': 'Look at the plastic bags in the sea.', 'meaning': '看海里的塑料袋啊。'},
                {'text': 'We want to clean the beach.', 'meaning': '我们想要清理这个沙滩。'},
                {"text": "Let's go and help.", 'meaning': '让我们去帮忙吧。'},
                {'text': 'Here you are.', 'meaning': '给你。'},
                {'text': 'Thank you, everyone.', 'meaning': '谢谢大家。'},
                {'text': 'Well done.', 'meaning': '干的好。'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U8·Cross-curricular 天气', 'items': [
                {"text": "What's the weather like?", 'meaning': '天气怎么样？'},
                {"text": "It's sunny.", 'meaning': '今天是晴天。'},
                {"text": "It's cloudy.", 'meaning': '今天多云。'},
                {"text": "It's rainy.", 'meaning': '今天下雨。'},
                {"text": "It's windy.", 'meaning': '今天有风。'},
                {"text": "It's snowy.", 'meaning': '今天下雪。'},
            ]},
        ],
    },
    'U09': {
        'title': 'Moving to the farm',
        'title_zh': '搬到农场',
        'vocabulary': [
            {
                'name': 'U9·Vocabulary 1 衣物词汇',
                'words': [
                    {'word': 'jacket', 'meaning': '夹克'},
                    {'word': 'jeans', 'meaning': '牛仔裤'},
                    {'word': 'shoes', 'meaning': '鞋子'},
                    {'word': 'sock', 'meaning': '袜子'},
                    {'word': 'T-shirt', 'meaning': 'T恤'},
                ]
            },
            {
                'name': 'U9·Vocabulary 2 农场动物',
                'words': [
                    {'word': 'dog', 'meaning': '小狗'},
                    {'word': 'duck', 'meaning': '鸭子'},
                    {'word': 'goat', 'meaning': '山羊'},
                    {'word': 'horse', 'meaning': '马'},
                    {'word': 'sheep', 'meaning': '绵羊'},
                ]
            },
        ],
        'phrases': [
            {'name': 'U9·want/have got 短语', 'items': [
                {'text': 'Do you want your shoes?', 'meaning': '你想要你的鞋子吗？'},
                {'text': 'Do you want this old teddy?', 'meaning': '你想要这个旧的泰迪吗？'},
                {'text': 'Do you want this T-shirt?', 'meaning': '你想要这件T恤吗？'},
                {'text': 'I want this T-shirt.', 'meaning': '我想要这件T恤。'},
                {'text': 'Have you got your blue jeans?', 'meaning': '你有蓝色的牛仔裤吗？'},
                {'text': 'How many T-shirts have you got?', 'meaning': '你有多少件T恤衫？'},
                {'text': 'Have you got your socks?', 'meaning': '你有袜子吗？'},
                {"text": "I've got my new green jacket.", 'meaning': '我有我绿色的新夹克。'},
            ]},
        ],
        'grammar': [
            {'name': 'U9·want 想要表达', 'items': [
                {'text': 'I want...', 'meaning': '我想要...'},
                {"text": "I don't want...", 'meaning': '我不想要...'},
                {'text': 'Do you want...?', 'meaning': '你想要...吗？'},
            ]},
            {'name': 'U9·Let\'s 建议句型', 'items': [
                {"text": "Let's play a game.", 'meaning': '让我们玩游戏吧。'},
                {"text": "Let's clean our bedroom.", 'meaning': '让我们打扫我们的卧室吧。'},
                {"text": "Let's eat some watermelon.", 'meaning': '让我们吃一些西瓜吧。'},
                {"text": "Let's drink some orange juice.", 'meaning': '让我们喝一些橙汁吧。'},
                {"text": "Let's put the goat in the flowers.", 'meaning': '让我们把山羊放在花丛中吧。'},
                {"text": "Let's put the horse with the dog.", 'meaning': '让我们把马和小狗放在一起吧。'},
                {"text": "Let's put the goat under the tree.", 'meaning': '让我们把山羊放在树下吧。'},
                {'text': 'Yes, OK/great/please.', 'meaning': '好的。'},
                {'text': 'No, thank you.', 'meaning': '不了谢谢。'},
            ]},
        ],
        'pattern': [
            {'name': 'U9·衣物与农场句型', 'items': [
                {'text': 'Do you want your shoes?', 'meaning': '你想要你的鞋子吗？'},
                {'text': 'Do you want this old teddy?', 'meaning': '你想要这个旧的泰迪吗？'},
                {'text': 'Do you want this T-shirt?', 'meaning': '你想要这件T恤吗？'},
                {'text': 'I want this T-shirt.', 'meaning': '我想要这件T恤。'},
                {'text': 'Have you got your blue jeans?', 'meaning': '你有蓝色的牛仔裤吗？'},
                {'text': 'How many T-shirts have you got?', 'meaning': '你有多少件T恤衫？'},
                {'text': 'Have you got your socks?', 'meaning': '你有袜子吗？'},
                {"text": "I've got my new green jacket.", 'meaning': '我有我绿色的新夹克。'},
                {"text": "Let's play a game.", 'meaning': '让我们玩游戏吧。'},
                {"text": "Let's clean our bedroom.", 'meaning': '让我们打扫我们的卧室吧。'},
                {"text": "Let's eat some watermelon.", 'meaning': '让我们吃一些西瓜吧。'},
                {"text": "Let's drink some orange juice.", 'meaning': '让我们喝一些橙汁吧。'},
                {"text": "Let's put the goat in the flowers.", 'meaning': '让我们把山羊放在花丛中吧。'},
                {"text": "Let's put the horse with the dog.", 'meaning': '让我们把马和小狗放在一起吧。'},
                {"text": "Let's put the goat under the tree.", 'meaning': '让我们把山羊放在树下吧。'},
            ]},
        ],
        'phonics': [
            {'name': 'U9·Phonics 语音', 'items': [
                {'text': '农场动物与衣物词汇发音练习', 'meaning': ''},
            ]},
        ],
        'literature': [
            {'name': 'U9·Literature Where\'s Duck故事', 'items': [
                {"text": "Where's Duck?", 'meaning': '鸭子去哪了？'},
                {"text": "I don't know.", 'meaning': '我不知道。'},
                {"text": "I'm very hungry.", 'meaning': '我很饿。'},
                {"text": "Let's find him.", 'meaning': '让我们找到他。'},
                {"text": "It's hot today.", 'meaning': '今天很热。'},
                {'text': 'Is he in the forest?', 'meaning': '他在森林里吗？'},
                {"text": "Let's catch the duck.", 'meaning': '让我们抓住这只鸭子。'},
                {'text': 'Come back.', 'meaning': '回来。'},
                {"text": "Now we've got the duck.", 'meaning': '现在我们抓住了这只鸭子。'},
                {'text': 'We can help him.', 'meaning': '我们可以帮他。'},
                {'text': 'Thank you very much.', 'meaning': '非常谢谢你。'},
                {"text": "Let's look at the farm.", 'meaning': '让我们看看农场。'},
                {'text': 'Good idea.', 'meaning': '好主意。'},
                {'text': 'Look at that goat.', 'meaning': '看那只山羊。'},
                {"text": "Where's Cameron?", 'meaning': 'Cameron 在哪？'},
                {"text": "It's eating a sock.", 'meaning': '它在吃一只袜子。'},
                {"text": "What's he doing?", 'meaning': '他在干什么？'},
                {"text": "He's climbing the tree.", 'meaning': '他在爬树。'},
                {"text": "Let's be friends.", 'meaning': '让我们做朋友吧！'},
            ]},
        ],
        'cross_curricular': [
            {'name': 'U9·Cross-curricular 动物需求', 'items': [
                {'text': '动物需要食物', 'meaning': 'Animals need food'},
                {'text': '动物需要水', 'meaning': 'Animals need water'},
                {'text': '动物需要住所', 'meaning': 'Animals need shelter'},
            ]},
        ],
    },
}


def build_content_items_vocabulary(vocab_groups):
    """构建词汇维度的 content_items"""
    items = []
    for group in vocab_groups:
        for w in group['words']:
            items.append({'word': w['word'], 'meaning': w['meaning']})
    return items


def build_content_items_list(items_list):
    """构建通用的 content_items"""
    items = []
    for group in items_list:
        for item in group['items']:
            entry = {}
            if 'text' in item:
                entry['text'] = item['text']
            if 'meaning' in item:
                entry['meaning'] = item['meaning']
            if 'word' in item:
                entry['word'] = item['word']
            if entry:
                items.append(entry)
    return items


def migrate():
    """执行数据库迁移"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    ts = now()
    
    # 1. 删除所有现有 PU0 英语知识点
    print("步骤1: 删除现有 PU0 英语知识点...")
    cursor.execute("DELETE FROM knowledge_points WHERE subject='EN' AND level='PU0'")
    deleted = cursor.rowcount
    print(f"  删除了 {deleted} 条记录")
    
    # 2. 插入新的知识点
    print("\n步骤2: 插入新的 PU0 知识点...")
    
    total_inserted = 0
    
    for unit_num, unit_data in sorted(UNITS.items()):
        unit_title = f"{unit_data['title']}（{unit_data['title_zh']}）"
        
        # Vocabulary
        for vocab_group in unit_data.get('vocabulary', []):
            kp_id = new_id()
            code = f"EN-PU0-V-{unit_num}-{vocab_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_vocabulary([vocab_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'vocabulary', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, vocab_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [vocab] {vocab_group['name']} ({len(content)} words)")
        
        # Phrases
        for phrase_group in unit_data.get('phrases', []):
            kp_id = new_id()
            code = f"EN-PU0-P-{unit_num}-{phrase_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([phrase_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'pattern', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, phrase_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [phrase] {phrase_group['name']} ({len(content)} items)")
        
        # Grammar
        for grammar_group in unit_data.get('grammar', []):
            kp_id = new_id()
            code = f"EN-PU0-G-{unit_num}-{grammar_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([grammar_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'grammar', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, grammar_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [grammar] {grammar_group['name']} ({len(content)} items)")
        
        # Pattern
        for pattern_group in unit_data.get('pattern', []):
            kp_id = new_id()
            code = f"EN-PU0-S-{unit_num}-{pattern_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([pattern_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'pattern', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, pattern_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [pattern] {pattern_group['name']} ({len(content)} items)")
        
        # Phonics (new dimension)
        for phonics_group in unit_data.get('phonics', []):
            kp_id = new_id()
            code = f"EN-PU0-H-{unit_num}-{phonics_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([phonics_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'phonics', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, phonics_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [phonics] {phonics_group['name']} ({len(content)} items)")
        
        # Literature (new dimension)
        for lit_group in unit_data.get('literature', []):
            kp_id = new_id()
            code = f"EN-PU0-L-{unit_num}-{lit_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([lit_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'literature', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, lit_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [literature] {lit_group['name']} ({len(content)} items)")
        
        # Cross-curricular (new dimension)
        for cc_group in unit_data.get('cross_curricular', []):
            kp_id = new_id()
            code = f"EN-PU0-C-{unit_num}-{cc_group['name'][:20].replace(' ', '_')}"
            content = build_content_items_list([cc_group])
            cursor.execute("""
                INSERT INTO knowledge_points (id, subject, name, code, dimension, level, unit, content_items, description, created_at, updated_at)
                VALUES (?, 'EN', ?, ?, 'cross_curricular', 'PU0', ?, ?, ?, ?, ?)
            """, (kp_id, cc_group['name'], code, unit_num, json.dumps(content, ensure_ascii=False), unit_title, ts, ts))
            total_inserted += 1
            print(f"  [cross_curricular] {cc_group['name']} ({len(content)} items)")
    
    conn.commit()
    
    # 3. 验证
    print(f"\n步骤3: 验证...")
    cursor.execute("SELECT COUNT(*) FROM knowledge_points WHERE subject='EN' AND level='PU0'")
    new_total = cursor.fetchone()[0]
    print(f"  新知识点总数: {new_total}")
    
    cursor.execute("""
        SELECT dimension, COUNT(*) FROM knowledge_points 
        WHERE subject='EN' AND level='PU0' GROUP BY dimension ORDER BY dimension
    """)
    print(f"  维度分布:")
    for row in cursor.fetchall():
        print(f"    {row[0]:20s}: {row[1]} 条")
    
    cursor.execute("""
        SELECT unit, COUNT(*) FROM knowledge_points 
        WHERE subject='EN' AND level='PU0' GROUP BY unit ORDER BY unit
    """)
    print(f"  单元分布:")
    for row in cursor.fetchall():
        print(f"    {row[0]}: {row[1]} 条")
    
    conn.close()
    print(f"\n迁移完成! 共插入 {total_inserted} 条知识点")


if __name__ == '__main__':
    migrate()
