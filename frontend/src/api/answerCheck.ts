/**
 * 单题即时判分 API（答题反馈层 P2）
 *
 * 只读接口：不写会话、不写画像，专给「一题一反馈」的练习流使用。
 * 判分口径与整卷提交完全一致（后端复用同一个 _judge_answer），不会出现
 * 「即时说对了、交卷算错了」的分歧。最终落库仍由各模块自己的 submit 完成。
 */
import request from '@/utils/request'

export interface AnswerCheckResult {
  question_id: string
  question_type: string
  student_answer: string
  /** 1=对 0=错 */
  is_correct: number
  correct_answer: string
  explanation: string
}

export async function checkAnswer(
  questionId: string,
  studentAnswer: string,
): Promise<AnswerCheckResult> {
  const res = await request.post(`/api/v1/questions/${questionId}/check`, {
    student_answer: studentAnswer,
  })
  return res.data
}
