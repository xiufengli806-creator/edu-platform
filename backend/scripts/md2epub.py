#!/usr/bin/env python3
"""
md2epub.py — 通用 Markdown → EPUB 转换工具（儿童优化版）

用法:
  python3 md2epub.py -i input.md -o output.epub
  python3 md2epub.py -i input.md -n 5          # 只取前5个故事
  python3 md2epub.py -i input.md --intro intros.json  # 故事引导卡片

⚠️ SVG 安全规则:
  1. CSS content 属性中的 emoji 必须用 \\U0001XXXX 格式（8位十六进制）
     正确: content: "\\U0001F4A1"   错误: content: "\\1F4A1"
  2. 装饰元素禁止 position: absolute（会遮挡正文文字）
     正确: display: inline-block + margin   错误: position: absolute + top/left
  3. SVG 图片用 <img> 标签引用 + display: block 居中
     禁止在 XHTML body 中直接内联 SVG 代码
"""

import re, os, sys, json, argparse, hashlib, tempfile
from ebooklib import epub

# SVG → PNG 转换（移动端 EPUB 不支持 SVG）
def _svg_to_png(svg_str, width=400):
    """将 SVG 字符串转换为 PNG bytes；失败时返回 None"""
    try:
        from svglib.svglib import svg2rlg
        from reportlab.graphics import renderPM
        with tempfile.NamedTemporaryFile(suffix='.svg', delete=False, mode='w') as f:
            f.write(svg_str)
            tmp = f.name
        try:
            drawing = svg2rlg(tmp)
            if drawing is None:
                return None
            # 按宽度等比缩放
            scale = width / drawing.width if drawing.width else 1
            drawing.width = width
            drawing.height = drawing.height * scale
            drawing.scale(scale, scale)
            out = tempfile.NamedTemporaryFile(suffix='.png', delete=False)
            out.close()
            renderPM.drawToFile(drawing, out.name, fmt='PNG', dpi=150)
            with open(out.name, 'rb') as pf:
                data = pf.read()
            os.unlink(out.name)
            return data
        finally:
            os.unlink(tmp)
    except Exception as e:
        print(f"⚠️ SVG→PNG 失败: {e}")
        return None

# ============================================================
# 主题色系统（7色循环）
# ============================================================
THEMES = [
    {'bg': '#fff3e0', 'accent': '#e65100', 'light': '#ffe0b2', 'name': '橙'},
    {'bg': '#e8f5e9', 'accent': '#2e7d32', 'light': '#c8e6c9', 'name': '绿'},
    {'bg': '#e3f2fd', 'accent': '#1565c0', 'light': '#bbdefb', 'name': '蓝'},
    {'bg': '#fce4ec', 'accent': '#c62828', 'light': '#f8bbd0', 'name': '粉'},
    {'bg': '#f3e5f5', 'accent': '#6a1b9a', 'light': '#e1bee7', 'name': '紫'},
    {'bg': '#e0f7fa', 'accent': '#00838f', 'light': '#b2ebf2', 'name': '青'},
    {'bg': '#fffde7', 'accent': '#f9a825', 'light': '#fff9c4', 'name': '黄'},
]

# ============================================================
# CSS — 出版社级 EPUB 设计规范
# ============================================================
# ⚠️ 关键: emoji 必须用 \U0001XXXX 格式，不能用 \1XXXX（Python 会解析为八进制）
# 设计定位：中国儿童百科 + 出版社图书 + 国风启蒙读物
# 兼容：Apple Books / 微信读书 / 静读天下 / Thorium / Calibre / Kindle / ReadEra
# 禁止：flex / grid / position:absolute / animation / calc / WebFont / SVG背景
CSS = '''
@charset "utf-8";

/* ================================================================
   EPUB CSS Design Specification v2.0
   定位：中国儿童百科 · 出版社图书 · 国风启蒙读物
   ─────────────────────────────────────────────────────────────
   主色绿:  #4F7B62    标题棕:  #6A4A2D
   正文黑:  #333333    强调橙:  #D98C2B
   背景米:  #FFFDF8    分隔线:  #D4C4A8
   ================================================================ */

/* ================================================================
   第一层：基础 Markdown 样式
   ================================================================ */

/* ── 基础排版（左右边距交给阅读器，不再叠加 padding）── */
body {
  font-family: serif;
  font-size: 1em;
  line-height: 1.9;
  color: #333333;
  margin: 0;
  padding: 0;
  background-color: #FFFDF8;
}

/* ── H1 章节页 ── */
h1 {
  text-align: center;
  font-size: 2.2em;
  color: #4F7B62;
  margin: 3em 0 1em;
  padding-bottom: 0.5em;
  border-bottom: 1px solid #D4C4A8;
  page-break-before: always;
  font-weight: bold;
  line-height: 1.4;
}

/* ── H2 节标题（浅米黄底 + 绿色左边框）── */
h2 {
  font-size: 1.4em;
  color: #6A4A2D;
  font-weight: bold;
  background-color: #FDF8EE;
  border-left: 4px solid #4F7B62;
  padding: 0.55em 0.8em;
  margin: 1.6em 0 0.8em;
  line-height: 1.5;
  page-break-after: avoid;
  break-after: avoid;
}

/* ── H3 小节标题（绿色加粗）── */
h3 {
  font-size: 1.25em;
  color: #4F7B62;
  font-weight: bold;
  margin: 1.4em 0 0.5em;
  padding: 0.1em 0;
  page-break-after: avoid;
  break-after: avoid;
}

/* ── H4 子标题 ── */
h4 {
  font-size: 1.08em;
  color: #6A4A2D;
  font-weight: bold;
  margin: 1em 0 0.4em;
  padding: 0;
  page-break-after: avoid;
  break-after: avoid;
}

/* ── 正文段落 ── */
p {
  text-indent: 2em;
  margin: 0 0 0.6em;
  line-height: 1.9;
  color: #333;
}

/* ── 内联强调（棕色而非满屏橙色，更图书化）── */
strong { color: #6A4A2D; font-weight: bold; }
em { font-style: normal; color: #6A4A2D; }

/* ── 引用块（单行 blockquote）── */
blockquote {
  background-color: #F0F7F0;
  border-left: 3px solid #4F7B62;
  border-radius: 4px;
  padding: 0.7em 1em;
  margin: 1em 0;
  font-size: 0.95em;
  line-height: 1.85;
  color: #444;
  page-break-inside: avoid;
  break-inside: avoid;
}
blockquote p { text-indent: 0; margin: 0.2em 0; }

/* ── 列表项（emoji marker 替代默认黑点）── */
.list-item {
  text-indent: 0;
  padding-left: 1.2em;
  margin: 0 0 0.3em;
  line-height: 1.8;
  color: #333;
}

/* ── 诗歌标题行 ── */
.poem-title {
  text-indent: 0;
  font-weight: bold;
  color: #6A4A2D;
  margin: 0 0 0.3em;
}

/* ── 无序列表（emoji marker）── */
ul {
  margin: 0.6em 0;
  padding-left: 1.5em;
  list-style: none;
}
li {
  margin: 0.3em 0;
  line-height: 1.8;
  color: #333;
}

/* ── 有序列表 ── */
ol {
  margin: 0.6em 0;
  padding-left: 1.5em;
}
ol li { margin: 0.3em 0; line-height: 1.8; }

/* ── 图片 ── */
img {
  width: 100%;
  height: auto;
  margin: 1em 0;
  display: block;
  page-break-inside: avoid;
  break-inside: avoid;
}

/* ── 水平分隔线 ── */
hr {
  border: none;
  border-top: 1px solid #D4C4A8;
  margin: 2em 0;
}

/* ── 表格（标准）── */
table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 0.88em;
  margin: 1em 0;
  page-break-inside: avoid;
  break-inside: avoid;
}
thead tr { background-color: #EAF6E8; }
th {
  padding: 8px;
  border: 1px solid #CCC;
  text-align: left;
  font-weight: bold;
  color: #333;
}
td {
  padding: 8px;
  border: 1px solid #CCC;
  text-align: left;
  vertical-align: top;
}
tbody tr:nth-child(odd) { background-color: #FFFFFF; }
tbody tr:nth-child(even) { background-color: #F9F9F6; }

/* ── 代码块 ── */
code {
  font-family: monospace;
  background-color: #F5F5F0;
  padding: 0.15em 0.4em;
  border-radius: 3px;
  font-size: 0.9em;
}
pre {
  background-color: #F5F5F0;
  padding: 0.8em 1em;
  border-radius: 4px;
  overflow-x: auto;
  font-size: 0.85em;
  line-height: 1.6;
}
pre code { background: none; padding: 0; }


/* ================================================================
   第二层：语义组件样式
   ================================================================ */

/* ── 封面 ── */
.cover {
  text-align: center;
  padding: 3em 0 1em;
}
.cover h1 {
  font-size: 2.2em;
  color: #4F7B62;
  margin: 0.3em 0 0.2em;
  font-weight: bold;
  letter-spacing: 0.1em;
  line-height: 1.4;
  border-bottom: none;
  page-break-before: avoid;
}
.cover-sub {
  font-size: 1.05em;
  color: #8B7355;
  margin: 0.3em 0;
  text-indent: 0;
}
.cover-author {
  font-size: 0.88em;
  color: #999;
  margin-top: 1.2em;
  text-indent: 0;
}

/* ── 目录页 ── */
.toc-page { padding: 0; }
.toc-stage-title {
  font-size: 1.1em;
  font-weight: bold;
  color: #6A4A2D;
  margin: 1em 0 0.4em;
  padding: 0.3em 0;
  border-bottom: 1px solid #E8DCC8;
}
.toc-page h2 {
  text-align: center;
  color: #4F7B62;
  font-size: 1.5em;
  border-bottom: 2px solid #4F7B62;
  border-left: none;
  background-color: transparent;
  padding-bottom: 0.4em;
  margin-bottom: 0.8em;
}
.toc-card {
  margin: 0.4em 0 0.4em 0.5em;
  border: 1px solid #E8DCC8;
  border-radius: 4px;
}
.toc-link {
  display: block;
  padding: 0.5em;
  text-decoration: none;
  color: inherit;
}
.toc-badge {
  display: inline-block;
  width: 1.8em;
  height: 1.8em;
  text-align: center;
  line-height: 1.8em;
  vertical-align: middle;
  font-size: 0.8em;
  font-weight: bold;
  color: #fff;
  background-color: #4F7B62;
  margin-right: 0.5em;
  border-radius: 3px;
}
.toc-text {
  display: inline-block;
  vertical-align: middle;
}
.toc-text .t1 {
  font-weight: bold;
  font-size: 0.98em;
  color: #333;
}

/* ── 树形目录 ── */
.toc-tree { margin: 0.3em 0 0.8em 0; padding: 0; }
.toc-tree-node {
  display: block;
  text-decoration: none;
  color: inherit;
  padding: 0.25em 0.4em;
  line-height: 1.6;
}
.toc-tree-l2 {
  font-weight: bold;
  font-size: 1em;
  color: #4F7B62;
  padding: 0.45em 0.5em;
  margin-top: 0.5em;
  border-bottom: 1px solid #E8F5E9;
  background-color: #F7FBF7;
}
.toc-tree-l3 {
  font-size: 0.92em;
  color: #333;
  padding-left: 1.2em;
  margin-left: 0.4em;
}
.toc-tree-l4 {
  font-size: 0.84em;
  color: #8B7355;
  padding-left: 2.8em;
  margin-left: 0.4em;
}
.toc-tree-icon {
  display: inline-block;
  margin-right: 0.2em;
  font-family: monospace;
  color: #4F7B62;
}
.toc-tree-l2 .toc-tree-icon { font-family: serif; }
.toc-tree-l4 .toc-tree-icon { color: #B8A88A; }

/* ── 诗歌块（连续 > 行合并）── */
.poem-box {
  background-color: #F7FBF7;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.poem-box p {
  margin: 0.25em 0;
  text-indent: 0;
  font-size: 1em;
  line-height: 2;
  color: #333;
}

/* ── 信息卡片（作品名片 / 基本信息）── */
.info-card {
  background-color: #FDF8EE;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.info-card h3 {
  margin: 0 0 0.5em;
  padding: 0;
  font-size: 1.15em;
}

/* ── 人物卡片 ── */
.person-card {
  background-color: #F5F0E8;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.person-card h3 {
  margin: 0 0 0.5em;
  padding: 0;
  color: #6A4A2D;
  font-size: 1.15em;
}

/* ── 时间轴 ── */
.timeline {
  background-color: #F0F7F0;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.timeline h3 {
  margin: 0 0 0.5em;
  padding: 0;
  font-size: 1.15em;
}

/* ── 成语卡 ── */
.idiom-card {
  background-color: #FFF8F0;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.idiom-card h3 {
  margin: 0 0 0.5em;
  padding: 0;
  color: #D98C2B;
  font-size: 1.15em;
}

/* ── 知识卡 ── */
.note-box {
  background-color: #FFFFF0;
  border-radius: 4px;
  padding: 0.8em 1em;
  margin: 1em 0;
  font-size: 0.95em;
}

/* ── 启示卡 ── */
.quote-box {
  background-color: #F0F7F0;
  border-radius: 4px;
  padding: 0.8em 1em;
  margin: 1em 0;
  font-size: 0.95em;
}

/* ── 总结卡 ── */
.summary-box {
  background-color: #F5F0E8;
  border-radius: 4px;
  padding: 0.9em 1em;
  margin: 1.2em 0;
}
.summary-box h3 {
  margin: 0 0 0.5em;
  padding: 0;
  font-size: 1.15em;
}

/* ── 所有语义卡片统一防分页截断 ── */
.poem-box, .info-card, .person-card, .timeline,
.idiom-card, .note-box, .quote-box, .summary-box {
  page-break-inside: avoid;
  break-inside: avoid;
}

/* ── 阶段分隔页 ── */
.stage-page {
  text-align: center;
  padding: 2em 0;
}
.stage-page h1 {
  font-size: 1.8em;
  color: #4F7B62;
  margin: 0.5em 0 0.3em;
  letter-spacing: 0.1em;
  border-bottom: none;
  page-break-before: always;
}
.stage-page .stage-sub {
  font-size: 1em;
  color: #8B7355;
  margin: 0.2em 0 1em;
  text-indent: 0;
}
.stage-page .stage-timeline {
  text-align: left;
  margin-top: 1em;
}
.stage-page .stage-timeline h3 {
  background-color: #EAF6E8;
  color: #4F7B62;
  padding: 0.3em 0.7em;
  display: inline-block;
  font-size: 0.95em;
  margin-bottom: 0.5em;
  border-radius: 3px;
}

/* ── 模块页 ── */
.module-page { padding: 0; }

/* ── 章末装饰 ── */
.ch-end {
  text-align: center;
  margin: 2.5em 0 1em;
  font-size: 1em;
  letter-spacing: 0.5em;
  color: #C8B89A;
}

/* ── 表格包装（移动端横滚）── */
.table-wrap { overflow-x: auto; margin: 1em 0; }

/* ── 强制单栏（防止任何阅读器双栏渲染）── */
body, div, section, article {
  column-count: 1 !important;
  -webkit-column-count: 1 !important;
  column-width: auto !important;
  -webkit-column-width: auto !important;
}
'''

