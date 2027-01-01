"""
英语听力模块 · 知识点树种子脚本（混合维度：题型轴 × 能力轴）

在 knowledge_points 中新建 dimension='listening' 的两级树：
  L1 根节点  LST  英语听力
  L2 题型轴  LST-QT-*   听词辨析 / 听句理解 / 短文理解 / 对话理解
  L2 能力轴  LST-SK-*   语音辨析 / 捕捉细节 / 推断主旨 / 情景应答

说明（与原计划的一处务实调整）：
  计划曾设想 PU0-PU3 每级同构。但存量 10 道听力样板题的 content 不携带 PU 级别，
  按 PU 建节点会得到全空节点、导航无题可抽。故本树以「题型 × 能力」混合维度组织，
  与样板题的 sub_type 天然对齐；未来若听力题补充 level，可在 code 上加级别前缀扩展。

幂等：先删除 dimension='listening' 的既有节点（及其听力辅关联），再重建。
运行:
  cd backend
  python scripts/seed_listening_kp.py            # dry-run
  python scripts/seed_listening_kp.py --apply    # 写库
"""
import argparse
import sqlite3
import sys
import uuid
from datetime import datetime

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
DIMENSION = "listening"
CURRICULUM = "Power Up"

# code -> (name, parent_code, description)
NODES = [
    ("LST", "英语听力", None, "听力练习知识点根节点（混合维度：题型 × 能力）"),
    # 题型轴
    ("LST-QT-word", "听词辨析", "LST", "听录音，从形近/音近选项中选出所听单词"),
    ("LST-QT-sentence", "听句理解", "LST", "听单句，选出正确应答或判断句意"),
    ("LST-QT-passage", "短文理解", "LST", "听短文，回答细节/归属/主旨等问题"),
    ("LST-QT-dialogue", "对话理解", "LST", "听对话，回答关于说话人、时间、地点等的推断题"),
    # 能力轴
    ("LST-SK-phonetics", "语音辨析", "LST", "辨别长短元音、形近音近词等语音细节"),
    ("LST-SK-detail", "捕捉细节", "LST", "从听力材料中定位具体时间、地点、人物、事实"),
    ("LST-SK-infer", "推断主旨", "LST", "基于听力内容进行推理、归纳主旨或最佳标题"),
    ("LST-SK-response", "情景应答", "LST", "听懂问句/情景，选出得体恰当的应答"),
]


def run(apply: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()

    # 幂等：清除既有听力节点及其辅关联
    cur.execute("""
        SELECT id FROM knowledge_points WHERE subject=? AND dimension=?
    """, (SUBJECT, DIMENSION))
    old_ids = [r[0] for r in cur.fetchall()]
    if old_ids:
        q = ",".join("?" * len(old_ids))
        n_link = cur.execute(
            f"DELETE FROM question_knowledge_points WHERE knowledge_point_id IN ({q})",
            old_ids,
        ).rowcount
        n_kp = cur.execute(
            f"DELETE FROM knowledge_points WHERE subject=? AND dimension=?",
            (SUBJECT, DIMENSION),
        ).rowcount
        print(f"将清除历史听力节点 {n_kp} 个 / 辅关联 {n_link} 条")
    else:
        print("无历史听力节点")

    if not apply:
        print(f"\n[dry-run] 将新建 {len(NODES)} 个节点：")
        for code, name, parent, _ in NODES:
            print(f"  {code:20s} {name}  (parent={parent or '-'})")
        print("\n加 --apply 正式写入。")
        conn.close()
        return

    id_map = {}
    # 先建根/父，再建子（NODES 顺序已保证父在前）
    for code, name, parent, desc in NODES:
        kid = str(uuid.uuid4())
        parent_id = id_map.get(parent)
        cur.execute("""
            INSERT INTO knowledge_points
              (id, subject, name, parent_id, code, dimension, curriculum, level,
               stage, description, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, (kid, SUBJECT, name, parent_id, code, DIMENSION, CURRICULUM, None,
              1, desc, now, now))
        id_map[code] = kid

    conn.commit()
    conn.close()
    print(f"✅ 已写入 {len(id_map)} 个听力知识点节点")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
