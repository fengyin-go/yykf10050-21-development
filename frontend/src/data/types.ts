/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

/** 补正工作台：补正对象、待签发清单（补正申请）与补正通知。 */
export type RectifyTarget = {
  id: number
  目标编号: string
  合同编号: string
  缺失条款id?: number
  风险理由: string
  模板义务编号: string
  义务编号: string
  责任主体: string
  义务内容: string
  履行期限: string
  原证据: string
  状态: string
  附件状态: string
  附件名称: string
  附件原因: string
  附件提交时间: string
  附件审批时间: string
}

export type RectifyScopeItem = {
  目标id: number
  目标编号: string
  合同编号: string
  义务编号: string
  模板义务编号: string
  责任主体: string
  义务内容: string
  原证据: string
  目标状态: string
  附件状态: string
  纳入: boolean
  选择原因: string
  可签发: boolean
  资格说明: string
}

export type RectifyIssueLine = {
  目标id: number
  目标编号: string
  签发: boolean
  通知编号?: string
  说明: string
}

export type RectifyApplication = {
  id: number
  申请编号: string
  报告编号: string
  状态: string
  创建时间: string
  重新确认说明: string
  已发目标: number[]
  范围: RectifyScopeItem[]
  纳入数量: number
  可签发数量: number
  已发数量: number
  本次签发?: RectifyIssueLine[]
}

export type RectifyNotice = {
  id: number
  通知编号: string
  申请编号: string
  报告编号: string
  目标编号: string
  合同编号: string
  义务编号: string
  模板义务编号: string
  责任主体: string
  义务内容: string
  原证据: string
  选择原因: string
  签发时间: string
}

export type RectifyReportCard = {
  目标id: number
  目标编号: string
  合同编号: string
  义务编号: string
  责任主体: string
  原证据: string
  目标状态: string
  附件状态: string
  已发通知编号: string
  处理说明: string
}

export type RectifyReportView = {
  报告编号: string
  补正对象: RectifyReportCard[]
  关联申请: RectifyApplication[]
  通知数量: number
}

export type RectifyResult<T> = {
  ok: boolean
  message: string
  data: T
}