# ============================================================
# SVG 生成器
# ============================================================

def make_cover_svg(title, subtitle="", author=""):
    """封面 SVG — 通用模板"""
    # 截断长标题
    display_title = title[:6] if len(title) > 6 else title
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 560">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#1a237e"/><stop offset="50%" stop-color="#5c6bc0"/>
<stop offset="80%" stop-color="#ff8a65"/><stop offset="100%" stop-color="#ffcc80"/>
</linearGradient>
<linearGradient id="w" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="#8d6e63"/><stop offset="100%" stop-color="#4e342e"/>
</linearGradient>
<radialGradient id="sun" cx="50%" cy="50%">
<stop offset="0%" stop-color="#fff9c4"/><stop offset="50%" stop-color="#ffb74d"/>
<stop offset="100%" stop-color="#ff8a65" stop-opacity="0"/>
</radialGradient>
</defs>
<rect width="400" height="560" fill="url(#bg)"/>
<circle cx="310" cy="140" r="50" fill="url(#sun)"/>
<circle cx="310" cy="140" r="22" fill="#fff9c4" opacity=".8"/>
<path d="M0,260 Q60,230 120,255 Q180,220 240,250 Q300,215 360,245 Q380,235 400,248 L400,290 L0,290Z" fill="#5d4037" opacity=".25"/>
<rect x="0" y="280" width="400" height="280" fill="url(#w)"/>
<rect x="0" y="275" width="400" height="8" fill="#3e2723"/>
<g fill="#6d4c41"><rect x="10" y="262" width="22" height="16" rx="2"/>
<rect x="45" y="262" width="22" height="16" rx="2"/><rect x="80" y="262" width="22" height="16" rx="2"/>
<rect x="278" y="262" width="22" height="16" rx="2"/><rect x="313" y="262" width="22" height="16" rx="2"/>
<rect x="348" y="262" width="22" height="16" rx="2"/></g>
<rect x="150" y="210" width="100" height="68" fill="#c62828" rx="4"/>
<rect x="145" y="204" width="110" height="10" fill="#b71c1c" rx="3"/>
<polygon points="155,204 200,170 245,204" fill="#d32f2f"/>
<rect x="178" y="228" width="44" height="50" fill="#3e2723" rx="4"/>
<path d="M178,278 Q200,255 222,278" fill="#4e342e"/>
<g><line x1="30" y1="190" x2="30" y2="265" stroke="#3e2723" stroke-width="3"/>
<polygon points="32,190 68,201 32,213" fill="#f44336"/></g>
<g><line x1="370" y1="190" x2="370" y2="265" stroke="#3e2723" stroke-width="3"/>
<polygon points="368,190 332,201 368,213" fill="#f44336"/></g>
<g fill="#fff9c4"><circle cx="40" cy="30" r="2.5"/><circle cx="100" cy="55" r="2"/>
<circle cx="180" cy="25" r="3"/><circle cx="250" cy="45" r="2"/>
<circle cx="60" cy="75" r="1.5"/><circle cx="350" cy="35" r="2"/></g>
<rect x="60" y="340" width="280" height="80" fill="#b71c1c" rx="16" opacity=".88"/>
<text x="200" y="380" text-anchor="middle" font-size="36" fill="#fff9c4" font-weight="bold" font-family="serif">{display_title}</text>
<text x="200" y="405" text-anchor="middle" font-size="14" fill="#fff9c4" opacity=".7">{subtitle or "儿童精选版"}</text>
<text x="200" y="530" text-anchor="middle" font-size="11" fill="#fff9c4" opacity=".35">{author}</text>
</svg>'''


# ============================================================
# 场景分类 + 儿童风格 SVG 插图系统（12种场景）
# ============================================================

# ── 场景关键词分类 ──
SCENE_RULES = [
    ('battle',   '战 杀 破 攻 伐 围 阵 军 兵 追 败 逃 征 敌 骑 矛 刀 箭'),
    ('oath',     '结义 结拜 誓 盟 义 兄弟 拜'),
    ('court',    '朝 帝 皇 封 禅 登基 圣旨 废 立 宫 廷 龙椅 官'),
    ('water',    '江 河 湖 海 水 船 渡 淹 洪 渔 港 岸'),
    ('mountain', '山 林 关 谷 岭 崖 峰 峡 野 猎'),
    ('feast',    '宴 酒 饮 杯 醉 食 席 筵'),
    ('indoor',   '室 堂 殿 房 书 灯 帐 帘 梦 卧 镜'),
    ('strategy', '谋 计 策 令 献 伏 诈 骗 偷 劫 火攻 草船'),
    ('myth',     '妖 魔 仙 神 鬼 天 灵 法 变 咒 龙 凤 筋斗 蟠桃 天宫'),
    ('farm',     '田 村 农 耕 牧 牛 羊 鸡 花 园 庄'),
    ('sad',      '死 亡 泪 哭 别 离 托孤 悲 叹 病 殒 殉 丧'),
    ('scholar',  '学 书 读 诗 文 考 赋 吟 词 才 笔 墨'),
]

# ── 儿童化 SVG 绘图 Helper ──
def _kid(x, y, body='#4a90d9', hair='#3e2723', prop=''):
    """可爱小人：圆头+圆眼+微笑+身体+道具"""
    s = (f'<g transform="translate({x},{y})">'
         f'<rect x="-9" y="2" width="18" height="22" fill="{body}" rx="6"/>'
         f'<circle r="12" fill="#ffcc80"/>'
         f'<path d="M-10,-4 Q0,-15 10,-4" fill="{hair}"/>'
         f'<circle cx="-4" cy="-2" r="2.2" fill="#3e2723"/>'
         f'<circle cx="4" cy="-2" r="2.2" fill="#3e2723"/>'
         f'<circle cx="-3.5" cy="-2.5" r=".8" fill="#fff"/>'
         f'<circle cx="4.5" cy="-2.5" r=".8" fill="#fff"/>'
         f'<path d="M-3,5 Q0,9 3,5" stroke="#c62828" stroke-width="1.2" fill="none"/>'
         f'<circle cx="-8" cy="3" r="3" fill="#ffcdd2" opacity=".35"/>'
         f'<circle cx="8" cy="3" r="3" fill="#ffcdd2" opacity=".35"/>')
    if prop == 'sword':
        s += '<line x1="12" y1="-2" x2="24" y2="-16" stroke="#bdbdbd" stroke-width="3" stroke-linecap="round"/><polygon points="24,-16 22,-20 26,-18" fill="#e0e0e0"/>'
    elif prop == 'spear':
        s += '<line x1="12" y1="0" x2="12" y2="-32" stroke="#795548" stroke-width="2.5"/><polygon points="8,-32 12,-42 16,-32" fill="#9e9e9e"/>'
    elif prop == 'fan':
        s += '<ellipse cx="16" cy="-6" rx="10" ry="6" fill="#fff9c4" stroke="#f9a825" stroke-width="1" transform="rotate(-20 16 -6)"/>'
    elif prop == 'flag':
        s += '<line x1="0" y1="-12" x2="0" y2="-42" stroke="#5d4037" stroke-width="2"/><polygon points="2,-42 24,-35 2,-28" fill="#f44336"/>'
    elif prop == 'book':
        s += '<rect x="-14" y="6" width="12" height="9" fill="#e3f2fd" rx="1.5" stroke="#90a4ae" stroke-width=".5"/>'
    elif prop == 'crown':
        s += '<polygon points="-9,-14 -6,-22 -2,-16 0,-24 2,-16 6,-22 9,-14" fill="#ffd600"/>'
    elif prop == 'staff':
        s += '<line x1="12" y1="5" x2="12" y2="-28" stroke="#ffd600" stroke-width="3" stroke-linecap="round"/><circle cx="12" cy="-30" r="5" fill="#ff6e40" opacity=".6"/>'
    elif prop == 'rake':
        s += '<line x1="12" y1="0" x2="12" y2="-28" stroke="#795548" stroke-width="2.5"/><rect x="5" y="-30" width="14" height="4" fill="#9e9e9e" rx="1"/><line x1="7" y1="-30" x2="7" y2="-34" stroke="#9e9e9e" stroke-width="1.5"/><line x1="12" y1="-30" x2="12" y2="-34" stroke="#9e9e9e" stroke-width="1.5"/><line x1="17" y1="-30" x2="17" y2="-34" stroke="#9e9e9e" stroke-width="1.5"/>'
    elif prop == 'lantern':
        s += '<ellipse cx="0" cy="-20" rx="7" ry="9" fill="#ff6e40" opacity=".8"/><rect x="-4" y="-30" width="8" height="4" fill="#d32f2f" rx="1"/><line x1="0" y1="-30" x2="0" y2="-36" stroke="#795548" stroke-width="1"/>'
    s += '</g>'
    return s

def _tree(x, y, leaf='#66bb6a', trunk='#6d4c41', sz=1.0):
    """可爱圆树"""
    r = int(18 * sz)
    return (f'<g transform="translate({x},{y})">'
            f'<rect x="-3" y="0" width="6" height="{int(20*sz)}" fill="{trunk}" rx="2"/>'
            f'<circle cx="0" cy="-{int(8*sz)}" r="{r}" fill="{leaf}"/>'
            f'<circle cx="-{int(8*sz)}" cy="-{int(4*sz)}" r="{int(12*sz)}" fill="{leaf}" opacity=".7"/>'
            f'<circle cx="{int(8*sz)}" cy="-{int(4*sz)}" r="{int(12*sz)}" fill="{leaf}" opacity=".7"/>'
            f'</g>')

def _cloud(x, y, sz=1.0, color='#fff'):
    """蓬松白云"""
    return (f'<g transform="translate({x},{y})" opacity=".65">'
            f'<ellipse rx="{int(22*sz)}" ry="{int(10*sz)}" fill="{color}"/>'
            f'<ellipse cx="-{int(10*sz)}" cy="-{int(3*sz)}" rx="{int(14*sz)}" ry="{int(8*sz)}" fill="{color}"/>'
            f'<ellipse cx="{int(10*sz)}" cy="-{int(3*sz)}" rx="{int(14*sz)}" ry="{int(8*sz)}" fill="{color}"/>'
            f'</g>')

def _mtn(x, y, w, h, color='#5d4037', snow=False):
    """远山"""
    s = f'<polygon points="{x},{y} {x+w//2},{y-h} {x+w},{y}" fill="{color}"/>'
    if snow:
        sh = h // 3
        s += f'<polygon points="{x+w//2-sh//2},{y-h+sh} {x+w//2},{y-h} {x+w//2+sh//2},{y-h+sh}" fill="#fff" opacity=".6"/>'
    return s

def _flag(x, y, color='#f44336', text='', pole='#5d4037'):
    """旗帜"""
    s = (f'<g transform="translate({x},{y})">'
         f'<line x1="0" y1="0" x2="0" y2="-50" stroke="{pole}" stroke-width="2.5"/>'
         f'<polygon points="2,-50 30,-42 2,-34" fill="{color}"/>')
    if text:
        s += f'<text x="14" y="-40" text-anchor="middle" font-size="8" fill="#fff" font-weight="bold">{text}</text>'
    s += '</g>'
    return s

def _sparkles(positions, color='#ffd600'):
    """✨ 闪光装饰"""
    return ''.join(f'<text x="{x}" y="{y}" font-size="8" opacity=".5">{chr(0x2728)}</text>' for x, y in positions)

def _butterfly(x, y, color='#e91e63'):
    """🦋 蝴蝶"""
    return (f'<g transform="translate({x},{y})">'
            f'<ellipse cx="-5" cy="-2" rx="5" ry="3" fill="{color}" opacity=".6" transform="rotate(-20 -5 -2)"/>'
            f'<ellipse cx="5" cy="-2" rx="5" ry="3" fill="{color}" opacity=".6" transform="rotate(20 5 -2)"/>'
            f'<ellipse cx="0" cy="0" rx="1.5" ry="3" fill="#3e2723"/></g>')

def _wave_row(y, color='#42a5f5', opacity='.3'):
    """一排波浪"""
    return (f'<path d="M0,{y} Q20,{y-8} 40,{y} Q60,{y+8} 80,{y} Q100,{y-8} 120,{y} '
            f'Q140,{y+8} 160,{y} Q180,{y-8} 200,{y} Q220,{y+8} 240,{y} '
            f'Q260,{y-8} 280,{y} Q300,{y+8} 320,{y} L320,{y+12} L0,{y+12}Z" '
            f'fill="{color}" opacity="{opacity}"/>')

def _stars(n=6):
    """夜空星星"""
    import random
    random.seed(42)
    pts = [(random.randint(10, 310), random.randint(8, 60)) for _ in range(n)]
    return ''.join(f'<circle cx="{x}" cy="{y}" r="{1.5 if i%2 else 2.5}" fill="#fff9c4" opacity=".7"/>'
                   for i, (x, y) in enumerate(pts))

def _grass(y=165, color='#81c784'):
    """草地"""
    return (f'<rect x="0" y="{y}" width="320" height="{200-y}" fill="{color}"/>'
            f'<path d="M0,{y} Q80,{y-6} 160,{y+2} Q240,{y-4} 320,{y} L320,{y+4} L0,{y+4}Z" '
            f'fill="{color}" opacity=".5"/>')

def _building(x, y, w, h, roof='#c62828', wall='#efebe9'):
    """中式建筑"""
    rh = h // 3
    return (f'<g transform="translate({x},{y})">'
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="{wall}" rx="3"/>'
            f'<polygon points="-6,0 {w//2},{-rh} {w+6},0" fill="{roof}"/>'
            f'<rect x="{w//2-6}" y="{h-18}" width="12" height="18" fill="#5d4037" rx="2"/>'
            f'<rect x="5" y="4" width="{w//3}" height="{h//3}" fill="#e3f2fd" rx="1" opacity=".5"/>'
            f'<rect x="{w-w//3-5}" y="4" width="{w//3}" height="{h//3}" fill="#e3f2fd" rx="1" opacity=".5"/>'
            f'</g>')

def _rainbow():
    """彩虹"""
    colors = ['#f44336','#ff9800','#ffeb3b','#4caf50','#2196f3','#9c27b0']
    arcs = ''
    for i, c in enumerate(colors):
        r = 140 - i * 6
        arcs += f'<path d="M20,180 A{r},{r} 0 0,1 300,180" stroke="{c}" stroke-width="4" fill="none" opacity=".25"/>'
    return arcs


# ── 场景分类 ──
def classify_scene(title, content=''):
    """根据标题+内容关键词自动分类场景类型"""
    text = title + ' ' + (content[:200] if content else '')
    best_type, best_score = 'generic', 0
    for stype, kws in SCENE_RULES:
        score = sum(1 for kw in kws.split() if kw in text)
        if score > best_score:
            best_score, best_type = score, stype
    return best_type


# ── 12种场景 SVG 模板 ──

def _scene_battle(idx, title, T):
    """战斗场景：两军对阵、刀光剑影"""
    a, bg = T['accent'], T['bg']
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffcc80"/><stop offset="100%" stop-color="#ff8a65"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_mtn(0,130,100,70,'#8d6e63')}{_mtn(220,130,100,55,'#a1887f')}
{_grass(135,'#a5d6a7')}
{_flag(40,140,'#f44336','蜀')}{_flag(260,140,'#1565c0','魏')}
{_kid(90,120,'#1565c0','#212121','sword')}
{_kid(140,125,'#2e7d32','#3e2723','spear')}
{_kid(210,122,'#c62828','#212121','sword')}
{_cloud(80,25,.8)}{_cloud(240,20,.6)}
<path d="M155,95 L165,85" stroke="#ffd600" stroke-width="2" opacity=".6"/>
<path d="M160,90 L170,82" stroke="#ffd600" stroke-width="2" opacity=".5"/>
</svg>'''

