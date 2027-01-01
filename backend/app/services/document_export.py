"""
Document Export Service
文档导出服务 - 支持Word和PDF导出
"""
import io
import re
from typing import Optional
from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


class DocumentExportService:
    """文档导出服务"""
    
    def export_to_word(self, content: str, title: str = "导出内容") -> bytes:
        """
        导出内容为Word文档
        
        Args:
            content: 要导出的内容（支持Markdown格式）
            title: 文档标题
            
        Returns:
            Word文档的字节内容
        """
        doc = Document()
        
        # 设置文档标题
        title_para = doc.add_heading(title, level=0)
        title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # 处理内容
        lines = content.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            if not line:
                i += 1
                continue
            
            # 处理标题
            if line.startswith('### '):
                doc.add_heading(line[4:], level=3)
            elif line.startswith('## '):
                doc.add_heading(line[3:], level=2)
            elif line.startswith('# '):
                doc.add_heading(line[2:], level=1)
            
            # 处理表格
            elif line.startswith('|') and '|' in line[1:]:
                # 收集表格内容
                table_lines = []
                while i < len(lines) and lines[i].strip().startswith('|'):
                    table_lines.append(lines[i].strip())
                    i += 1
                i -= 1  # 回退一行
                
                # 解析表格
                table_data = []
                for tl in table_lines:
                    # 跳过分隔行
                    if re.match(r'^\|[\s\-:|]+\|$', tl):
                        continue
                    cells = [c.strip() for c in tl.split('|')[1:-1]]
                    if cells:
                        table_data.append(cells)
                
                if table_data:
                    # 创建表格
                    num_cols = len(table_data[0])
                    table = doc.add_table(rows=len(table_data), cols=num_cols)
                    table.style = 'Table Grid'
                    
                    for row_idx, row_data in enumerate(table_data):
                        for col_idx, cell_text in enumerate(row_data):
                            if col_idx < num_cols:
                                table.rows[row_idx].cells[col_idx].text = cell_text
                    
                    doc.add_paragraph()  # 表格后添加空行
            
            # 处理列表
            elif line.startswith('- ') or line.startswith('* '):
                para = doc.add_paragraph(line[2:], style='List Bullet')
            elif re.match(r'^\d+\. ', line):
                text = re.sub(r'^\d+\. ', '', line)
                para = doc.add_paragraph(text, style='List Number')
            
            # 普通段落
            else:
                # 处理粗体和斜体
                para = doc.add_paragraph()
                self._add_formatted_text(para, line)
            
            i += 1
        
        # 导出为字节
        buffer = io.BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        return buffer.getvalue()
    
    def export_to_pdf(self, content: str, title: str = "导出内容") -> bytes:
        """
        导出内容为PDF文档
        
        Args:
            content: 要导出的内容（支持Markdown格式）
            title: 文档标题
            
        Returns:
            PDF文档的字节内容
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=Cm(2),
            leftMargin=Cm(2),
            topMargin=Cm(2),
            bottomMargin=Cm(2)
        )
        
        # 创建样式
        styles = getSampleStyleSheet()
        
        # 添加中文支持
        try:
            # 尝试注册中文字体
            pdfmetrics.registerFont(TTFont('SimHei', '/System/Library/Fonts/STHeiti Light.ttc'))
            chinese_font = 'SimHei'
        except:
            try:
                pdfmetrics.registerFont(TTFont('SimHei', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
                chinese_font = 'SimHei'
            except:
                chinese_font = 'Helvetica'
        
        # 自定义样式
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontName=chinese_font,
            fontSize=18,
            spaceAfter=20,
            alignment=1  # 居中
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontName=chinese_font,
            fontSize=14,
            spaceBefore=12,
            spaceAfter=6
        )
        
        body_style = ParagraphStyle(
            'CustomBody',
            parent=styles['Normal'],
            fontName=chinese_font,
            fontSize=11,
            spaceBefore=6,
            spaceAfter=6
        )
        
        # 构建文档内容
        story = []
        
        # 添加标题
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 12))
        
        # 处理内容
        lines = content.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            if not line:
                i += 1
                continue
            
            # 处理标题
            if line.startswith('### '):
                story.append(Paragraph(f"<b>{line[4:]}</b>", body_style))
            elif line.startswith('## '):
                story.append(Paragraph(line[3:], heading_style))
            elif line.startswith('# '):
                story.append(Paragraph(line[2:], heading_style))
            
            # 处理表格
            elif line.startswith('|') and '|' in line[1:]:
                # 收集表格内容
                table_lines = []
                while i < len(lines) and lines[i].strip().startswith('|'):
                    table_lines.append(lines[i].strip())
                    i += 1
                i -= 1
                
                # 解析表格
                table_data = []
                for tl in table_lines:
                    if re.match(r'^\|[\s\-:|]+\|$', tl):
                        continue
                    cells = [c.strip() for c in tl.split('|')[1:-1]]
                    if cells:
                        table_data.append(cells)
                
                if table_data:
                    # 创建表格
                    num_cols = len(table_data[0])
                    t = Table(table_data, num_cols * [2.5*cm])
                    t.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTSIZE', (0, 0), (-1, -1), 9),
                        ('FONTNAME', (0, 0), (-1, -1), chinese_font),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ]))
                    story.append(t)
                    story.append(Spacer(1, 12))
            
            # 处理列表
            elif line.startswith('- ') or line.startswith('* '):
                story.append(Paragraph(f"• {line[2:]}", body_style))
            elif re.match(r'^\d+\. ', line):
                text = re.sub(r'^\d+\. ', '', line)
                story.append(Paragraph(f"  {text}", body_style))
            
            # 普通段落
            else:
                # 处理Markdown格式
                text = line
                text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
                text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text)
                story.append(Paragraph(text, body_style))
            
            i += 1
        
        # 生成PDF
        doc.build(story)
        buffer.seek(0)
        return buffer.getvalue()
    
    def _add_formatted_text(self, para, text: str):
        """添加带格式的文本到段落"""
        # 简单处理粗体和斜体
        # 实际实现可以更复杂
        import re
        
        # 处理 **粗体**
        parts = re.split(r'(\*\*[^*]+\*\*)', text)
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                run = para.add_run(part[2:-2])
                run.bold = True
            else:
                para.add_run(part)
