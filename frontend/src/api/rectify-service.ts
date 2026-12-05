/** 补正工作台接口：补正对象筛选、附件审批、补正申请与通知签发、报告回查。 */
import { request } from './client'
import type {
  RectifyApplication,
  RectifyNotice,
  RectifyReportView,
  RectifyResult,
  RectifyTarget,
} from '@/data/types'

async function call<T>(path: string, init?: RequestInit): Promise<RectifyResult<T>> {
  const response = await request(path, init)
  const body = (await response.json()) as RectifyResult<T>
  if (!response.ok || !body.ok) {
    throw new Error(body.message || '补正工作台操作失败')
  }
  return body
}

export async function listRectifyTargets(
  filters: Record<string, string> = {},
): Promise<{ items: RectifyTarget[]; summary: Record<string, number> }> {
  const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v?.trim()))
  const body = await call<{ items: RectifyTarget[]; summary: Record<string, number> }>(
    `/api/rectify/targets?${query.toString()}`,
  )
  return body.data
}

export function submitAttachment(
  targetId: number,
  attachmentName: string,
  reason: string,
): Promise<RectifyResult<RectifyTarget>> {
  return call(`/api/rectify/targets/${targetId}/attachments`, {
    method: 'POST',
    body: JSON.stringify({ attachment_name: attachmentName, reason }),
  })
}

export function approveAttachment(targetId: number): Promise<RectifyResult<RectifyTarget>> {
  return call(`/api/rectify/targets/${targetId}/approve`, { method: 'POST' })
}

export function rejectAttachment(targetId: number): Promise<RectifyResult<RectifyTarget>> {
  return call(`/api/rectify/targets/${targetId}/reject`, { method: 'POST' })
}

export async function createApplication(
  targetIds: number[],
  reportNo: string,
  reasons: Record<number, string>,
): Promise<RectifyApplication> {
  const reasonText: Record<string, string> = {}
  for (const [key, value] of Object.entries(reasons)) {
    reasonText[String(key)] = value
  }
  const body = await call<RectifyApplication>('/api/rectify/applications', {
    method: 'POST',
    body: JSON.stringify({ target_ids: targetIds, report_no: reportNo, reasons: reasonText }),
  })
  return body.data
}

export async function listApplications(): Promise<RectifyApplication[]> {
  const body = await call<{ items: RectifyApplication[] }>('/api/rectify/applications')
  return body.data.items
}

export async function getApplication(applicationId: number): Promise<RectifyApplication> {
  const body = await call<RectifyApplication>(`/api/rectify/applications/${applicationId}`)
  return body.data
}

export async function confirmScope(applicationId: number): Promise<RectifyApplication> {
  const body = await call<RectifyApplication>(
    `/api/rectify/applications/${applicationId}/confirm`,
    { method: 'POST' },
  )
  return body.data
}

export async function reopenScope(
  applicationId: number,
  includedIds: number[],
  reasons: Record<number, string>,
  note: string,
): Promise<RectifyApplication> {
  const reasonText: Record<string, string> = {}
  for (const [key, value] of Object.entries(reasons)) reasonText[String(key)] = value
  const body = await call<RectifyApplication>(
    `/api/rectify/applications/${applicationId}/reopen`,
    {
      method: 'POST',
      body: JSON.stringify({ included_ids: includedIds, reasons: reasonText, note }),
    },
  )
  return body.data
}

export async function issueApplication(applicationId: number): Promise<RectifyApplication> {
  const body = await call<RectifyApplication>(
    `/api/rectify/applications/${applicationId}/issue`,
    { method: 'POST' },
  )
  return body.data
}

export async function listRectifyNotices(
  filters: Record<string, string> = {},
): Promise<{ items: RectifyNotice[]; total: number }> {
  const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v?.trim()))
  const body = await call<{ items: RectifyNotice[]; total: number }>(
    `/api/rectify/notices?${query.toString()}`,
  )
  return body.data
}

export async function getRectifyNotice(noticeId: number): Promise<RectifyNotice> {
  const body = await call<RectifyNotice>(`/api/rectify/notices/${noticeId}`)
  return body.data
}

export async function getRectifyReport(reportNo: string): Promise<RectifyReportView> {
  const body = await call<RectifyReportView>(`/api/rectify/reports/${encodeURIComponent(reportNo)}`)
  return body.data
}
