"""
Aliyun OCR Adapter
Implements OCR service using Aliyun Education OCR API with official SDK

支持的教育场景API：
- RecognizeEduPaperOcr: 整页试卷识别
- RecognizeEduPaperCut: 试卷切题识别
- RecognizeEduQuestionOcr: 题目识别
- RecognizeEduFormula: 数学公式识别
- RecognizeEduOralCalculation: 口算判断题
- RecognizeEduPaperStructured: 精细版结构化切题
"""
import json
import re
from typing import Optional, Dict, Any, List
from io import BytesIO

from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_ocr_api20210707 import models as ocr_models
from alibabacloud_ocr_api20210707.client import Client

from app.ocr_services.interfaces import (
    IOCRService,
    IEduOCRService,
    OCRResult,
    OCRAnswerResult,
    OCRAnswerItem,
    OCRProvider,
    EduOCRApi,
    EduPaperResult,
    EduPaperCutResult,
    EduPaperPart,
    EduQuestionItem,
)
from app.core.config import settings


class AliyunOCRAdapter(IOCRService, IEduOCRService):
    """阿里云OCR适配器
    
    使用阿里云教育场景OCR服务进行答题卡识别
    支持手写体、印刷体、数学公式识别
    
    API文档：https://help.aliyun.com/document_detail/ocr-api.html
    """
    
    def __init__(
        self,
        access_key_id: Optional[str] = None,
        access_key_secret: Optional[str] = None,
        endpoint: Optional[str] = None,
    ):
        """初始化阿里云OCR适配器
        
        Args:
            access_key_id: 阿里云AccessKey ID
            access_key_secret: 阿里云AccessKey Secret
            endpoint: API端点地址
        """
        self._access_key_id = access_key_id or getattr(settings, 'ALIYUN_ACCESS_KEY_ID', None)
        self._access_key_secret = access_key_secret or getattr(settings, 'ALIYUN_ACCESS_KEY_SECRET', None)
        self._endpoint = endpoint or getattr(settings, 'ALIYUN_OCR_ENDPOINT', "ocr-api.cn-hangzhou.aliyuncs.com")
        self._client: Optional[Client] = None
    
    @property
    def provider(self) -> OCRProvider:
        """返回服务商标识"""
        return OCRProvider.ALIYUN
    
    def _get_client(self) -> Client:
        """获取SDK客户端（延迟初始化）"""
        if self._client is None:
            config = open_api_models.Config(
                access_key_id=self._access_key_id,
                access_key_secret=self._access_key_secret,
            )
            # 端点需要去掉 https:// 前缀
            endpoint = self._endpoint.replace("https://", "").replace("http://", "")
            config.endpoint = endpoint
            self._client = Client(config)
        return self._client
    
    async def _call_api_with_body(
        self,
        request_model,
        image_data: bytes,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """调用阿里云OCR API（使用body传递图片）
        
        Args:
            request_model: 请求模型类
            image_data: 图片二进制数据
            extra_params: 额外参数
            
        Returns:
            Dict: API响应结果
        """
        if not self._access_key_id or not self._access_key_secret:
            raise ValueError("阿里云OCR凭证未配置，请检查ALIYUN_ACCESS_KEY_ID和ALIYUN_ACCESS_KEY_SECRET")
        
        client = self._get_client()
        
        # 创建请求对象，使用body传递图片二进制数据
        request = request_model()
        
        # 设置额外参数
        if extra_params:
            for key, value in extra_params.items():
                if hasattr(request, key):
                    setattr(request, key, value)
        
        # 使用同步方式调用（SDK的限制）
        import asyncio
        loop = asyncio.get_event_loop()
        
        # 使用 run_in_executor 来运行同步代码
        def sync_call():
            # 使用 body 属性传递图片二进制数据
            request.body = image_data
            return client.recognize_education_paper_structured_with_options(request, None, None)
        
        response = await loop.run_in_executor(None, sync_call)
        
        # 解析响应
        result = response.body.to_map()
        return result
    
    async def _call_api(
        self,
        api_name: str,
        image_data: bytes,
        extra_params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """调用阿里云OCR API
        
        Args:
            api_name: API名称
            image_data: 图片二进制数据
            extra_params: 额外参数
            
        Returns:
            Dict: API响应结果
        """
        if not self._access_key_id or not self._access_key_secret:
            raise ValueError("阿里云OCR凭证未配置，请检查ALIYUN_ACCESS_KEY_ID和ALIYUN_ACCESS_KEY_SECRET")
        
        client = self._get_client()
        
        import asyncio
        loop = asyncio.get_event_loop()
        
        def sync_call():
            if api_name == EduOCRApi.PAPER_STRUCTURED.value:
                request = ocr_models.RecognizeEduPaperStructedRequest()
                request.body = image_data
                if extra_params:
                    if "subject" in extra_params:
                        request.subject = extra_params["subject"]
                    if "need_rotate" in extra_params:
                        request.need_rotate = extra_params["need_rotate"]
                    if "output_oricoord" in extra_params:
                        request.output_oricoord = extra_params["output_oricoord"]
                return client.recognize_edu_paper_structed(request)
            
            elif api_name == EduOCRApi.PAPER_OCR.value:
                request = ocr_models.RecognizeEduPaperOcrRequest()
                request.body = image_data
                # ImageType 是必填参数：scan(扫描图) / photo(实拍图)
                if extra_params:
                    request.image_type = extra_params.get("image_type", "photo")
                    if "subject" in extra_params:
                        request.subject = extra_params["subject"]
                    if "output_oricoord" in extra_params:
                        request.output_oricoord = extra_params["output_oricoord"]
                else:
                    request.image_type = "photo"  # 默认实拍图
                return client.recognize_edu_paper_ocr(request)
            
            elif api_name == EduOCRApi.PAPER_CUT.value:
                request = ocr_models.RecognizeEduPaperCutRequest()
                request.body = image_data
                return client.recognize_edu_paper_cut(request)
            
            elif api_name == EduOCRApi.QUESTION_OCR.value:
                request = ocr_models.RecognizeEduQuestionOcrRequest()
                request.body = image_data
                return client.recognize_edu_question_ocr(request)
            
            elif api_name == EduOCRApi.FORMULA.value:
                request = ocr_models.RecognizeEduFormulaRequest()
                request.body = image_data
                return client.recognize_edu_formula(request)
            
            elif api_name == EduOCRApi.ORAL_CALCULATION.value:
                request = ocr_models.RecognizeEduOralCalculationRequest()
                request.body = image_data
                return client.recognize_edu_oral_calculation(request)
            
            else:
                raise ValueError(f"未知的API: {api_name}")
        
        response = await loop.run_in_executor(None, sync_call)
        
        # 解析响应
        result = response.body.to_map()
        return result
    
    # ==================== 基础OCR接口 ====================
    
    async def recognize_answer_sheet(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """识别答题卡图片
        
        使用精细结构化切题API识别答题卡，提取学生答案
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
                - question_count: 题目数量
                - answer_format: 答案格式 (choice/fill_blank)
                
        Returns:
            OCRAnswerResult: 答题卡识别结果
        """
        try:
            # 使用精细结构化切题API
            cut_result = await self.recognize_paper_structured(image_data, options)
            
            if not cut_result.success:
                return OCRAnswerResult(
                    success=False,
                    error_message=cut_result.error_message,
                )
            
            # 转换为答案结果
            answers = []
            for q in cut_result.questions:
                answers.append(OCRAnswerItem(
                    question_number=q.question_number,
                    answer=q.answer,
                    confidence=q.confidence,
                    raw_text=q.question_text,
                    bbox=q.bbox,
                ))
            
            return OCRAnswerResult(
                success=True,
                answers=answers,
                overall_confidence=sum(a.confidence for a in answers) / len(answers) if answers else 0.0,
                raw_result=cut_result.raw_result,
            )
            
        except Exception as e:
            return OCRAnswerResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_text(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """通用文本识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRResult: 文本识别结果
        """
        try:
            # 使用整页试卷识别API
            paper_result = await self.recognize_paper(image_data, options)
            
            return OCRResult(
                success=paper_result.success,
                text=paper_result.content,
                blocks=paper_result.elements,
                confidence=paper_result.confidence,
                raw_result=paper_result.raw_result,
                error_message=paper_result.error_message,
            )
            
        except Exception as e:
            return OCRResult(
                success=False,
                error_message=str(e),
            )
    
    # ==================== 教育场景OCR接口 ====================
    
    async def recognize_paper(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperResult:
        """整页试卷识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduPaperResult: 整页识别结果
        """
        try:
            result = await self._call_api(
                EduOCRApi.PAPER_OCR.value,
                image_data,
                options,
            )
            
            return self._parse_paper_result(result)
            
        except Exception as e:
            return EduPaperResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_paper_cut(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """试卷切题识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduPaperCutResult: 切题识别结果
        """
        try:
            result = await self._call_api(
                EduOCRApi.PAPER_CUT.value,
                image_data,
                options,
            )
            
            return self._parse_paper_cut_result(result)
            
        except Exception as e:
            return EduPaperCutResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_question(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduQuestionItem:
        """题目识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduQuestionItem: 题目识别结果
        """
        try:
            result = await self._call_api(
                EduOCRApi.QUESTION_OCR.value,
                image_data,
                options,
            )
            
            return self._parse_question_result(result)
            
        except Exception as e:
            return EduQuestionItem(
                question_number=0,
                question_text="",
            )
    
    async def recognize_formula(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """数学公式识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRResult: 公式识别结果（LaTeX格式）
        """
        try:
            result = await self._call_api(
                EduOCRApi.FORMULA.value,
                image_data,
                options,
            )
            
            return self._parse_formula_result(result)
            
        except Exception as e:
            return OCRResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_oral_calculation(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """口算判断题识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRAnswerResult: 口算识别结果
        """
        try:
            result = await self._call_api(
                EduOCRApi.ORAL_CALCULATION.value,
                image_data,
                options,
            )
            
            return self._parse_oral_calculation_result(result)
            
        except Exception as e:
            return OCRAnswerResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_paper_structured(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """精细版结构化切题
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
                - subject: 学科类型
                - need_rotate: 是否自动旋转
                - output_oricoord: 是否输出原图坐标
            
        Returns:
            EduPaperCutResult: 结构化切题结果
        """
        try:
            result = await self._call_api(
                EduOCRApi.PAPER_STRUCTURED.value,
                image_data,
                options,
            )
            
            return self._parse_paper_structured_result(result)
            
        except Exception as e:
            return EduPaperCutResult(
                success=False,
                error_message=str(e),
            )
    
    async def recognize_question_with_figure(
        self,
        image_data: bytes,
    ) -> Dict[str, Any]:
        """题目识别（含插图坐标）
        
        调用 RecognizeEduQuestionOcr，返回 figure 字段（插图 bbox）。
        失败返回 {"success": False, "figures": []}。
        """
        try:
            result = await self._call_api(
                EduOCRApi.QUESTION_OCR.value,
                image_data,
            )
            raw_data = result.get("Data")
            data_resp = json.loads(raw_data) if isinstance(raw_data, str) else (raw_data or {})
            figures = data_resp.get("figure") or []
            return {"success": True, "figures": figures}
        except Exception as e:
            logger.warning(f"题目识别（含插图）失败：{e}")
            return {"success": False, "figures": [], "error": str(e)}
    
    async def health_check(self) -> bool:
        """健康检查"""
        try:
            if not self._access_key_id or not self._access_key_secret:
                return False
            # 检查配置是否有效
            return True
        except Exception:
            return False
    
    # ==================== 结果解析方法 ====================
    
    def _parse_paper_result(self, result: Dict[str, Any]) -> EduPaperResult:
        """解析整页试卷识别结果
        
        返回格式：
        {
            "content": "整页文本内容",
            "prism_wordsInfo": [{"word": "...", "pos": [...], "charInfo": [...]}],
            "figure": [{"type": "...", "x": 0, "y": 0, "w": 0, "h": 0}],
            "width": 4716,
            "height": 7000
        }
        """
        # 检查错误
        if "Code" in result:
            return EduPaperResult(
                success=False,
                error_message=result.get("Message", "Unknown error"),
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        elements = []
        content = ""
        
        # 解析文字块列表
        if "prism_wordsInfo" in data:
            for elem in data["prism_wordsInfo"]:
                # 提取坐标
                pos = elem.get("pos", [])
                bbox = None
                if pos and len(pos) >= 4:
                    bbox = {
                        "x": pos[0].get("x", 0),
                        "y": pos[0].get("y", 0),
                        "width": pos[2].get("x", 0) - pos[0].get("x", 0),
                        "height": pos[2].get("y", 0) - pos[0].get("y", 0),
                    }
                
                elements.append({
                    "text": elem.get("word", ""),
                    "bbox": bbox,
                    "angle": elem.get("angle", 0),
                    "prob": elem.get("prob", 0),
                    "char_info": elem.get("charInfo", []),  # 单字信息
                })
                content += elem.get("word", "") + "\n"
        
        # 解析图案信息（仅scan模式）
        figures = []
        if "figure" in data:
            for fig in data["figure"]:
                figures.append({
                    "type": fig.get("type", ""),
                    "x": fig.get("x", 0),
                    "y": fig.get("y", 0),
                    "width": fig.get("w", 0),
                    "height": fig.get("h", 0),
                    "points": fig.get("points", []),
                })
        
        return EduPaperResult(
            success=True,
            content=content.strip(),
            elements=elements,
            width=data.get("width", 0),
            height=data.get("height", 0),
            confidence=0.0,
            raw_result=result,
        )
    
    def _parse_paper_cut_result(self, result: Dict[str, Any]) -> EduPaperCutResult:
        """解析试卷切题识别结果"""
        # 检查错误
        if "Code" in result:
            return EduPaperCutResult(
                success=False,
                error_message=result.get("Message", "Unknown error"),
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        questions, parts = self._extract_questions_from_structured_data_with_parts(data)
        
        return EduPaperCutResult(
            success=True,
            questions=questions,
            parts=parts,
            raw_result=result,
        )
    
    def _parse_paper_structured_result(self, result: Dict[str, Any]) -> EduPaperCutResult:
        """解析精细版结构化切题结果"""
        # 检查错误
        if "Code" in result:
            return EduPaperCutResult(
                success=False,
                error_message=result.get("Message", "Unknown error"),
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        questions, parts = self._extract_questions_from_structured_data_with_parts(data)
        
        return EduPaperCutResult(
            success=True,
            questions=questions,
            parts=parts,
            raw_result=result,
        )
    
    def _extract_questions_from_structured_data_with_parts(self, data: Dict[str, Any]) -> tuple:
        """从结构化数据中提取题目列表和层级结构"""
        questions = []
        parts = []
        global_question_num = 0
        
        # 解析 part_info 结构
        part_info_list = data.get("part_info", [])
        
        for part_idx, part_info in enumerate(part_info_list, 1):
            part_title = part_info.get("part_title", "")
            part_questions = []
            
            subject_list = part_info.get("subject_list", [])
            
            for subject_idx, subject in enumerate(subject_list, 1):
                # 提取题干
                question_text = subject.get("text", "")
                
                # 从 element_list 中提取更详细的内容
                element_list = subject.get("element_list", [])
                options = []
                full_text = question_text
                
                for elem in element_list:
                    elem_type = elem.get("type", 0)
                    
                    # type=1 是选项
                    if elem_type == 1:
                        opt_text = elem.get("text", "")
                        if opt_text and opt_text[0] in "ABCD":
                            options.append(opt_text)
                    
                    # 从 content_list 中提取文本
                    content_list = elem.get("content_list", [])
                    for content in content_list:
                        text = content.get("string", "")
                        if text and len(text) > len(full_text):
                            full_text = text
                
                if not question_text and full_text:
                    question_text = full_text
                
                # 检测题型
                question_type = self._detect_question_type(part_title, question_text, options)
                
                # 提取坐标（合并所有 pos_list 多边形，取整体外接矩形）
                pos_list = subject.get("pos_list", [[]])
                bbox = None
                all_xs, all_ys = [], []
                for poly in pos_list:
                    if not poly:
                        continue
                    for pt in poly:
                        all_xs.append(pt.get("x", 0))
                        all_ys.append(pt.get("y", 0))
                if all_xs and all_ys:
                    bbox = {
                        "x": min(all_xs),
                        "y": min(all_ys),
                        "width": max(all_xs) - min(all_xs),
                        "height": max(all_ys) - min(all_ys),
                    }
                
                # 尝试拆分小题（适用于所有题型）
                sub_questions = self._split_sub_questions(question_text, part_idx, part_title, question_type)
                
                # 如果没有识别到小题，对于计算题尝试拆分算式
                if not sub_questions and question_type == "calculation" and question_text:
                    sub_questions = self._split_calculation_questions(question_text, part_idx, part_title)
                
                # 如果识别到子题，创建大题+小题结构
                if sub_questions and len(sub_questions) >= 2:
                    # 创建大题（包含子题）
                    global_question_num += 1
                    main_question = EduQuestionItem(
                        question_number=global_question_num,
                        question_text=question_text,
                        options=options,
                        answer="",
                        question_type=question_type,
                        bbox=bbox,
                        confidence=subject.get("prob", 0.0),
                        part_number=part_idx,
                        part_title=part_title,
                        sub_number=subject_idx,
                        sub_questions=sub_questions,
                    )
                    questions.append(main_question)
                    part_questions.append(main_question)
                    
                    # 同时将子题添加到扁平列表（用于入库）
                    for sub_q in sub_questions:
                        global_question_num += 1
                        sub_q.question_number = global_question_num
                        questions.append(sub_q)
                    continue
                
                # 普通题目（无子题）
                global_question_num += 1
                question = EduQuestionItem(
                    question_number=global_question_num,
                    question_text=question_text,
                    options=options,
                    answer="",
                    question_type=question_type,
                    bbox=bbox,
                    confidence=subject.get("prob", 0.0),
                    part_number=part_idx,
                    part_title=part_title,
                    sub_number=subject_idx,
                )
                questions.append(question)
                part_questions.append(question)
            
            # 记录大题信息
            if part_title or part_questions:
                parts.append(EduPaperPart(
                    part_number=part_idx,
                    part_title=part_title,
                    questions=part_questions,
                ))
        
        return questions, parts
    
    def _extract_questions_from_structured_data(self, data: Dict[str, Any]) -> List[EduQuestionItem]:
        """从结构化数据中提取题目列表（支持层级结构）"""
        questions = []
        parts = []
        global_question_num = 0
        
        # 解析 part_info 结构
        part_info_list = data.get("part_info", [])
        
        for part_idx, part_info in enumerate(part_info_list, 1):
            part_title = part_info.get("part_title", "")
            part_questions = []
            
            subject_list = part_info.get("subject_list", [])
            
            for subject_idx, subject in enumerate(subject_list, 1):
                # 提取题干
                question_text = subject.get("text", "")
                
                # 从 element_list 中提取更详细的内容
                element_list = subject.get("element_list", [])
                options = []
                full_text = question_text
                
                for elem in element_list:
                    elem_type = elem.get("type", 0)
                    
                    # type=1 是选项
                    if elem_type == 1:
                        opt_text = elem.get("text", "")
                        if opt_text and opt_text[0] in "ABCD":
                            options.append(opt_text)
                    
                    # 从 content_list 中提取文本
                    content_list = elem.get("content_list", [])
                    for content in content_list:
                        text = content.get("string", "")
                        if text and len(text) > len(full_text):
                            full_text = text
                
                if not question_text and full_text:
                    question_text = full_text
                
                # 检测题型
                question_type = self._detect_question_type(part_title, question_text, options)
                
                # 提取坐标（合并所有 pos_list 多边形，取整体外接矩形）
                pos_list = subject.get("pos_list", [[]])
                bbox = None
                all_xs, all_ys = [], []
                for poly in pos_list:
                    if not poly:
                        continue
                    for pt in poly:
                        all_xs.append(pt.get("x", 0))
                        all_ys.append(pt.get("y", 0))
                if all_xs and all_ys:
                    bbox = {
                        "x": min(all_xs),
                        "y": min(all_ys),
                        "width": max(all_xs) - min(all_xs),
                        "height": max(all_ys) - min(all_ys),
                    }
                
                # 对于计算题，尝试拆分多个算式
                if question_type == "calculation" and question_text:
                    sub_questions = self._split_calculation_questions(question_text, part_idx, part_title)
                    
                    if sub_questions:
                        # 创建大题（包含子题）
                        global_question_num += 1
                        main_question = EduQuestionItem(
                            question_number=global_question_num,
                            question_text=question_text,
                            options=options,
                            answer="",
                            question_type=question_type,
                            bbox=bbox,
                            confidence=subject.get("prob", 0.0),
                            part_number=part_idx,
                            part_title=part_title,
                            sub_number=subject_idx,
                            sub_questions=sub_questions,
                        )
                        questions.append(main_question)
                        part_questions.append(main_question)
                        
                        # 同时将子题添加到扁平列表
                        for sub_q in sub_questions:
                            global_question_num += 1
                            sub_q.question_number = global_question_num
                            questions.append(sub_q)
                        continue
                
                # 普通题目
                global_question_num += 1
                question = EduQuestionItem(
                    question_number=global_question_num,
                    question_text=question_text,
                    options=options,
                    answer="",
                    question_type=question_type,
                    bbox=bbox,
                    confidence=subject.get("prob", 0.0),
                    part_number=part_idx,
                    part_title=part_title,
                    sub_number=subject_idx,
                )
                questions.append(question)
                part_questions.append(question)
            
            # 记录大题信息
            if part_title or part_questions:
                parts.append(EduPaperPart(
                    part_number=part_idx,
                    part_title=part_title,
                    questions=part_questions,
                ))
        
        return questions
    
    def _detect_question_type(self, part_title: str, question_text: str, options: List[str]) -> str:
        """检测题型"""
        # 有选项的是选择题
        if options:
            return "choice"
        
        # 根据大题标题判断
        if part_title:
            if "计算" in part_title:
                return "calculation"
            if "填空" in part_title:
                return "fill_blank"
            if "选择" in part_title:
                return "choice"
            if "判断" in part_title:
                return "choice"
            if "解答" in part_title or "应用" in part_title:
                return "short_answer"
        
        # 根据题目内容判断
        if question_text:
            # 有括号或下划线的是填空题
            if re.search(r'\(\s*\)|（\s*）|[_]{2,}|【\s*】', question_text):
                return "fill_blank"
        
        return "short_answer"
    
    def _split_calculation_questions(self, text: str, part_number: int, part_title: str) -> List[EduQuestionItem]:
        """拆分计算题中的多个算式"""
        sub_questions = []
        
        # 匹配算式模式：数字 运算符 数字 = 数字
        # 支持加减乘除（× ÷ 或 x /）
        calc_pattern = re.compile(
            r'(\d+\s*[+\-xX*/÷×]\s*\d+\s*=\s*\d*)|'  # 基本算式
            r'(\d+\s*[+\-xX*/÷×]\s*\(\s*\d+\s*\)\s*=\s*\d*)|'  # 带括号
            r'(\d+\s*[+\-xX*/÷×]\s*\d+\s*[+\-xX*/÷×]\s*\d+\s*=\s*\d*)',  # 连续运算
            re.IGNORECASE
        )
        
        # 找到所有算式
        matches = calc_pattern.findall(text)
        
        for idx, match in enumerate(matches, 1):
            # 获取匹配的文本
            formula = ''.join([m for m in match if m])
            if formula:
                formula = formula.strip()
                # 标准化运算符
                formula = formula.replace('x', '×').replace('X', '×')
                formula = formula.replace('/', '÷')
                
                sub_questions.append(EduQuestionItem(
                    question_number=0,  # 后续设置
                    question_text=formula,
                    question_type="calculation",
                    part_number=part_number,
                    part_title=part_title,
                    sub_number=idx,
                ))
        
        # 如果没有匹配到算式，尝试按空格或换行拆分
        if not sub_questions:
            # 按换行或多个空格拆分
            parts = re.split(r'[\n\s]{2,}', text)
            for idx, part in enumerate(parts, 1):
                part = part.strip()
                if part and len(part) > 3 and ('=' in part or '+' in part or '-' in part or '×' in part or '÷' in part):
                    sub_questions.append(EduQuestionItem(
                        question_number=0,
                        question_text=part,
                        question_type="calculation",
                        part_number=part_number,
                        part_title=part_title,
                        sub_number=idx,
                    ))
        
        return sub_questions
    
    def _split_sub_questions(self, text: str, part_number: int, part_title: str, main_question_type: str) -> List[EduQuestionItem]:
        """拆分题目中的小题（层级结构）
        
        识别模式：
        1. (1) xxx (2) xxx (3) xxx - 带括号的数字
        2. ① xxx ② xxx ③ xxx - 圆圈数字
        3. （一）xxx （二）xxx - 中文括号
        4. 1. xxx 2. xxx - 数字加点（在大题内部）
        5. 第1小题 xxx 第2小题 xxx - 显式标记
        6. 数字开头+等式模式（如 100厘米=( )米 26米+15米=( )米）
        """
        sub_questions = []
        
        # 定义多种小题识别模式
        patterns = [
            # 模式1: (1) 或 （1） 带括号的数字
            (r'[(\uff08](\d+)[)\uff09]\s*', 'bracket_num'),
            # 模式2: ①②③等圆圈数字
            (r'[\u2460-\u2473\u3251-\u325f\u32b1-\u32bf]\s*', 'circle_num'),
            # 模式3: （一）（二）中文括号
            (r'[\uff08\(]([一二三四五六七八九十]+)[\uff09\)]\s*', 'chinese_num'),
            # 模式4: 第1小题、第2小题
            (r'第(\d+)小题[：:\s]*', 'explicit_num'),
            # 模式5: 小题1、小题2
            (r'小题(\d+)[：:\s]*', 'small_question'),
            # 模式6: 数字加点 (1. 2. 3.) - 需要确保是题号
            (r'(?:^|[\s])(\d+)[\.、\uff0e]\s*(?=[^\d\s])', 'dot_num'),
        ]
        
        # 尝试每种模式
        for pattern, pattern_type in patterns:
            matches = list(re.finditer(pattern, text))
            
            if len(matches) >= 2:  # 至少要有2个小题才拆分
                # 提取每个小题的内容
                for idx, match in enumerate(matches):
                    start = match.end()
                    # 下一个小题的开始位置，或者是文本末尾
                    end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
                    sub_text = text[start:end].strip()
                    
                    if sub_text and len(sub_text) > 2:
                        # 提取小题编号
                        if pattern_type == 'bracket_num':
                            sub_num = int(match.group(1))
                        elif pattern_type == 'circle_num':
                            # 圆圈数字转普通数字
                            circle_char = match.group(0)[0]
                            if '\u2460' <= circle_char <= '\u2473':
                                sub_num = ord(circle_char) - ord('\u2460') + 1
                            elif '\u3251' <= circle_char <= '\u325f':
                                sub_num = ord(circle_char) - ord('\u3251') + 1
                            else:
                                sub_num = idx + 1
                        elif pattern_type == 'chinese_num':
                            chinese_to_num = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5,
                                            '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
                            sub_num = chinese_to_num.get(match.group(1), idx + 1)
                        else:
                            sub_num = int(match.group(1)) if match.group(1) else idx + 1
                        
                        # 检测小题类型
                        sub_type = self._detect_sub_question_type(sub_text, main_question_type)
                        
                        sub_questions.append(EduQuestionItem(
                            question_number=0,  # 后续设置
                            question_text=sub_text,
                            question_type=sub_type,
                            part_number=part_number,
                            part_title=part_title,
                            sub_number=sub_num,
                        ))
                
                if sub_questions:
                    break  # 找到匹配的模式就停止
        
        # 如果没有找到标准模式，尝试按填空题模式拆分
        if not sub_questions and main_question_type == 'fill_blank':
            sub_questions = self._split_fill_blank_questions(text, part_number, part_title)
        
        return sub_questions
    
    def _split_fill_blank_questions(self, text: str, part_number: int, part_title: str) -> List[EduQuestionItem]:
        """拆分填空题中的多个独立问题
        
        适用于：100厘米=( )米 26米+15米=( )米 这种格式
        每个 xxx=( )xxx 或 xxx=( ) 是一个独立问题
        """
        sub_questions = []
        
        # 模式1: 匹配独立的填空题（包含括号填空）
        # 如: "100厘米=( )米" 或 "26米+15米=( )米"
        fill_blank_pattern = r'([^\s]+?\s*[\(（]\s*[\)）]\s*[^\s]*(?:米|厘米|分米|千米|克|千克|吨|元|角|分|时|分|秒)?)'
        
        matches = list(re.finditer(fill_blank_pattern, text))
        
        if len(matches) >= 2:
            for idx, match in enumerate(matches, 1):
                sub_text = match.group(1).strip()
                if sub_text and len(sub_text) > 3:
                    sub_questions.append(EduQuestionItem(
                        question_number=0,
                        question_text=sub_text,
                        question_type="fill_blank",
                        part_number=part_number,
                        part_title=part_title,
                        sub_number=idx,
                    ))
        
        return sub_questions
    
    def _detect_sub_question_type(self, text: str, main_type: str) -> str:
        """检测小题类型"""
        # 如果有选项，是选择题
        if re.search(r'[ABCD][\.\、\uff0e]', text):
            return "choice"
        
        # 如果有括号或下划线，是填空题
        if re.search(r'\(\s*\)|（\s*）|[_]{2,}|【\s*】', text):
            return "fill_blank"
        
        # 如果是算式，是计算题
        if re.search(r'\d+\s*[+\-xX*/÷×]\s*\d+\s*=', text):
            return "calculation"
        
        # 默认继承大题类型
        return main_type
    
    def _parse_question_result(self, result: Dict[str, Any]) -> EduQuestionItem:
        """解析题目识别结果"""
        # 检查错误
        if "Code" in result:
            return EduQuestionItem(
                question_number=0,
                question_text="",
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        questions = self._extract_questions_from_structured_data(data)
        
        if questions:
            return questions[0]
        
        return EduQuestionItem(
            question_number=0,
            question_text="",
        )
    
    def _parse_formula_result(self, result: Dict[str, Any]) -> OCRResult:
        """解析数学公式识别结果"""
        # 检查错误
        if "Code" in result:
            return OCRResult(
                success=False,
                error_message=result.get("Message", "Unknown error"),
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        # 提取公式内容
        content = data.get("content", "")
        
        return OCRResult(
            success=True,
            text=content,  # LaTeX格式
            confidence=data.get("conf", 0.0),
            raw_result=result,
        )
    
    def _parse_oral_calculation_result(self, result: Dict[str, Any]) -> OCRAnswerResult:
        """解析口算判断题识别结果
        
        返回格式：
        {
            "mathsInfo": [
                {
                    "pos": [{"x": 128, "y": 456}, ...],
                    "result": "right",  # right/wrong/unknown
                    "title": "59 - 25 = 34"
                }
            ]
        }
        """
        # 检查错误
        if "Code" in result:
            return OCRAnswerResult(
                success=False,
                error_message=result.get("Message", "Unknown error"),
            )
        
        # 解析Data字段
        data_str = result.get("Data", "{}")
        if isinstance(data_str, str):
            data = json.loads(data_str)
        else:
            data = data_str
        
        answers = []
        
        # 解析 mathsInfo 列表（注意字段名是 mathsInfo 不是 questions）
        maths_info = data.get("mathsInfo", [])
        for idx, item in enumerate(maths_info, 1):
            # 提取坐标
            pos = item.get("pos", [])
            bbox = None
            if pos and len(pos) >= 4:
                bbox = {
                    "x": pos[0].get("x", 0),
                    "y": pos[0].get("y", 0),
                    "width": pos[2].get("x", 0) - pos[0].get("x", 0),
                    "height": pos[2].get("y", 0) - pos[0].get("y", 0),
                }
            
            answers.append(OCRAnswerItem(
                question_number=idx,
                answer=item.get("result", ""),  # right/wrong/unknown
                confidence=1.0 if item.get("result") in ["right", "wrong"] else 0.5,
                raw_text=item.get("title", ""),  # 题目内容
                bbox=bbox,
            ))
        
        return OCRAnswerResult(
            success=True,
            answers=answers,
            overall_confidence=sum(a.confidence for a in answers) / len(answers) if answers else 0.0,
            raw_result=result,
        )
    
    async def close(self):
        """关闭客户端连接"""
        self._client = None
