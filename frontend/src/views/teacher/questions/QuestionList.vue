<template>
  <div class="question-list">
    <!-- 左侧树形导航 -->
    <div class="left-sidebar">
      <CategoryTree
        :data="treeData"
        title="题目分类"
        @node-click="handleTreeNodeClick"
        @refresh="loadTreeData"
      />
    </div>

    <!-- 右侧内容区 -->
    <div class="right-content">
      <PageHeader title="题库管理" :description="currentTreeNode?.label">
        <template #actions>
          <el-button @click="$router.push('/teacher/question-review')">待审题目</el-button>
          <el-button type="success" @click="showImportDialog">
            <el-icon><Upload /></el-icon>
            导入试题
          </el-button>
          <el-button type="primary" @click="showCreateDialog">
            <el-icon><Plus /></el-icon>
            新建题目
          </el-button>
        </template>
      </PageHeader>

      <!-- 搜索筛选 -->
      <PanelCard>
        <el-form :inline="true" class="search-form">
          <el-form-item label="题型">
            <el-select v-model="filters.question_type" placeholder="全部题型" clearable @change="loadQuestions">
              <el-option label="选择题" value="choice" />
              <el-option label="填空题" value="fill_blank" />
              <el-option label="简答题" value="short_answer" />
              <el-option label="作文" value="essay" />
            </el-select>
          </el-form-item>
          <el-form-item label="难度">
            <el-select v-model="filters.difficulty" placeholder="全部难度" clearable @change="loadQuestions">
              <el-option label="简单" :value="1" />
              <el-option label="较易" :value="2" />
              <el-option label="中等" :value="3" />
              <el-option label="较难" :value="4" />
              <el-option label="困难" :value="5" />
            </el-select>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="loadQuestions">搜索</el-button>
          </el-form-item>
        </el-form>
      </PanelCard>

      <!-- 题目列表 -->
      <PanelCard flush>
        <el-table :data="questions" v-loading="loading" stripe>
          <el-table-column prop="subject" label="学科" width="80" />
          <el-table-column label="题干" min-width="300">
            <template #default="{ row }">
              <div class="question-content">
                {{ row.content.text }}
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="question_type" label="题型" width="100">
            <template #default="{ row }">
              <el-tag :type="getTypeTagType(row.question_type)">
                {{ getTypeName(row.question_type) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="90">
            <template #default="{ row }"><el-tag :type="row.status === 'pending' ? 'warning' : row.status === 'disabled' ? 'info' : 'success'">{{ row.status === 'pending' ? '待审核' : row.status === 'disabled' ? '已下架' : '已上架' }}</el-tag></template>
          </el-table-column>
          <el-table-column prop="difficulty" label="难度" width="100">
            <template #default="{ row }">
              <el-rate v-model="row.difficulty" disabled :max="5" size="small" />
            </template>
          </el-table-column>
          <el-table-column label="知识点" width="150">
            <template #default="{ row }">
              <el-tag v-for="kp in row.knowledge_points" :key="kp.id" size="small" class="kp-tag">
                {{ kp.name }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="150" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" link @click="editQuestion(row)">编辑</el-button>
              <el-button type="danger" link @click="deleteQuestion(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <!-- 分页 -->
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadQuestions"
          @current-change="loadQuestions"
          class="pagination"
        />
      </PanelCard>

    <!-- 创建/编辑对话框 -->
    <el-dialog v-model="dialogVisible" :title="isEdit ? '编辑题目' : '新建题目'" width="700px">
      <el-form :model="formData" :rules="rules" ref="formRef" label-width="100px">
        <el-form-item label="学科" prop="subject">
          <el-select v-model="formData.subject" placeholder="选择学科" @change="loadKnowledgePoints">
            <el-option label="数学" value="数学" />
            <el-option label="语文" value="语文" />
            <el-option label="英语" value="英语" />
            <el-option label="物理" value="物理" />
            <el-option label="化学" value="化学" />
          </el-select>
        </el-form-item>
        <el-form-item label="题型" prop="question_type">
          <el-select v-model="formData.question_type" placeholder="选择题型">
            <el-option label="选择题" value="choice" />
            <el-option label="填空题" value="fill_blank" />
            <el-option label="简答题" value="short_answer" />
            <el-option label="作文" value="essay" />
          </el-select>
        </el-form-item>
        <el-form-item label="难度" prop="difficulty">
          <el-rate v-model="formData.difficulty" :max="5" />
        </el-form-item>
        <el-form-item label="题干" prop="content.text">
          <el-input v-model="formData.content.text" type="textarea" :rows="3" placeholder="请输入题干内容" />
        </el-form-item>
        <el-form-item v-if="formData.question_type === 'choice'" label="选项">
          <div v-for="(_, index) in formData.content.options" :key="index" class="option-row">
            <el-input v-model="formData.content.options[index]" :placeholder="`选项 ${String.fromCharCode(65 + index)}`">
              <template #prepend>{{ String.fromCharCode(65 + index) }}</template>
            </el-input>
            <el-button v-if="formData.content.options && formData.content.options.length > 2" type="danger" link @click="removeOption(index)">删除</el-button>
          </div>
          <el-button v-if="formData.content.options && formData.content.options.length < 6" type="primary" link @click="addOption">添加选项</el-button>
        </el-form-item>
        <el-form-item v-if="formData.content.micro_skill !== undefined" label="细分技能">
          <el-input v-model="formData.content.micro_skill" />
        </el-form-item>
        <el-form-item v-if="formData.content.tested_rule !== undefined" label="具体规则">
          <el-input v-model="formData.content.tested_rule" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="正确答案" prop="answer.correct">
          <el-input v-model="formData.answer.correct" placeholder="请输入正确答案" />
        </el-form-item>
        <el-form-item label="答案解析">
          <el-input v-model="formData.answer.explanation" type="textarea" :rows="2" placeholder="请输入答案解析" />
        </el-form-item>
        <el-form-item label="题目解析">
          <el-input v-model="formData.analysis" type="textarea" :rows="2" placeholder="请输入题目解析" />
        </el-form-item>
        <el-form-item label="知识点">
          <el-button type="primary" plain @click="showKnowledgePointSelector">
            <el-icon><Setting /></el-icon>
            {{ formData.knowledge_point_ids.length > 0 ? `已选 ${formData.knowledge_point_ids.length} 个知识点` : '选择知识点' }}
          </el-button>
          <div v-if="formData.knowledge_point_ids.length > 0" class="selected-kp-tags">
            <el-tag
              v-for="kpId in formData.knowledge_point_ids"
              :key="kpId"
              closable
              @close="removeSelectedKp(kpId)"
              style="margin: 2px"
            >
              {{ getKpName(kpId) }}
            </el-tag>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">确定</el-button>
      </template>
    </el-dialog>

    <!-- 导入对话框 -->
    <el-dialog v-model="importDialogVisible" title="导入试题" width="800px">
      <el-steps :active="importStep" finish-status="success" simple style="margin-bottom: 20px">
        <el-step title="上传文件" />
        <el-step title="预览确认" />
        <el-step title="导入完成" />
      </el-steps>

      <!-- Step 1: 上传文件 -->
      <div v-if="importStep === 0" class="import-step">
        <el-form :model="importForm" label-width="100px">
          <el-form-item label="学科" required>
            <el-select v-model="importForm.subject" placeholder="选择学科">
              <el-option label="数学" value="数学" />
              <el-option label="语文" value="语文" />
              <el-option label="英语" value="英语" />
              <el-option label="物理" value="物理" />
              <el-option label="化学" value="化学" />
            </el-select>
          </el-form-item>
          <el-form-item label="年级">
            <el-select v-model="importForm.grade" placeholder="选择年级" clearable>
              <el-option v-for="g in 12" :key="g" :label="`${g}年级`" :value="g" />
            </el-select>
          </el-form-item>
          <el-form-item label="默认难度">
            <el-rate v-model="importForm.difficulty" :max="5" />
          </el-form-item>
          
          <!-- OCR 设置（仅图片上传时显示） -->
          <el-form-item v-if="importForm.importType === 'ocr'" label="OCR服务商">
            <el-radio-group v-model="importForm.ocrProvider">
              <el-radio value="aliyun">阿里云</el-radio>
              <el-radio value="mock">模拟</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item v-if="importForm.importType === 'ocr'" label="识别模式">
            <el-radio-group v-model="importForm.ocrApi">
              <el-radio value="structured">结构化切题</el-radio>
              <el-radio value="paper">整页识别</el-radio>
            </el-radio-group>
          </el-form-item>
          
          <el-form-item label="导入方式">
            <el-radio-group v-model="importForm.importType" @change="handleImportTypeChange">
              <el-radio value="document">文档导入</el-radio>
              <el-radio value="ocr">图片OCR</el-radio>
              <el-radio value="json">JSON导入</el-radio>
            </el-radio-group>
          </el-form-item>
          
          <!-- 文件上传（文档和OCR模式） -->
          <el-form-item v-if="importForm.importType !== 'json'" label="文件" required>
            <el-upload
              ref="uploadRef"
              class="upload-area"
              drag
              :auto-upload="false"
              :limit="1"
              :on-change="handleFileChange"
              :on-remove="handleFileRemove"
              :accept="importForm.importType === 'ocr' ? '.jpg,.jpeg,.png' : '.pdf,.doc,.docx'"
            >
              <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
              <div class="el-upload__text">
                将文件拖到此处，或<em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  <template v-if="importForm.importType === 'ocr'">
                    支持 JPG、PNG 图片格式，使用 OCR 智能识别题目
                  </template>
                  <template v-else>
                    支持 PDF、Word (.doc, .docx) 格式文件
                  </template>
                </div>
              </template>
            </el-upload>
          </el-form-item>
          
          <!-- JSON输入区域 -->
          <template v-if="importForm.importType === 'json'">
            <el-alert title="AI 题目须包含细考点、认知任务和每个干扰项的错因；可通过知识点智能出题生成。导入后进入待审区。" type="info" :closable="false" style="margin-bottom: 16px" />
            <el-form-item label="JSON数据" required>
              <el-input
                v-model="jsonInputText"
                type="textarea"
                :rows="12"
                placeholder="请粘贴从豆包App等AI工具生成的JSON数据...&#10;&#10;示例格式：&#10;{&#10;  &quot;subject&quot;: &quot;英语&quot;,&#10;  &quot;questions&quot;: [&#10;    {&#10;      &quot;question_type&quot;: &quot;choice&quot;,&#10;      &quot;question_text&quot;: &quot;题目内容&quot;,&#10;      &quot;options&quot;: [&quot;A. 选项1&quot;, &quot;B. 选项2&quot;, &quot;C. 选项3&quot;, &quot;D. 选项4&quot;],&#10;      &quot;correct_answer&quot;: &quot;B&quot;,&#10;      &quot;explanation&quot;: &quot;答案解析&quot;,&#10;      &quot;difficulty&quot;: 2&#10;    }&#10;  ]&#10;}"
              />
              <div class="json-actions">
                <el-button type="primary" @click="validateJsonData" :loading="jsonValidating">
                  校验JSON
                </el-button>
                <el-button @click="jsonInputText = ''">清空</el-button>
              </div>
            </el-form-item>
            
            <!-- JSON校验结果 -->
            <el-form-item v-if="jsonValidateResult" label="校验结果">
              <el-alert
                :title="jsonValidateResult.message"
                :type="jsonValidateResult.is_valid ? 'success' : 'warning'"
                show-icon
                :closable="false"
              >
                <template v-if="jsonValidateResult.errors.length > 0">
                  <div v-for="err in jsonValidateResult.errors" :key="err.index" class="json-error">
                    题目 {{ err.index + 1 }}: {{ err.error }}
                  </div>
                </template>
              </el-alert>
            </el-form-item>
            
            <!-- 提示词帮助 -->
            <el-form-item label="提示词模板">
              <el-alert type="info" :closable="false">
                <template #title>
                  使用豆包App等AI工具生成试题
                </template>
                <p style="margin: 8px 0">
                  1. 前往 <el-link type="primary" href="/admin/prompts">提示词管理</el-link> 复制「试题导入」提示词
                </p>
                <p style="margin: 8px 0">
                  2. 将提示词粘贴到豆包App，输入题目素材
                </p>
                <p style="margin: 8px 0">
                  3. 将AI生成的JSON粘贴到此处导入
                </p>
              </el-alert>
            </el-form-item>
          </template>
          
          <!-- 图片预览 -->
          <el-form-item v-if="imagePreview" label="图片预览">
            <el-image
              :src="imagePreview"
              fit="contain"
              class="import-preview-image"
              :preview-src-list="[imagePreview]"
            />
          </el-form-item>
        </el-form>
      </div>

      <!-- Step 2: 预览确认 -->
      <div v-if="importStep === 1" class="import-step">
        <div v-if="previewLoading" class="preview-loading">
          <el-icon class="is-loading"><Loading /></el-icon>
          <span>正在解析文件...</span>
        </div>
        
        <!-- OCR 模式预览 -->
        <template v-else-if="importForm.importType === 'ocr' && ocrResult">
          <el-alert
            v-if="!ocrResult.success"
            :title="ocrResult.error || '识别失败'"
            type="error"
            show-icon
            :closable="false"
          />
          <template v-else>
            <!-- 统计信息 -->
            <el-descriptions :column="4" border class="stats-desc">
              <el-descriptions-item label="文件类型">{{ ocrResult.file_type }}</el-descriptions-item>
              <el-descriptions-item label="识别题目数">{{ ocrResult.question_count }}</el-descriptions-item>
              <el-descriptions-item label="平均置信度">
                {{ (ocrResult.overall_confidence * 100).toFixed(1) }}%
              </el-descriptions-item>
              <el-descriptions-item label="OCR API">{{ ocrResult.ocr_api }}</el-descriptions-item>
            </el-descriptions>
            
            <!-- 层级结构显示 -->
            <el-divider>待入库题目 (勾选确认入库)</el-divider>
            
            <div v-if="ocrResult.parts && ocrResult.parts.length > 0" class="hierarchy-view">
              <el-collapse v-model="activeOcrParts" class="parts-collapse">
                <el-collapse-item 
                  v-for="part in ocrResult.parts" 
                  :key="part.part_number"
                  :name="part.part_number"
                >
                  <template #title>
                    <div class="part-title">
                      <el-checkbox 
                        :model-value="isOcrPartSelected(part)"
                        :indeterminate="isOcrPartIndeterminate(part)"
                        @change="(val: string | number | boolean) => toggleOcrPartSelection(part, !!val)"
                        @click.stop
                      />
                      <span class="part-label">{{ part.part_title || `第${part.part_number}大题` }}</span>
                      <el-tag size="small" type="info">{{ part.questions.length }}题</el-tag>
                    </div>
                  </template>
                  
                  <!-- 小题列表 -->
                  <el-table 
                    :data="getOcrPartQuestions(part)" 
                    stripe 
                    row-key="number"
                    @selection-change="handleOcrSelectionChange"
                  >
                    <el-table-column type="selection" width="50" />
                    <el-table-column prop="number" label="题号" width="80">
                      <template #default="{ row }">
                        <div class="question-number-cell">
                          <span>{{ row.number }}</span>
                          <el-icon v-if="getQuestionValidationStatus(row.number).hasError" color="#f56c6c" style="margin-left: 4px">
                            <Warning />
                          </el-icon>
                          <el-icon v-else-if="getQuestionValidationStatus(row.number).hasWarning" color="#e6a23c" style="margin-left: 4px">
                            <Warning />
                          </el-icon>
                        </div>
                      </template>
                    </el-table-column>
                    <el-table-column prop="question_type" label="类型" width="100">
                      <template #default="{ row }">
                        <el-select v-model="row.question_type" size="small" style="width: 80px">
                          <el-option label="选择题" value="choice" />
                          <el-option label="填空题" value="fill_blank" />
                          <el-option label="简答题" value="short_answer" />
                          <el-option label="计算题" value="calculation" />
                          <el-option label="几何题" value="geometry" />
                        </el-select>
                      </template>
                    </el-table-column>
                    <el-table-column prop="question_text" label="题干（可编辑）" min-width="250">
                      <template #default="{ row }">
                        <el-input
                          v-model="row.question_text"
                          type="textarea"
                          :rows="2"
                          placeholder="题干内容"
                        />
                        <!-- 子题显示 -->
                        <div v-if="row.sub_questions && row.sub_questions.length > 0" class="sub-questions">
                          <el-tag size="small" type="warning">含{{ row.sub_questions.length }}个子题</el-tag>
                          <el-button 
                            size="small" 
                            type="primary" 
                            link
                            @click="toggleOcrSubQuestions(row)"
                          >
                            {{ expandedOcrQuestions.has(row.number) ? '收起' : '展开' }}子题
                          </el-button>
                        </div>
                        <!-- 子题列表 -->
                        <div v-if="row.sub_questions && row.sub_questions.length > 0 && expandedOcrQuestions.has(row.number)" class="sub-questions-list">
                          <div v-for="(sq, sIdx) in row.sub_questions" :key="sq.number" class="sub-question-item">
                            <div class="sub-question-header">
                              <el-checkbox v-model="sq.selected" />
                              <el-tag size="small" type="info">({{ Number(sq.sub_number || 0) || Number(sIdx) + 1 }})</el-tag>
                              <el-select v-model="sq.question_type" size="small" style="width: 80px; margin-left: 8px">
                                <el-option label="选择题" value="choice" />
                                <el-option label="填空题" value="fill_blank" />
                                <el-option label="简答题" value="short_answer" />
                                <el-option label="计算题" value="calculation" />
                              </el-select>
                            </div>
                            <el-input
                              v-model="sq.question_text"
                              type="textarea"
                              :rows="2"
                              placeholder="子题内容"
                              class="sub-question-input"
                            />
                            <div class="sub-question-answer">
                              <span class="answer-label">答案:</span>
                              <el-input v-model="sq.answer" size="small" style="width: 100px" />
                            </div>
                          </div>
                        </div>
                      </template>
                    </el-table-column>
                    <el-table-column prop="answer" label="答案" width="120">
                      <template #default="{ row }">
                        <el-input v-model="row.answer" placeholder="答案" size="small" />
                      </template>
                    </el-table-column>
                    <el-table-column label="知识点" width="180">
                      <template #default="{ row }">
                        <el-select 
                          v-model="row.knowledge_point_ids" 
                          multiple 
                          collapse-tags
                          collapse-tags-tooltip
                          placeholder="选择知识点"
                          size="small"
                          style="width: 100%"
                          filterable
                        >
                          <el-option 
                            v-for="kp in filteredKnowledgePoints" 
                            :key="kp.id" 
                            :label="kp.name" 
                            :value="kp.id"
                          />
                        </el-select>
                      </template>
                    </el-table-column>
                    <el-table-column label="操作" width="160" fixed="right">
                      <template #default="{ row, $index }">
                        <el-button 
                          type="primary" 
                          size="small" 
                          link
                          @click="showSplitDialog(row)"
                        >
                          拆分
                        </el-button>
                        <el-button 
                          type="danger" 
                          size="small" 
                          :icon="Delete"
                          circle
                          @click="removeOcrQuestion(row, $index)"
                        />
                        <el-button 
                          v-if="$index === getOcrPartQuestions(part).length - 1"
                          type="primary" 
                          size="small" 
                          :icon="Plus"
                          circle
                          @click="addOcrQuestion(part.part_number)"
                        />
                      </template>
                    </el-table-column>
                  </el-table>
                </el-collapse-item>
              </el-collapse>
            </div>
            
            <!-- 扁平列表（备用） -->
            <el-table 
              v-else
              :data="ocrEditableQuestions" 
              stripe 
              max-height="350" 
              row-key="number"
              @selection-change="handleOcrSelectionChange"
            >
              <el-table-column type="selection" width="50" />
              <el-table-column prop="number" label="题号" width="80">
                <template #default="{ row }">
                  <div class="question-number-cell">
                    <span>{{ row.number }}</span>
                    <el-icon v-if="getQuestionValidationStatus(row.number).hasError" color="#f56c6c" style="margin-left: 4px">
                      <Warning />
                    </el-icon>
                    <el-icon v-else-if="getQuestionValidationStatus(row.number).hasWarning" color="#e6a23c" style="margin-left: 4px">
                      <Warning />
                    </el-icon>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="question_type" label="类型" width="100">
                <template #default="{ row }">
                  <el-select v-model="row.question_type" size="small" style="width: 80px">
                    <el-option label="选择题" value="choice" />
                    <el-option label="填空题" value="fill_blank" />
                    <el-option label="简答题" value="short_answer" />
                    <el-option label="计算题" value="calculation" />
                    <el-option label="几何题" value="geometry" />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column prop="question_text" label="题干" min-width="250">
                <template #default="{ row }">
                  <el-input
                    v-model="row.question_text"
                    type="textarea"
                    :rows="2"
                    placeholder="题干内容"
                  />
                </template>
              </el-table-column>
              <el-table-column prop="answer" label="答案" width="120">
                <template #default="{ row }">
                  <el-input v-model="row.answer" placeholder="答案" size="small" />
                </template>
              </el-table-column>
              <el-table-column label="知识点" width="180">
                <template #default="{ row }">
                  <el-select 
                    v-model="row.knowledge_point_ids" 
                    multiple 
                    collapse-tags
                    collapse-tags-tooltip
                    placeholder="选择知识点"
                    size="small"
                    style="width: 100%"
                    filterable
                  >
                    <el-option 
                      v-for="kp in filteredKnowledgePoints" 
                      :key="kp.id" 
                      :label="kp.name" 
                      :value="kp.id"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="160" fixed="right">
                <template #default="{ row, $index }">
                  <el-button 
                    type="primary" 
                    size="small" 
                    link
                    @click="showSplitDialog(row)"
                  >
                    拆分
                  </el-button>
                  <el-button 
                    type="danger" 
                    size="small" 
                    :icon="Delete"
                    circle
                    @click="removeOcrQuestionFlat($index)"
                  />
                  <el-button 
                    v-if="$index === ocrEditableQuestions.length - 1"
                    type="primary" 
                    size="small" 
                    :icon="Plus"
                    circle
                    @click="addOcrQuestionFlat()"
                  />
                </template>
              </el-table-column>
            </el-table>
            
            <div class="import-actions">
              <el-button type="success" @click="selectAllOcrQuestions">全选</el-button>
              <el-button @click="deselectAllOcrQuestions">取消全选</el-button>
              <el-button type="warning" @click="showMergeDialog" :disabled="selectedOcrQuestions.length < 2">
                合并选中
              </el-button>
              <el-button type="info" @click="showBatchKnowledgeDialog" :disabled="selectedOcrQuestions.length === 0">
                批量设置知识点
              </el-button>
              <el-button type="primary" @click="executeAIKnowledgeMatch" :loading="aiKnowledgeMatching" :disabled="selectedOcrQuestions.length === 0">
                <el-icon><MagicStick /></el-icon>
                AI智能关联
              </el-button>
              <el-button 
                :type="hasValidationErrors ? 'danger' : hasValidationWarnings ? 'warning' : 'success'" 
                @click="showValidationDialog"
              >
                数据验证
                <el-badge 
                  v-if="validationErrors.length > 0" 
                  :value="validationErrors.length" 
                  class="validation-badge"
                />
              </el-button>
              <span class="import-hint">
                已选择 {{ selectedOcrQuestions.length }} 道题目入库
              </span>
            </div>
          </template>
        </template>
        
        <!-- 文档导入模式预览 -->
        <template v-else-if="previewData.questions.length > 0">
          <el-alert
            :title="`共解析出 ${previewData.total} 道题目`"
            type="success"
            show-icon
            style="margin-bottom: 20px"
          />
          <el-collapse>
            <el-collapse-item
              v-for="(q, index) in previewData.questions.slice(0, 10)"
              :key="index"
              :name="index"
            >
              <template #title>
                <div class="preview-title">
                  <el-tag :type="getTypeTagType(q.question_type)" size="small">
                    {{ getTypeName(q.question_type) }}
                  </el-tag>
                  <span class="preview-text">{{ q.content.text.substring(0, 50) }}...</span>
                </div>
              </template>
              <div class="preview-content">
                <p><strong>题干：</strong>{{ q.content.text }}</p>
                <div v-if="q.content.options">
                  <strong>选项：</strong>
                  <p v-for="(opt, i) in q.content.options" :key="i">
                    {{ String.fromCharCode(65 + i) }}. {{ opt }}
                  </p>
                </div>
                <p><strong>答案：</strong>{{ q.answer.correct }}</p>
                <p v-if="q.analysis"><strong>解析：</strong>{{ q.analysis }}</p>
              </div>
            </el-collapse-item>
          </el-collapse>
          <p v-if="previewData.questions.length > 10" class="more-hint">
            还有 {{ previewData.questions.length - 10 }} 道题目未显示...
          </p>
        </template>
        <el-empty v-else description="未能从文件中解析出题目，请检查文件格式" />
      </div>

      <!-- Step 3: 导入完成 -->
      <div v-if="importStep === 2" class="import-step">
        <el-result
          v-if="importResult.success > 0"
          icon="success"
          :title="`成功导入 ${importResult.success} 道题目`"
        >
          <template #sub-title>
            <span v-if="importResult.failed > 0" style="color: #e6a23c">
              {{ importResult.failed }} 道题目导入失败
            </span>
          </template>
        </el-result>
        <el-result
          v-else
          icon="error"
          title="导入失败"
          sub-title="未能成功导入任何题目"
        />
        <div v-if="importResult.errors.length > 0" class="import-errors">
          <el-collapse>
            <el-collapse-item title="查看错误详情">
              <div v-for="(err, i) in importResult.errors" :key="i" class="error-item">
                <p><strong>题目 {{ err.index + 1 }}:</strong> {{ err.error }}</p>
              </div>
            </el-collapse-item>
          </el-collapse>
        </div>
      </div>

      <template #footer>
        <el-button @click="closeImportDialog">{{ importStep === 2 ? '关闭' : '取消' }}</el-button>
        
        <!-- JSON导入模式的按钮 -->
        <template v-if="importStep === 0 && importForm.importType === 'json'">
          <el-button
            type="primary"
            :disabled="!importForm.subject || !jsonValidateResult?.is_valid"
            :loading="jsonImporting"
            @click="executeJsonImport"
          >
            确认导入
          </el-button>
        </template>
        
        <!-- 文档/OCR导入模式的按钮 -->
        <template v-else>
          <el-button
            v-if="importStep === 0"
            type="primary"
            :disabled="!importForm.subject || !selectedFile"
            :loading="previewLoading"
            @click="previewImport"
          >
            下一步
          </el-button>
          <el-button v-if="importStep === 1" @click="importStep = 0">上一步</el-button>
          <el-button
            v-if="importStep === 1"
            type="primary"
            :disabled="previewData.questions.length === 0"
            :loading="importLoading"
            @click="executeImport"
          >
            确认导入
          </el-button>
        </template>
        
        <el-button v-if="importStep === 2" type="primary" @click="resetAndClose">
          完成
        </el-button>
      </template>
    </el-dialog>
    
    <!-- 拆分题目对话框 -->
    <el-dialog 
      v-model="splitDialogVisible" 
      title="拆分题目" 
      width="600px"
      destroy-on-close
    >
      <div class="split-dialog-content">
        <el-alert type="info" :closable="false" style="margin-bottom: 16px">
          <template #title>
            将当前题目拆分为多道独立题目
          </template>
        </el-alert>
        
        <el-form :model="splitForm" label-width="100px">
          <el-form-item label="原题内容">
            <el-input 
              v-model="splitForm.originalText" 
              type="textarea" 
              :rows="4"
              readonly
            />
          </el-form-item>
          
          <el-form-item label="拆分方式">
            <el-radio-group v-model="splitForm.splitType">
              <el-radio value="separator">按分隔符拆分</el-radio>
              <el-radio value="manual">手动编辑拆分</el-radio>
            </el-radio-group>
          </el-form-item>
          
          <template v-if="splitForm.splitType === 'separator'">
            <el-form-item label="分隔符">
              <el-select v-model="splitForm.separator" style="width: 200px">
                <el-option label="换行符" value="\n" />
                <el-option label="数字编号 (如 1. 2.)" value="number" />
                <el-option label="小括号编号 (如 (1) (2))" value="parentheses" />
                <el-option label="自定义" value="custom" />
              </el-select>
              <el-input 
                v-if="splitForm.separator === 'custom'"
                v-model="splitForm.customSeparator"
                placeholder="输入自定义分隔符"
                style="width: 150px; margin-left: 10px"
              />
            </el-form-item>
            
            <el-form-item label="拆分预览">
              <div class="split-preview">
                <div v-for="(text, idx) in splitPreview" :key="idx" class="split-item">
                  <el-tag size="small" type="primary">题目 {{ idx + 1 }}</el-tag>
                  <span class="split-text">{{ text.substring(0, 50) }}{{ text.length > 50 ? '...' : '' }}</span>
                </div>
                <el-empty v-if="splitPreview.length === 0" description="无拆分结果" :image-size="60" />
              </div>
            </el-form-item>
          </template>
          
          <template v-else>
            <el-form-item label="拆分结果">
              <div class="manual-split-container">
                <div v-for="(item, idx) in splitForm.manualItems" :key="idx" class="manual-split-item">
                  <div class="manual-split-header">
                    <el-tag size="small">题目 {{ idx + 1 }}</el-tag>
                    <el-button 
                      type="danger" 
                      size="small" 
                      :icon="Delete"
                      circle
                      @click="removeManualSplitItem(idx)"
                    />
                  </div>
                  <el-input 
                    v-model="item.text" 
                    type="textarea" 
                    :rows="2"
                    placeholder="题干内容"
                  />
                  <el-input 
                    v-model="item.answer" 
                    placeholder="答案（可选）"
                    style="margin-top: 8px"
                  />
                </div>
                <el-button type="primary" plain @click="addManualSplitItem">
                  + 添加题目
                </el-button>
              </div>
            </el-form-item>
          </template>
        </el-form>
      </div>
      
      <template #footer>
        <el-button @click="splitDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="executeSplit" :disabled="!canSplit">
          确认拆分
        </el-button>
      </template>
    </el-dialog>
    
    <!-- 合并题目对话框 -->
    <el-dialog 
      v-model="mergeDialogVisible" 
      title="合并题目" 
      width="600px"
      destroy-on-close
    >
      <div class="merge-dialog-content">
        <el-alert type="info" :closable="false" style="margin-bottom: 16px">
          <template #title>
            将选中的题目合并为一道大题（带子题）
          </template>
        </el-alert>
        
        <el-form :model="mergeForm" label-width="100px">
          <el-form-item label="已选题目">
            <div class="merge-preview">
              <div v-for="q in mergeForm.questions" :key="q.number" class="merge-item">
                <el-tag size="small">第{{ q.number }}题</el-tag>
                <span class="merge-text">{{ q.question_text?.substring(0, 40) }}...</span>
              </div>
            </div>
          </el-form-item>
          
          <el-form-item label="大题题干">
            <el-input 
              v-model="mergeForm.mainQuestionText" 
              type="textarea" 
              :rows="3"
              placeholder="输入大题的题干内容（可选）"
            />
          </el-form-item>
          
          <el-form-item label="大题类型">
            <el-select v-model="mergeForm.mainQuestionType" style="width: 150px">
              <el-option label="简答题" value="short_answer" />
              <el-option label="计算题" value="calculation" />
              <el-option label="综合题" value="comprehensive" />
            </el-select>
          </el-form-item>
        </el-form>
      </div>
      
      <template #footer>
        <el-button @click="mergeDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="executeMerge" :disabled="mergeForm.questions.length < 2">
          确认合并
        </el-button>
      </template>
    </el-dialog>
    
    <!-- 批量设置知识点对话框 -->
    <el-dialog 
      v-model="batchKnowledgeDialogVisible" 
      title="批量设置知识点" 
      width="500px"
      destroy-on-close
    >
      <div class="batch-knowledge-content">
        <el-alert type="info" :closable="false" style="margin-bottom: 16px">
          <template #title>
            为选中的 {{ selectedOcrQuestions.length }} 道题目设置知识点
          </template>
        </el-alert>
        
        <el-form label-width="100px">
          <el-form-item label="知识点">
            <el-select 
              v-model="batchKnowledgePointIds" 
              multiple 
              collapse-tags
              collapse-tags-tooltip
              placeholder="选择知识点"
              style="width: 100%"
              filterable
            >
              <el-option 
                v-for="kp in filteredKnowledgePoints" 
                :key="kp.id" 
                :label="kp.name" 
                :value="kp.id"
              />
            </el-select>
          </el-form-item>
          
          <el-form-item label="设置方式">
            <el-radio-group v-model="batchKnowledgeMode">
              <el-radio value="replace">替换现有知识点</el-radio>
              <el-radio value="append">追加到现有知识点</el-radio>
            </el-radio-group>
          </el-form-item>
        </el-form>
      </div>
      
      <template #footer>
        <el-button @click="batchKnowledgeDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="executeBatchKnowledge" :disabled="batchKnowledgePointIds.length === 0">
          确认设置
        </el-button>
      </template>
    </el-dialog>

    <!-- 知识点选择器对话框 -->
    <el-dialog 
      v-model="kpSelectorVisible" 
      title="选择知识点" 
      width="800px"
      destroy-on-close
    >
      <KnowledgePointSelector
        v-model="tempKnowledgePointIds"
        :subject="formData.subject"
        @confirm="handleKpConfirm"
      />
    </el-dialog>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Upload, UploadFilled, Loading, Delete, Warning, Setting, MagicStick } from '@element-plus/icons-vue'
import { questionsApi, knowledgePointsApi, type Question, type KnowledgePoint, type ParsedQuestion, type QuestionJsonValidateResult } from '@/api/questions'
import { knowledgePointSelectorApi } from '@/api/textbooks'
import CategoryTree, { type TreeNode } from '@/components/common/CategoryTree.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import KnowledgePointSelector from '@/components/KnowledgePointAiSelector.vue'
import ocrDemoApi, { 
  type OCRPreviewResponse, 
  type OCRPaperPart,
  type QuestionImportItem
} from '@/api/ocrDemo'

const loading = ref(false)
const questions = ref<Question[]>([])
const knowledgePoints = ref<KnowledgePoint[]>([])

// 知识点选择器相关
const kpSelectorVisible = ref(false)
const tempKnowledgePointIds = ref<string[]>([])

// 根据当前选择的学科过滤知识点
const filteredKnowledgePoints = computed(() => {
  if (!importForm.subject) return knowledgePoints.value
  return knowledgePoints.value.filter(kp => kp.subject === importForm.subject)
})

// 树形导航相关
const currentTreeNode = ref<TreeNode | null>(null)
const treeData = ref<TreeNode[]>([])

const filters = reactive({
  subject: '',
  question_type: '',
  difficulty: null as number | null,
  knowledge_point_id: '',
})

const pagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0,
})

const dialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const formRef = ref()

const defaultFormData = () => ({
  subject: '',
  grade: 7,
  question_type: 'choice',
  difficulty: 3,
  content: {
    text: '',
    options: ['', '', '', ''],
    micro_skill: undefined as string | undefined,
    tested_rule: undefined as string | undefined,
  },
  answer: {
    correct: '',
    explanation: '',
  },
  analysis: '',
  knowledge_point_ids: [] as string[],
})

const formData = reactive(defaultFormData())

const rules = {
  subject: [{ required: true, message: '请选择学科', trigger: 'change' }],
  question_type: [{ required: true, message: '请选择题型', trigger: 'change' }],
  difficulty: [{ required: true, message: '请选择难度', trigger: 'change' }],
  'content.text': [{ required: true, message: '请输入题干', trigger: 'blur' }],
  'answer.correct': [{ required: true, message: '请输入正确答案', trigger: 'blur' }],
}

const getTypeName = (type: string) => {
  const map: Record<string, string> = {
    choice: '选择题',
    fill_blank: '填空题',
    short_answer: '简答题',
    essay: '作文',
  }
  return map[type] || type
}

const getTypeTagType = (type: string): 'primary' | 'success' | 'warning' | 'danger' | 'info' => {
  const map: Record<string, 'primary' | 'success' | 'warning' | 'danger' | 'info'> = {
    choice: 'primary',
    fill_blank: 'success',
    short_answer: 'warning',
    essay: 'danger',
  }
  return map[type] || 'info'
}

