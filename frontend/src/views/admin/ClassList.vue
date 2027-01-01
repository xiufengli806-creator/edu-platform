<template>
  <div class="class-list-page">
    <PageHeader title="班级管理" description="维护班级信息与师生归属">
      <template #actions>
        <el-button type="primary" @click="showCreateDialog" :icon="Plus">
          新建班级
        </el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="班级名称">
          <el-input v-model="filters.name" placeholder="搜索班级名称" clearable @clear="loadClasses" @keyup.enter="loadClasses" />
        </el-form-item>
        <el-form-item label="年级">
          <el-select v-model="filters.grade" placeholder="全部年级" clearable>
            <el-option v-for="g in 12" :key="g" :label="`${g}年级`" :value="g" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadClasses">搜索</el-button>
        </el-form-item>
      </el-form>
    </PanelCard>

    <div class="class-grid">
      <div v-for="cls in classes" :key="cls.id" class="class-card" @click="showClassDetail(cls)">
        <div class="class-header">
          <div class="class-icon">
            <el-icon :size="22"><School /></el-icon>
          </div>
          <div class="class-info">
            <h3>{{ cls.name }}</h3>
            <span v-if="cls.grade" class="grade-tag">{{ cls.grade }}年级</span>
          </div>
        </div>
        <div class="class-stats">
          <div class="stat">
            <span class="stat-value">{{ cls.student_count }}</span>
            <span class="stat-label">学生</span>
          </div>
          <div class="stat">
            <span class="stat-value">{{ cls.teacher_count }}</span>
            <span class="stat-label">教师</span>
          </div>
        </div>
        <div class="class-actions">
          <el-button type="primary" link size="small" @click.stop="showEditDialog(cls)">编辑</el-button>
          <el-button type="danger" link size="small" @click.stop="handleDelete(cls)">删除</el-button>
        </div>
      </div>
    </div>

    <div class="pagination-wrapper">
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :total="pagination.total"
        :page-sizes="[12, 24, 48]"
        layout="total, sizes, prev, pager, next"
        @size-change="loadClasses"
        @current-change="loadClasses"
      />
    </div>
    
    <!-- Create/Edit Dialog -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑班级' : '新建班级'"
      width="500px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="80px">
        <el-form-item label="班级名称" prop="name">
          <el-input v-model="form.name" placeholder="请输入班级名称" />
        </el-form-item>
        <el-form-item label="年级" prop="grade">
          <el-select v-model="form.grade" placeholder="请选择年级">
            <el-option v-for="g in 12" :key="g" :label="`${g}年级`" :value="g" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="请输入班级描述" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">确定</el-button>
      </template>
    </el-dialog>
    
    <!-- Class Detail Dialog -->
    <el-dialog
      v-model="detailVisible"
      :title="currentClass?.name"
      width="800px"
      destroy-on-close
    >
      <el-tabs v-model="activeTab">
        <el-tab-pane label="学生列表" name="students">
          <div class="tab-header">
            <el-button type="primary" size="small" @click="showAddStudentDialog">添加学生</el-button>
          </div>
          <el-table :data="classDetail?.students" stripe max-height="400">
            <el-table-column prop="username" label="用户名" />
            <el-table-column prop="real_name" label="姓名" />
            <el-table-column prop="student_number" label="学号" />
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button type="danger" link size="small" @click="removeStudent(row)">移除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="教师列表" name="teachers">
          <div class="tab-header">
            <el-button type="primary" size="small" @click="showAddTeacherDialog">添加教师</el-button>
          </div>
          <el-table :data="classDetail?.teachers" stripe max-height="400">
            <el-table-column prop="username" label="用户名" />
            <el-table-column prop="real_name" label="姓名" />
            <el-table-column prop="subjects" label="教授科目" />
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button type="danger" link size="small" @click="removeTeacher(row)">移除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-dialog>
    
    <!-- Add Student Dialog -->
    <el-dialog v-model="addStudentVisible" title="添加学生" width="500px">
      <el-select v-model="selectedStudents" multiple placeholder="选择学生" style="width: 100%">
        <el-option
          v-for="student in availableStudents"
          :key="student.id"
          :label="student.real_name || student.username"
          :value="student.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="addStudentVisible = false">取消</el-button>
        <el-button type="primary" :loading="addingStudent" @click="handleAddStudents">确定</el-button>
      </template>
    </el-dialog>
    
    <!-- Add Teacher Dialog -->
    <el-dialog v-model="addTeacherVisible" title="添加教师" width="500px">
      <el-select v-model="selectedTeachers" multiple placeholder="选择教师" style="width: 100%">
        <el-option
          v-for="teacher in availableTeachers"
          :key="teacher.id"
          :label="teacher.real_name || teacher.username"
          :value="teacher.id"
        />
      </el-select>
      <template #footer>
        <el-button @click="addTeacherVisible = false">取消</el-button>
        <el-button type="primary" :loading="addingTeacher" @click="handleAddTeachers">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, School } from '@element-plus/icons-vue'
import type { FormInstance, FormRules } from 'element-plus'
import { classesApi, type ClassInfo, type ClassDetail, type ClassCreate } from '@/api/classes'
import { usersApi, type User } from '@/api/users'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const loading = ref(false)
const submitting = ref(false)
const classes = ref<ClassInfo[]>([])
const dialogVisible = ref(false)
const isEdit = ref(false)
const editingId = ref('')
const formRef = ref<FormInstance>()

const filters = reactive({
  name: '',
  grade: undefined as number | undefined,
})

const pagination = reactive({
  page: 1,
  pageSize: 12,
  total: 0,
})