def _scene_oath(idx, title, T):
    """结义场景：桃花飘落、焚香结拜"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#fce4ec"/><stop offset="100%" stop-color="#f8bbd0"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_grass(155,'#a5d6a7')}
{_tree(55,105,'#f48fb1','#6d4c41',1.1)}
{_tree(265,110,'#f48fb1','#6d4c41',.9)}
<rect x="130" y="130" width="60" height="25" fill="#8d6e63" rx="3"/>
<rect x="153" y="118" width="3" height="14" fill="#ff8a65"/><circle cx="154" cy="115" r="4" fill="#ff6e40" opacity=".7"/>
{_kid(100,130,'#1565c0','#212121')}
{_kid(160,128,'#2e7d32','#3e2723')}
{_kid(220,130,'#212121','#212121')}
<ellipse cx="90" cy="40" rx="5" ry="3" fill="#f8bbd0" opacity=".5" transform="rotate(30 90 40)"/>
<ellipse cx="200" cy="55" rx="4" ry="2.5" fill="#f8bbd0" opacity=".5" transform="rotate(-25 200 55)"/>
<ellipse cx="140" cy="30" rx="4" ry="2.5" fill="#f8bbd0" opacity=".4" transform="rotate(15 140 30)"/>
<ellipse cx="250" cy="70" rx="5" ry="3" fill="#f8bbd0" opacity=".45" transform="rotate(-35 250 70)"/>
{_cloud(160,15,.7,'#fce4ec')}
</svg>'''

def _scene_court(idx, title, T):
    """宫廷场景：龙椅、朝臣"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<rect width="320" height="200" fill="#fff3e0" rx="8"/>