const loadQuestions = async () => {
  loading.value = true
  try {
    const res = await questionsApi.getList({
      page: pagination.page,
      page_size: pagination.pageSize,
      subject: filters.subject || undefined,
      question_type: filters.question_type || undefined,
      difficulty: filters.difficulty || undefined,
      knowledge_point_id: filters.knowledge_point_id || undefined,
    })
    questions.value = res.items
    pagination.total = res.total
  } catch (error) {
    ElMessage.error('加载题目列表失败')
  } finally {
    loading.value = false
  }
}

// 加载树形导航数据
const loadTreeData = async () => {
  try {
    // 获取知识点树形数据
    const kpTree = await knowledgePointsApi.getTree({ subject: 'EN' })
    
    // 构建学科树
    const subjects = [
      { id: 'EN', label: '英语', children: [] as TreeNode[] },
      { id: 'MA', label: '数学', children: [] as TreeNode[] },
      { id: 'ZH', label: '语文', children: [] as TreeNode[] },
    ]
    
    // 按维度分组知识点
    const dimensionMap: Record<string, string> = {
      grammar: '语法',
      vocabulary: '词汇',
      topic: '话题',
      phonics: '自然拼读',
      pattern: '句型',
      literature: '文学',
      cross_curricular: '跨学科',
    }
    
    // 为英语学科添加维度分组
    const enSubject = subjects.find(s => s.id === 'EN')
    if (enSubject) {
      const dimensionGroups: Record<string, TreeNode> = {}
      
      for (const kp of kpTree) {
        const dim = kp.dimension || 'other'
        const dimLabel = dimensionMap[dim] || dim
        
        if (!dimensionGroups[dim]) {
          dimensionGroups[dim] = {
            id: `dim-${dim}`,
            label: dimLabel,
            children: [],
          }
        }
        
        dimensionGroups[dim].children!.push({
          id: kp.id,
          label: kp.name,
          knowledge_point_id: kp.id,
        })
      }
      
      enSubject.children = Object.values(dimensionGroups)
    }
    
    // 获取每个知识点的题目数量
    for (const subject of subjects) {
      if (subject.children) {
        for (const dim of subject.children) {
          if (dim.children) {
            let totalStats = 0
            for (const kp of dim.children) {
              try {
                const res = await questionsApi.getList({
                  knowledge_point_id: String(kp.id),
                  page_size: 1,
                })
                kp.stats = res.total
                totalStats += res.total
              } catch (e) {
                kp.stats = 0
              }
            }
            dim.stats = totalStats
          }
        }
      }
    }
    
    treeData.value = subjects
  } catch (error) {
    console.error('加载树形数据失败:', error)
  }
}

