"""
作业单 PDF 生成服务
用于拍照批改场景：生成可打印的作业单 PDF（含二维码、题号、答题区域）
"""
import io
import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional

import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, PageBreak
)
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# 尝试注册中文字体
FONT_NAME = "Helvetica"  # 默认
FONT_NAME_BOLD = "Helvetica-Bold"

# 尝试加载中文字体
FONT_PATHS = [
    "/System/Library/Fonts/PingFang.ttc",           # macOS
    "/System/Library/Fonts/STHeiti Light.ttc",       # macOS 备选
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", # Linux
    "C:/Windows/Fonts/msyh.ttc",                     # Windows
]

for fp in FONT_PATHS:
    if os.path.exists(fp):
        try:
            pdfmetrics.registerFont(TTFont("ChineseFont", fp, subfontIndex=0))
            FONT_NAME = "ChineseFont"
            FONT_NAME_BOLD = "ChineseFont"
            break
        except Exception:
            continue


# 输出目录
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "uploads")
SHEETS_DIR = os.path.join(UPLOAD_DIR, "sheets")


def generate_qr_image(data: str, size: int = 80) -> io.BytesIO:
    """生成二维码图片，返回 BytesIO"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=1,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _render_choice_options(options: List[str]) -> str:
    """渲染选择题选项为文本"""
    labels = ["A", "B", "C", "D", "E", "F"]
    parts = []
    for i, opt in enumerate(options):
        if i < len(labels):
            parts.append(f"  {labels[i]}. {opt}  ")
    return "    ".join(parts)


def _render_answer_circles() -> str:
    """渲染选择题答题圈"""
    return "○ A    ○ B    ○ C    ○ D"


def _render_fill_blank() -> str:
    """渲染填空题答题区"""
    return "答：________________________"


def generate_assignment_sheet(
    assignment_id: str,
    title: str,
    class_name: str = "",
    subject: str = "",
    due_time: Optional[str] = None,
    questions: List[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    生成作业单 PDF

    Args:
        assignment_id: 作业ID
        title: 作业标题
        class_name: 班级名称
        subject: 学科
        due_time: 截止时间
        questions: 题目列表，每项包含:
            {
                "question_id": "xxx",
                "order": 1,
                "question_type": "choice" | "fill_blank",
                "content": {"text": "题干", "options": ["A", "B", "C", "D"]},
                "score": 5,
            }

    Returns:
        {"pdf_path": "...", "qr_data": "...", "layout": [...], "page_count": N}
    """
    if questions is None:
        questions = []

    os.makedirs(SHEETS_DIR, exist_ok=True)

    # 二维码数据
    qr_data = json.dumps({"assignment_id": assignment_id, "ts": int(datetime.utcnow().timestamp())})
    qr_buf = generate_qr_image(qr_data)

    # PDF 文件路径
    filename = f"sheet_{assignment_id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.pdf"
    pdf_path = os.path.join(SHEETS_DIR, filename)

    # 样式
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SheetTitle",
        parent=styles["Title"],
        fontName=FONT_NAME_BOLD,
        fontSize=18,
        spaceAfter=6*mm,
        alignment=TA_CENTER,
    )
    header_style = ParagraphStyle(
        "SheetHeader",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=11,
        spaceAfter=2*mm,
    )
    question_style = ParagraphStyle(
        "Question",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=12,
        spaceAfter=2*mm,
        leading=18,
    )
    option_style = ParagraphStyle(
        "Option",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=11,
        leftIndent=10*mm,
        spaceAfter=1*mm,
    )
    answer_style = ParagraphStyle(
        "Answer",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=11,
        leftIndent=10*mm,
        spaceAfter=4*mm,
        textColor=colors.gray,
    )
    score_style = ParagraphStyle(
        "Score",
        parent=styles["Normal"],
        fontName=FONT_NAME,
        fontSize=10,
        textColor=colors.gray,
    )

    # 构建 PDF 内容
    story = []

    # 标题
    story.append(Paragraph(title, title_style))

    # 头部信息 + 二维码
    header_text = f"班级：{class_name}    姓名：_______________    日期：_______________"
    if due_time:
        header_text += f"    截止：{due_time[:10]}"
    story.append(Paragraph(header_text, header_style))
    story.append(Spacer(1, 3*mm))

    # 二维码放在右上角（用表格实现）
    qr_img = RLImage(qr_buf, width=25*mm, height=25*mm)
    qr_table = Table(
        [[Paragraph("", header_style), qr_img]],
        colWidths=[130*mm, 30*mm],
        rowHeights=[25*mm],
    )
    qr_table.setStyle(TableStyle([
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(qr_table)
    story.append(Spacer(1, 5*mm))

    # 分隔线
    story.append(Paragraph("_" * 80, header_style))
    story.append(Spacer(1, 3*mm))

    # 布局信息（记录每题位置，用于 OCR 定位）
    layout_info = []

    # 题目
    current_y = 60*mm  # 大致起始 Y 坐标
    for q in questions:
        q_order = q.get("order", 1)
        q_type = q.get("question_type", "fill_blank")
        q_content = q.get("content", {})
        q_text = q_content.get("text", "")
        q_score = q.get("score", 5)
        q_id = q.get("question_id", "")

        # 题号 + 题干 + 分值
        q_line = f"<b>{q_order}.</b> {q_text} <font color='gray'>（{q_score}分）</font>"
        story.append(Paragraph(q_line, question_style))
        current_y += 8*mm

        if q_type == "choice":
            # 选项
            options = q_content.get("options", [])
            if options:
                opt_text = _render_choice_options(options)
                story.append(Paragraph(opt_text, option_style))
                current_y += 5*mm
            # 答题圈
            story.append(Paragraph(_render_answer_circles(), answer_style))
            current_y += 6*mm
        else:
            # 填空题答题区
            story.append(Paragraph(_render_fill_blank(), answer_style))
            current_y += 6*mm

        # 记录布局
        layout_info.append({
            "question_id": q_id,
            "order": q_order,
            "question_type": q_type,
            "score": q_score,
            "approx_y_mm": current_y,  # 近似 Y 坐标
        })

    # 底部提示
    story.append(Spacer(1, 10*mm))
    story.append(Paragraph("— 请认真作答，完成后拍照上传 —", ParagraphStyle(
        "Footer", parent=styles["Normal"], fontName=FONT_NAME, fontSize=10,
        alignment=TA_CENTER, textColor=colors.gray,
    )))

    # 生成 PDF
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=20*mm,
        rightMargin=20*mm,
        topMargin=15*mm,
        bottomMargin=15*mm,
    )
    doc.build(story)

    return {
        "pdf_path": pdf_path,
        "qr_data": qr_data,
        "layout": layout_info,
        "page_count": 1,  # 简单起见，先假设 1 页
        "filename": filename,
    }