<rect x="0" y="0" width="320" height="40" fill="#c62828" opacity=".12"/>
<rect x="20" y="35" width="280" height="4" fill="#8d6e63" rx="2"/>
<rect x="120" y="50" width="80" height="55" fill="#ffe082" rx="5"/>
<rect x="115" y="44" width="90" height="8" fill="#c62828" rx="3"/>
<polygon points="125,44 160,22 195,44" fill="#d32f2f"/>
<rect x="135" y="48" width="10" height="10" fill="#ffd600" rx="1"/>
{_kid(160,82,'#ffd600','#212121','crown')}
{_kid(60,120,'#795548','#3e2723')}{_kid(100,125,'#795548','#3e2723')}
{_kid(220,125,'#795548','#3e2723')}{_kid(260,120,'#795548','#3e2723')}
<rect x="0" y="155" width="320" height="45" fill="#d7ccc8"/>
<rect x="0" y="152" width="320" height="5" fill="#8d6e63" rx="2"/>
</svg>'''

def _scene_water(idx, title, T):
    """水域场景：江河湖泊、船只"""
    a = T['accent']
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#e3f2fd"/><stop offset="60%" stop-color="#90caf9"/><stop offset="100%" stop-color="#42a5f5"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_cloud(70,22,.9)}{_cloud(230,30,.7)}
<circle cx="280" cy="30" r="18" fill="#fff9c4" opacity=".6"/>
{_mtn(-20,100,120,65,'#78909c')}{_mtn(240,100,100,55,'#90a4ae')}
{_wave_row(110,'#64b5f6','.25')}{_wave_row(125,'#42a5f5','.3')}{_wave_row(140,'#2196f3','.35')}{_wave_row(158,'#1e88e5','.4')}
<g transform="translate(130,118)">
<path d="M-25,0 Q-20,-8 0,-10 Q20,-8 25,0 L20,8 L-20,8Z" fill="#8d6e63"/>
<line x1="0" y1="-10" x2="0" y2="-40" stroke="#5d4037" stroke-width="2"/>
<polygon points="2,-40 2,-15 18,-25" fill="#e0e0e0" opacity=".7"/>
</g>
{_kid(130,105,'#1565c0','#212121')}
</svg>'''

def _scene_mountain(idx, title, T):
    """山林场景：高山、密林、小路"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#e8f5e9"/><stop offset="100%" stop-color="#a5d6a7"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_mtn(20,160,130,120,'#5d4037',True)}{_mtn(160,160,150,100,'#6d4c41',True)}
{_mtn(80,160,100,80,'#795548')}{_mtn(250,160,80,65,'#8d6e63')}
{_tree(40,140,'#66bb6a','#5d4037',1.0)}{_tree(90,148,'#81c784','#6d4c41',.8)}
{_tree(230,145,'#66bb6a','#5d4037',.9)}{_tree(280,150,'#81c784','#6d4c41',.7)}
<path d="M150,200 Q155,170 160,155 Q165,145 170,140" stroke="#d7ccc8" stroke-width="6" fill="none" opacity=".4" stroke-linecap="round"/>
{_cloud(60,18,.7)}{_cloud(220,12,.8)}
{_butterfly(200,90,'#e91e63')}{_butterfly(120,75,'#ff9800')}
{_kid(160,140,'#2e7d32','#3e2723')}
</svg>'''

def _scene_feast(idx, title, T):
    """宴会场景：酒桌、觥筹交错"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<rect width="320" height="200" fill="#fff3e0" rx="8"/>
<rect x="0" y="0" width="320" height="35" fill="#c62828" opacity=".08"/>
<rect x="80" y="90" width="160" height="50" fill="#8d6e63" rx="6"/>
<rect x="75" y="85" width="170" height="8" fill="#6d4c41" rx="3"/>
<circle cx="120" cy="82" r="5" fill="#ffeb3b" opacity=".6"/>
<circle cx="160" cy="80" r="6" fill="#ff6e40" opacity=".7"/>
<rect x="155" y="68" width="3" height="14" fill="#ff8a65"/>
<circle cx="200" cy="82" r="5" fill="#ffeb3b" opacity=".6"/>
<ellipse cx="130" cy="100" rx="8" ry="5" fill="#ef9a9a" opacity=".4"/>
<ellipse cx="190" cy="100" rx="8" ry="5" fill="#ef9a9a" opacity=".4"/>
{_kid(70,115,'#c62828','#212121')}{_kid(130,118,'#1565c0','#3e2723')}
{_kid(190,118,'#2e7d32','#3e2723')}{_kid(250,115,'#6a1b9a','#212121')}
<rect x="0" y="155" width="320" height="45" fill="#d7ccc8"/>
{_cloud(160,12,.5,'#ffe0b2')}
</svg>'''

def _scene_indoor(idx, title, T):
    """室内场景：帷帐、灯烛"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<rect width="320" height="200" fill="#efebe9" rx="8"/>
<rect x="15" y="15" width="290" height="170" fill="#fff8e1" rx="4" stroke="#d7ccc8" stroke-width="2"/>
<path d="M20,20 Q55,40 90,20" fill="#c62828" opacity=".25"/>
<path d="M90,20 Q125,40 160,20" fill="#c62828" opacity=".2"/>
<path d="M160,20 Q195,40 230,20" fill="#c62828" opacity=".25"/>
<path d="M230,20 Q265,40 300,20" fill="#c62828" opacity=".2"/>
<rect x="180" y="90" width="100" height="45" fill="#8d6e63" rx="4"/>
<rect x="175" y="85" width="110" height="8" fill="#6d4c41" rx="3"/>
<rect x="195" y="100" width="70" height="28" fill="#ef9a9a" rx="4"/>
<rect x="40" y="60" width="16" height="22" fill="#e3f2fd" rx="3" stroke="#90a4ae" stroke-width="1.5"/>
<rect x="44" y="64" width="8" height="14" fill="#bbdefb" rx="1"/>
<circle cx="270" cy="65" r="8" fill="#fff9c4" opacity=".7"/>
<rect x="268" y="55" width="4" height="6" fill="#ff8a65" rx="1"/>
<circle cx="270" cy="53" r="3" fill="#ff6e40" opacity=".8"/>
{_kid(100,110,'#1565c0','#212121')}
{_kid(230,108,'#c62828','#3e2723')}
<rect x="15" y="162" width="290" height="23" fill="#bcaaa4" rx="2"/>
</svg>'''

def _scene_strategy(idx, title, T):
    """计谋场景：帐篷、地图、密谋"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#1a237e"/><stop offset="100%" stop-color="#3949ab"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_stars(8)}
<circle cx="280" cy="30" r="15" fill="#fff9c4" opacity=".5"/>
<path d="M0,140 L320,140 L320,200 L0,200Z" fill="#4e342e" opacity=".3"/>
<g transform="translate(100,60)">
<polygon points="0,60 60,-5 120,60" fill="#8d6e63" opacity=".7"/>
<rect x="20" y="30" width="80" height="30" fill="#d7ccc8" opacity=".5"/>
<rect x="35" y="35" width="50" height="20" fill="#efebe9" rx="2"/>
<line x1="40" y1="40" x2="80" y2="40" stroke="#c62828" stroke-width="1" opacity=".4"/>
<line x1="40" y1="45" x2="70" y2="45" stroke="#1565c0" stroke-width="1" opacity=".4"/>
</g>
{_kid(90,125,'#c62828','#212121','fan')}{_kid(220,125,'#1565c0','#3e2723')}
<circle cx="160" cy="145" r="6" fill="#ff6e40" opacity=".5"/>
<circle cx="160" cy="145" r="3" fill="#ffcc80" opacity=".8"/>
</svg>'''

def _scene_myth(idx, title, T):
    """神魔场景：仙境、妖怪、法术"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#4a148c"/><stop offset="50%" stop-color="#7b1fa2"/><stop offset="100%" stop-color="#ce93d8"/></linearGradient>
<radialGradient id="au{idx}" cx="50%" cy="40%"><stop offset="0%" stop-color="#fff9c4" stop-opacity=".3"/><stop offset="100%" stop-color="#fff9c4" stop-opacity="0"/></radialGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
<rect width="320" height="200" fill="url(#au{idx})"/>
{_stars(10)}
<path d="M30,160 Q70,130 110,155 Q150,125 190,150 Q230,120 270,145 Q300,135 320,150 L320,200 L0,200Z" fill="#e1bee7" opacity=".2"/>
{_cloud(60,50,.6,'#e1bee7')}{_cloud(220,40,.7,'#ce93d8')}
<circle cx="160" cy="100" r="35" fill="#fff9c4" opacity=".08"/>
<circle cx="160" cy="100" r="20" fill="#fff9c4" opacity=".1"/>
{_kid(155,105,'#ffd600','#e65100','staff')}
{_kid(60,135,'#4caf50','#212121','rake')}
{_kid(250,130,'#9c27b0','#212121')}
<circle cx="50" cy="80" r="4" fill="#ff6e40" opacity=".4"/>
<circle cx="270" cy="75" r="3" fill="#64b5f6" opacity=".4"/>
<circle cx="100" cy="45" r="3.5" fill="#ffd600" opacity=".5"/>
</svg>'''

def _scene_farm(idx, title, T):
    """田园场景：农田、村庄"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#e3f2fd"/><stop offset="60%" stop-color="#bbdefb"/><stop offset="100%" stop-color="#a5d6a7"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
<circle cx="270" cy="35" r="20" fill="#fff9c4" opacity=".7"/>
{_cloud(80,25,.8)}{_cloud(200,18,.6)}
{_mtn(-10,120,130,60,'#a5d6a7')}{_mtn(220,115,120,55,'#81c784')}
{_grass(130,'#a5d6a7')}
<rect x="100" y="100" width="60" height="40" fill="#d7ccc8" rx="3"/>
<polygon points="95,100 130,72 165,100" fill="#c62828" opacity=".7"/>
<rect x="120" y="120" width="12" height="20" fill="#5d4037" rx="2"/>
<rect x="105" y="105" width="10" height="8" fill="#e3f2fd" rx="1"/>
{_tree(50,118,'#66bb6a','#5d4037',.8)}{_tree(260,125,'#81c784','#6d4c41',.7)}
<g fill="#fdd835" opacity=".4">{"".join(f'<rect x="{80+i*18}" y="155" width="3" height="15" rx="1"/>' for i in range(8))}</g>
{_kid(200,130,'#8d6e63','#3e2723')}{_butterfly(175,100,'#ff9800')}
</svg>'''