// 处理树节点点击
const handleTreeNodeClick = (node: TreeNode) => {
  currentTreeNode.value = node
  
  // 根据节点类型设置筛选条件
  if (node.subject) {
    filters.subject = node.subject
    filters.knowledge_point_id = ''
  } else if (node.knowledge_point_id) {
    filters.knowledge_point_id = node.knowledge_point_id
    // 从知识点ID推断学科
    if (node.id.toString().startsWith('EN') || currentTreeNode.value?.subject === 'EN') {
      filters.subject = '英语'
    }
  } else {
    // 点击的是维度节点，使用父节点的学科
    filters.knowledge_point_id = ''
  }
  
  pagination.page = 1
  loadQuestions()
}

const loadKnowledgePoints = async () => {
  try {
    knowledgePoints.value = await knowledgePointsApi.getList({ subject: formData.subject })
  } catch (error) {
    console.error('加载知识点失败', error)
  }
}

// 知识点选择器方法
const showKnowledgePointSelector = () => {
  tempKnowledgePointIds.value = [...formData.knowledge_point_ids]
  kpSelectorVisible.value = true
}

const getKpName = (kpId: string): string => {
  const kp = knowledgePoints.value.find(k => k.id === kpId)
  return kp?.name || kpId
}

const removeSelectedKp = (kpId: string) => {
  const index = formData.knowledge_point_ids.indexOf(kpId)
  if (index > -1) {
    formData.knowledge_point_ids.splice(index, 1)
  }
}

