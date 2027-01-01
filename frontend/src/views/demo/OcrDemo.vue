<template>
  <div class="ocr-demo">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>🔬 OCR功能测试Demo</span>
          <el-tag type="warning" size="small">测试验证</el-tag>
        </div>
      </template>

      <el-tabs v-model="activeTab" class="demo-tabs">
        <!-- Tab 1: 试题录入测试 -->
        <el-tab-pane label="📝 试题录入测试" name="question">
          <QuestionImportDemo />
        </el-tab-pane>

        <!-- Tab 2: 作业批改测试 -->
        <el-tab-pane label="✏️ 作业批改测试" name="answer">
          <AnswerGradingDemo />
        </el-tab-pane>

        <!-- Tab 3: 口算判题测试 -->
        <el-tab-pane label="🔢 口算判题测试" name="oral">
          <OralCalculationDemo />
        </el-tab-pane>

        <!-- Tab 4: 公式识别测试 -->
        <el-tab-pane label="📐 公式识别测试" name="formula">
          <FormulaRecognitionDemo />
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import QuestionImportDemo from './components/QuestionImportDemo.vue'
import AnswerGradingDemo from './components/AnswerGradingDemo.vue'
import OralCalculationDemo from './components/OralCalculationDemo.vue'
import FormulaRecognitionDemo from './components/FormulaRecognitionDemo.vue'

const activeTab = ref('question')
</script>

<style scoped>
.ocr-demo {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.demo-tabs {
  min-height: 600px;
}
</style>
