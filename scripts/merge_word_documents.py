#!/usr/bin/env python3
"""
合并多个Word文档为一个文件
直接物理合并文件，保持原文档内容完全不变
只在每个文档前添加标题（使用原文件名）
"""

import os
import copy
import zipfile
import shutil
import io
import re
from pathlib import Path
from lxml import etree
from docx import Document


# Word XML命名空间
NAMESPACES = {
    'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'pic': 'http://schemas.openxmlformats.org/drawingml/2006/picture',
    'rels': 'http://schemas.openxmlformats.org/package/2006/relationships',
}


def merge_word_documents(input_dir: str, output_file: str):
    """
    合并指定目录下的所有Word文档
    直接复制XML内容，保持原文档格式完全不变
    """
    input_path = Path(input_dir)
    
    # 获取所有.docx文件并排序
    docx_files = sorted(input_path.glob("*.docx"))
    
    if not docx_files:
        print(f"目录 {input_dir} 下没有找到Word文件")
        return
    
    print(f"找到 {len(docx_files)} 个Word文件:")
    for f in docx_files:
        print(f"  - {f.name}")
    
    # 创建临时目录
    temp_dir = Path("/tmp/merge_word_temp")
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True)
    
    # 解压第一个文档作为基础
    first_file = docx_files[0]
    first_dir = temp_dir / "doc_0"
    
    print(f"\n解压第一个文档: {first_file.name}")
    with zipfile.ZipFile(first_file, 'r') as z:
        z.extractall(first_dir)
    
    # 读取第一个文档的document.xml
    doc_path = first_dir / "word" / "document.xml"
    tree = etree.parse(str(doc_path))
    root = tree.getroot()
    body = root.find('.//w:body', NAMESPACES)
    
    # 在开头插入标题（不修改原文档内容）
    _insert_title_before(body, 0, first_file.stem)
    
    # 收集图片和关系计数器
    media_dir = first_dir / "word" / "media"
    if not media_dir.exists():
        media_dir.mkdir(parents=True)
    
    image_counter = len(list(media_dir.glob("*"))) if media_dir.exists() else 0
    rels_counter = _get_max_rel_id(first_dir / "word" / "_rels" / "document.xml.rels")
    
    # 处理剩余文档
    for idx, docx_file in enumerate(docx_files[1:], 1):
        print(f"\n正在处理: {docx_file.name}")
        
        try:
            # 解压当前文档
            current_dir = temp_dir / f"doc_{idx}"
            with zipfile.ZipFile(docx_file, 'r') as z:
                z.extractall(current_dir)
            
            # 读取当前文档的关系文件
            current_rels_path = current_dir / "word" / "_rels" / "document.xml.rels"
            current_rels = {}
            if current_rels_path.exists():
                current_rels_tree = etree.parse(str(current_rels_path))
                for rel in current_rels_tree.getroot():
                    rel_id = rel.get('Id')
                    rel_type = rel.get('Type')
                    rel_target = rel.get('Target')
                    current_rels[rel_id] = {'type': rel_type, 'target': rel_target}
            
            # ID映射：旧关系ID -> 新关系ID
            id_mapping = {}
            
            # 复制图片文件到主文档的media目录
            current_media_dir = current_dir / "word" / "media"
            if current_media_dir.exists():
                for img_file in sorted(current_media_dir.iterdir()):
                    image_counter += 1
                    new_name = f"image{image_counter}{img_file.suffix}"
                    shutil.copy(img_file, media_dir / new_name)
            
            # 读取当前文档的document.xml
            current_doc_path = current_dir / "word" / "document.xml"
            current_tree = etree.parse(str(current_doc_path))
            current_root = current_tree.getroot()
            current_body = current_root.find('.//w:body', NAMESPACES)
            
            # 添加分页符
            _add_page_break(body)
            
            # 添加标题
            _add_title(body, docx_file.stem)
            
            # 复制当前文档的所有body内容
            main_rels_path = first_dir / "word" / "_rels" / "document.xml.rels"
            elements_added = 0
            
            for child in current_body:
                tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                
                # 跳过节属性
                if tag == 'sectPr':
                    continue
                
                # 深度复制元素（保持原文档格式）
                new_element = copy.deepcopy(child)
                
                # 处理图片引用 - 更新关系ID
                for blip in new_element.findall('.//a:blip', NAMESPACES):
                    r_embed = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
                    old_embed = blip.get(r_embed)
                    
                    if old_embed and old_embed in current_rels:
                        rel_info = current_rels[old_embed]
                        
                        if 'image' in rel_info['type']:
                            # 如果这个ID还没有映射，创建新的
                            if old_embed not in id_mapping:
                                rels_counter += 1
                                new_rel_id = f"rId{rels_counter}"
                                id_mapping[old_embed] = new_rel_id
                                
                                # 添加关系到主文档
                                # 找到对应的图片文件
                                old_target = rel_info['target']
                                old_img_name = old_target.split('/')[-1]
                                
                                # 在已复制的图片中找到对应的（按顺序）
                                copied_images = sorted(media_dir.glob("*.png"))
                                if copied_images:
                                    new_img_name = copied_images[-1].name  # 最后复制的图片
                                
                                _add_relationship(
                                    main_rels_path,
                                    new_rel_id,
                                    f"media/{old_img_name}",
                                    rel_info['type']
                                )
                            
                            # 更新图片引用
                            blip.set(r_embed, id_mapping[old_embed])
                
                body.append(new_element)
                elements_added += 1
            
            print(f"    添加了 {elements_added} 个元素")
            
        except Exception as e:
            print(f"  错误: 无法处理文件 - {e}")
            import traceback
            traceback.print_exc()
            continue
    
    # 保存修改后的document.xml
    tree.write(str(doc_path), xml_declaration=True, encoding='UTF-8', standalone=True)
    
    # 重新打包为docx
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for file_path in first_dir.rglob('*'):
            if file_path.is_file():
                arcname = file_path.relative_to(first_dir)
                z.write(file_path, arcname)
    
    # 清理临时目录
    shutil.rmtree(temp_dir)
    
    print(f"\n✅ 合并完成!")
    print(f"   输出文件: {output_path}")
    print(f"   文件大小: {output_path.stat().st_size / 1024:.1f} KB")
    
    # 验证输出
    verify_doc = Document(str(output_path))
    print(f"   验证 - 段落数: {len(verify_doc.paragraphs)}, 表格数: {len(verify_doc.tables)}")
    image_count = sum(1 for rel in verify_doc.part.rels.values() if 'image' in rel.reltype)
    print(f"   验证 - 图片数: {image_count}")