const handleKpConfirm = (selected: { id: string; is_primary: boolean; weight: number }[]) => {
  formData.knowledge_point_ids = selected.map(s => s.id)
  kpSelectorVisible.value = false
}

const showCreateDialog = () => {
  isEdit.value = false
  Object.assign(formData, defaultFormData())
  dialogVisible.value = true
}

const editQuestion = (question: Question) => {
  isEdit.value = true
  // 清理选项中已有的A./B.前缀
  const contentCopy = { ...question.content }
  const rawOptions: unknown = contentCopy.options
  if (rawOptions && !Array.isArray(rawOptions) && typeof rawOptions === 'object') {
    contentCopy.options = Object.entries(rawOptions).sort(([a], [b]) => a.localeCompare(b)).map(([,v]) => String(v))
  }
  if (contentCopy.options && Array.isArray(contentCopy.options)) {
    contentCopy.options = contentCopy.options.map((opt: string) => {
      if (typeof opt === 'string') {
        const m = opt.match(/^[A-Za-z][.、.\s]\s*(.+)$/)
        return m ? m[1] : opt
      }
      return opt
    })
  }
  Object.assign(formData, {
    subject: question.subject,
    grade: question.grade,
    question_type: question.question_type,
    difficulty: question.difficulty,
    content: contentCopy,
    answer: { ...question.answer },
    analysis: question.analysis || '',
    knowledge_point_ids: question.knowledge_points.map(kp => kp.id),
    id: question.id,
  })
  loadKnowledgePoints()
  dialogVisible.value = true
}

