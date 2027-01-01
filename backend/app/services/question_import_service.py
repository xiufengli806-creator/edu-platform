"""
Question Import Service
Supports importing questions from PDF and Word documents
"""
import re
import uuid
from typing import List, Dict, Any, Optional, Tuple
from io import BytesIO
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.question import Question, QuestionTag
from app.schemas.question import QuestionContent, QuestionAnswer
from app.services.question_integrity import audit_question, blocking_issues, describe
from app.services.question_authoring import quality_errors


class QuestionImportService:
    """Service for importing questions from documents"""
    
    # Common question patterns
    CHOICE_PATTERN = re.compile(
        r'(\d+)[\.、\s]+(.+?)\s*\n\s*([Aa][\.、\)]\s*.+?)\s*\n\s*([Bb][\.、\)]\s*.+?)\s*\n\s*([Cc][\.、\)]\s*.+?)\s*\n\s*([Dd][\.、\)]\s*.+?)(?=\n\s*\d+[\.、\s]|$)',
        re.DOTALL
    )
    
    FILL_BLANK_PATTERN = re.compile(
        r'(\d+)[\.、\s]+(.+?)(?=答案[：:]\s*(.+?)(?=\d+[\.、\s]|$))',
        re.DOTALL
    )
    
    SHORT_ANSWER_PATTERN = re.compile(
        r'(\d+)[\.、\s]+(.+?)(?=答案[：:]\s*(.+?)(?=\d+[\.、\s]|$))',
        re.DOTALL
    )
    
    # Answer patterns
    ANSWER_PATTERN = re.compile(r'答案[：:]\s*([A-Da-d]|[①②③④⑤⑥⑦⑧⑨⑩]+|.+?)(?=\n|解析|$)', re.DOTALL)
    ANALYSIS_PATTERN = re.compile(r'解析[：:]\s*(.+?)(?=\n\s*\d+[\.、\s]|$)', re.DOTALL)
    
    @staticmethod
    def extract_text_from_pdf(file_content: bytes) -> str:
        """Extract text from PDF file"""
        try:
            import pdfplumber
            
            text_parts = []
            with pdfplumber.open(BytesIO(file_content)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            
            return '\n'.join(text_parts)
        except ImportError:
            raise RuntimeError("pdfplumber not installed. Please install it with: pip install pdfplumber")
        except Exception as e:
            raise RuntimeError(f"Failed to extract text from PDF: {str(e)}")
    
    @staticmethod
    def extract_text_from_word(file_content: bytes) -> str:
        """Extract text from Word document"""
        try:
            from docx import Document
            
            doc = Document(BytesIO(file_content))
            text_parts = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = ' '.join(cell.text.strip() for cell in row.cells)
                    if row_text.strip():
                        text_parts.append(row_text)
            
            return '\n'.join(text_parts)
        except ImportError:
            raise RuntimeError("python-docx not installed. Please install it with: pip install python-docx")
        except Exception as e:
            raise RuntimeError(f"Failed to extract text from Word document: {str(e)}")
    
    @staticmethod
    def parse_choice_question(text: str) -> List[Dict[str, Any]]:
        """Parse choice questions from text"""
        questions = []
        
        # Normalize text: convert full-width characters to half-width
        # Full-width numbers: ０１２３４５６７８９ -> 0123456789
        # Full-width punctuation: ．，、（） -> .,()
        normalized_text = QuestionImportService._normalize_text(text)
        
        # Split by question numbers (supports both half-width and full-width)
        question_blocks = re.split(r'\n\s*(?=\d+[\.、\s])', normalized_text)
        
        for block in question_blocks:
            if not block.strip():
                continue
            
            # Try to parse as choice question
            choice_result = QuestionImportService._parse_single_choice(block)
            if choice_result:
                questions.append(choice_result)
        
        return questions
    
    @staticmethod
    def _parse_single_choice(text: str) -> Optional[Dict[str, Any]]:
        """Parse a single choice question from text block"""
        # Extract question number and text
        header_match = re.match(r'(\d+)[\.、\s]+(.+)', text, re.DOTALL)
        if not header_match:
            return None
        
        question_num = header_match.group(1)
        remaining_text = header_match.group(2)
        
        # Extract options - improved pattern to handle various formats
        options = []
        
        # Pattern 1: A. xxx B. xxx C. xxx D. xxx (on same line or multiple lines)
        option_pattern = re.compile(
            r'([A-Da-d])[\.、\)]\s*([^A-Da-d\.、\)]+?)(?=\s*[A-Da-d][\.、\)]|\s*答案|\s*$)',
            re.DOTALL
        )
        
        for match in option_pattern.finditer(remaining_text):
            option_text = match.group(2).strip()
            if option_text and len(option_text) > 0:
                options.append(option_text)
        
        # If no options found, try another approach - look for options on separate lines
        if len(options) < 2:
            lines = remaining_text.split('\n')
            for line in lines:
                line = line.strip()
                # Match: A. xxx or A、xxx or A）xxx or A．xxx
                opt_match = re.match(r'([A-Da-d])[\.、\)．]\s*(.+)', line)
                if opt_match:
                    option_text = opt_match.group(2).strip()
                    if option_text:
                        options.append(option_text)
        
        # Extract question text (before options)
        question_text = remaining_text
        first_option_match = re.search(r'[Aa][\.、\)．]', remaining_text)
        if first_option_match:
            question_text = remaining_text[:first_option_match.start()].strip()
        
        # Extract answer - support multiple formats
        answer = None
        answer_patterns = [
            r'答案[：:]\s*([A-Da-d])',  # 答案：A
            r'答案[：:]\s*（([A-Da-d])）',  # 答案：（A）
            r'【答案】\s*([A-Da-d])',  # 【答案】A
            r'\(\s*答案[：:]\s*([A-Da-d])\s*\)',  # (答案：A)
        ]
        for pattern in answer_patterns:
            answer_match = re.search(pattern, text)
            if answer_match:
                answer = answer_match.group(1).upper()
                break
        
        # Extract analysis
        analysis_match = re.search(r'解析[：:]\s*(.+?)(?=\n\s*\d+[\.、\s]|$)', text, re.DOTALL)
        analysis = analysis_match.group(1).strip() if analysis_match else None
        
        # Only return if we have valid question text and at least 2 options
        if question_text and len(options) >= 2:
            return {
                'question_type': 'choice',
                'content': {
                    'text': question_text,
                    'options': options,
                },
                'answer': {
                    'correct': answer or '',
                    'explanation': analysis,
                },
                'analysis': analysis,
            }
        
        return None
    
    @staticmethod
    def parse_fill_blank_question(text: str) -> List[Dict[str, Any]]:
        """Parse fill-in-the-blank questions from text"""
        questions = []
        
        # Normalize text
        normalized_text = QuestionImportService._normalize_text(text)
        
        # Split by question numbers
        question_blocks = re.split(r'\n\s*(?=\d+[\.、\s])', normalized_text)
        
        for block in question_blocks:
            if not block.strip():
                continue
            
            result = QuestionImportService._parse_single_fill_blank(block)
            if result:
                questions.append(result)
        
        return questions
    
    @staticmethod
    def _parse_single_fill_blank(text: str) -> Optional[Dict[str, Any]]:
        """Parse a single fill-in-the-blank question"""
        # Extract question number and text
        header_match = re.match(r'(\d+)[\.、\s]+(.+)', text, re.DOTALL)
        if not header_match:
            return None
        
        remaining_text = header_match.group(2)
        
        # Look for blanks - expanded patterns
        # (  ) or （  ） or ____ or [  ] or 【  】
        has_blank = re.search(
            r'\(\s*\)|（\s*）|[_]{2,}|\[\s*\]|【\s*】|\(\s*\s*\)|\uff08\s*\uff09',
            remaining_text
        )
        
        # Also check for questions with "填空" keyword
        is_fill_blank_type = '填空' in text or '填一填' in text
        
        if not has_blank and not is_fill_blank_type:
            return None
        
        # Extract question text (before answer)
        answer_match = re.search(r'答案[：:]', remaining_text)
        if answer_match:
            question_text = remaining_text[:answer_match.start()].strip()
        else:
            question_text = remaining_text.strip()
        
        # Must have some content
        if len(question_text) < 3:
            return None
        
        # Extract answer
        answer_patterns = [
            r'答案[：:]\s*(.+?)(?=\n解析|\n\s*\d+[\.、\s]|$)',
            r'【答案】\s*(.+?)(?=\n|$)',
        ]
        answer_text = ''
        for pattern in answer_patterns:
            answer_match = re.search(pattern, text, re.DOTALL)
            if answer_match:
                answer_text = answer_match.group(1).strip()
                break
        
        # Extract analysis
        analysis_match = re.search(r'解析[：:]\s*(.+?)(?=\n\s*\d+[\.、\s]|$)', text, re.DOTALL)
        analysis = analysis_match.group(1).strip() if analysis_match else None
        
        return {
            'question_type': 'fill_blank',
            'content': {
                'text': question_text,
            },
            'answer': {
                'correct': answer_text,
                'explanation': analysis,
            },
            'analysis': analysis,
        }
    
    @staticmethod
    def parse_short_answer_question(text: str) -> List[Dict[str, Any]]:
        """Parse short answer questions from text"""
        questions = []
        
        # Normalize text
        normalized_text = QuestionImportService._normalize_text(text)
        
        # Split by question numbers
        question_blocks = re.split(r'\n\s*(?=\d+[\.、\s])', normalized_text)
        
        for block in question_blocks:
            if not block.strip():
                continue
            
            result = QuestionImportService._parse_single_short_answer(block)
            if result:
                questions.append(result)
        
        return questions
    
    @staticmethod
    def _parse_single_short_answer(text: str) -> Optional[Dict[str, Any]]:
        """Parse a single short answer question"""
        # Extract question number and text
        header_match = re.match(r'(\d+)[\.、\s]+(.+)', text, re.DOTALL)
        if not header_match:
            return None
        
        remaining_text = header_match.group(2)
        
        # Check if it's not a choice question (no options)
        if re.search(r'[A-Da-d][\.、\)．]\s*.+', remaining_text):
            return None
        
        # Check if it's not a fill blank (no blanks)
        if re.search(r'\(\s*\)|（\s*）|[_]{2,}|\[\s*\]|【\s*】', remaining_text):
            return None
        
        # Extract question text (before answer)
        answer_match = re.search(r'答案[：:]', remaining_text)
        if answer_match:
            question_text = remaining_text[:answer_match.start()].strip()
        else:
            question_text = remaining_text.strip()
        
        # Must have substantial content (at least 5 characters)
        if len(question_text) < 5:
            return None
        
        # Extract answer - support multiple formats
        answer_patterns = [
            r'答案[：:]\s*(.+?)(?=\n解析|\n\s*\d+[\.、\s]|$)',
            r'【答案】\s*(.+?)(?=\n|$)',
        ]
        answer_text = ''
        for pattern in answer_patterns:
            answer_match = re.search(pattern, text, re.DOTALL)
            if answer_match:
                answer_text = answer_match.group(1).strip()
                break
        
        # Extract analysis
        analysis_match = re.search(r'解析[：:]\s*(.+?)(?=\n\s*\d+[\.、\s]|$)', text, re.DOTALL)
        analysis = analysis_match.group(1).strip() if analysis_match else None
        
        return {
            'question_type': 'short_answer',
            'content': {
                'text': question_text,
            },
            'answer': {
                'correct': answer_text,
                'explanation': analysis,
            },
            'analysis': analysis,
        }
    
    @staticmethod
    def _normalize_text(text: str) -> str:
        """Normalize text by converting full-width characters to half-width"""
        # Full-width to half-width mapping
        result = []
        for char in text:
            code = ord(char)
            # Full-width numbers (０-９: FF10-FF19) -> half-width (0-9: 30-39)
            if 0xFF10 <= code <= 0xFF19:
                result.append(chr(code - 0xFF10 + 0x30))
            # Full-width uppercase letters (Ａ-Ｚ: FF21-FF3A) -> half-width (A-Z: 41-5A)
            elif 0xFF21 <= code <= 0xFF3A:
                result.append(chr(code - 0xFF21 + 0x41))
            # Full-width lowercase letters (ａ-ｚ: FF41-FF5A) -> half-width (a-z: 61-7A)
            elif 0xFF41 <= code <= 0xFF5A:
                result.append(chr(code - 0xFF41 + 0x61))
            # Full-width period (．: FF0E) -> half-width period (. : 2E)
            elif char == '．':
                result.append('.')
            # Full-width comma (，: FF0C) -> half-width comma
            elif char == '，':
                result.append(',')
            # Full-width parentheses （） -> ()
            elif char == '（':
                result.append('(')
            elif char == '）':
                result.append(')')
            # Full-width colon (：: FF1A) -> half-width colon
            elif char == '：':
                result.append(':')
            else:
                result.append(char)
        return ''.join(result)
    
    @staticmethod
    def parse_questions_from_text(text: str, question_type: str = 'auto') -> List[Dict[str, Any]]:
        """
        Parse questions from extracted text
        
        Args:
            text: The extracted text from document
            question_type: 'choice', 'fill_blank', 'short_answer', or 'auto' for auto-detection
        
        Returns:
            List of parsed question dictionaries
        """
        all_questions = []
        
        if question_type == 'auto' or question_type == 'choice':
            choice_questions = QuestionImportService.parse_choice_question(text)
            all_questions.extend(choice_questions)
        
        if question_type == 'auto' or question_type == 'fill_blank':
            fill_blank_questions = QuestionImportService.parse_fill_blank_question(text)
            # Avoid duplicates with choice questions
            existing_texts = {q['content']['text'] for q in all_questions}
            for q in fill_blank_questions:
                if q['content']['text'] not in existing_texts:
                    all_questions.append(q)
        
        if question_type == 'auto' or question_type == 'short_answer':
            short_answer_questions = QuestionImportService.parse_short_answer_question(text)
            # Avoid duplicates
            existing_texts = {q['content']['text'] for q in all_questions}
            for q in short_answer_questions:
                if q['content']['text'] not in existing_texts:
                    all_questions.append(q)
        
        return all_questions
    
    @staticmethod
    async def import_from_file(
        db: AsyncSession,
        file_content: bytes,
        file_type: str,
        subject: str,
        created_by: str,
        grade: Optional[int] = None,
        difficulty: int = 3,
        question_type: str = 'auto',
    ) -> Tuple[List[Question], List[Dict[str, Any]]]:
        """
        Import questions from file
        
        Args:
            db: Database session
            file_content: File content as bytes
            file_type: 'pdf' or 'docx'
            subject: Subject of questions
            created_by: User ID who is importing
            grade: Grade level (optional)
            difficulty: Default difficulty (1-5)
            question_type: 'choice', 'fill_blank', 'short_answer', or 'auto'
        
        Returns:
            Tuple of (created questions, parse errors)
        """
        subject = {"英语": "EN", "语文": "ZH", "数学": "MA"}.get(subject, subject)
        # Extract text from file
        if file_type == 'pdf':
            text = QuestionImportService.extract_text_from_pdf(file_content)
        elif file_type in ('docx', 'doc'):
            text = QuestionImportService.extract_text_from_word(file_content)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        # Parse questions from text
        parsed_questions = QuestionImportService.parse_questions_from_text(text, question_type)
        
        # Create questions in database
        created_questions = []
        errors = []
        question_ids = []
        
        for i, parsed in enumerate(parsed_questions):
            try:
                # 入库前结构校验：OCR/文本解析常把答案丢干净，这样的题不能进学生端
                blocking = quality_errors(
                    parsed['question_type'],
                    parsed['content'],
                    parsed['answer'],
                    parsed.get('analysis'),
                )
                if blocking:
                    errors.append({
                        'index': i,
                        'content': parsed['content'].get('text', '')[:100],
                        'error': f"题目结构不完整，已驳回：{describe(blocking)}",
                    })
                    continue

                question = Question(
                    subject=subject,
                    grade=grade,
                    question_type=parsed['question_type'],
                    difficulty=difficulty,
                    content=parsed['content'],
                    answer=parsed['answer'],
                    analysis=parsed.get('analysis'),
                    source='import',
                    status='pending',
                    created_by=created_by,
                )
                db.add(question)
                await db.flush()
                question_ids.append(question.id)
            except Exception as e:
                errors.append({
                    'index': i,
                    'content': parsed['content'].get('text', '')[:100],
                    'error': str(e),
                })
        
        # Reload questions with relationships
        if question_ids:
            from sqlalchemy import select
            from sqlalchemy.orm import selectinload
            result = await db.execute(
                select(Question)
                .options(selectinload(Question.tags), selectinload(Question.knowledge_points))
                .where(Question.id.in_(question_ids))
            )
            created_questions = list(result.scalars().all())
        
        return created_questions, errors
    
    @staticmethod
    async def preview_import(
        file_content: bytes,
        file_type: str,
        question_type: str = 'auto',
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Preview questions from file without importing
        
        Returns:
            Tuple of (parsed questions, extracted text)
        """
        # Extract text from file
        if file_type == 'pdf':
            text = QuestionImportService.extract_text_from_pdf(file_content)
        elif file_type in ('docx', 'doc'):
            text = QuestionImportService.extract_text_from_word(file_content)
        else:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        # Parse questions from text
        parsed_questions = QuestionImportService.parse_questions_from_text(text, question_type)
        
        return parsed_questions, text