def _scene_sad(idx, title, T):
    """悲伤场景：离别、眼泪"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#cfd8dc"/><stop offset="100%" stop-color="#90a4ae"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_cloud(80,20,1.0,'#b0bec5')}{_cloud(220,25,.8,'#b0bec5')}
<path d="M0,165 Q80,155 160,162 Q240,155 320,165 L320,200 L0,200Z" fill="#a5d6a7" opacity=".3"/>
{_tree(50,130,'#90a4ae','#5d4037',.9)}
<g transform="translate(160,115)">
<rect x="-9" y="2" width="18" height="22" fill="#795548" rx="6"/>
<circle r="12" fill="#ffcc80"/>
<path d="M-10,-4 Q0,-15 10,-4" fill="#3e2723"/>
<circle cx="-4" cy="-1" r="2" fill="#3e2723"/><circle cx="4" cy="-1" r="2" fill="#3e2723"/>
<path d="M-3,5 Q0,2 3,5" stroke="#c62828" stroke-width="1.2" fill="none"/>
<line x1="-6" y1="4" x2="-8" y2="10" stroke="#64b5f6" stroke-width="1.5" opacity=".6"/>
<line x1="6" y1="4" x2="8" y2="10" stroke="#64b5f6" stroke-width="1.5" opacity=".6"/>
</g>
{_kid(250,130,'#5d4037','#3e2723')}
<g opacity=".15" fill="#90a4ae">{"".join(f'<line x1="{30+i*35}" y1="60" x2="{25+i*35}" y2="85" stroke="#90a4ae" stroke-width="1"/>' for i in range(8))}</g>
</svg>'''

def _scene_scholar(idx, title, T):
    """学者场景：书房、吟诗"""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<rect width="320" height="200" fill="#efebe9" rx="8"/>
<rect x="20" y="15" width="280" height="170" fill="#fff8e1" rx="3" stroke="#d7ccc8" stroke-width="1.5"/>
<rect x="40" y="30" width="50" height="65" fill="#8d6e63" rx="2"/>
<g fill="#e3f2fd">{"".join(f'<rect x="{44+i*12}" y="35" width="8" height="55" rx="1" fill="{"#bbdefb" if i%2 else "#e3f2fd"}"/>' for i in range(3))}</g>
<rect x="140" y="80" width="100" height="45" fill="#8d6e63" rx="4"/>
<rect x="135" y="75" width="110" height="8" fill="#6d4c41" rx="3"/>
<rect x="155" y="88" width="40" height="28" fill="#fff9c4" rx="2"/>
<g opacity=".3"><line x1="160" y1="92" x2="190" y2="92" stroke="#3e2723" stroke-width=".8"/>
<line x1="160" y1="97" x2="185" y2="97" stroke="#3e2723" stroke-width=".8"/>
<line x1="160" y1="102" x2="188" y2="102" stroke="#3e2723" stroke-width=".8"/></g>
<rect x="180" y="70" width="3" height="10" fill="#ff8a65" rx="1"/>
<circle cx="181" cy="67" r="4" fill="#ff6e40" opacity=".6"/>
{_tree(270,110,'#66bb6a','#5d4037',.6)}
{_kid(160,120,'#1565c0','#3e2723','book')}
<rect x="20" y="162" width="280" height="23" fill="#bcaaa4" rx="2"/>
</svg>'''

def _scene_generic(idx, title, T):
    """通用场景：抽象装饰 + 标题首字"""
    a, bg, light = T['accent'], T['bg'], T['light']
    char = title[0] if title else '?'
    emojis = ['📖','⚔️','🌸','🏰','🐉','🌙','🔥','💫','🎭','🌊','⛰️','🎪']
    emo = emojis[idx % len(emojis)]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200">
<defs><linearGradient id="g{idx}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{bg}"/><stop offset="100%" stop-color="{light}"/></linearGradient></defs>
<rect width="320" height="200" fill="url(#g{idx})" rx="8"/>
{_cloud(60,25,.7,light)}{_cloud(230,18,.6,light)}
<path d="M0,150 Q40,130 80,145 Q120,120 160,140 Q200,118 240,138 Q280,125 320,142 L320,200 L0,200Z" fill="{a}" opacity=".1"/>
<circle cx="160" cy="100" r="50" fill="{a}" opacity=".06"/>
<text x="160" y="118" text-anchor="middle" font-size="56" fill="{a}" opacity=".2" font-family="serif" font-weight="bold">{char}</text>
<text x="160" y="170" text-anchor="middle" font-size="20" opacity=".4">{emo}</text>
{_butterfly(50,80,a)}{_butterfly(270,70,a)}
<rect x="100" y="178" width="120" height="2" fill="{a}" opacity=".15" rx="1"/>
</svg>'''


# ── 场景分发表 ──
SCENE_BUILDERS = {
    'battle': _scene_battle, 'oath': _scene_oath, 'court': _scene_court,
    'water': _scene_water, 'mountain': _scene_mountain, 'feast': _scene_feast,
    'indoor': _scene_indoor, 'strategy': _scene_strategy, 'myth': _scene_myth,
    'farm': _scene_farm, 'sad': _scene_sad, 'scholar': _scene_scholar,
}


def make_story_svg(index, title, content, theme):
    """根据故事内容自动分类场景，生成儿童风格 SVG 插图"""
    scene_type = classify_scene(title, content)
    builder = SCENE_BUILDERS.get(scene_type, _scene_generic)
    return builder(index, title, theme)


def make_header_svg(num, theme):
    """章节编号横幅 SVG"""
    c = theme['accent']; l = theme['light']; bg = theme['bg']
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 90">
<rect width="320" height="90" fill="{bg}" rx="14"/>
<rect x="0" y="0" width="320" height="90" fill="{c}" rx="14" opacity=".06"/>
<circle cx="45" cy="45" r="30" fill="{l}" opacity=".6"/>
<text x="45" y="54" text-anchor="middle" font-size="28" fill="{c}" font-weight="bold">{num}</text>
<rect x="90" y="30" width="210" height="3" fill="{c}" opacity=".12" rx="1.5"/>
<rect x="90" y="42" width="160" height="3" fill="{c}" opacity=".08" rx="1.5"/>
<g transform="translate(290,18)"><polygon points="0,-12 7,5 -7,5" fill="{c}" opacity=".15"/>
<polygon points="0,12 7,-5 -7,-5" fill="{c}" opacity=".1"/></g>
</svg>'''


def make_cloud_divider():
    """云朵分隔线 SVG"""
    return '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 30">
<g opacity=".25" fill="#90a4ae">
<ellipse cx="80" cy="15" rx="35" ry="12"/><ellipse cx="110" cy="10" rx="25" ry="10"/>
<ellipse cx="60" cy="10" rx="20" ry="9"/>
<ellipse cx="190" cy="15" rx="35" ry="12"/><ellipse cx="220" cy="10" rx="25" ry="10"/>
<ellipse cx="170" cy="10" rx="20" ry="9"/>
</g>
<circle cx="150" cy="15" r="4" fill="#ef9a9a" opacity=".5"/>
<circle cx="150" cy="15" r="2" fill="#c62828" opacity=".4"/>
</svg>'''


# ============================================================
# Markdown 结构化解析
# ============================================================

def extract_title(md):
    """从 MD 提取一级标题"""
    m = re.search(r'^# (.+)', md, re.MULTILINE)
    return m.group(1).strip() if m else ''


# ── 故事引导卡片自动生成 ──
# 常见三国人物别名映射
_HERO_MAP = {
    '刘备': '蜀汉开国皇帝，仁义之君', '关羽': '蜀汉五虎将之首，忠义化身',
    '张飞': '蜀汉猛将，豪爽直率', '诸葛亮': '蜀汉丞相，智慧化身',
    '曹操': '魏国奠基人，乱世枭雄', '孙权': '东吴之主，善于用人',
    '周瑜': '东吴大都督，儒雅名将', '赵云': '蜀汉五虎将，完美武将',
    '吕布': '天下第一猛将，有勇无谋', '董卓': '残暴军阀，祸乱朝纲',
    '袁绍': '四世三公，优柔寡断', '司马懿': '魏国权臣，隐忍大师',
    '貂蝉': '四大美人之一，连环计关键', '马超': '西凉锦马超，勇猛无双',
    '张辽': '魏国名将，威震逍遥津', '黄忠': '蜀汉老将，老当益壮',
    '姜维': '诸葛亮接班人，蜀汉孤臣', '邓艾': '魏国名将，偷渡阴平',
    '司马昭': '司马家二代，野心勃勃', '孙策': '小霸王，东吴奠基人',
    '孙坚': '江东猛虎，孙策之父', '刘禅': '蜀汉后主，扶不起的阿斗',
    '祢衡': '狂士才子，击鼓骂曹', '杨修': '聪明才子，恃才傲物',
    '吕蒙': '东吴名将，士别三日', '蒋干': '曹操谋士，自作聪明',
    '徐庶': '刘备早期谋士，孝子', '王允': '汉朝忠臣，连环计主谋',
    '孟获': '南蛮首领，七擒七纵', '袁术': '四世公子，妄自称帝',
    '陶谦': '徐州牧，三让徐州', '严颜': '巴郡老将，宁死不降',
    '于禁': '魏国名将，水淹七军', '钟会': '魏国将领，野心家',
    '羊祜': '西晋名将，德高望重', '陆抗': '东吴名将，羊祜知己',
    '王濬': '西晋将领，楼船破吴', '张角': '太平道创始人，黄巾起义领袖',
    '何进': '大将军，引狼入室', '陈宫': '智谋之士，忠义不屈',
    '鲁肃': '东吴谋士，忠厚老实', '魏延': '蜀汉将领，脑后有反骨',
    '马谡': '蜀汉将领，纸上谈兵', '石崇': '西晋富豪，奢靡成风',
    '王恺': '西晋富豪，斗富对手',
}

# 通用好奇心钩子模板（按场景类型）
_HOOK_TEMPLATES = {
    'battle': ['这场大战到底谁赢谁输？', '战场上会发生什么意想不到的事？',
              '以少胜多的奇迹是怎么发生的？'],
    'oath':   ['他们为什么要结为兄弟？', '这个誓言改变了他们的命运！',
              '什么样的友情能经得起生死考验？'],
    'court':  ['朝廷里隐藏着什么阴谋？', '皇帝和臣子之间发生了什么？',
              '权力斗争中谁是最后的赢家？'],
    'water':  ['水上会发生什么惊险的故事？', '大江大河见证了怎样的历史？',
              '水战到底怎么打才能赢？'],
    'mountain': ['山林里藏着什么秘密？', '险峻的地形会带来怎样的挑战？',
                '深山老林中发生了什么改变历史的事？'],
    'feast':  ['宴会上会发生什么意想不到的事？', '酒杯背后藏着什么心思？',
              '这顿饭吃得可一点也不简单！'],
    'indoor': ['室内密谈，到底说了什么？', '灯下发生了什么改变命运的事？',
              '秘密对话会改变整个局势吗？'],
    'strategy': ['这个计谋能成功吗？', '谁的脑子更聪明？',
                '聪明人之间的较量，谁笑到最后？'],
    'myth':   ['神话世界里有什么不可思议的事？', '法术和神通真的存在吗？',
              '这个故事会让你大开眼界！'],
    'farm':   ['田园生活背后有什么故事？', '平静的村庄里发生了什么？',
              '最普通的地方，最不平凡的故事！'],
    'sad':    ['这个结局让人忍不住流泪……', '英雄也有无奈的时候……',
              '命运为什么要这样捉弄人？'],
    'scholar': ['读书人有什么了不起的本事？', '诗词歌赋中藏着什么智慧？',
               '文人的力量有时候比刀剑更强！'],
    'generic': ['这个故事会告诉你什么道理？', '接下来会发生什么？',
               '让我们一起走进这个精彩的故事！'],
}

def auto_generate_intro(title, subtitle, content, scene_type='generic'):
    """自动生成故事引导卡片：关键词 + 人物 + 好奇心钩子"""
    import random as _rand
    _rand.seed(hash(title + subtitle))

    # ── 提取关键词（从加粗文字中）──
    bolds = re.findall(r'\*\*(.+?)\*\*', content[:600])
    # 过滤掉过长的和重复的，去除引号
    keywords = [b.strip().strip('"').strip('"').strip('"') for b in bolds if len(b.strip()) <= 8]
    seen = set()
    unique_kw = []
    for k in keywords:
        if k not in seen and k != subtitle:
            seen.add(k)
            unique_kw.append(k)
    keywords = unique_kw[:5]
    # 如果关键词太少，从标题补充
    if len(keywords) < 2:
        for word in re.findall(r'[\u4e00-\u9fff]{2,4}', title):
            if word not in seen:
                keywords.append(word)
                seen.add(word)
                if len(keywords) >= 3:
                    break

    # ── 识别主角 ──
    hero_name = ''
    hero_desc = ''
    for name, desc in _HERO_MAP.items():
        if name in content[:300] or name in subtitle:
            hero_name = name
            hero_desc = desc
            break
    if not hero_name:
        # 尝试从加粗文字中提取人名（2-3字）
        for b in bolds:
            if 2 <= len(b.strip()) <= 3 and re.match(r'^[\u4e00-\u9fff]+$', b.strip()):
                hero_name = b.strip()
                hero_desc = '故事主角'
                break

    # ── 好奇心钩子 ──
    templates = _HOOK_TEMPLATES.get(scene_type, _HOOK_TEMPLATES['generic'])
    hook = _rand.choice(templates)
    emojis = ['🤔', '💡', '🔥', '⚡', '🌟', '🎯', '💫', '🏆']
    emoji = _rand.choice(emojis)

    return {
        'keys': '、'.join(keywords),
        'hero': f'{hero_name}——{hero_desc}' if hero_name else '',
        'hook': hook,
        'emoji': emoji,
    }


def _split_h2_sections(md):
    """按 ## 标题拆分为 [(title, content), ...]"""
    sections = []
    parts = re.split(r'^(## .+)$', md, flags=re.MULTILINE)
    # parts[0] is before first ##, then alternating: title, content, title, content...
    for i in range(1, len(parts), 2):
        title = parts[i].lstrip('#').strip()
        content = parts[i + 1] if i + 1 < len(parts) else ''
        sections.append((title, content))
    return sections