const deleteQuestion = async (question: Question) => {
  try {
    await ElMessageBox.confirm('确定要删除这道题目吗？', '提示', {
      type: 'warning',
    })
    await questionsApi.delete(question.id)
    ElMessage.success('删除成功')
    loadQuestions()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

const addOption = () => {
  if (formData.content.options) {
    formData.content.options.push('')
  }
}

const removeOption = (index: number) => {
  if (formData.content.options) {
    formData.content.options.splice(index, 1)
  }
}

const submitForm = async () => {
  await formRef.value.validate()
  submitting.value = true
  try {
    if (isEdit.value && (formData as any).id) {
      await questionsApi.update((formData as any).id, formData)
      ElMessage.success('已更新，需重新审核后上架')
    } else {
      await questionsApi.create(formData)
      ElMessage.success('已保存待审题目，审核通过后上架')
    }
    dialogVisible.value = false
    loadQuestions()
  } catch (error) {
    ElMessage.error(isEdit.value ? '更新失败' : '创建失败')
  } finally {
    submitting.value = false
  }
}

// ============ Import functionality ============
const importDialogVisible = ref(false)
const importStep = ref(0)
const selectedFile = ref<File | null>(null)
const previewLoading = ref(false)
const importLoading = ref(false)
const uploadRef = ref()

const importForm = reactive({
  subject: '',
  grade: null as number | null,
  difficulty: 3,
  questionType: 'auto',
  importType: 'document' as 'document' | 'ocr' | 'json',  // 导入方式
  ocrProvider: 'aliyun',  // OCR 服务商
  ocrApi: 'structured',   // 识别模式
})

// JSON导入相关状态
const jsonInputText = ref('')
const jsonValidateResult = ref<QuestionJsonValidateResult | null>(null)
const jsonValidating = ref(false)
const jsonImporting = ref(false)

// OCR 相关状态
const imagePreview = ref<string | null>(null)
const ocrResult = ref<OCRPreviewResponse | null>(null)
const ocrEditableQuestions = ref<QuestionImportItem[]>([])
const selectedOcrQuestions = ref<QuestionImportItem[]>([])
const activeOcrParts = ref<number[]>([])
const expandedOcrQuestions = ref<Set<number>>(new Set())

const previewData = reactive<{
  questions: ParsedQuestion[]
  total: number
  extractedText: string
}>({
  questions: [],
  total: 0,
  extractedText: '',
})

const importResult = reactive<{
  success: number
  failed: number
  errors: Array<{ index: number; content: string; error: string }>
}>({
  success: 0,
  failed: 0,
  errors: [],
})

const showImportDialog = () => {
  importStep.value = 0
  importForm.subject = ''
  importForm.grade = null
  importForm.difficulty = 3
  importForm.questionType = 'auto'
  importForm.importType = 'document'
  importForm.ocrProvider = 'aliyun'
  importForm.ocrApi = 'structured'
  selectedFile.value = null
  previewData.questions = []
  previewData.total = 0
  importResult.success = 0
  importResult.failed = 0
  importResult.errors = []
  // 重置 OCR 相关状态
  imagePreview.value = null
  ocrResult.value = null
  ocrEditableQuestions.value = []
  selectedOcrQuestions.value = []
  activeOcrParts.value = []
  expandedOcrQuestions.value = new Set()
  // 重置 JSON 导入相关状态
  jsonInputText.value = ''
  jsonValidateResult.value = null
  importDialogVisible.value = true
}

// JSON导入相关方法
const validateJsonData = async () => {
  if (!jsonInputText.value.trim()) {
    ElMessage.warning('请输入JSON数据')
    return
  }
  
  jsonValidating.value = true
  try {
    // 解析JSON
    let jsonData: any
    try {
      jsonData = JSON.parse(jsonInputText.value)
    } catch (e) {
      ElMessage.error('JSON格式错误，请检查')
      jsonValidating.value = false
      return
    }
    
    // 构建请求数据
    const requestData = {
      subject: importForm.subject,
      grade: importForm.grade || undefined,
      questions: jsonData.questions || [jsonData]
    }
    
    const result = await questionsApi.validateJsonImport(requestData)
    jsonValidateResult.value = result
    
    if (result.is_valid) {
      ElMessage.success(result.message)
    } else {
      ElMessage.warning(result.message)
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '校验失败')
  } finally {
    jsonValidating.value = false
  }
}

const executeJsonImport = async () => {
  if (!jsonValidateResult.value?.is_valid) {
    ElMessage.warning('请先校验JSON数据')
    return
  }
  
  jsonImporting.value = true
  try {
    // 解析JSON
    const jsonData = JSON.parse(jsonInputText.value)
    
    const result = await questionsApi.importJsonQuestions({
      subject: importForm.subject,
      grade: importForm.grade || undefined,
      questions: jsonData.questions || [jsonData]
    })
    
    importResult.success = result.success
    importResult.failed = result.failed
    importResult.errors = result.errors.map((e) => ({
      index: e.index,
      content: e.question_text,
      error: e.error
    }))
    
    importStep.value = 2
    if (result.success > 0) {
      ElMessage.success(result.message)
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '导入失败')
  } finally {
    jsonImporting.value = false
  }
}

const closeImportDialog = () => {
  importDialogVisible.value = false
}

const resetAndClose = () => {
  closeImportDialog()
  loadQuestions()
}

const handleFileChange = (uploadFile: any) => {
  selectedFile.value = uploadFile.raw
  // 图片预览
  if (uploadFile.raw && uploadFile.raw.type.startsWith('image/')) {
    const reader = new FileReader()
    reader.onload = (e) => {
      imagePreview.value = e.target?.result as string
    }
    reader.readAsDataURL(uploadFile.raw)
  } else {
    imagePreview.value = null
  }
}

const handleFileRemove = () => {
  selectedFile.value = null
  imagePreview.value = null
}

const handleImportTypeChange = () => {
  // 切换导入方式时清空已选文件
  selectedFile.value = null
  imagePreview.value = null
  uploadRef.value?.clearFiles()
}

const previewImport = async () => {
  if (!selectedFile.value || !importForm.subject) {
    ElMessage.warning('请选择学科和文件')
    return
  }

  previewLoading.value = true
  try {
    if (importForm.importType === 'ocr') {
      // OCR 模式
      const result = await ocrDemoApi.previewQuestions(
        selectedFile.value,
        importForm.ocrProvider,
        importForm.ocrApi
      )
      
      ocrResult.value = result
      
      if (result.success) {
        // 转换为可编辑格式
        ocrEditableQuestions.value = result.questions.map(q => ({
          number: q.number,
          question_text: q.question_text,
          question_type: q.question_type,
          options: q.options || [],
          answer: q.answer || '',
          analysis: '',
          subject: importForm.subject,
          grade: importForm.grade,
          difficulty: importForm.difficulty,
          formulas: q.formulas || [],
          image_regions: q.image_regions || [],
          has_geometry: q.has_geometry || false,
          selected: true,
          part_number: q.part_number || 0,
          part_title: q.part_title || '',
          sub_number: q.sub_number || 0,
          sub_questions: q.sub_questions?.map(sq => ({
            number: sq.number,
            question_text: sq.question_text,
            question_type: sq.question_type,
            options: sq.options || [],
            answer: sq.answer || '',
            analysis: '',
            subject: importForm.subject,
            grade: importForm.grade,
            difficulty: importForm.difficulty,
            formulas: sq.formulas || [],
            image_regions: sq.image_regions || [],
            has_geometry: sq.has_geometry || false,
            selected: true,
            part_number: sq.part_number || 0,
            part_title: sq.part_title || '',
            sub_number: sq.sub_number || 0,
          })) || [],
        }))
        
        // 默认展开所有大题
        if (result.parts && result.parts.length > 0) {
          activeOcrParts.value = result.parts.map(p => p.part_number)
        }
        
        // 设置图片预览
        if (result.image_preview) {
          imagePreview.value = result.image_preview
        }
        
        importStep.value = 1
        ElMessage.success(`OCR识别成功，共 ${result.question_count} 道题目`)
      } else {
        ElMessage.error(result.error || 'OCR识别失败')
      }
    } else {
      // 文档导入模式
      const result = await questionsApi.previewImport(selectedFile.value, importForm.questionType)
      previewData.questions = result.questions
      previewData.total = result.total
      previewData.extractedText = result.extracted_text
      importStep.value = 1
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '预览失败')
  } finally {
    previewLoading.value = false
  }
}

const executeImport = async () => {
  if (!selectedFile.value || !importForm.subject) {
    return
  }

  importLoading.value = true
  try {
    if (importForm.importType === 'ocr') {
      // OCR 模式入库
      const questionsToImport = selectedOcrQuestions.value.map(q => ({
        ...q,
        subject: importForm.subject,
        grade: importForm.grade,
        difficulty: importForm.difficulty,
      }))
      
      const response = await ocrDemoApi.importQuestions(questionsToImport)
      
      importResult.success = response.imported
      importResult.failed = response.failed
      importResult.errors = response.results
        .filter(r => !r.success)
        .map((r, i) => ({ index: i, content: questionsToImport[i]?.question_text || '', error: r.error || '入库失败' }))
      
      importStep.value = 2
      if (response.imported > 0) {
        ElMessage.success(`成功入库 ${response.imported} 道题目`)
      }
    } else {
      // 文档导入模式
      const result = await questionsApi.importQuestions(
        selectedFile.value,
        importForm.subject,
        {
          grade: importForm.grade || undefined,
          difficulty: importForm.difficulty,
          questionType: importForm.questionType,
        }
      )
      importResult.success = result.success
      importResult.failed = result.failed
      importResult.errors = result.errors
      importStep.value = 2
      if (result.success > 0) {
        ElMessage.success(`成功导入 ${result.success} 道题目`)
      }
    }
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '导入失败')
  } finally {
    importLoading.value = false
  }
}

// ============ OCR 相关方法 ============
const getOcrPartQuestions = (part: OCRPaperPart): QuestionImportItem[] => {
  return ocrEditableQuestions.value.filter(q => q.part_number === part.part_number)
}

const isOcrPartSelected = (part: OCRPaperPart): boolean => {
  const partQuestions = getOcrPartQuestions(part)
  return partQuestions.length > 0 && partQuestions.every(q => q.selected)
}

const isOcrPartIndeterminate = (part: OCRPaperPart): boolean => {
  const partQuestions = getOcrPartQuestions(part)
  const selectedCount = partQuestions.filter(q => q.selected).length
  return selectedCount > 0 && selectedCount < partQuestions.length
}

const toggleOcrPartSelection = (part: OCRPaperPart, selected: boolean) => {
  const partQuestions = getOcrPartQuestions(part)
  partQuestions.forEach(q => {
    q.selected = selected
  })
  selectedOcrQuestions.value = ocrEditableQuestions.value.filter(q => q.selected)
}

const handleOcrSelectionChange = (selection: QuestionImportItem[]) => {
  selectedOcrQuestions.value = selection
}

const selectAllOcrQuestions = () => {
  ocrEditableQuestions.value.forEach(q => q.selected = true)
  selectedOcrQuestions.value = [...ocrEditableQuestions.value]
}

const deselectAllOcrQuestions = () => {
  ocrEditableQuestions.value.forEach(q => q.selected = false)
  selectedOcrQuestions.value = []
}

const toggleOcrSubQuestions = (question: QuestionImportItem) => {
  if (expandedOcrQuestions.value.has(question.number)) {
    expandedOcrQuestions.value.delete(question.number)
  } else {
    expandedOcrQuestions.value.add(question.number)
  }
  expandedOcrQuestions.value = new Set(expandedOcrQuestions.value)
}

// ============ 题目添加/删除方法 ============
const removeOcrQuestion = (question: QuestionImportItem, _index: number) => {
  const idx = ocrEditableQuestions.value.findIndex(q => q.number === question.number)
  if (idx !== -1) {
    ocrEditableQuestions.value.splice(idx, 1)
    // 更新 ocrResult 中的题目数
    if (ocrResult.value) {
      ocrResult.value.question_count = ocrEditableQuestions.value.length
    }
    // 更新选中状态
    selectedOcrQuestions.value = selectedOcrQuestions.value.filter(q => q.number !== question.number)
    ElMessage.success('已删除题目')
  }
}

const removeOcrQuestionFlat = (index: number) => {
  const question = ocrEditableQuestions.value[index]
  if (question) {
    ocrEditableQuestions.value.splice(index, 1)
    // 更新 ocrResult 中的题目数
    if (ocrResult.value) {
      ocrResult.value.question_count = ocrEditableQuestions.value.length
    }
    // 更新选中状态
    selectedOcrQuestions.value = selectedOcrQuestions.value.filter(q => q.number !== question.number)
    ElMessage.success('已删除题目')
  }
}

const addOcrQuestion = (partNumber: number) => {
  // 生成新的题号
  const maxNumber = Math.max(0, ...ocrEditableQuestions.value.map(q => q.number))
  const newNumber = maxNumber + 1
  
  // 创建新题目
  const newQuestion: QuestionImportItem = {
    number: newNumber,
    question_text: '',
    question_type: 'fill_blank',
    options: [],
    answer: '',
    analysis: '',
    subject: importForm.subject,
    grade: importForm.grade,
    difficulty: importForm.difficulty,
    formulas: [],
    image_regions: [],
    has_geometry: false,
    selected: true,
    part_number: partNumber,
    part_title: ocrResult.value?.parts?.find(p => p.part_number === partNumber)?.part_title || '',
    sub_number: 0,
    sub_questions: [],
  }
  
  ocrEditableQuestions.value.push(newQuestion)
  
  // 更新 ocrResult 中的题目数
  if (ocrResult.value) {
    ocrResult.value.question_count = ocrEditableQuestions.value.length
  }
  
  ElMessage.success('已添加新题目')
}

const addOcrQuestionFlat = () => {
  // 生成新的题号
  const maxNumber = Math.max(0, ...ocrEditableQuestions.value.map(q => q.number))
  const newNumber = maxNumber + 1
  
  // 创建新题目
  const newQuestion: QuestionImportItem = {
    number: newNumber,
    question_text: '',
    question_type: 'fill_blank',
    options: [],
    answer: '',
    analysis: '',
    subject: importForm.subject,
    grade: importForm.grade,
    difficulty: importForm.difficulty,
    formulas: [],
    image_regions: [],
    has_geometry: false,
    selected: true,
    part_number: 0,
    part_title: '',
    sub_number: 0,
    sub_questions: [],
  }
  
  ocrEditableQuestions.value.push(newQuestion)
  
  // 更新 ocrResult 中的题目数
  if (ocrResult.value) {
    ocrResult.value.question_count = ocrEditableQuestions.value.length
  }
  
  ElMessage.success('已添加新题目')
}

// ============ 题目拆分/合并方法 ============
// 拆分对话框
const splitDialogVisible = ref(false)
const splitForm = reactive({
  originalText: '',
  splitType: 'separator' as 'separator' | 'manual',
  separator: '\n',
  customSeparator: '',
  manualItems: [] as { text: string; answer: string }[],
  targetQuestion: null as QuestionImportItem | null,
})
const splitPreview = computed(() => {
  if (splitForm.splitType !== 'separator' || !splitForm.originalText) return []
  
  let parts: string[] = []
  const text = splitForm.originalText
  
  switch (splitForm.separator) {
    case '\n':
      parts = text.split('\n').filter(s => s.trim())
      break
    case 'number':
      parts = text.split(/(?=\d+\.\s)/).filter(s => s.trim())
      break
    case 'parentheses':
      parts = text.split(/(?=\(\d+\))/).filter(s => s.trim())
      break
    case 'custom':
      if (splitForm.customSeparator) {
        parts = text.split(splitForm.customSeparator).filter(s => s.trim())
      }
      break
  }
  
  return parts
})
const canSplit = computed(() => {
  if (splitForm.splitType === 'separator') {
    return splitPreview.value.length >= 2
  } else {
    return splitForm.manualItems.filter(item => item.text.trim()).length >= 2
  }
})

const showSplitDialog = (question: QuestionImportItem) => {
  splitForm.originalText = question.question_text || ''
  splitForm.splitType = 'separator'
  splitForm.separator = '\n'
  splitForm.customSeparator = ''
  splitForm.manualItems = []
  splitForm.targetQuestion = question
  splitDialogVisible.value = true
}

const addManualSplitItem = () => {
  splitForm.manualItems.push({ text: '', answer: '' })
}

const removeManualSplitItem = (index: number) => {
  splitForm.manualItems.splice(index, 1)
}

const executeSplit = () => {
  if (!splitForm.targetQuestion) return
  
  const targetIdx = ocrEditableQuestions.value.findIndex(
    q => q.number === splitForm.targetQuestion!.number
  )
  if (targetIdx === -1) return
  
  let newQuestions: QuestionImportItem[] = []
  const baseQuestion = splitForm.targetQuestion
  
  if (splitForm.splitType === 'separator') {
    // 按分隔符拆分
    splitPreview.value.forEach((text, idx) => {
      const maxNumber = Math.max(0, ...ocrEditableQuestions.value.map(q => q.number))
      newQuestions.push({
        ...baseQuestion,
        number: maxNumber + idx + 1,
        question_text: text.trim(),
        answer: '',
        selected: true,
      })
    })
  } else {
    // 手动拆分
    const validItems = splitForm.manualItems.filter(item => item.text.trim())
    validItems.forEach((item, idx) => {
      const maxNumber = Math.max(0, ...ocrEditableQuestions.value.map(q => q.number))
      newQuestions.push({
        ...baseQuestion,
        number: maxNumber + idx + 1,
        question_text: item.text.trim(),
        answer: item.answer,
        selected: true,
      })
    })
  }
  
  // 删除原题目，添加新题目
  ocrEditableQuestions.value.splice(targetIdx, 1)
  ocrEditableQuestions.value.push(...newQuestions)
  
  // 更新 ocrResult 中的题目数
  if (ocrResult.value) {
    ocrResult.value.question_count = ocrEditableQuestions.value.length
  }
  
  // 更新选中状态
  selectedOcrQuestions.value = selectedOcrQuestions.value.filter(
    q => q.number !== splitForm.targetQuestion?.number
  )
  selectedOcrQuestions.value.push(...newQuestions)
  
  splitDialogVisible.value = false
  ElMessage.success(`已拆分为 ${newQuestions.length} 道题目`)
}

// 合并对话框
const mergeDialogVisible = ref(false)
const mergeForm = reactive({
  questions: [] as QuestionImportItem[],
  mainQuestionText: '',
  mainQuestionType: 'short_answer' as string,
})

const showMergeDialog = () => {
  if (selectedOcrQuestions.value.length < 2) {
    ElMessage.warning('请至少选择 2 道题目进行合并')
    return
  }
  
  mergeForm.questions = [...selectedOcrQuestions.value]
  mergeForm.mainQuestionText = ''
  mergeForm.mainQuestionType = 'short_answer'
  mergeDialogVisible.value = true
}

const executeMerge = () => {
  if (mergeForm.questions.length < 2) return
  
  const maxNumber = Math.max(0, ...ocrEditableQuestions.value.map(q => q.number))
  
  // 创建合并后的大题
  const mergedQuestion: QuestionImportItem = {
    number: maxNumber + 1,
    question_text: mergeForm.mainQuestionText || '综合题',
    question_type: mergeForm.mainQuestionType,
    options: [],
    answer: '',
    analysis: '',
    subject: mergeForm.questions[0].subject,
    grade: mergeForm.questions[0].grade,
    difficulty: mergeForm.questions[0].difficulty,
    formulas: [],
    image_regions: [],
    has_geometry: false,
    selected: true,
    part_number: mergeForm.questions[0].part_number || 0,
    part_title: mergeForm.questions[0].part_title || '',
    sub_number: 0,
    sub_questions: mergeForm.questions.map((q, idx) => ({
      number: q.number,
      sub_number: idx + 1,
      question_text: q.question_text,
      question_type: q.question_type,
      options: q.options || [],
      answer: q.answer || '',
      analysis: q.analysis || '',
      subject: q.subject,
      grade: q.grade,
      difficulty: q.difficulty,
      formulas: q.formulas || [],
      image_regions: q.image_regions || [],
      has_geometry: q.has_geometry || false,
      selected: true,
      part_number: q.part_number || 0,
      part_title: q.part_title || '',
      sub_questions: [],
    })),
  }
  
  // 删除原题目
  const numbersToRemove = new Set(mergeForm.questions.map(q => q.number))
  ocrEditableQuestions.value = ocrEditableQuestions.value.filter(
    q => !numbersToRemove.has(q.number)
  )
  
  // 添加合并后的题目
  ocrEditableQuestions.value.push(mergedQuestion)
  
  // 更新 ocrResult 中的题目数
  if (ocrResult.value) {
    ocrResult.value.question_count = ocrEditableQuestions.value.length
  }
  
  // 更新选中状态
  selectedOcrQuestions.value = selectedOcrQuestions.value.filter(
    q => !numbersToRemove.has(q.number)
  )
  selectedOcrQuestions.value.push(mergedQuestion)
  
  mergeDialogVisible.value = false
  ElMessage.success('已合并题目')
}

// 批量设置知识点
const batchKnowledgeDialogVisible = ref(false)
const batchKnowledgePointIds = ref<number[]>([])
const batchKnowledgeMode = ref<'replace' | 'append'>('replace')

// AI知识点关联
const aiKnowledgeMatching = ref(false)

const showBatchKnowledgeDialog = () => {
  if (selectedOcrQuestions.value.length === 0) {
    ElMessage.warning('请先选择题目')
    return
  }
  batchKnowledgePointIds.value = []
  batchKnowledgeMode.value = 'replace'
  batchKnowledgeDialogVisible.value = true
}

const executeBatchKnowledge = () => {
  const selectedNumbers = new Set(selectedOcrQuestions.value.map(q => q.number))
  
  ocrEditableQuestions.value.forEach(q => {
    if (selectedNumbers.has(q.number)) {
      if (batchKnowledgeMode.value === 'replace') {
        q.knowledge_point_ids = [...batchKnowledgePointIds.value]
      } else {
        // 追加模式
        const existing = q.knowledge_point_ids || []
        q.knowledge_point_ids = [...new Set([...existing, ...batchKnowledgePointIds.value])]
      }
    }
  })
  
  batchKnowledgeDialogVisible.value = false
  ElMessage.success(`已为 ${selectedOcrQuestions.value.length} 道题目设置知识点`)
}

// AI智能关联知识点
const executeAIKnowledgeMatch = async () => {
  if (selectedOcrQuestions.value.length === 0) {
    ElMessage.warning('请先选择题目')
    return
  }
  
  aiKnowledgeMatching.value = true
  let successCount = 0
  let failCount = 0
  
  try {
    // 为每个选中的题目执行AI关联
    for (const question of selectedOcrQuestions.value) {
      if (!question.question_text?.trim()) {
        failCount++
        continue
      }
      
      try {
        const response = await knowledgePointSelectorApi.aiMatch({
          question_content: question.question_text,
          question_type: question.question_type,
          subject: importForm.subject,
        })
        
        if (response.success && response.matched.length > 0) {
          // 取前3个最相关的知识点
          const topKpIds = response.matched.slice(0, 3).map(m => m.knowledge_point_id) as unknown as number[]
          question.knowledge_point_ids = topKpIds
          successCount++
        } else {
          failCount++
        }
      } catch (e) {
        failCount++
      }
    }
    
    if (successCount > 0) {
      ElMessage.success(`成功关联 ${successCount} 道题目，失败 ${failCount} 道`)
    } else {
      ElMessage.warning('未能为任何题目关联知识点')
    }
  } catch (error) {
    ElMessage.error('AI关联失败')
  } finally {
    aiKnowledgeMatching.value = false
  }
}

// ============ 数据验证功能 ============
interface ValidationError {
  number: number
  field: string
  message: string
  severity: 'error' | 'warning'
}

const validationErrors = computed<ValidationError[]>(() => {
  const errors: ValidationError[] = []
  
  ocrEditableQuestions.value.forEach(q => {
    // 检测题干为空
    if (!q.question_text || q.question_text.trim() === '') {
      errors.push({
        number: q.number,
        field: 'question_text',
        message: '题干为空',
        severity: 'error'
      })
    }
    
    // 检测答案未填
    if (!q.answer || q.answer.trim() === '') {
      errors.push({
        number: q.number,
        field: 'answer',
        message: '答案未填写',
        severity: 'warning'
      })
    }
    
    // 检测选择题无选项
    if (q.question_type === 'choice' && (!q.options || q.options.length < 2)) {
      errors.push({
        number: q.number,
        field: 'options',
        message: '选择题选项不足',
        severity: 'warning'
      })
    }
    
    // 检测知识点未设置
    if (!q.knowledge_point_ids || q.knowledge_point_ids.length === 0) {
      errors.push({
        number: q.number,
        field: 'knowledge_point_ids',
        message: '未设置知识点',
        severity: 'warning'
      })
    }
  })
  
  return errors
})

const hasValidationErrors = computed(() => validationErrors.value.some(e => e.severity === 'error'))
const hasValidationWarnings = computed(() => validationErrors.value.some(e => e.severity === 'warning'))

const getQuestionValidationStatus = (questionNumber: number): { hasError: boolean; hasWarning: boolean } => {
  const errors = validationErrors.value.filter(e => e.number === questionNumber)
  return {
    hasError: errors.some(e => e.severity === 'error'),
    hasWarning: errors.some(e => e.severity === 'warning')
  }
}

const showValidationDialog = () => {
  if (validationErrors.value.length === 0) {
    ElMessage.success('所有题目验证通过')
    return
  }
  
  const errorCount = validationErrors.value.filter(e => e.severity === 'error').length
  const warningCount = validationErrors.value.filter(e => e.severity === 'warning').length
  
  let message = ''
  if (errorCount > 0) {
    message += `发现 ${errorCount} 个错误\n`
  }
  if (warningCount > 0) {
    message += `发现 ${warningCount} 个警告\n`
  }
  message += '\n详细问题:\n'
  message += validationErrors.value.slice(0, 10).map(e => 
    `第${e.number}题: ${e.message}`
  ).join('\n')
  if (validationErrors.value.length > 10) {
    message += `\n...还有 ${validationErrors.value.length - 10} 个问题`
  }
  
  ElMessageBox.alert(message, '数据验证结果', {
    confirmButtonText: '确定',
    type: errorCount > 0 ? 'error' : 'warning',
  })
}

onMounted(() => {
  loadTreeData()
  loadQuestions()
})
</script>

<style scoped>
.question-list {
  display: flex;
  height: calc(100vh - 120px);
  padding: 20px;
  gap: 16px;
}

.left-sidebar {
  width: 240px;
  flex-shrink: 0;
  border-radius: 8px;
  overflow: hidden;
}

.right-content {
  flex: 1;
  min-width: 0;
  overflow: auto;
}

.search-form :deep(.el-form-item) {
  margin-bottom: 0;
}

.question-content {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 400px;
}

.kp-tag {
  margin-right: 5px;
  margin-bottom: 2px;
}

.pagination {
  margin: 0;
  padding: 14px 18px;
  justify-content: flex-end;
  border-top: 1px solid var(--border-light);
}

.option-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.option-row .el-input {
  flex: 1;
}

/* Import styles */
.header-buttons {
  display: flex;
  gap: 10px;
}

.import-step {
  min-height: 300px;
}

.upload-area {
  width: 100%;
}

.preview-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 200px;
  gap: 10px;
}