def _insert_title_before(body, position, title_text):
    """在指定位置前插入标题（用于第一个文档）"""
    # 创建标题段落
    title_para = etree.Element('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
    
    # 段落属性 - 居中
    pPr = etree.SubElement(title_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr')
    jc = etree.SubElement(pPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}jc')
    jc.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', 'center')
    
    # 运行
    r = etree.SubElement(title_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r')
    
    # 运行属性 - 加粗、大号、蓝色
    rPr = etree.SubElement(r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rPr')
    sz = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}sz')
    sz.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '36')
    szCs = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}szCs')
    szCs.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '36')
    color = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}color')
    color.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '00529B')
    etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}b')
    
    # 文本
    t = etree.SubElement(r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')
    t.text = title_text
    
    # 插入标题
    body.insert(position, title_para)
    
    # 插入分隔线
    sep_para = etree.Element('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
    sep_r = etree.SubElement(sep_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r')
    sep_t = etree.SubElement(sep_r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')
    sep_t.text = "—" * 30
    body.insert(position + 1, sep_para)


def _add_title(body, title_text):
    """在body末尾添加标题（用于后续文档）"""
    # 创建标题段落
    title_para = etree.SubElement(body, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
    
    # 段落属性 - 居中
    pPr = etree.SubElement(title_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}pPr')
    jc = etree.SubElement(pPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}jc')
    jc.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', 'center')
    
    # 运行
    r = etree.SubElement(title_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r')
    
    # 运行属性
    rPr = etree.SubElement(r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rPr')
    sz = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}sz')
    sz.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '36')
    szCs = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}szCs')
    szCs.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '36')
    color = etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}color')
    color.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val', '00529B')
    etree.SubElement(rPr, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}b')
    
    # 文本
    t = etree.SubElement(r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')
    t.text = title_text
    
    # 分隔线
    sep_para = etree.SubElement(body, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
    sep_r = etree.SubElement(sep_para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r')
    sep_t = etree.SubElement(sep_r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t')
    sep_t.text = "—" * 30


def _add_page_break(body):
    """在body末尾添加分页符"""
    para = etree.SubElement(body, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p')
    r = etree.SubElement(para, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}r')
    br = etree.SubElement(r, '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}br')
    br.set('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type', 'page')


def _get_max_rel_id(rels_path):
    """获取关系文件中最大的rId编号"""
    if not rels_path.exists():
        return 0
    
    tree = etree.parse(str(rels_path))
    max_id = 0
    for rel in tree.getroot():
        rel_id = rel.get('Id', '')
        match = re.search(r'rId(\d+)', rel_id)
        if match:
            max_id = max(max_id, int(match.group(1)))
    return max_id


def _add_relationship(rels_path, rel_id, target, rel_type):
    """添加关系到关系文件"""
    if not rels_path.exists():
        return
    
    tree = etree.parse(str(rels_path))
    rels_root = tree.getroot()
    
    # 检查是否已存在
    for rel in rels_root:
        if rel.get('Id') == rel_id:
            return
    
    # 创建新关系
    ns = '{http://schemas.openxmlformats.org/package/2006/relationships}'
    new_rel = etree.SubElement(rels_root, f'{ns}Relationship')
    new_rel.set('Id', rel_id)
    new_rel.set('Type', rel_type)
    new_rel.set('Target', target)
    
    # 保存
    tree.write(str(rels_path), xml_declaration=True, encoding='UTF-8', standalone=True)


def main():
    # 输入目录
    input_dir = "/Users/01代码/code/edu/data/教材/英语/PU0/知识清单"
    
    # 输出文件
    output_file = "/Users/01代码/code/edu/data/教材/英语/PU0/知识清单_合并版.docx"
    
    print("=" * 50)
    print("Word文档合并工具")
    print("=" * 50)
    print(f"输入目录: {input_dir}")
    print(f"输出文件: {output_file}")
    print("=" * 50)
    
    merge_word_documents(input_dir, output_file)


if __name__ == "__main__":
    main()