def _extract_stories_from_text(text):
    """从文本中提取 ### 标题的故事（支持两种格式：带冒号和不带冒号）"""
    stories = []
    # 先尝试带冒号格式：### 标题：副标题
    for m in re.finditer(r'### ([^：\n]+)：([^\n]+)\n(.*?)(?=\n### |\n## |\Z)', text, re.DOTALL):
        t = m.group(1).strip()
        s = m.group(2).strip()
        c = m.group(3).strip()
        if '时间线' in t or '总览' in t:
            continue
        stories.append({'t': t, 's': s, 'c': c, 'f': f"{t}：{s}", 'pos': m.start()})
    if stories:
        return stories
    # 不带冒号格式：### 标题（任意内容直到下一个 ### 或 ##）
    for m in re.finditer(r'### ([^\n]+)\n(.*?)(?=\n### |\n## |\Z)', text, re.DOTALL):
        full_title = m.group(1).strip()
        c = m.group(2).strip()
        if '时间线' in full_title or '总览' in full_title or '速记' in full_title:
            continue
        if not c:
            continue
        # 拆分标题和描述（如果有 ——）
        if '——' in full_title:
            t, s = full_title.split('——', 1)
            t, s = t.strip(), s.strip()
        else:
            t, s = full_title, ''
        stories.append({'t': t, 's': s, 'c': c, 'f': full_title, 'pos': m.start()})
    # 按位置排序
    stories.sort(key=lambda x: x.get('pos', 0))
    return stories


def _extract_timeline_from_text(text):
    """从文本中提取时间线表格"""
    tl = re.search(r'### .*时间线\s*\n(\|.*?\n\|[-|\s:]+\n(?:\|.*?\n)+)', text, re.DOTALL)
    return tl.group(1) if tl else ''


def _extract_h3_h4_from_text(text):
    """提取 ### 和 #### 子标题及其内容（用于教育模块）"""
    parts = []
    for m in re.finditer(r'^(#{3,4})\s+(.+?)\n(.*?)(?=^#{2,4}\s|\Z)', text, re.DOTALL | re.MULTILINE):
        level = len(m.group(1))
        title = m.group(2).strip()
        content = m.group(3).strip()
        if '时间线' in title:
            continue
        parts.append({'level': level, 'title': title, 'content': content})
    return parts


def parse_document(md, max_stories=0):
    """
    结构化解析 MD 文档，返回：
    {
      'title': str,
      'profile': str,           # 作品名片内容
      'overview': str,          # 故事时间线/总览
      'stages': [               # 阶段列表
        {'title': str, 'timeline': str, 'stories': [story, ...]},
      ],
      'modules': [              # 教育模块列表
        {'title': str, 'subsections': [{'level': int, 'title': str, 'content': str}]},
      ],
      'appendix': str,          # 完整大事时间线
    }
    """
    doc = {
        'title': extract_title(md),
        'profile': '',
        'overview': '',
        'overview_title': '',
        'stages': [],
        'modules': [],
        'appendix': '',
    }

    sections = _split_h2_sections(md)

    for sec_title, sec_content in sections:
        # ── 作品名片 ──
        if '作品名片' in sec_title or '朝代名片' in sec_title:
            doc['profile'] = sec_content.strip()
        # ── 完整大事时间线（附录）──
        elif '完整' in sec_title and '时间线' in sec_title:
            doc['appendix'] = sec_content.strip()
        # ── 纯时间线表格（内容以表格为主、无多个 ### 子标题、无 #### 子章节）──
        elif ('时间线' in sec_title or '总览' in sec_title or '大事记' in sec_title) \
                and len(re.findall(r'^### ', sec_content, re.MULTILINE)) < 3 \
                and len(re.findall(r'^#### ', sec_content, re.MULTILINE)) == 0:
            doc['overview'] = sec_content.strip()
            doc['overview_title'] = sec_title
        # ── 其他所有章节 → 模块页面（保留原始 ### / #### 层级结构）──
        else:
            subs = _extract_h3_h4_from_text(sec_content)
            if subs or sec_content.strip():
                doc['modules'].append({
                    'title': sec_title,
                    'content': sec_content.strip(),
                    'subsections': subs,
                })

    # 故事数量限制
    if max_stories > 0:
        count = 0
        for stage in doc['stages']:
            keep = []
            for s in stage['stories']:
                if count < max_stories:
                    keep.append(s)
                    count += 1
            stage['stories'] = keep

    return doc


def inline_fmt(t):
    """内联 Markdown → HTML"""
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'\*(.+?)\*', r'<em>\1</em>', t)
    return t


def make_table(rows):
    """Markdown 表格行 → HTML table（外包 table-wrap 支持移动端横向滚动）"""
    if not rows:
        return ''
    h = '<div class="table-wrap"><table><thead><tr>' + ''.join(f'<th>{inline_fmt(c)}</th>' for c in rows[0]) + '</tr></thead><tbody>'
    for r in rows[1:]:
        h += '<tr>' + ''.join(f'<td>{inline_fmt(c)}</td>' for c in r) + '</tr>'
    return h + '</tbody></table></div>'