.preview-title {
  display: flex;
  align-items: center;
  gap: 10px;
}

.preview-text {
  color: #606266;
}

.preview-content {
  padding: 10px;
  background: #f5f7fa;
  border-radius: 4px;
}

.preview-content p {
  margin: 5px 0;
}

.more-hint {
  text-align: center;
  color: #909399;
  margin-top: 10px;
}

.import-errors {
  margin-top: 20px;
}

.error-item {
  padding: 5px 0;
  border-bottom: 1px solid #ebeef5;
}

.error-item:last-child {
  border-bottom: none;
}

/* OCR 导入样式 */
.import-preview-image {
  max-width: 200px;
  max-height: 150px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
}

.stats-desc {
  margin-bottom: 20px;
}

.import-actions {
  margin-top: 20px;
  display: flex;
  align-items: center;
  gap: 15px;
}

.import-hint {
  color: #909399;
  font-size: 14px;
}

.hierarchy-view {
  margin-top: 10px;
}

.parts-collapse {
  border: 1px solid #e4e7ed;
  border-radius: 4px;
}

.part-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}

.part-label {
  font-weight: 500;
  font-size: 14px;
}

.sub-questions {
  margin-top: 5px;
}

.sub-questions-list {
  margin-top: 10px;
  padding: 10px;
  background-color: #f5f7fa;
  border-radius: 4px;
  border-left: 3px solid var(--color-primary);
}

