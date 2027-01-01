/**
 * Classes API
 */
import request from '@/utils/request'

export interface ClassInfo {
  id: string
  name: string
  grade: number | null
  description: string | null
  created_at: string
  updated_at: string
  student_count: number
  teacher_count: number
}

export interface StudentBrief {
  id: string
  user_id: string
  username: string
  real_name: string | null
  grade: number | null
  student_number: string | null
}

export interface TeacherBrief {
  id: string
  user_id: string
  username: string
  real_name: string | null
  subjects: string | null
}

export interface ClassDetail extends ClassInfo {
  students: StudentBrief[]
  teachers: TeacherBrief[]
}

export interface ClassListResponse {
  items: ClassInfo[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface ClassCreate {
  name: string
  grade?: number
  description?: string
}

export interface ClassUpdate {
  name?: string
  grade?: number
  description?: string
}

export interface ClassListParams {
  page?: number
  page_size?: number
  grade?: number
  name?: string
}

export const classesApi = {
  /**
   * Get my classes (for teachers)
   */
  async getMyClasses(): Promise<ClassInfo[]> {
    const response = await request.get('/api/v1/classes/my-classes')
    return response.data
  },

  /**
   * Get class list
   */
  async getList(params: ClassListParams = {}): Promise<ClassListResponse> {
    const response = await request.get('/api/v1/classes', { params })
    return response.data
  },

  /**
   * Create class
   */
  async create(data: ClassCreate): Promise<ClassInfo> {
    const response = await request.post('/api/v1/classes', data)
    return response.data
  },

  /**
   * Get class by ID
   */
  async getById(id: string): Promise<ClassDetail> {
    const response = await request.get(`/api/v1/classes/${id}`)
    return response.data
  },

  /**
   * Update class
   */
  async update(id: string, data: ClassUpdate): Promise<ClassInfo> {
    const response = await request.patch(`/api/v1/classes/${id}`, data)
    return response.data
  },

  /**
   * Delete class
   */
  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/classes/${id}`)
  },

  /**
   * Add students to class
   */
  async addStudents(id: string, studentIds: string[]): Promise<ClassDetail> {
    const response = await request.post(`/api/v1/classes/${id}/students`, { student_ids: studentIds })
    return response.data
  },

  /**
   * Remove student from class
   */
  async removeStudent(classId: string, studentId: string): Promise<ClassDetail> {
    const response = await request.delete(`/api/v1/classes/${classId}/students/${studentId}`)
    return response.data
  },

  /**
   * Add teachers to class
   */
  async addTeachers(id: string, teacherIds: string[]): Promise<ClassDetail> {
    const response = await request.post(`/api/v1/classes/${id}/teachers`, { teacher_ids: teacherIds })
    return response.data
  },

  /**
   * Remove teacher from class
   */
  async removeTeacher(classId: string, teacherId: string): Promise<ClassDetail> {
    const response = await request.delete(`/api/v1/classes/${classId}/teachers/${teacherId}`)
    return response.data
  },
}

// Export individual functions for convenience
export const getMyClasses = classesApi.getMyClasses