const form = reactive({
  name: '',
  grade: undefined as number | undefined,
  description: '',
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入班级名称', trigger: 'blur' }],
}

// Detail dialog
const detailVisible = ref(false)
const currentClass = ref<ClassInfo | null>(null)
const classDetail = ref<ClassDetail | null>(null)
const activeTab = ref('students')

// Add student/teacher
const addStudentVisible = ref(false)
const addTeacherVisible = ref(false)
const selectedStudents = ref<string[]>([])
const selectedTeachers = ref<string[]>([])
const availableStudents = ref<User[]>([])
const availableTeachers = ref<User[]>([])
const addingStudent = ref(false)
const addingTeacher = ref(false)

onMounted(() => {
  loadClasses()
})

async function loadClasses() {
  loading.value = true
  try {
    const res = await classesApi.getList({
      page: pagination.page,
      page_size: pagination.pageSize,
      ...filters,
    })
    classes.value = res.items
    pagination.total = res.total
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}

function showCreateDialog() {
  isEdit.value = false
  editingId.value = ''
  Object.assign(form, { name: '', grade: undefined, description: '' })
  dialogVisible.value = true
}

function showEditDialog(cls: ClassInfo) {
  isEdit.value = true
  editingId.value = cls.id
  Object.assign(form, {
    name: cls.name,
    grade: cls.grade,
    description: cls.description || '',
  })
  dialogVisible.value = true
}

async function handleSubmit() {
  const valid = await formRef.value?.validate()
  if (!valid) return

  submitting.value = true
  try {
    const data: ClassCreate = {
      name: form.name,
      grade: form.grade,
      description: form.description || undefined,
    }
    if (isEdit.value) {
      await classesApi.update(editingId.value, data)
      ElMessage.success('更新成功')
    } else {
      await classesApi.create(data)
      ElMessage.success('创建成功')
    }
    dialogVisible.value = false
    loadClasses()
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

async function handleDelete(cls: ClassInfo) {
  try {
    await ElMessageBox.confirm(`确定要删除班级 "${cls.name}" 吗？`, '确认删除', { type: 'warning' })
    await classesApi.delete(cls.id)
    ElMessage.success('删除成功')
    loadClasses()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '删除失败')
    }
  }
}

async function showClassDetail(cls: ClassInfo) {
  currentClass.value = cls
  try {
    classDetail.value = await classesApi.getById(cls.id)
    detailVisible.value = true
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '加载详情失败')
  }
}

async function showAddStudentDialog() {
  selectedStudents.value = []
  try {
    const res = await usersApi.getList({ page: 1, page_size: 100, role: 'student' })
    // Filter out already added students
    const existingIds = classDetail.value?.students.map(s => s.id) || []
    availableStudents.value = res.items.filter(u => !existingIds.includes(u.id))
    addStudentVisible.value = true
  } catch (error: any) {
    ElMessage.error('加载学生列表失败')
  }
}

async function showAddTeacherDialog() {
  selectedTeachers.value = []
  try {
    const res = await usersApi.getList({ page: 1, page_size: 100, role: 'teacher' })
    const existingIds = classDetail.value?.teachers.map(t => t.id) || []
    availableTeachers.value = res.items.filter(u => !existingIds.includes(u.id))
    addTeacherVisible.value = true
  } catch (error: any) {
    ElMessage.error('加载教师列表失败')
  }
}

async function handleAddStudents() {
  if (selectedStudents.value.length === 0) return
  addingStudent.value = true
  try {
    classDetail.value = await classesApi.addStudents(currentClass.value!.id, selectedStudents.value)
    addStudentVisible.value = false
    ElMessage.success('添加成功')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '添加失败')
  } finally {
    addingStudent.value = false
  }
}

async function handleAddTeachers() {
  if (selectedTeachers.value.length === 0) return
  addingTeacher.value = true
  try {
    classDetail.value = await classesApi.addTeachers(currentClass.value!.id, selectedTeachers.value)
    addTeacherVisible.value = false
    ElMessage.success('添加成功')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '添加失败')
  } finally {
    addingTeacher.value = false
  }
}

async function removeStudent(student: any) {
  try {
    await ElMessageBox.confirm(`确定要移除学生 "${student.real_name || student.username}" 吗？`, '确认移除', { type: 'warning' })
    classDetail.value = await classesApi.removeStudent(currentClass.value!.id, student.id)
    ElMessage.success('移除成功')
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '移除失败')
    }
  }
}

async function removeTeacher(teacher: any) {
  try {
    await ElMessageBox.confirm(`确定要移除教师 "${teacher.real_name || teacher.username}" 吗？`, '确认移除', { type: 'warning' })
    classDetail.value = await classesApi.removeTeacher(currentClass.value!.id, teacher.id)
    ElMessage.success('移除成功')
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.response?.data?.detail || '移除失败')
    }
  }
}
</script>

<style scoped>
.class-list-page {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.class-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.class-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 18px;
  box-shadow: var(--shadow-sm);
  cursor: pointer;
  transition: border-color var(--transition-fast), transform var(--transition-fast);
}

.class-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--color-primary) 35%, var(--border-base));
}

.class-header {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.class-icon {
  width: 44px;
  height: 44px;
  background: var(--color-primary);
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-inverse);
}

.class-info h3 {
  font-family: var(--font-family-sans);
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin: 0 0 4px 0;
}

.grade-tag {
  font-size: 12px;
  color: var(--text-tertiary);
}

.class-stats {
  display: flex;
  gap: 28px;
  margin-bottom: 14px;
}

.stat {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-family: var(--font-family-display);
  font-size: 22px;
  font-weight: 700;
  color: var(--text-primary);
}

.stat-label {
  font-size: 12px;
  color: var(--text-tertiary);
}

.class-actions {
  display: flex;
  gap: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--border-light);
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
}

.tab-header {
  margin-bottom: 16px;
}
</style>