.sub-question-item {
  margin-bottom: 12px;
  padding: 8px;
  background-color: #fff;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
}

.sub-question-item:last-child {
  margin-bottom: 0;
}

.sub-question-header {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}

.sub-question-input {
  margin-bottom: 8px;
}

.sub-question-answer {
  display: flex;
  align-items: center;
  gap: 8px;
}

.answer-label {
  font-size: 12px;
  color: #606266;
  white-space: nowrap;
}

@media (max-width: 768px) {
  .question-list {
    flex-direction: column;
    height: auto;
  }

  .left-sidebar {
    width: 100%;
    max-height: 200px;
  }
}

/* 拆分对话框样式 */
.split-dialog-content {
  max-height: 500px;
  overflow-y: auto;
}

.split-preview {
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 10px;
}

.split-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px dashed #e4e7ed;
}

.split-item:last-child {
  border-bottom: none;
}

.split-text {
  flex: 1;
  font-size: 13px;
  color: #606266;
  word-break: break-all;
}

.manual-split-container {
  max-height: 300px;
  overflow-y: auto;
}

.manual-split-item {
  padding: 12px;
  margin-bottom: 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
  border: 1px solid #e4e7ed;
}

.manual-split-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

/* 合并对话框样式 */
.merge-dialog-content {
  max-height: 500px;
  overflow-y: auto;
}

.merge-preview {
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 10px;
}

.merge-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px dashed #e4e7ed;
}

.merge-item:last-child {
  border-bottom: none;
}

.merge-text {
  flex: 1;
  font-size: 13px;
  color: #606266;
}

/* 验证状态样式 */
.question-number-cell {
  display: flex;
  align-items: center;
}

.validation-badge {
  margin-left: 8px;
}

.batch-knowledge-content {
  max-height: 400px;
  overflow-y: auto;
}

.selected-kp-tags {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
</style>
