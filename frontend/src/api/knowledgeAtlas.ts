import request from "@/utils/request";
import type { PracticeQuestion, PracticeAnswerPayload, PracticeSubmitResult } from "./explanations";
export interface KnowledgeAtlasNode {
  id: string;
  code: string | null;
  name: string;
  subject: string;
  curriculum?: string | null;
  grade: number | null;
  level: string | null;
  term: string | null;
  unit: string | null;
  unit_title: string | null;
  strand: string;
  classification_status: string;
  content_review: string;
  source_status: string;
  description: string | null;
  curriculum_warning: string | null;
  curriculum_warning_label?: string | null;
  curriculum_source_url?: string | null;
  content_warning?: string | null;
  content_source?: {
    url: string;
    label: string;
    edition: string;
    pages: string;
  } | null;
  source_refs: {
    content_id: string;
    source_file: string;
    source_path: string;
    review: string;
  }[];
  explanation_id: string | null;
  content_status: "available_pending_review" | "missing";
  practice_count: number;
  performance_task_count?: number;
  cross_stage_prerequisites?: {
    name: string;
    level: string;
    explanation_id: string;
    evidence: string;
  }[];
  performance_progress?: {
    status: "submitted" | "feedback_received" | "revision_submitted" | "revision_reviewed";
    submission_id: string;
  };
  mastery_status?: string;
}
export interface AtlasEditionEntry {
  section_code?: string;
  id: string;
  unit: string;
  order: number;
  kind: string;
  lesson_number: number | null;
  title: string;
  page?: number;
  part_pages?: Record<string, number>;
  part_titles?: string[];
  source_url?: string;
  knowledge_point_id: string | null;
  binding_status: string;
  content_review: string;
  preview?: {
    source_url: string;
    scope: string;
    practice: { prompt: string; answer: string };
  };
  resource_candidates?: {
    knowledge_point_id: string;
    review_status: string;
    scope_note: string;
  }[];
}
export interface AtlasEdition {
  id: string;
  subject: string;
  label: string;
  status: string;
  grade?: number | null;
  term?: string | null;
  stage?: "primary" | "junior" | "senior";
  module?: string | null;
  source_url?: string;
  source_scope?: string;
  source_image_url?: string;
  directory_scope?: string;
  version_note: string;
  entries: AtlasEditionEntry[];
}
export interface KnowledgeAtlasResponse {
  schema_version: number;
  subject: string;
  subject_name: string;
  strands: { id: string; name: string; description: string }[];
  nodes: KnowledgeAtlasNode[];
  edges: { source: string; target: string; type: string; evidence: string }[];
  mastery_available: boolean;
  review_note: string;
  editions: AtlasEdition[];
  curriculum_profile: {
    label: string;
    region_name: string;
    publisher_label: string;
    preferred_revision: string;
    legacy_label: string;
    directory_status: string;
    note: string;
    status?: string;
    candidate_banner?: string;
    textbook_family?: string | null;
  } | null;
  standard_bridge?: {
    id?: string;
    label?: string;
    stage: string;
    status?: string;
    grade_range?: number[];
    revision?: string;
    note: string;
    source_url?: string;
    topics: {
      id: string;
      title: string;
      bridge: string;
      next: string;
      pdf_page: number;
      printed_page: string;
    }[];
  } | null;
  summary: {
    points: number;
    with_explanation: number;
    with_practice: number;
    reviewed_edges: number;
  };
}
export async function getKnowledgeAtlas(
  subject: "MA" | "ZH" | "EN",
  includeMastery = false,
  stage: "primary" | "junior" | "senior" = "primary",
) {
  const response = await request.get<KnowledgeAtlasResponse>(
    "/api/v1/knowledge-graph/atlas",
    {
      params: { subject, include_mastery: includeMastery, stage },
    },
  );
  return response.data;
}

export interface AtlasQuestionPage {
  example: (PracticeQuestion & { analysis: string; correct_answer: string }) | null;
  total: number;
  questions: PracticeQuestion[];
}

function atlasQuestionsPath(pointId: string) {
  return `/api/v1/explanations/by-knowledge-point/${encodeURIComponent(pointId)}/atlas-questions`;
}

export async function getAtlasQuestions(pointId: string, offset = 0, limit = 2) {
  return (await request.get<AtlasQuestionPage>(atlasQuestionsPath(pointId), { params: { offset, limit } })).data;
}

export async function submitAtlasQuestion(pointId: string, answer: PracticeAnswerPayload) {
  return (await request.post<PracticeSubmitResult>(`${atlasQuestionsPath(pointId)}/submit`, answer)).data;
}
