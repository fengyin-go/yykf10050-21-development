"""补正工作台路由：补正对象筛选、附件审批、补正申请与通知签发。

业务判断全部在 RectifyService 内，路由层只做参数收集与回执包装。
前缀固定 /api/rectify，必须在通用 /api/{module} 资源路由之前注册。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.rectify import rectify_service

router = APIRouter(prefix="/api/rectify", tags=["补正工作台"])


class Result(BaseModel):
    ok: bool
    message: str
    data: dict[str, Any] | list[Any] | None = None


class AttachmentPayload(BaseModel):
    attachment_name: str = ""
    reason: str = ""


class ApplicationPayload(BaseModel):
    target_ids: list[int] = Field(default_factory=list)
    report_no: str = ""
    # JSON 对象键恒为字符串，服务层再转成补正对象 id。
    reasons: dict[str, str] = Field(default_factory=dict)


class ReopenPayload(BaseModel):
    included_ids: list[int] = Field(default_factory=list)
    reasons: dict[str, str] = Field(default_factory=dict)
    note: str = ""


def _ok(message: str, data: Any = None) -> Result:
    return Result(ok=True, message=message, data=data)


def _fail(message: str) -> Result:
    return Result(ok=False, message=message, data=None)


@router.get("/targets", response_model=Result)
def list_targets(
    合同编号: str | None = None,
    模板义务编号: str | None = None,
    责任主体: str | None = None,
    义务编号: str | None = None,
    目标编号: str | None = None,
    状态: str | None = None,
    附件状态: str | None = None,
) -> Result:
    raw = {
        "合同编号": 合同编号,
        "模板义务编号": 模板义务编号,
        "责任主体": 责任主体,
        "义务编号": 义务编号,
        "目标编号": 目标编号,
        "状态": 状态,
        "附件状态": 附件状态,
    }
    filters = {key: value for key, value in raw.items() if value}
    items = rectify_service.list_targets(filters)
    return _ok("ok", {"items": items, "summary": rectify_service.target_summary()})


@router.post("/targets/{target_id}/attachments", response_model=Result)
def submit_attachment(target_id: int, payload: AttachmentPayload) -> Result:
    entry, message = rectify_service.submit_attachment(target_id, payload.attachment_name, payload.reason)
    return Result(ok=entry is not None, message=message, data=entry)


@router.post("/targets/{target_id}/approve", response_model=Result)
def approve_attachment(target_id: int) -> Result:
    entry, message = rectify_service.approve_attachment(target_id)
    return Result(ok=entry is not None, message=message, data=entry)


@router.post("/targets/{target_id}/reject", response_model=Result)
def reject_attachment(target_id: int) -> Result:
    entry, message = rectify_service.reject_attachment(target_id)
    return Result(ok=entry is not None, message=message, data=entry)


@router.post("/applications", response_model=Result)
def create_application(payload: ApplicationPayload) -> Result:
    application, message = rectify_service.create_application(
        payload.target_ids, payload.report_no, payload.reasons
    )
    return Result(ok=application is not None, message=message, data=application)


@router.get("/applications", response_model=Result)
def list_applications() -> Result:
    return _ok("ok", {"items": rectify_service.list_applications()})


@router.get("/applications/{application_id}", response_model=Result)
def get_application(application_id: int) -> Result:
    application = rectify_service.get_application(application_id)
    if application is None:
        raise HTTPException(status_code=404, detail=f"补正申请 {application_id} 不存在或已归档")
    return _ok("ok", application)


@router.post("/applications/{application_id}/confirm", response_model=Result)
def confirm_scope(application_id: int) -> Result:
    application, message = rectify_service.confirm_scope(application_id)
    return Result(ok=application is not None, message=message, data=application)


@router.post("/applications/{application_id}/reopen", response_model=Result)
def reopen_scope(application_id: int, payload: ReopenPayload) -> Result:
    application, message = rectify_service.reopen_scope(
        application_id, payload.included_ids, payload.reasons, payload.note
    )
    return Result(ok=application is not None, message=message, data=application)


@router.post("/applications/{application_id}/issue", response_model=Result)
def issue_application(application_id: int) -> Result:
    application, message = rectify_service.issue_application(application_id)
    return Result(ok=application is not None, message=message, data=application)


@router.get("/notices", response_model=Result)
def list_notices(
    通知编号: str | None = None,
    合同编号: str | None = None,
    责任主体: str | None = None,
    义务编号: str | None = None,
    报告编号: str | None = None,
    申请编号: str | None = None,
) -> Result:
    filters = {
        "通知编号": 通知编号,
        "合同编号": 合同编号,
        "责任主体": 责任主体,
        "义务编号": 义务编号,
        "报告编号": 报告编号,
        "申请编号": 申请编号,
    }
    items = rectify_service.list_notices({k: v for k, v in filters.items() if v})
    return _ok("ok", {"items": items, "total": len(items)})


@router.get("/notices/{notice_id}", response_model=Result)
def get_notice(notice_id: int) -> Result:
    notice = rectify_service.get_notice(notice_id)
    if notice is None:
        raise HTTPException(status_code=404, detail=f"补正通知 {notice_id} 不存在或已归档")
    return _ok("ok", notice)


@router.get("/reports/{report_no}", response_model=Result)
def report_view(report_no: str) -> Result:
    return _ok("ok", rectify_service.report_view(report_no))
