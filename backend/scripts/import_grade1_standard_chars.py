"""录入一年级上册标准字表"""
import json
import urllib.request

BASE = "http://localhost:8099"

# 登录获取 token（表单格式）
login_data = b"username=admin&password=admin123"
req = urllib.request.Request(f"{BASE}/api/v1/auth/login", data=login_data, headers={"Content-Type": "application/x-www-form-urlencoded"})
resp = json.loads(urllib.request.urlopen(req).read())
token = resp.get("data", {}).get("access_token") or resp.get("access_token", "")
print(f"Token: {token[:20]}...")

# 查找一年级上册教材
req = urllib.request.Request(f"{BASE}/api/v1/characters/admin/textbooks?grade=1", headers={"Authorization": f"Bearer {token}"})
textbooks = json.loads(urllib.request.urlopen(req).read())

tb_id = None
for t in textbooks:
    if "一年级" in t.get("name", "") and "上" in t.get("semester_display", ""):
        tb_id = t["id"]
        print(f"找到教材: {t['name']} (ID: {tb_id})")
        break

if not tb_id:
    # 如果没有，创建一个
    create_data = json.dumps({"name": "人教版语文一年级上册", "grade": 1, "semester": "上", "publisher": "人教版", "subject": "ZH"}).encode()
    req = urllib.request.Request(f"{BASE}/api/v1/characters/admin/textbooks", data=create_data, headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    result = json.loads(urllib.request.urlopen(req).read())
    tb_id = result.get("id", "")
    print(f"创建教材: ID={tb_id}")

# 一年级上册字库（按行分组，每行作为一个单元）
lines = [
    "天地人你我他一二三四五上下口耳目手足站坐",
    "日月山川水火田禾六七八九十片飞入花鸟虫云",
    "雨风树叶秋气了大可采莲鱼东西南北几步没参",
    "加雪梅鸭鸡竹牙用青蛙皮就冬男女开关正反先",
    "后内外春草尖说夏弯鞠谷穗雪对云雨风花鸟虫",
    "山清柳绿水桃红明田力男尘从众双木林森条心",
    "黄金尖泪苗歪包尺作业本笔刀早课少宝贝升国",
    "旗五星红歌声中起迎飘扬多么美丽向立望敬礼",
    "老师工厂医院生门卫蓝色写报纸年桥桃莲菜影",
    "购超古玉盘疑瑶镜端呼松鼠鲜艳阳摘旁怪落果",
    "船儿两头见闪蓝星河左右前后常跟黑狗朋友件宝",
    "双手脑工思考办创舅姨妈爷奶姥叔姑爸哥姐弟",
    "明晚昨春晨向阳东西北南千里行足栽乘凉竿",
    "步猴井糟掉捞挂碰喘抬尾巴伞兔鼠扁雀乌鸦渴",
]

# 构建标准字表
characters = []
idx = 0
for line_idx, line in enumerate(lines):
    unit = f"第{line_idx + 1}组"
    for ch in line.strip():
        characters.append({
            "character": ch,
            "unit": unit,
            "order_index": idx,
            "is_required_write": False,
        })
        idx += 1

print(f"共 {len(characters)} 个字，分 {len(lines)} 组")

# 设置标准字表
payload = json.dumps({"characters": characters}).encode()
req = urllib.request.Request(
    f"{BASE}/api/v1/characters/admin/textbooks/{tb_id}/standard",
    data=payload,
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    method="POST",
)
result = json.loads(urllib.request.urlopen(req).read())
print(f"结果: {result.get('message', result)}")

# 查看覆盖率
req = urllib.request.Request(f"{BASE}/api/v1/characters/admin/textbooks/{tb_id}/coverage", headers={"Authorization": f"Bearer {token}"})
coverage = json.loads(urllib.request.urlopen(req).read())
print(f"覆盖率: 标准{coverage['standard_count']}字 / 已导入{coverage['matched_count']}字 / 缺字{coverage['missing_count']}字 / {coverage['coverage_rate']}%")