def story_to_html(text):
    """Markdown → HTML（支持 ### / #### 标题、诗歌块、列表、表格）"""
    lines = text.split('\n')
    out = []
    in_tbl = False
    trows = []
    poem_lines = []  # 收集连续的诗句行
    list_idx = 0     # 列表 emoji 循环计数
    _list_emojis = ['\U0001F343', '\U0001F338', '\U0001F4DA', '\u2B50']  # 🍃🌸📚⭐

    def _flush_poem():
        """将累积的 > 行输出：首行若为加粗标题则单独展示，其余为诗歌块或引用块"""
        nonlocal poem_lines
        if not poem_lines:
            return
        # 检测首行是否为"标题行"（如 **经典名篇：《XXX》**）
        title_line = ''
        body_lines = poem_lines
        if len(poem_lines) >= 2 and '<strong>' in poem_lines[0]:
            title_line = poem_lines[0]
            body_lines = [l for l in poem_lines[1:] if l.strip()]  # 跳过空行

        if len(body_lines) >= 2:
            # 多行 → 诗歌块
            title_html = f'<p class="poem-title">{title_line}</p>' if title_line else ''
            html = ''.join(f'<p>{l}</p>' for l in body_lines)
            out.append(f'<div class="poem-box">{title_html}{html}</div>')
        elif len(body_lines) == 1:
            # 单行 → 引用块（带语义 emoji 前缀）
            q = body_lines[0]
            prefix_emoji = '\U0001F4A1'  # 💡 默认
            if '成语' in q:
                prefix_emoji = '\U0001F4DA'  # 📚
            elif '知识' in q or '小知' in q:
                prefix_emoji = '\u2B50'      # ⭐
            elif '启示' in q or '思考' in q:
                prefix_emoji = '\U0001F4A1'  # 💡
            title_html = f'<p class="poem-title">{title_line}</p>' if title_line else ''
            out.append(f'<blockquote>{title_html}<p>{prefix_emoji} {q}</p></blockquote>')
        elif title_line and not body_lines:
            # 只有标题行，无内容
            out.append(f'<p class="poem-title">{title_line}</p>')
        poem_lines = []

    def _flush_table():
        if trows:
            out.append(make_table(trows))
            trows.clear()

    for line in lines:
        s = line.strip()

        # 空行
        if not s:
            _flush_poem()
            if in_tbl:
                _flush_table()
                in_tbl = False
            continue

        # 表格行
        if s.startswith('|'):
            _flush_poem()
            if '---' in s:
                continue
            in_tbl = True
            trows.append([c.strip() for c in s.strip('|').split('|')])
            continue
        if in_tbl:
            _flush_table()
            in_tbl = False

        # 连续 > 行 → 诗句；单独 > 行 → 引用块
        if s.startswith('>'):
            q = inline_fmt(s.lstrip('> ').strip())
            poem_lines.append(q)
            continue

        # 有内容行 → 先把诗句输出
        _flush_poem()

        # Markdown 标题（### / #### 加锚点 id 供目录跳转）
        hm = re.match(r'^(#{2,4})\s+(.+)$', s)
        if hm:
            level = len(hm.group(1))
            raw_title = hm.group(2).strip()
            title_text = inline_fmt(raw_title)
            if level >= 3:
                anchor = f'h-{abs(hash(raw_title)) % 0xffff:x}'
                out.append(f'<h{level} id="{anchor}">{title_text}</h{level}>')
            else:
                out.append(f'<h{level}>{title_text}</h{level}>')
            continue

        # 列表项（循环使用 🍃🌸📚⭐ 作为列表符）
        lm = re.match(r'^[-*]\s+(.+)$', s)
        if lm:
            emoji = _list_emojis[list_idx % len(_list_emojis)]
            list_idx += 1
            out.append(f'<p class="list-item">{emoji} {inline_fmt(lm.group(1))}</p>')
            continue

        # 单独成行的加粗诗题（如 **《观沧海》**）
        bm = re.match(r'^\*\*(.+)\*\*$', s)
        if bm and '《' in s:
            out.append(f'<h4>{inline_fmt(bm.group(1))}</h4>')
            continue

        out.append(f'<p>{inline_fmt(s)}</p>')

    _flush_poem()
    if in_tbl:
        _flush_table()
    return '\n'.join(out)


# ============================================================
# EPUB 构建
# ============================================================

# ── 语义组件标题 → CSS 类名映射 ──
_COMPONENT_RULES = [
    ('person-card',  ['人物档案', '人物介绍', '诗人档案', '诗人简介', '作者简介']),
    ('info-card',    ['作品名片', '朝代名片', '基本信息', '作品简介', '书籍名片']),
    ('timeline',     ['故事时间线', '时间线', '大事记', '历史时间线', '年表']),
    ('idiom-card',   ['成语积累', '成语', '词汇积累', '词语积累']),
    ('summary-box',  ['知识总结', '总结', '本章小结', '小结', '归纳总结', '知识归纳']),
    ('quote-box',    ['启示', '思考', '读后感', '想一想', '读后思考']),
    ('note-box',     ['小知识', '知识点', '课外知识', '拓展知识', '趣味知识']),
]

def _detect_component_class(h3_title):
    """根据 h3 标题文字检测应该使用哪个语义组件 CSS 类"""
    clean = re.sub(r'[^\u4e00-\u9fffA-Za-z]', '', h3_title)  # 去掉 emoji 和标点
    for css_class, keywords in _COMPONENT_RULES:
        for kw in keywords:
            if kw in clean:
                return css_class
    return 'info-card'  # 默认使用 info-card


def _wrap_info_cards(html_content):
    """将 h3 节包装为语义卡片（根据标题自动检测组件类型）"""
    parts = re.split(r'(<h3[^>]*>.*?</h3>)', html_content)
    result = []
    i = 0
    while i < len(parts):
        if re.match(r'<h3[^>]*>', parts[i]):
            h3_tag = parts[i]
            body = parts[i + 1] if i + 1 < len(parts) else ''
            # 从 h3 标签中提取标题文字
            title_text = re.sub(r'<[^>]+>', '', h3_tag).strip()
            css_class = _detect_component_class(title_text)
            result.append(f'<div class="{css_class}">{h3_tag}{body}</div>')
            i += 2
        else:
            if parts[i].strip():
                result.append(parts[i])
            i += 1
    return '\n'.join(result)


def build_epub(doc, author, output_path, intros=None):
    """构建 EPUB 文件（保持原始 MD 阶段结构）"""
    book_title = doc['title'] or '未命名'
    book = epub.EpubBook()
    uid = hashlib.md5(book_title.encode()).hexdigest()[:12]
    book.set_identifier(uid)
    book.set_title(book_title)
    book.set_language('zh-CN')
    book.add_author(author)

    css = epub.EpubItem(uid='css', file_name='s/c.css',
                        media_type='text/css', content=CSS.encode())
    book.add_item(css)

    # ── 封面（纯文字）──
    cover_xhtml = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="cover">
<h1>{book_title}</h1>
<p class="cover-sub">\U0001F4D6 儿童精选版</p>
<p class="cover-sub">适合小学生的经典读物</p>
<p class="cover-author">{author}</p>
</div></body></html>'''
    cp = epub.EpubHtml(title='封面', file_name='cover.xhtml', lang='zh-CN')
    cp.content = cover_xhtml.encode()
    cp.add_item(css)
    book.add_item(cp)

    # ── 全局故事编号 ──
    story_idx = [0]  # 用列表以便在嵌套函数中修改
    badge_colors = ['#4F7B62', '#6A4A2D', '#D98C2B', '#8B7355', '#5C8A6F', '#B87333', '#7A6A4D']

    def _make_story_page(s):
        """生成一个故事 XHTML 页"""
        i = story_idx[0]
        story_idx[0] += 1
        theme = THEMES[i % len(THEMES)]

        body = story_to_html(s['c'])

        # ── 生成故事引导卡片（优先用JSON，否则自动生成）──
        intro_html = ''
        if intros and i < len(intros):
            it = intros[i]
            tags = ''.join(f'<span class="tag">{k.strip()}</span>' for k in it.get('keys', '').split('、'))
            intro_html = f'''<div class="intro-card">
<div class="intro-label">读前想一想</div>
<div class="intro-keys">🔑 {tags}</div>
<div class="intro-hero">🎭 {it.get("hero", "")}</div>
<div class="intro-hook">{it.get("emoji", "💭")} {it.get("hook", "")}</div>
</div>'''
        else:
            # 自动从故事内容生成引导卡片
            scene = classify_scene(s['t'], s['c'])
            it = auto_generate_intro(s['t'], s['s'], s['c'], scene)
            if it['keys']:
                tags = ''.join(f'<span class="tag">{k.strip()}</span>' for k in it['keys'].split('、'))
                hero_block = f'<div class="intro-hero">🎭 {it["hero"]}</div>' if it['hero'] else ''
                intro_html = f'''<div class="intro-card">
<div class="intro-label">读前想一想</div>
<div class="intro-keys">🔑 {tags}</div>
{hero_block}
<div class="intro-hook">{it["emoji"]} {it["hook"]}</div>
</div>'''

        ch = epub.EpubHtml(title=f'{i + 1}. {s["t"]}', file_name=f'ch{i}.xhtml', lang='zh-CN')
        ch.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<h2>第 {i + 1} 个故事</h2>
<h3>📌 {s["f"]}</h3>
{intro_html}
{body}
<div class="ch-end">✦ ✦ ✦</div>
</body></html>'''.encode()
        ch.add_item(css)
        book.add_item(ch)
        return ch, epub.Link(f'ch{i}.xhtml', f'{i + 1}. {s["t"]}', f'ch{i}')

    def _make_stage_page(stage, stage_num):
        """生成阶段分隔页（标题 + 时间线表格）"""
        tl_html = ''
        if stage['timeline']:
            rows = [r.strip('|').split('|') for r in stage['timeline'].strip().split('\n') if '---' not in r]
            tl_html = make_table(rows)
        fn = f'stage{stage_num}.xhtml'
        sp = epub.EpubHtml(title=f'📖 {stage["title"]}', file_name=fn, lang='zh-CN')
        sp.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="stage-page">
