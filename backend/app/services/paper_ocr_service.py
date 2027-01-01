"""
试卷 OCR + AI 生成服务
用于试卷拍照识别与题库入库场景：
1. 阿里云 OCR 结构化切题
2. 大模型生成答案和解析
"""
import json
import re
import os
import uuid
import logging
from typing import List, Dict, Any, Optional

import httpx

logger = logging.getLogger(__name__)


class PaperOCRService:
    """试卷 OCR + AI 生成服务"""

    def __init__(self):
        self._ocr_adapter = None

    def _get_ocr_adapter(self):
        """获取 OCR 适配器（延迟初始化）"""
        if self._ocr_adapter is None:
            from app.ocr_services import AliyunOCRAdapter
            self._ocr_adapter = AliyunOCRAdapter()
        return self._ocr_adapter

    async def process_paper(
        self,
        photo_urls: List[str],
        subject: Optional[str] = None,
    ) -> Dict[str, Any]:
        """处理试卷照片：OCR 识别 + AI 生成答案

        Args:
            photo_urls: 照片 URL 列表（相对于 uploads 目录的路径）
            subject: 学科（MA/ZH/EN）

        Returns:
            {
                "ocr_text": "全文文本",
                "ocr_structured": [...],  # 阿里云结构化结果
                "ai_questions": [...]     # 大模型生成的题目列表
            }
        """
        adapter = self._get_ocr_adapter()
        upload_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "uploads"
        )
        logger.info(f"PaperOCRService: upload_dir={upload_dir}, photo_urls={photo_urls}")

        all_questions = []
        all_parts = []
        full_text_parts = []
        # 每张照片的碎片坐标（用于裁剪题目区域图）
        photo_meta = []
        # 每张照片的插图坐标（用于裁剪配图）
        photo_figures = []

        # 逐页 OCR 识别
        for photo_url in photo_urls:
            # 兼容三种格式: /uploads/paper-photos/x.jpg / paper-photos/x.jpg / test-ocr/x.jpg
            url_clean = photo_url.lstrip("/")
            if url_clean.startswith("uploads/"):
                url_clean = url_clean[len("uploads/"):]
            photo_path = os.path.join(upload_dir, url_clean)
            logger.info(f"Processing photo: url={photo_url}, path={photo_path}, exists={os.path.exists(photo_path)}")
            if not os.path.exists(photo_path):
                logger.warning(f"Photo not found: {photo_path}")
                continue
            photo_meta.append({"path": photo_path, "questions": []})
            photo_figures.append({"path": photo_path, "figures": []})

            with open(photo_path, "rb") as f:
                image_data = f.read()

            # 调用阿里云精细结构化切题
            options = {"need_rotate": True, "output_oricoord": True}
            if subject:
                options["subject"] = subject

            result = await adapter.recognize_paper_structured(image_data, options)
            logger.info(f"OCR result: success={result.success}, questions={len(result.questions) if result.success else 0}")

            # 调用题目识别接口获取插图坐标（失败不影响主流程）
            try:
                figure_result = await adapter.recognize_question_with_figure(image_data)
                if figure_result.get("success"):
                    photo_figures[-1]["figures"] = figure_result.get("figures", [])
                    logger.info(f"插图识别成功：{len(photo_figures[-1]['figures'])} 个插图")
            except Exception as e:
                logger.warning(f"插图识别失败（不影响主流程）：{e}")

            if result.success:
                # 收集题目
                for q in result.questions:
                    question_data = {
                        "question_number": q.question_number,
                        "question_text": q.question_text,
                        "question_type": q.question_type,
                        "options": q.options,
                        "part_number": q.part_number,
                        "part_title": q.part_title,
                        "sub_number": q.sub_number,
                        "confidence": q.confidence,
                        "bbox": q.bbox,
                        "sub_questions": [
                            {
                                "question_number": sq.question_number,
                                "question_text": sq.question_text,
                                "question_type": sq.question_type,
                                "sub_number": sq.sub_number,
                            }
                            for sq in q.sub_questions
                        ] if q.sub_questions else [],
                    }
                    all_questions.append(question_data)
                    # 记录碎片坐标，供裁剪题目区域图
                    photo_meta[-1]["questions"].append({
                        "question_number": q.question_number,
                        "text": q.question_text or "",
                        "bbox": q.bbox,
                    })

                # 收集大题结构
                for part in result.parts:
                    all_parts.append({
                        "part_number": part.part_number,
                        "part_title": part.part_title,
                        "question_count": len(part.questions),
                    })

                # 收集全文文本
                for q in result.questions:
                    if q.question_text:
                        full_text_parts.append(f"{q.question_number}. {q.question_text}")
                        for opt in q.options:
                            full_text_parts.append(f"  {opt}")
            else:
                # OCR 失败，记录错误
                all_questions.append({
                    "question_number": 0,
                    "question_text": f"[OCR识别失败: {result.error_message}]",
                    "question_type": "unknown",
                    "options": [],
                    "part_number": 0,
                    "part_title": "",
                    "sub_number": 0,
                    "confidence": 0.0,
                    "bbox": None,
                    "sub_questions": [],
                })

        ocr_text = "\n".join(full_text_parts)

        # 第一步：大模型基于 OCR 结构化结果重组完整题目；失败则回退到逐题生成答案
        try:
            ai_questions = await self._generate_complete_questions(
                all_questions, all_parts, ocr_text, subject
            )
            if not ai_questions:
                raise ValueError("AI 重组结果为空，回退逐题生成")
        except Exception as e:
            logger.warning(f"AI 题目重组失败，回退逐题生成: {e}")
            ai_questions = await self._generate_ai_answers(all_questions, subject)

        # 第二步：为每道题裁剪原图区域图（crop_url），失败不影响主流程
        ai_questions = self._attach_crop_images(ai_questions, photo_meta, upload_dir)

        # 第三步：为每道题附加配图（figure_url），失败不影响主流程
        ai_questions = self._attach_figure_images(ai_questions, photo_figures, photo_meta, upload_dir)

        # 第四步：题目完整性校验
        ai_questions = self._check_questions_completeness(ai_questions)

        return {
            "ocr_text": ocr_text,
            "ocr_structured": {
                "questions": all_questions,
                "parts": all_parts,
            },
            "ai_questions": ai_questions,
        }

    def _attach_crop_images(
        self,
        questions: List[Dict[str, Any]],
        photo_meta: List[Dict[str, Any]],
        upload_dir: str,
    ) -> List[Dict[str, Any]]:
        """为每道题附加原图区域截图（crop_url）

        重组后的题号与 OCR 碎片题号不一定对应（碎片被合并/重编号），
        因此用文本相似度匹配：重组题全文（题干+子题）与碎片文本比对，
        取重合度高的碎片的外接矩形，从对应照片裁剪保存到 uploads/paper-crops/。
        任一步骤失败都不影响主流程（crop_url 为空）。
        """
        try:
            from PIL import Image
            import difflib
        except ImportError:
            logger.warning("Pillow/difflib 不可用，跳过题目区域图裁剪")
            return questions

        def _norm(s: str) -> str:
            return re.sub(r"\s+", "", s or "")

        crop_dir = os.path.join(upload_dir, "paper-crops")
        try:
            os.makedirs(crop_dir, exist_ok=True)
        except OSError:
            return questions

        # 收集全部碎片（含照片路径）
        fragments = []
        for meta in photo_meta:
            for frag in meta["questions"]:
                if frag.get("bbox"):
                    fragments.append({
                        "path": meta["path"],
                        "text": _norm(frag.get("text", "")),
                        "bbox": frag["bbox"],
                    })

        for q in questions:
            # 重组题全文（题干 + 全部子题）
            q_full = _norm(
                (q.get("question_text") or "") + " "
                + " ".join(s.get("question_text", "") for s in (q.get("sub_questions") or []))
            )
            if len(q_full) < 6:
                continue

            # 匹配碎片：碎片文本至少一半内容出现在重组题全文中
            matched = []
            for frag in fragments:
                if not frag["text"]:
                    continue
                sm = difflib.SequenceMatcher(None, frag["text"], q_full)
                overlap = sum(blk.size for blk in sm.get_matching_blocks())
                if overlap >= 6 and overlap * 2 >= len(frag["text"]):
                    matched.append(frag)
            if not matched:
                continue

            try:
                with Image.open(matched[0]["path"]) as img:
                    # 所有匹配碎片 bbox 的外接矩形
                    min_x = min(int(m["bbox"]["x"]) for m in matched)
                    min_y = min(int(m["bbox"]["y"]) for m in matched)
                    max_x = max(int(m["bbox"]["x"]) + int(m["bbox"]["width"]) for m in matched)
                    max_y = max(int(m["bbox"]["y"]) + int(m["bbox"]["height"]) for m in matched)
                    # 外扩边距并限制在图片范围内
                    pad = 10
                    x1 = max(0, min_x - pad)
                    y1 = max(0, min_y - pad)
                    x2 = min(img.width, max_x + pad)
                    y2 = min(img.height, max_y + pad)
                    if x2 - x1 < 10 or y2 - y1 < 10:
                        continue
                    save_name = f"{uuid.uuid4().hex}.jpg"
                    img.crop((x1, y1, x2, y2)).save(
                        os.path.join(crop_dir, save_name), "JPEG", quality=88
                    )
                    q["crop_url"] = f"/uploads/paper-crops/{save_name}"
            except Exception as e:
                logger.warning(f"题目 #{q.get('question_number')} 区域图裁剪失败：{e}")
        return questions
    
    def _attach_figure_images(
        self,
        questions: List[Dict[str, Any]],
        photo_figures: List[Dict[str, Any]],
        photo_meta: List[Dict[str, Any]],
        upload_dir: str,
    ) -> List[Dict[str, Any]]:
        """为每道题附加配图（figure_url）
        
        策略：
        1. 用原始 OCR 题目 bbox 计算扩展 y 范围（到下一题起始位置）
        2. 插图按空间位置归属 OCR 题目
        3. 重组题通过文本匹配继承 OCR 题目的插图
        失败不影响主流程。
        """
        try:
            from PIL import Image
            import difflib
        except ImportError:
            logger.warning("Pillow/difflib 不可用，跳过插图裁剪")
            return questions
    
        figure_dir = os.path.join(upload_dir, "paper-figures")
        try:
            os.makedirs(figure_dir, exist_ok=True)
        except OSError:
            return questions
    
        def _norm(s: str) -> str:
            return re.sub(r"\s+", "", s or "")
    
        # 逐张照片处理
        for fig_meta, q_meta in zip(photo_figures, photo_meta):
            figures = fig_meta.get("figures", [])
            ocr_qs = q_meta.get("questions", [])
            if not figures or not ocr_qs:
                continue
    
            photo_path = fig_meta["path"]
    
            # 按 y 排序原始 OCR 题目
            ocr_with_bbox = []
            for oq in ocr_qs:
                bbox = oq.get("bbox")
                if bbox:
                    ocr_with_bbox.append({
                        "question_number": oq.get("question_number", 0),
                        "text": _norm(oq.get("text", "")),
                        "y_min": int(bbox["y"]),
                        "y_max": int(bbox["y"]) + int(bbox.get("height", 0)),
                    })
            ocr_with_bbox.sort(key=lambda x: x["y_min"])
    
            if not ocr_with_bbox:
                continue
    
            # 计算扩展 y 范围：每题从 y_min 到下一题的 y_min
            for i, oq in enumerate(ocr_with_bbox):
                if i + 1 < len(ocr_with_bbox):
                    oq["y_range_max"] = ocr_with_bbox[i + 1]["y_min"]
                else:
                    oq["y_range_max"] = 99999  # 最后一题延伸到页底
    
            # 将插图归属到 OCR 题目
            oq_figures = {oq["question_number"]: [] for oq in ocr_with_bbox}
            for fig in figures:
                fig_y_center = int(fig.get("y", 0)) + int(fig.get("h", 0)) // 2
                matched_oq = None
                for oq in ocr_with_bbox:
                    if oq["y_min"] <= fig_y_center <= oq["y_range_max"]:
                        matched_oq = oq
                        break
                if not matched_oq:
                    # 回退：找 y 距离最近的
                    best_dist = float("inf")
                    for oq in ocr_with_bbox:
                        dist = abs(fig_y_center - (oq["y_min"] + oq["y_range_max"]) // 2)
                        if dist < best_dist:
                            best_dist = dist
                            matched_oq = oq
                if matched_oq:
                    oq_figures[matched_oq["question_number"]].append({
                        "path": photo_path,
                        "x": int(fig.get("x", 0)),
                        "y": int(fig.get("y", 0)),
                        "w": int(fig.get("w", 0)),
                        "h": int(fig.get("h", 0)),
                    })
    
            # 为重组题匹配 OCR 题并继承插图
            for q in questions:
                if q.get("figure_url"):
                    continue  # 已有配图
                q_full = _norm(
                    (q.get("question_text") or "") + " "
                    + " ".join(s.get("question_text", "") for s in (q.get("sub_questions") or []))
                )
                if len(q_full) < 6:
                    continue
    
                # 文本匹配找对应的 OCR 题号
                best_qn = None
                best_overlap = 0
                for oq in ocr_with_bbox:
                    if not oq["text"]:
                        continue
                    sm = difflib.SequenceMatcher(None, oq["text"], q_full)
                    overlap = sum(blk.size for blk in sm.get_matching_blocks())
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_qn = oq["question_number"]
    
                if not best_qn or best_overlap < 6:
                    continue
    
                # 取该 OCR 题的第一张插图
                figs = oq_figures.get(best_qn, [])
                if not figs:
                    continue
    
                best_fig = figs[0]
                try:
                    with Image.open(best_fig["path"]) as img:
                        x1 = max(0, best_fig["x"] - 5)
                        y1 = max(0, best_fig["y"] - 5)
                        x2 = min(img.width, best_fig["x"] + best_fig["w"] + 5)
                        y2 = min(img.height, best_fig["y"] + best_fig["h"] + 5)
                        if x2 - x1 < 10 or y2 - y1 < 10:
                            continue
                        save_name = f"{uuid.uuid4().hex}.jpg"
                        img.crop((x1, y1, x2, y2)).save(
                            os.path.join(figure_dir, save_name), "JPEG", quality=90
                        )
                        q["figure_url"] = f"/uploads/paper-figures/{save_name}"
                except Exception as e:
                    logger.warning(f"题目 #{q.get('question_number')} 插图裁剪失败：{e}")
        return questions
    
    def _check_questions_completeness(
        self,
        questions: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """题目完整性校验，标记不完整题
            
        校验规则：
        1. 题干非空
        2. 题型合理
        3. 选择题必须有选项
        4. 题干与子题不重复
        5. AI 答案非空且非拒答
        6. 有图题必须带配图
        """
        valid_types = {"choice", "fill_blank", "calculation", "short_answer", "true_false", "essay", "unknown"}
        refuse_keywords = ["无法", "未能", "AI 无法", "信息不足", "无法确定", "无法判断"]
        figure_keywords = ["如图", "图中", "看图", "见下图", "下图"]
    
        for q in questions:
            issues = []
    
            # 1. 题干非空
            if not q.get("question_text", "").strip():
                issues.append("题干为空")
    
            # 2. 题型合理
            if q.get("question_type") not in valid_types:
                issues.append(f"题型未知：{q.get('question_type')}")
    
            # 3. 选择题必须有选项
            if q.get("question_type") == "choice" and not q.get("options"):
                issues.append("选择题缺选项")
    
            # 4. 题干与子题不重复
            subs = q.get("sub_questions", [])
            if subs and q.get("question_text"):
                sub_texts = [s.get("question_text", "") for s in subs]
                combined = "".join(sub_texts)
                if combined and len(combined) > 10 and combined in q["question_text"]:
                    issues.append("题干与子题重复")
    
            # 5. AI 答案非空且非拒答
            ans = q.get("ai_answer", "")
            if not ans:
                issues.append("AI 未作答")
            elif any(kw in ans for kw in refuse_keywords):
                issues.append("AI 拒答")
    
            # 6. 有图题必须带配图
            q_text = q.get("question_text", "")
            has_figure_hint = any(kw in q_text for kw in figure_keywords)
            if has_figure_hint and not q.get("figure_url") and not q.get("crop_url"):
                issues.append("题干提及图但无配图")
    
            q["completeness_issues"] = issues
            q["is_complete"] = len(issues) == 0
    
        return questions

    async def _generate_complete_questions(
        self,
        ocr_questions: List[Dict[str, Any]],
        ocr_parts: List[Dict[str, Any]],
        ocr_text: str,
        subject: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """调用大模型将 OCR 碎片题重组为完整题目，并生成答案/解析/难度/知识点

        OCR 切题结果是碎片化的（题干被截断、一题多空被拆成多条、大题标题混入题干），
        这一步让大模型基于原始 JSON + 全文还原出语义完整的题目。

        Returns:
            完整题目列表（含 ai_answer/ai_analysis/difficulty/knowledge_points），
            解析失败或结果为空时返回 []（由调用方回退到逐题生成）
        """
        from app.core.config import settings

        if not settings.AI_API_KEY:
            return []

        subject_desc = {"MA": "数学", "ZH": "语文", "EN": "英语"}.get(subject or "", "小学")

        # 给模型原始的 OCR 结构化 JSON（比格式化文本更忠实，避免二次噪声）
        ocr_json = json.dumps(
            {
                "questions": ocr_questions,
                "parts": ocr_parts,
            },
            ensure_ascii=False,
        )

        prompt = f"""你是一位资深的小学{subject_desc}教育专家和试卷排版专家。

下面是从试卷照片 OCR 识别得到的结构化数据，可能存在以下问题：
- 一道题被拆成多条（一题多空的填空、跨行截断的题干）
- 大题标题（如“一、我会填。(18分)”）混入题干开头
- 文字被截断、缺字、乱码
- 子题与选项分离、选项丢失

请基于 OCR 数据 + 全文文本，还原出【完整的试卷题目】，要求：
1. 将碎片合并成完整题目（合并后的 question_number 取碎片中最小编号）
2. 去除混入题干的大题标题文字，题干只保留题目本身内容
3. 保留每题原始 question_number；如有明显断号，按顺序补全
4. 选项尽量补全；信息不足时根据上下文合理推断，但不要编造原卷没有的内容
5. 子题合并进 sub_questions，子题文本要完整
6. 每道题给出：标准答案(ai_answer)、适合小学生的详细解析(ai_analysis)、难度(difficulty 1-5)、知识点(knowledge_points 1-3个)
7. 计算题给出完整计算过程和结果；选择题答案给选项字母；判断题答案给 √/×
8. 【重要】当题目有子题时（如计算大题、阅读理解），题干 question_text 只写引导语（如“二、我会算。(12分)”或“阅读短文，回答问题”），具体小问/算式只放在 sub_questions 里，严禁在题干中重复子题内容
9. 输出严格 JSON 数组，每题包含全部字段，不要省略

OCR 结构化数据：
{ocr_json}

全文文本：
{ocr_text}

请严格按以下 JSON 格式输出（不要输出任何其他内容）：
```json
[
  {{
    "question_number": 1,
    "question_type": "fill_blank",
    "question_text": "完整题干",
    "options": ["A. ...", "B. ..."],
    "sub_questions": [{{"sub_number": 1, "question_text": "完整子题"}}],
    "ai_answer": "标准答案",
    "ai_analysis": "详细解析",
    "difficulty": 3,
    "knowledge_points": ["知识点1", "知识点2"]
  }}
]
```"""

        try:
            async with httpx.AsyncClient(timeout=180.0) as client:
                response = await client.post(
                    f"{settings.AI_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.AI_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.AI_MODEL,
                        "messages": [
                            {"role": "system", "content": f"你是一位资深的小学{subject_desc}教育专家和试卷排版专家，擅长从 OCR 碎片中还原完整题目。请严格按JSON格式输出。"},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.2,
                        "max_tokens": 8000,
                    },
                )

            if response.status_code != 200:
                raise ValueError(f"AI API 调用失败: {response.status_code}")

            ai_content = response.json()["choices"][0]["message"]["content"]
            parsed = self._parse_ai_json(ai_content)
            if not isinstance(parsed, list) or not parsed:
                return []

            # 规范化字段，确保与现有 ai_questions schema 一致
            result = []
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                try:
                    q = self._normalize_complete_question(item)
                except Exception as e:
                    logger.warning(f"题目规范化失败: {e}, 原始数据: {json.dumps(item, ensure_ascii=False)[:500]}")
                    continue
                if q:
                    result.append(q)
            return result

        except Exception as e:
            logger.warning(f"AI 题目重组异常: {e}")
            return []

    def _normalize_complete_question(self, item: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """规范化大模型输出的完整题目字段，确保与现有 schema 一致"""
        def _to_str(v) -> str:
            """字段转字符串：list（多空答案）用逗号连接"""
            if v is None:
                return ""
            if isinstance(v, list):
                return ", ".join(str(x).strip() for x in v if x is not None and str(x).strip())
            return str(v).strip()

        q_text = _to_str(item.get("question_text"))
        if not q_text:
            return None

        # question_number 转 int，失败用 0
        q_num = item.get("question_number", 0)
        try:
            q_num = int(str(q_num).split(".")[0].strip() or 0)
        except (TypeError, ValueError):
            q_num = 0

        # 选项规范化
        options = item.get("options") or []
        if not isinstance(options, list):
            options = []
        options = [str(o).strip() for o in options if str(o).strip()]

        # 子题规范化
        subs = item.get("sub_questions") or []
        sub_list = []
        if isinstance(subs, list):
            for s in subs:
                if not isinstance(s, dict):
                    continue
                s_text = _to_str(s.get("question_text"))
                if not s_text:
                    continue
                sub_list.append({
                    "question_number": q_num,
                    "question_text": s_text,
                    "question_type": _to_str(s.get("question_type")) or "unknown",
                    "sub_number": s.get("sub_number", len(sub_list) + 1),
                })

        # 知识点规范化（可能含非字符串项）
        kps = item.get("knowledge_points") or []
        if not isinstance(kps, list):
            kps = [kps]
        knowledge_points = [str(k).strip() for k in kps if k is not None and str(k).strip()]

        # 题干去重：若题干包含全部子题内容（计算大题场景），截断至第一个子题前
        if sub_list and q_text:
            q_text = self._trim_duplicated_sub_text(q_text, sub_list)

        return {
            "question_number": q_num,
            "question_text": q_text,
            "question_type": _to_str(item.get("question_type")) or "unknown",
            "options": options,
            "part_number": item.get("part_number", 0),
            "part_title": _to_str(item.get("part_title")),
            "sub_number": item.get("sub_number"),
            "confidence": item.get("confidence", 1.0),
            "bbox": item.get("bbox"),
            "sub_questions": sub_list,
            "ai_answer": _to_str(item.get("ai_answer")),
            "ai_analysis": _to_str(item.get("ai_analysis")),
            "difficulty": int(item.get("difficulty") or 3) if str(item.get("difficulty") or "").isdigit() else 3,
            "knowledge_points": knowledge_points,
        }

    def _trim_duplicated_sub_text(self, q_text: str, sub_list: List[Dict[str, Any]]) -> str:
        """题干去重：当题干文本包含全部子题内容时，截断至第一个子题之前

        适用场景：计算大题（题干 = 引导语 + 全部算式，子题 = 算式列表）。
        保护：阅读题题干是文章，子题问题通常不会整体出现在文章中，
        需同时满足“全部子题按顺序连续出现”且“子题总长度覆盖题干一半以上”才截断。
        """
        def _norm(s: str) -> str:
            # 全角标点转半角 + 去除所有空白
            t = s.translate(str.maketrans("　，。！？；：（）＝＋×÷−‐", " ,.!?;:()=+*/--"))
            return re.sub(r"\s+", "", t)

        def _norm_map(s: str) -> tuple:
            # 返回 (归一化文本, 每个归一化字符对应的原文索引)
            chars, idxs = [], []
            t = s.translate(str.maketrans("　，。！？；：（）＝＋×÷−‐", " ,.!?;:()=+*/--"))
            for i, ch in enumerate(t):
                if not ch.isspace():
                    chars.append(ch)
                    idxs.append(i)
            return "".join(chars), idxs

        norm_text, norm_idxs = _norm_map(q_text)
        merged = "".join(_norm(s["question_text"]) for s in sub_list)
        if not merged or norm_text.find(merged) < 0:
            return q_text
        # 子题总长度须覆盖题干一半以上，防止误伤阅读题等题干较长的题
        if len(merged) * 2 < len(norm_text):
            return q_text
        # 截断至第一个子题在原文中的起始位置
        first = _norm(sub_list[0]["question_text"])
        first_pos = norm_text.find(first)
        cut = norm_idxs[first_pos] if first_pos >= 0 else norm_text.find(merged)
        trimmed = q_text[:cut].rstrip("，,；;：:、 ")
        return trimmed

    async def _generate_ai_answers(
        self,
        ocr_questions: List[Dict[str, Any]],
        subject: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """调用大模型为 OCR 识别出的题目生成答案和解析

        Args:
            ocr_questions: OCR 识别出的题目列表
            subject: 学科

        Returns:
            每题包含 ai_answer, ai_analysis, difficulty 的列表
        """
        from app.core.config import settings

        if not settings.AI_API_KEY:
            # AI 不可用时返回空答案
            return [
                {
                    **q,
                    "ai_answer": "",
                    "ai_analysis": "AI 服务不可用，请手动填写答案",
                    "difficulty": 3,
                    "knowledge_points": [],
                }
                for q in ocr_questions
            ]

        # 构建 prompt
        questions_text = self._format_questions_for_prompt(ocr_questions)
        subject_desc = {"MA": "数学", "ZH": "语文", "EN": "英语"}.get(subject or "", "小学")

        prompt = f"""你是一位资深的小学{subject_desc}教育专家。以下是从试卷照片中 OCR 识别出的题目。

请为每道题生成：
1. 标准答案（选择题给出选项字母，填空题给出具体答案）
2. 详细解析（适合小学生理解，步骤清晰）
3. 难度评级（1-5，1最简单，5最难）
4. 建议的知识点标签（1-3个关键词）

注意：
- 题目中可能包含学生的手写答案，请忽略手写内容，只关注题目本身
- 如果 OCR 识别有误（如文字乱码、缺字），请根据上下文合理推断修正
- 对于计算题，请给出完整的计算步骤
- 输出严格 JSON 格式

题目列表：
{questions_text}

请严格按以下 JSON 格式输出（不要输出其他内容）：
```json
[
  {{
    "question_number": 1,
    "ai_answer": "A",
    "ai_analysis": "解析内容...",
    "difficulty": 3,
    "knowledge_points": ["知识点1", "知识点2"]
  }}
]
```"""

        try:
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
                            {"role": "system", "content": f"你是一位资深的小学{subject_desc}教育专家，擅长解题和编写解析。请严格按JSON格式输出。"},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 4000,
                    },
                )

            if response.status_code != 200:
                raise ValueError(f"AI API 调用失败: {response.status_code}")

            ai_content = response.json()["choices"][0]["message"]["content"]

            # 解析 JSON
            ai_answers = self._parse_ai_json(ai_content)

            # 合并到 OCR 题目中
            result = []
            for q in ocr_questions:
                # 跳过 OCR 失败的题目
                if "OCR识别失败" in q.get("question_text", ""):
                    result.append({
                        **q,
                        "ai_answer": "",
                        "ai_analysis": "",
                        "difficulty": 3,
                        "knowledge_points": [],
                    })
                    continue

                # 查找匹配的 AI 答案
                ai_answer = None
                for ans in ai_answers:
                    if ans.get("question_number") == q.get("question_number"):
                        ai_answer = ans
                        break

                if ai_answer:
                    result.append({
                        **q,
                        "ai_answer": ai_answer.get("ai_answer", ""),
                        "ai_analysis": ai_answer.get("ai_analysis", ""),
                        "difficulty": ai_answer.get("difficulty", 3),
                        "knowledge_points": ai_answer.get("knowledge_points", []),
                    })
                else:
                    result.append({
                        **q,
                        "ai_answer": "",
                        "ai_analysis": "AI 未能生成答案，请手动填写",
                        "difficulty": 3,
                        "knowledge_points": [],
                    })

            return result

        except Exception as e:
            # AI 调用失败时返回空答案
            return [
                {
                    **q,
                    "ai_answer": "",
                    "ai_analysis": f"AI 生成失败: {str(e)}",
                    "difficulty": 3,
                    "knowledge_points": [],
                }
                for q in ocr_questions
            ]

    def _format_questions_for_prompt(self, questions: List[Dict[str, Any]]) -> str:
        """将题目列表格式化为 prompt 文本"""
        lines = []
        current_part = ""

        for q in questions:
            part_title = q.get("part_title", "")
            if part_title and part_title != current_part:
                current_part = part_title
                lines.append(f"\n【{part_title}】")

            q_num = q.get("question_number", 0)
            q_text = q.get("question_text", "")
            q_type = q.get("question_type", "")
            options = q.get("options", [])

            if q_type == "choice" and options:
                lines.append(f"{q_num}. {q_text}")
                for opt in options:
                    lines.append(f"   {opt}")
            else:
                lines.append(f"{q_num}. {q_text}")

            # 子题
            for sq in q.get("sub_questions", []):
                lines.append(f"   ({sq.get('sub_number', '')}) {sq.get('question_text', '')}")

        return "\n".join(lines)

    def _parse_ai_json(self, content: str) -> List[Dict[str, Any]]:
        """从大模型响应中提取 JSON"""
        # 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # 尝试从 markdown 代码块中提取
        match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass

        # 尝试找到第一个 [ 和最后一个 ]
        start = content.find("[")
        end = content.rfind("]")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(content[start:end + 1])
            except json.JSONDecodeError:
                pass

        return []
