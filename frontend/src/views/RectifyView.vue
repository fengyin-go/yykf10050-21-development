<template>
  <section class="page rectify-page" data-testid="rectify-page">
    <header class="page-head">
      <div>
        <h2>补正工作台</h2>
        <p class="page-desc">
          缺失条款按风险理由与责任主体定位可补正义务；待审批附件与已确认补齐分开，
          签发逐项核实资格，已补齐、未选及已发事项均不重复发通知。
        </p>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in summaryCards" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <nav class="tab-bar" role="tablist">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        type="button"
        class="tab-btn"
        :class="{ active: activeTab === tab.key }"
        :data-testid="`tab-${tab.key}`"
        @click="switchTab(tab.key)"
      >
        {{ tab.label }}
      </button>
    </nav>

    <p v-if="message" class="flash" :class="messageKind" data-testid="flash">{{ message }}</p>

    <!-- 一、补正对象筛选与勾选 -->
    <section v-if="activeTab === 'targets'" data-testid="panel-targets">
      <form class="filter-bar" @submit.prevent="loadTargets">
        <label class="filter-item">
          <span>合同编号</span>
          <input v-model="targetFilters.合同编号" data-testid="filter-contract" placeholder="按合同编号筛选" />
        </label>
        <label class="filter-item">
          <span>模板义务编号</span>
          <input v-model="targetFilters.模板义务编号" data-testid="filter-template" placeholder="按模板义务筛选" />
        </label>
        <label class="filter-item">
          <span>责任主体</span>
          <input v-model="targetFilters.责任主体" data-testid="filter-party" placeholder="如：乙方" />
        </label>
        <label class="filter-item">
          <span>义务编号</span>
          <input v-model="targetFilters.义务编号" placeholder="按义务编号筛选" />
        </label>
        <button class="btn" type="submit" data-testid="target-query">查询</button>
        <button class="btn ghost" type="button" @click="resetTargetFilters">重置条件</button>
      </form>

      <form class="selection-bar" @submit.prevent="submitSelection">
        <label class="filter-item">
          <span>审核报告编号</span>
          <input v-model="reportNo" data-testid="report-no" placeholder="如：REPO-A101" required />
        </label>
        <button
          class="btn primary"
          type="submit"
          data-testid="create-application"
          :disabled="!selectedIds.length || !reportNo.trim()"
        >
          提交所选 {{ selectedIds.length }} 项到待签发清单
        </button>
        <span class="hint">仅勾选本报告待补正范围的义务；已补齐/已发项会在签发时自动剔除。</span>
      </form>

      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>选择</th>
              <th>目标编号</th>
              <th>合同编号</th>
              <th>责任主体</th>
              <th>模板义务</th>
              <th>义务编号 / 内容</th>
              <th>风险理由（曾查证据）</th>
              <th>补正状态</th>
              <th>附件</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in targets"
              :key="row.id"
              :data-testid="`target-row-${row.id}`"
              :data-status="row.状态"
            >
              <td>
                <input
                  type="checkbox"
                  :value="row.id"
                  v-model="selectedIds"
                  :data-testid="`select-${row.id}`"
                />
                <input
                  v-model="reasonMap[row.id]"
                  class="reason-input"
                  :data-testid="`reason-${row.id}`"
                  placeholder="选择原因"
                />
              </td>
              <td>{{ row.目标编号 }}</td>
              <td>{{ row.合同编号 }}</td>
              <td>{{ row.责任主体 }}</td>
              <td>{{ row.模板义务编号 }}</td>
              <td>
                <strong>{{ row.义务编号 }}</strong>
                <p class="cell-sub">{{ row.义务内容 }}</p>
              </td>
              <td>
                <p class="cell-sub">{{ row.风险理由 }}</p>
                <p class="cell-muted">{{ row.原证据 }}</p>
              </td>
              <td>
                <span class="badge" :class="row.状态 === '已补齐' ? 'badge-ok' : 'badge-open'">
                  {{ row.状态 }}
                </span>
              </td>
              <td>
                <span v-if="!row.附件状态" class="cell-muted">无附件</span>
                <span v-else class="badge" :class="attachmentClass(row.附件状态)">
                  {{ row.附件状态 }}
                </span>
                <p v-if="row.附件原因" class="cell-sub">{{ row.附件原因 }}</p>
              </td>
              <td class="row-actions">
                <button class="link" type="button" :data-testid="`attach-${row.id}`" @click="openAttach(row)">
                  提交附件
                </button>
                <button
                  v-if="row.附件状态 === '待审批'"
                  class="link"
                  type="button"
                  :data-testid="`approve-${row.id}`"
                  @click="approve(row.id)"
                >
                  批准补齐
                </button>
                <button
                  v-if="row.附件状态 === '待审批'"
                  class="link danger"
                  type="button"
                  :data-testid="`reject-${row.id}`"
                  @click="reject(row.id)"
                >
                  驳回
                </button>
              </td>
            </tr>
            <tr v-if="!targets.length">
              <td colspan="10" class="empty-state">没有符合筛选条件的补正对象</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 二、待签发清单（补正申请） -->
    <section v-if="activeTab === 'applications'" data-testid="panel-applications">
      <div class="section-head">
        <h3>待签发补正组</h3>
        <button class="btn" type="button" data-testid="reload-applications" @click="loadApplications">
          刷新清单
        </button>
      </div>
      <article v-for="app in applications" :key="app.id" class="app-card" :data-testid="`app-${app.id}`">
        <header class="app-card-head">
          <div>
            <strong>{{ app.申请编号 }}</strong>
            <span class="badge badge-open">{{ app.状态 }}</span>
            <span class="cell-muted">报告 {{ app.报告编号 }}</span>
          </div>
          <div class="row-actions">
            <button
              class="btn"
              type="button"
              data-testid="confirm-scope"
              :disabled="app.状态 === '已签发' || app.状态 === '已关闭'"
              @click="confirm(app.id)"
            >
              确认范围
            </button>
            <button class="btn ghost" type="button" data-testid="reopen-scope" @click="openReopen(app)">
              重开范围
            </button>
            <button
              class="btn primary"
              type="button"
              data-testid="issue-application"
              :disabled="app.状态 === '已关闭'"
              @click="issue(app.id)"
            >
              {{ app.状态 === '已签发' ? '再次提交（去重）' : '签发通知' }}
            </button>
          </div>
        </header>
        <p class="cell-sub">
          纳入 {{ app.纳入数量 }} 项 · 可签发 {{ app.可签发数量 }} 项 · 已发 {{ app.已发数量 }} 项
          <template v-if="app.重新确认说明"> · {{ app.重新确认说明 }}</template>
        </p>
        <div class="table-scroll">
          <table class="data-table inner">
            <thead>
              <tr>
                <th>目标编号</th><th>合同</th><th>责任主体</th><th>义务编号</th>
                <th>选择原因</th><th>当前资格</th><th>可签发</th><th>原证据</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in app.范围" :key="item.目标id" :data-testid="`scope-${app.id}-${item.目标id}`">
                <td>{{ item.目标编号 }}</td>
                <td>{{ item.合同编号 }}</td>
                <td>{{ item.责任主体 }}</td>
                <td>{{ item.义务编号 }}</td>
                <td>{{ item.选择原因 || '—' }}</td>
                <td>
                  <span class="badge" :class="item.可签发 ? 'badge-open' : 'badge-muted'">
                    {{ item.资格说明 }}
                  </span>
                </td>
                <td>{{ item.可签发 ? '是' : '否' }}</td>
                <td class="cell-muted">{{ item.原证据 }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="app.本次签发 && app.本次签发.length" class="issue-result" data-testid="issue-result">
          <p v-for="line in app.本次签发" :key="line.目标id" class="cell-sub">
            {{ line.目标编号 }}：
            <template v-if="line.签发">已签发 {{ line.通知编号 }}</template>
            <template v-else>未发（{{ line.说明 }}）</template>
          </p>
        </div>
      </article>
      <p v-if="!applications.length" class="empty-state">暂无补正申请，请先在补正对象中勾选并提交。</p>
    </section>

    <!-- 三、补正通知与凭据回查 -->
    <section v-if="activeTab === 'notices'" data-testid="panel-notices">
      <form class="filter-bar" @submit.prevent="loadNotices">
        <label class="filter-item">
          <span>责任主体</span>
          <input v-model="noticeFilters.责任主体" data-testid="notice-filter-party" placeholder="如：乙方" />
        </label>
        <label class="filter-item">
          <span>合同编号</span>
          <input v-model="noticeFilters.合同编号" placeholder="按合同筛选" />
        </label>
        <button class="btn" type="submit" data-testid="notice-query">查询</button>
        <button class="btn ghost" type="button" @click="resetNoticeFilters">重置</button>
      </form>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>通知编号</th><th>合同</th><th>责任主体</th><th>义务编号</th>
              <th>义务内容（凭据留痕）</th><th>原证据</th><th>报告</th><th>签发时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="notice in notices" :key="notice.id" :data-testid="`notice-row-${notice.id}`">
              <td>
                <button class="link" type="button" @click="openNotice(notice.id)">{{ notice.通知编号 }}</button>
              </td>
              <td>{{ notice.合同编号 }}</td>
              <td>{{ notice.责任主体 }}</td>
              <td>{{ notice.义务编号 }}</td>
              <td class="cell-sub">{{ notice.义务内容 }}</td>
              <td class="cell-muted">{{ notice.原证据 }}</td>
              <td>{{ notice.报告编号 }}</td>
              <td>{{ notice.签发时间 }}</td>
            </tr>
            <tr v-if="!notices.length">
              <td colspan="8" class="empty-state">尚无已签发补正通知</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 四、审核报告回查 -->
    <section v-if="activeTab === 'report'" data-testid="panel-report">
      <form class="filter-bar" @submit.prevent="loadReport">
        <label class="filter-item">
          <span>报告编号</span>
          <input v-model="reportQuery" data-testid="report-query-input" placeholder="如：REPO-A101" required />
        </label>
        <button class="btn" type="submit" data-testid="report-query">从报告核对</button>
      </form>
      <div v-if="reportView">
        <p class="hint">
          报告 {{ reportView.报告编号 }}：通知 {{ reportView.通知数量 }} 件，
          从待补正范围核对本次所选合同、义务与曾查证据。
        </p>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th>目标编号</th><th>合同</th><th>责任主体</th><th>义务编号</th>
                <th>目标状态</th><th>附件状态</th><th>已发通知</th><th>处理说明</th><th>原证据</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="card in reportView.补正对象" :key="card.目标id" :data-testid="`report-card-${card.目标id}`">
                <td>{{ card.目标编号 }}</td>
                <td>{{ card.合同编号 }}</td>
                <td>{{ card.责任主体 }}</td>
                <td>{{ card.义务编号 }}</td>
                <td>{{ card.目标状态 }}</td>
                <td>{{ card.附件状态 || '—' }}</td>
                <td>{{ card.已发通知编号 || '—' }}</td>
                <td>{{ card.处理说明 }}</td>
                <td class="cell-muted">{{ card.原证据 }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 附件提交弹窗 -->
    <div v-if="attachTarget" class="modal-backdrop" data-testid="attach-modal">
      <form class="modal" @submit.prevent="submitAttach">
        <h3>提交补正附件 · {{ attachTarget.目标编号 }}</h3>
        <p class="cell-sub">{{ attachTarget.义务内容 }}</p>
        <label class="create-field">
          <span>附件名称</span>
          <input v-model="attachName" data-testid="attach-name" required placeholder="如：技术附件v2.pdf" />
        </label>
        <label class="create-field">
          <span>审批原因 / 说明</span>
          <input v-model="attachReason" data-testid="attach-reason" placeholder="提交后进入待审批，仍显示需办" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="attachTarget = null">取消</button>
          <button class="btn primary" type="submit" data-testid="attach-submit">登记待审批附件</button>
        </div>
      </form>
    </div>

    <!-- 范围重开弹窗：保留原选择及原因 -->
    <div v-if="reopenApp" class="modal-backdrop" data-testid="reopen-modal">
      <form class="modal" @submit.prevent="submitReopen">
        <h3>重开范围 · {{ reopenApp.申请编号 }}</h3>
        <p class="cell-sub">未勾选的历史选择会保留原纳入标记与原因；签发时再逐项核实资格。</p>
        <label v-for="item in reopenApp.范围" :key="item.目标id" class="check-field">
          <input type="checkbox" :value="item.目标id" v-model="reopenIds" />
          <span>{{ item.目标编号 }}（{{ item.责任主体 }} · {{ item.义务编号 }}）</span>
          <input v-model="reopenReasons[item.目标id]" class="reason-input" :placeholder="item.选择原因 || '选择原因'" />
        </label>
        <label class="create-field">
          <span>重新确认说明</span>
          <input v-model="reopenNote" data-testid="reopen-note" placeholder="如：甲附件先获批，乙沿原范围办理" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="reopenApp = null">取消</button>
          <button class="btn primary" type="submit" data-testid="reopen-submit">保存并重开</button>
        </div>
      </form>
    </div>

    <!-- 通知凭据详情 -->
    <div v-if="noticeDetail" class="modal-backdrop" data-testid="notice-modal">
      <div class="modal">
        <h3>{{ noticeDetail.通知编号 }}</h3>
        <dl class="detail-grid">
          <template v-for="(value, key) in noticeDetail" :key="String(key)">
            <dt v-if="key !== 'id'">{{ key }}</dt>
            <dd v-if="key !== 'id'">{{ value }}</dd>
          </template>
        </dl>
        <div class="page-actions">
          <button class="btn primary" type="button" @click="noticeDetail = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'

import {
  approveAttachment,
  confirmScope,
  createApplication,
  getRectifyNotice,
  getRectifyReport,
  issueApplication,
  listApplications,
  listRectifyNotices,
  listRectifyTargets,
  rejectAttachment,
  reopenScope,
  submitAttachment,
} from '@/api/rectify-service'
import type {
  RectifyApplication,
  RectifyNotice,
  RectifyReportView,
  RectifyTarget,
} from '@/data/types'

type TabKey = 'targets' | 'applications' | 'notices' | 'report'
const tabs = [
  { key: 'targets' as TabKey, label: '补正对象筛选' },
  { key: 'applications' as TabKey, label: '待签发清单' },
  { key: 'notices' as TabKey, label: '补正通知凭据' },
  { key: 'report' as TabKey, label: '报告回查' },
]
const activeTab = ref<TabKey>('targets')

const targets = ref<RectifyTarget[]>([])
const targetSummary = ref<Record<string, number>>({})
const targetFilters = reactive<Record<string, string>>({
  合同编号: '',
  模板义务编号: '',
  责任主体: '',
  义务编号: '',
})
const selectedIds = ref<number[]>([])
const reasonMap = reactive<Record<number, string>>({})
const reportNo = ref('REPO-A101')

const applications = ref<RectifyApplication[]>([])
const notices = ref<RectifyNotice[]>([])
const noticeFilters = reactive<Record<string, string>>({ 责任主体: '', 合同编号: '' })
const reportQuery = ref('REPO-A101')
const reportView = ref<RectifyReportView | null>(null)

const message = ref('')
const messageKind = ref<'ok' | 'err'>('ok')
function flash(text: string, ok = true) {
  message.value = text
  messageKind.value = ok ? 'ok' : 'err'
}

const summaryCards = computed(() => [
  { label: '补正对象总数', value: targetSummary.value['补正对象总数'] ?? 0 },
  { label: '待补正', value: targetSummary.value['待补正'] ?? 0 },
  { label: '已补齐', value: targetSummary.value['已补齐'] ?? 0 },
  { label: '附件待审批', value: targetSummary.value['附件待审批'] ?? 0 },
])

function attachmentClass(status: string) {
  if (status === '已确认补齐') return 'badge-ok'
  if (status === '待审批') return 'badge-warn'
  return 'badge-muted'
}

async function loadTargets() {
  try {
    const data = await listRectifyTargets(targetFilters)
    targets.value = data.items
    targetSummary.value = data.summary
    selectedIds.value = selectedIds.value.filter((id) => data.items.some((item) => item.id === id))
  } catch (error) {
    flash(error instanceof Error ? error.message : '补正对象读取失败', false)
  }
}

function resetTargetFilters() {
  Object.keys(targetFilters).forEach((key) => {
    targetFilters[key] = ''
  })
  void loadTargets()
}

async function submitSelection() {
  if (!selectedIds.value.length) {
    flash('请先勾选补正对象', false)
    return
  }
  try {
    const reasons: Record<number, string> = {}
    for (const id of selectedIds.value) reasons[id] = reasonMap[id] ?? ''
    const app = await createApplication(selectedIds.value, reportNo.value.trim(), reasons)
    flash(`已建立 ${app.申请编号}：纳入 ${app.纳入数量} 项，可签发 ${app.可签发数量} 项`)
    selectedIds.value = []
    await loadApplications()
  } catch (error) {
    flash(error instanceof Error ? error.message : '提交补正组失败', false)
  }
}

const attachTarget = ref<RectifyTarget | null>(null)
const attachName = ref('')
const attachReason = ref('')
function openAttach(row: RectifyTarget) {
  attachTarget.value = row
  attachName.value = row.附件名称 || ''
  attachReason.value = row.附件原因 || ''
}
async function submitAttach() {
  if (!attachTarget.value) return
  try {
    await submitAttachment(attachTarget.value.id, attachName.value, attachReason.value)
    attachTarget.value = null
    flash('附件已登记为待审批，义务仍显示需办及审批原因')
    await loadTargets()
  } catch (error) {
    flash(error instanceof Error ? error.message : '附件提交失败', false)
  }
}
async function approve(id: number) {
  try {
    const result = await approveAttachment(id)
    flash(result.message)
    await Promise.all([loadTargets(), loadApplications()])
  } catch (error) {
    flash(error instanceof Error ? error.message : '审批失败', false)
  }
}
async function reject(id: number) {
  try {
    const result = await rejectAttachment(id)
    flash(result.message)
    await loadTargets()
  } catch (error) {
    flash(error instanceof Error ? error.message : '驳回失败', false)
  }
}

async function loadApplications() {
  try {
    applications.value = await listApplications()
  } catch (error) {
    flash(error instanceof Error ? error.message : '待签发清单读取失败', false)
  }
}
async function confirm(id: number) {
  try {
    await confirmScope(id)
    flash('范围已确认，补正组进入待签发')
    await loadApplications()
  } catch (error) {
    flash(error instanceof Error ? error.message : '范围确认失败', false)
  }
}
async function issue(id: number) {
  try {
    const app = await issueApplication(id)
    applications.value = applications.value.map((item) => (item.id === id ? app : item))
    flash(`签发完成：累计已发 ${app.已发数量} 项，仍可签发 ${app.可签发数量} 项，已补齐/未选/已发项不重复通知`)
    await loadNotices()
  } catch (error) {
    flash(error instanceof Error ? error.message : '签发失败', false)
  }
}

const reopenApp = ref<RectifyApplication | null>(null)
const reopenIds = ref<number[]>([])
const reopenReasons = reactive<Record<number, string>>({})
const reopenNote = ref('')
function openReopen(app: RectifyApplication) {
  reopenApp.value = app
  reopenIds.value = app.范围.filter((item) => item.纳入).map((item) => item.目标id)
  Object.keys(reopenReasons).forEach((key) => delete reopenReasons[Number(key)])
  for (const item of app.范围) reopenReasons[item.目标id] = item.选择原因 || ''
  reopenNote.value = ''
}
async function submitReopen() {
  if (!reopenApp.value) return
  try {
    const reasons: Record<number, string> = {}
    for (const id of reopenIds.value) reasons[id] = reopenReasons[id] ?? ''
    const app = await reopenScope(reopenApp.value.id, reopenIds.value, reasons, reopenNote.value)
    reopenApp.value = null
    flash('范围已重开，原选择及原因已保留，等待重新确认')
    applications.value = applications.value.map((item) => (item.id === app.id ? app : item))
  } catch (error) {
    flash(error instanceof Error ? error.message : '范围重开失败', false)
  }
}

async function loadNotices() {
  try {
    const data = await listRectifyNotices(noticeFilters)
    notices.value = data.items
  } catch (error) {
    flash(error instanceof Error ? error.message : '通知读取失败', false)
  }
}
function resetNoticeFilters() {
  noticeFilters.责任主体 = ''
  noticeFilters.合同编号 = ''
  void loadNotices()
}

const noticeDetail = ref<RectifyNotice | null>(null)
async function openNotice(id: number) {
  try {
    noticeDetail.value = await getRectifyNotice(id)
  } catch (error) {
    flash(error instanceof Error ? error.message : '凭据读取失败', false)
  }
}

async function loadReport() {
  try {
    reportView.value = await getRectifyReport(reportQuery.value.trim())
  } catch (error) {
    flash(error instanceof Error ? error.message : '报告回查失败', false)
  }
}

function switchTab(key: TabKey) {
  activeTab.value = key
  if (key === 'applications') void loadApplications()
  if (key === 'notices') void loadNotices()
}

onMounted(() => {
  void loadTargets()
  void loadApplications()
  void loadNotices()
})
</script>

<style scoped>
.rectify-page .tab-bar {
  display: flex;
  gap: 8px;
  margin: 12px 0;
  flex-wrap: wrap;
}
.tab-btn {
  border: 1px solid var(--border);
  background: #fff;
  border-radius: 8px;
  padding: 8px 16px;
  cursor: pointer;
  font: inherit;
}
.tab-btn.active {
  background: var(--brand);
  border-color: var(--brand);
  color: #fff;
}
.flash {
  padding: 10px 12px;
  border-radius: 8px;
  font-size: 13px;
  margin: 8px 0;
}
.flash.ok {
  background: #e7f4ec;
  color: #1c6b3c;
  border: 1px solid #b7dfc5;
}
.flash.err {
  background: #fdeceb;
  color: #b42318;
  border: 1px solid #f3c2bd;
}
.selection-bar {
  display: flex;
  gap: 12px;
  align-items: flex-end;
  flex-wrap: wrap;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 14px;
}
.hint {
  color: var(--muted);
  font-size: 12px;
}
.cell-sub {
  margin: 2px 0 0;
  font-size: 12px;
  color: #334155;
  max-width: 260px;
}
.cell-muted {
  color: var(--muted);
  font-size: 12px;
  max-width: 240px;
}
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  white-space: nowrap;
}
.badge-open {
  background: #fef3e2;
  color: #b45309;
}
.badge-ok {
  background: #e7f4ec;
  color: #1c6b3c;
}
.badge-warn {
  background: #e8f0fe;
  color: #1d4ed8;
}
.badge-muted {
  background: #eef1f4;
  color: #64748b;
}
.reason-input {
  display: block;
  margin-top: 4px;
  width: 120px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 4px 6px;
  font-size: 12px;
}
.app-card {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 14px;
}
.app-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.data-table.inner {
  margin-top: 8px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.issue-result {
  margin-top: 8px;
  padding: 8px 10px;
  background: #f6f8fb;
  border-radius: 8px;
}
.check-field {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 13px;
}
.detail-grid {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 6px 10px;
}
.detail-grid dt {
  color: var(--muted);
  font-size: 12px;
}
.detail-grid dd {
  margin: 0;
  font-size: 13px;
}
.link.danger {
  color: #b42318;
}
</style>