<h1>{stage["title"]}</h1>
<p class="stage-sub">共 {len(stage["stories"])} 个故事</p>
<div class="stage-timeline">
<h3>📅 本阶段时间线</h3>
{tl_html}
</div>
</div></body></html>'''.encode()
        sp.add_item(css)
        book.add_item(sp)
        return sp, epub.Link(fn, f'📖 {stage["title"]}', f'stage{stage_num}')

    def _make_module_page(mod, mod_num):
        """生成模块页面（保留原始 ### / #### 层级结构，h3 节自动包装为卡片）"""
        fn = f'mod{mod_num}.xhtml'
        raw_html = story_to_html(mod.get('content', ''))
        content_html = _wrap_info_cards(raw_html)

        mp = epub.EpubHtml(title=mod["title"], file_name=fn, lang='zh-CN')
        mp.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="module-page">
<h2>{mod["title"]}</h2>
{content_html}
</div></body></html>'''.encode()
        mp.add_item(css)
        book.add_item(mp)
        return mp, epub.Link(fn, mod["title"], f'mod{mod_num}')

    # ── 构建目录页 + spine ──
    spine = ['nav', cp]
    toc = []  # 用于 NCX 导航

    # 先构建所有章节，收集目录信息
    all_pages = []  # [(xhtml_item, toc_entry, type)]  type: 'stage','story','module','appendix'

    # 作品名片
    if doc['profile']:
        pf = epub.EpubHtml(title='\U0001F4D8 作品名片', file_name='profile.xhtml', lang='zh-CN')
        pf.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="module-page"><h2>\U0001F4D8 作品名片</h2>
{_wrap_info_cards(story_to_html(doc["profile"]))}
</div></body></html>'''.encode()
        pf.add_item(css)
        book.add_item(pf)
        all_pages.append((pf, epub.Link('profile.xhtml', '\U0001F4D8 作品名片', 'profile'), 'module'))

    # 故事时间线/总览
    if doc['overview']:
        ov_title = doc.get('overview_title', '') or '故事时间线'
        ov_display = f'📅 {ov_title}'
        ov = epub.EpubHtml(title=ov_display, file_name='overview.xhtml', lang='zh-CN')
        ov.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="module-page"><h2>{ov_display}</h2>
{story_to_html(doc["overview"])}
</div></body></html>'''.encode()
        ov.add_item(css)
        book.add_item(ov)
        all_pages.append((ov, epub.Link('overview.xhtml', ov_display, 'overview'), 'module'))

    # 阶段 + 故事
    for si, stage in enumerate(doc['stages']):
        sp_item, sp_link = _make_stage_page(stage, si)
        all_pages.append((sp_item, sp_link, 'stage'))
        for s in stage['stories']:
            ch_item, ch_link = _make_story_page(s)
            all_pages.append((ch_item, ch_link, 'story'))

    # 教育模块
    for mi, mod in enumerate(doc['modules']):
        mp_item, mp_link = _make_module_page(mod, mi)
        all_pages.append((mp_item, mp_link, 'module'))

    # 附录（完整大事时间线）
    if doc['appendix']:
        tl_rows = [r.strip('|').split('|') for r in doc['appendix'].strip().split('\n') if '---' not in r]
        ap = epub.EpubHtml(title='📅 完整时间线', file_name='appendix.xhtml', lang='zh-CN')
        ap.content = f'''<html xmlns="http://www.w3.org/1999/xhtml"><head>
<link rel="stylesheet" href="s/c.css"/></head><body>
<div class="module-page"><h2>📅 完整大事时间线</h2>
{make_table(tl_rows)}
</div></body></html>'''.encode()
        ap.add_item(css)
        book.add_item(ap)
        all_pages.append((ap, epub.Link('appendix.xhtml', '📅 完整时间线', 'appendix'), 'module'))

    # ── 构建可视化目录页（树形结构，展示到最后一层）──
    def _build_toc_tree(content, link_href):
        """从模块内容中提取 ###/#### 层级，构建树形目录 HTML（含父子关系）"""
        # 1. 解析为树结构: children = [(title, [sub_children]), ...]
        root_children = []
        cur_h3 = None  # (title, [####_children])

        for m in re.finditer(r'^(#{3,4})\s+(.+)$', content, re.MULTILINE):
            level = len(m.group(1))
            raw = m.group(2).strip()
            if level == 3:
                if cur_h3:
                    root_children.append(cur_h3)
                cur_h3 = (raw, [])
            elif level == 4:
                if cur_h3:
                    cur_h3[1].append((raw, []))
                else:
                    root_children.append((raw, []))
        if cur_h3:
            root_children.append(cur_h3)

        # 2. 过滤时间线表格章节（不过滤"总览"类内容章节）
        def _skip(title):
            return '时间线' in title or '速记' in title

        filtered = [(t, ch) for t, ch in root_children if not _skip(t)]

        if not filtered:
            return ''

        # 3. 渲染树形 HTML
        html_parts = ['<div class="toc-tree">']

        for h3_idx, (h3_title, h3_children) in enumerate(filtered):
            h3_anchor = f'h-{abs(hash(h3_title)) % 0xffff:x}'
            h3_is_last = (h3_idx == len(filtered) - 1)
            h3_icon = '└─' if h3_is_last else '├─'
            html_parts.append(
                f'<a class="toc-tree-node toc-tree-l3" href="{link_href}#{h3_anchor}">'
                f'<span class="toc-tree-icon">{h3_icon}</span>{h3_title}</a>'
            )

            # 渲染 #### 子节点
            for h4_idx, (h4_title, _) in enumerate(h3_children):
                h4_anchor = f'h-{abs(hash(h4_title)) % 0xffff:x}'
                h4_is_last = (h4_idx == len(h3_children) - 1)
                h4_icon = '└─' if h4_is_last else '├─'
                # 如果父级 h3 不是最后一个，子项需要加竖线前缀
                prefix = '│&nbsp;' if not h3_is_last else '&nbsp;&nbsp;'
                html_parts.append(
                    f'<a class="toc-tree-node toc-tree-l4" href="{link_href}#{h4_anchor}">'
                    f'<span class="toc-tree-icon">{prefix}{h4_icon}</span>{h4_title}</a>'
                )

        html_parts.append('</div>')
        return '\n'.join(html_parts)

    toc_x = '<html xmlns="http://www.w3.org/1999/xhtml"><head><link rel="stylesheet" href="s/c.css"/></head><body><div class="toc-page"><h2>📚 目 录</h2>'
    for item, link, ptype in all_pages:
        if ptype == 'stage':
            toc_x += f'<div class="toc-stage-title">📖 {link.title}</div>'
        elif ptype == 'story':
            # 从 link title 提取编号
            parts = link.title.split('. ', 1)
            num = parts[0] if len(parts) > 1 else ''
            name = parts[1] if len(parts) > 1 else link.title
            bc = badge_colors[int(num) % len(badge_colors)] if num.isdigit() else '#4F7B62'
            toc_x += f'''<div class="toc-card" style="border-color:{bc}20">
<a class="toc-link" href="{link.href}">
<div class="toc-badge" style="background:{bc}">{num}</div>
<div class="toc-text"><div class="t1">{name}</div></div>
</a></div>'''
        elif ptype == 'module':
            # 模块标题（## 级）
            toc_x += f'<a class="toc-tree-node toc-tree-l2" href="{link.href}"><span class="toc-tree-icon">📖</span>{link.title}</a>'
            # 提取该模块内容中的 ### / #### 标题，构建子树
            mod_data = next((m for m in doc['modules'] if m['title'] == link.title), None)
            if mod_data:
                content = mod_data.get('content', '')
                toc_x += _build_toc_tree(content, link.href)
    toc_x += '</div></body></html>'
    tp = epub.EpubHtml(title='📚 目录', file_name='toc.xhtml', lang='zh-CN')
    tp.content = toc_x.encode()
    tp.add_item(css)
    book.add_item(tp)

    # ── 构建嵌套 NCX/Nav TOC（读书软件识别的层级目录）──
    def _build_ncx_children(content, link_href):
        """从模块内容提取 ###/#### 层级，返回嵌套 epub.Link 列表"""
        # 解析为树结构
        root_children = []
        cur_h3 = None
        for m in re.finditer(r'^(#{3,4})\s+(.+)$', content, re.MULTILINE):
            level = len(m.group(1))
            raw = m.group(2).strip()
            if level == 3:
                if cur_h3:
                    root_children.append(cur_h3)
                cur_h3 = (raw, [])
            elif level == 4:
                if cur_h3:
                    cur_h3[1].append((raw, []))
                else:
                    root_children.append((raw, []))
        if cur_h3:
            root_children.append(cur_h3)

        def _skip(title):
            return '时间线' in title or '速记' in title

        ncx_children = []
        for h3_title, h3_children in root_children:
            if _skip(h3_title):
                continue
            h3_anchor = f'h-{abs(hash(h3_title)) % 0xffff:x}'
            h3_href = f'{link_href}#{h3_anchor}'
            h3_uid = h3_anchor

            if h3_children:
                # 有 #### 子节点 → 嵌套元组
                h4_links = []
                for h4_title, _ in h3_children:
                    h4_anchor = f'h-{abs(hash(h4_title)) % 0xffff:x}'
                    h4_href = f'{link_href}#{h4_anchor}'
                    h4_links.append(epub.Link(h4_href, h4_title, h4_anchor))
                ncx_children.append(
                    (epub.Link(h3_href, h3_title, h3_uid), h4_links)
                )
            else:
                ncx_children.append(epub.Link(h3_href, h3_title, h3_uid))

        return ncx_children

    # 组装 spine 和嵌套 toc
    spine.append(tp)
    for item, link, ptype in all_pages:
        spine.append(item)

        if ptype == 'module':
            # 检查是否有子标题可嵌套
            mod_data = next((m for m in doc['modules'] if m['title'] == link.title), None)
            if mod_data:
                children = _build_ncx_children(mod_data.get('content', ''), link.href)
                if children:
                    # 嵌套：(模块链接, [子标题链接列表])
                    toc.append((link, children))
                    continue
        # 无子标题或非模块 → 平铺条目
        toc.append(link)

    book.toc = toc
    book.spine = spine

    # ── 强制单栏/单页显示（防止阅读器双页跨页）──
    # EPUB3 property 格式（不是 name/content）
    book.add_metadata(None, 'meta', 'reflowable', {'property': 'rendition:layout'})
    book.add_metadata(None, 'meta', 'none', {'property': 'rendition:spread'})
    book.add_metadata(None, 'meta', 'auto', {'property': 'rendition:orientation'})

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    epub.write_epub(output_path, book, {})
    sz = os.path.getsize(output_path) / 1024
    total_stories = story_idx[0]
    print(f"✅ 生成完成: {output_path}")
    print(f"   📖 {total_stories} 个故事 | 📚 {len(doc['stages'])} 个阶段 | 📏 {sz:.1f} KB")


# ============================================================
# CLI
# ============================================================

def main():
    parser = argparse.ArgumentParser(description='Markdown → EPUB 转换工具（儿童优化版）')
    parser.add_argument('-i', '--input', required=True, help='输入 Markdown 文件路径')
    parser.add_argument('-o', '--output', help='输出 EPUB 文件路径（默认与 MD 同目录）')
    parser.add_argument('-t', '--title', help='书名（默认从 MD # 标题提取）')
    parser.add_argument('-a', '--author', default='AI 编著', help='作者')
    parser.add_argument('-n', '--stories', type=int, default=0, help='最多取N个故事（0=全部）')
    parser.add_argument('--intro', help='故事引导卡片 JSON 文件路径')

    args = parser.parse_args()

    # 读取 MD
    if not os.path.exists(args.input):
        print(f"❌ 文件不存在: {args.input}")
        sys.exit(1)
    with open(args.input, 'r', encoding='utf-8') as f:
        md = f.read()

    # 书名
    title = args.title or extract_title(md) or os.path.basename(args.input).replace('.md', '')

    # 输出路径
    if args.output:
        out = args.output
    else:
        base = os.path.splitext(args.input)[0]
        out = base.replace('核心知识', '').replace('（小学生版）', '') + '（儿童版）.epub'

    # 结构化解析
    doc = parse_document(md, max_stories=args.stories)

    # 覆盖标题
    if title:
        doc['title'] = title

    # 引导卡片
    intros = None
    if args.intro and os.path.exists(args.intro):
        with open(args.intro, 'r', encoding='utf-8') as f:
            intros = json.load(f)

    total_stories = sum(len(s['stories']) for s in doc['stages'])

    print(f"📖 MD → EPUB 转换")
    print(f"{'=' * 45}")
    print(f"📝 书名: {doc['title']}")
    print(f"📄 来源: {args.input}")
    print(f"📚 阶段数: {len(doc['stages'])} | 故事数: {total_stories} | 教育模块: {len(doc['modules'])}")
    for si, stage in enumerate(doc['stages']):
        print(f"   📖 {stage['title']}（{len(stage['stories'])} 个故事）")
        for i, s in enumerate(stage['stories'], 1):
            print(f"      {i}. {s['f']}")
    for mod in doc['modules']:
        print(f"   📚 {mod['title']}")
    print()

    build_epub(doc, args.author, out, intros)


if __name__ == '__main__':
    main()
