"""补正工作台领域服务。

把缺失条款按「风险理由 + 责任主体」定位到可补正义务，形成各合同的补正对象；
经办人在审核报告里勾选合同/义务组成补正申请（待签发清单），签发时逐项核实
资格并发出补正通知。关键规则：

* 待审批附件与已确认补齐分开管理，附件获批后该目标转为「已补齐」，不得再发通知；
* 已补齐及未选事项不发通知，只有申请范围内仍有效的义务才签发；
* 每项义务至多一张通知，整批重送或范围重开都不会重复发出（按目标去重）；
* 范围重开时保留责任主体的选择及原因，另一项仍可沿原选择继续办理；
* 已签凭据保留签发当时的义务编号与原证据，可从通知回查。

状态流转只允许在本服务内修改，路由层不做业务判断。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

MODULE = "rectify"

# 补正对象状态：待补正 -> 已补齐（附件获批）；已失效保留给历史场景，当前不自动流转。
TARGET_OPEN = "待补正"
TARGET_FILLED = "已补齐"
TARGET_VOID = "已失效"
ATTACH_PENDING = "待审批"
ATTACH_APPROVED = "已确认补齐"
ATTACH_REJECTED = "未通过"

# 补正申请（待签发清单）状态。
APP_DRAFT = "待确认"      # 范围可能还会重开/重新确认
APP_READY = "待签发"      # 范围已确认，等待逐项签发
APP_DONE = "已签发"       # 范围内所有有效义务均已签发
APP_CLOSED = "已关闭"

TARGET_FILTER_FIELDS = ["合同编号", "模板义务编号", "责任主体", "义务编号", "目标编号"]
SCOPE_FILTER_FIELDS = ["合同编号", "责任主体", "义务编号"]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def _is_issued(notices: list[dict[str, Any]], target_id: int) -> bool:
    return any(int(n.get("目标id", 0)) == int(target_id) for n in notices)


class RectifyService:
    """补正工作台：补正对象、补正申请（待签发清单）与补正通知。"""

    # ---- 基础读取 ------------------------------------------------------
    def _rows(self) -> list[dict[str, Any]]:
        return store.rows(MODULE)

    def _targets(self) -> list[dict[str, Any]]:
        return [r for r in self._rows() if r.get("kind") == "target"]

    def _applications(self) -> list[dict[str, Any]]:
        return [r for r in self._rows() if r.get("kind") == "application"]

    def _notices(self) -> list[dict[str, Any]]:
        return [r for r in self._rows() if r.get("kind") == "notice"]

    def _find_target(self, target_id: int) -> dict[str, Any] | None:
        return next((t for t in self._targets() if int(t["id"]) == int(target_id)), None)

    def _find_application(self, application_id: int) -> dict[str, Any] | None:
        return next(
            (a for a in self._applications() if int(a["id"]) == int(application_id)), None
        )

    @staticmethod
    def _match(row: dict[str, Any], field: str, expected: str) -> bool:
        return expected.casefold() in str(row.get(field, "")).casefold()

    # ---- 补正对象筛选 --------------------------------------------------
    def list_targets(self, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
        """按合同、模板义务、责任主体等定位各合同的补正对象。

        待审批附件与已确认补齐通过「附件状态/状态」字段区分展示，
        附件在途时目标仍显示「需办」以及审批原因。
        """
        rows = self._targets()
        for field, expected in (filters or {}).items():
            if field in TARGET_FILTER_FIELDS and expected.strip():
                rows = [r for r in rows if self._match(r, field, expected.strip())]
        if filters and filters.get("状态", "").strip():
            rows = [r for r in rows if r.get("状态") == filters["状态"].strip()]
        if filters and filters.get("附件状态", "").strip():
            rows = [r for r in rows if r.get("附件状态") == filters["附件状态"].strip()]
        return rows

    def target_summary(self) -> dict[str, Any]:
        targets = self._targets()
        return {
            "补正对象总数": len(targets),
            "待补正": sum(1 for t in targets if t.get("状态") == TARGET_OPEN),
            "已补齐": sum(1 for t in targets if t.get("状态") == TARGET_FILLED),
            "附件待审批": sum(1 for t in targets if t.get("附件状态") == ATTACH_PENDING),
        }

    # ---- 附件：提交与审批（待审批附件 vs 已确认补齐分开） ---------------
    def submit_attachment(
        self, target_id: int, attachment_name: str, reason: str
    ) -> tuple[dict[str, Any] | None, str]:
        with store.edit(MODULE):
            target = self._find_target(target_id)
            if target is None:
                return None, f"补正对象 {target_id} 不存在或已归档"
            if target.get("状态") == TARGET_FILLED:
                return None, "该义务已确认补齐，无需再次提交附件"
            if not attachment_name.strip():
                return None, "缺少附件名称，无法登记待审批附件"
            target["附件名称"] = attachment_name.strip()
            target["附件原因"] = reason.strip()
            target["附件状态"] = ATTACH_PENDING
            target["附件提交时间"] = _now()
            target["附件审批时间"] = ""
            # 在途审批不改变补正状态：仍显示需办及审批原因。
            return target, "附件已登记为待审批"

    def approve_attachment(self, target_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit(MODULE):
            target = self._find_target(target_id)
            if target is None:
                return None, f"补正对象 {target_id} 不存在或已归档"
            if target.get("附件状态") != ATTACH_PENDING:
                return None, "该补正对象没有待审批附件，无法批准"
            target["附件状态"] = ATTACH_APPROVED
            target["附件审批时间"] = _now()
            target["状态"] = TARGET_FILLED
            return target, "附件已批准，义务确认补齐，不再发送补正通知"

    def reject_attachment(self, target_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit(MODULE):
            target = self._find_target(target_id)
            if target is None:
                return None, f"补正对象 {target_id} 不存在或已归档"
            if target.get("附件状态") != ATTACH_PENDING:
                return None, "该补正对象没有待审批附件，无法驳回"
            target["附件状态"] = ATTACH_REJECTED
            target["附件审批时间"] = _now()
            # 驳回后义务仍有效，回到需办状态。
            return target, "附件未通过审批，义务仍需补正"

    # ---- 补正申请（待签发清单） ----------------------------------------
    @staticmethod
    def _eligible(target: dict[str, Any], notices: list[dict[str, Any]]) -> tuple[bool, str]:
        """逐项核实签发资格。"""
        if target.get("状态") == TARGET_FILLED:
            return False, "已确认补齐"
        if target.get("状态") == TARGET_VOID:
            return False, "义务已失效"
        if _is_issued(notices, int(target["id"])):
            return False, "已签发过通知"
        return True, "有效待办"

    def _scope_view(
        self, scope: list[dict[str, Any]], notices: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        view = []
        for item in scope:
            target = self._find_target(int(item["目标id"]))
            if target is None:
                continue
            eligible, reason = self._eligible(target, notices)
            view.append(
                {
                    "目标id": target["id"],
                    "目标编号": target["目标编号"],
                    "合同编号": target["合同编号"],
                    "义务编号": target["义务编号"],
                    "模板义务编号": target["模板义务编号"],
                    "责任主体": target["责任主体"],
                    "义务内容": target["义务内容"],
                    "原证据": target["原证据"],
                    "目标状态": target["状态"],
                    "附件状态": target.get("附件状态", ""),
                    "纳入": bool(item.get("纳入", True)),
                    "选择原因": item.get("选择原因", ""),
                    "可签发": eligible and bool(item.get("纳入", True)),
                    "资格说明": reason,
                }
            )
        return view

    def create_application(
        self, target_ids: list[int], report_no: str, reasons: dict[Any, str] | None = None
    ) -> tuple[dict[str, Any] | None, str]:
        """经办人从审核报告勾选合同/义务，组成待签发补正组。"""
        raw_reasons = reasons or {}
        reason_map = {int(key): value for key, value in raw_reasons.items()}
        clean_ids: list[int] = []
        for value in target_ids:
            tid = int(value)
            if tid not in clean_ids:
                clean_ids.append(tid)
        if not clean_ids:
            return None, "请至少选择一个补正对象"
        with store.edit(MODULE):
            rows = self._rows()
            notices = [r for r in rows if r.get("kind") == "notice"]
            scope: list[dict[str, Any]] = []
            skipped: list[str] = []
            for tid in clean_ids:
                target = self._find_target(tid)
                if target is None:
                    skipped.append(f"目标{tid}不存在")
                    continue
                eligible, reason = self._eligible(target, notices)
                scope.append(
                    {
                        "目标id": tid,
                        "纳入": eligible,
                        "选择原因": reason_map.get(tid, ""),
                        "资格说明": reason,
                    }
                )
            included = [s for s in scope if s["纳入"]]
            if not included:
                return None, "所选义务均不具备签发资格（已补齐或已签发），未建立待签发清单"
            seq = sum(1 for r in rows if r.get("kind") == "application") + 1
            application = {
                "id": _next_id(rows),
                "kind": "application",
                "申请编号": f"RECT-APP-{seq:03d}",
                "报告编号": report_no.strip(),
                "状态": APP_DRAFT,
                "创建时间": _now(),
                "范围": scope,
                "已发目标": [],
                "重新确认说明": "",
            }
            rows.append(application)
            return self._application_payload(application, notices), "补正申请已建立，进入待确认范围"

    def list_applications(self) -> list[dict[str, Any]]:
        notices = self._notices()
        return [self._application_payload(app, notices) for app in self._applications()]

    def get_application(self, application_id: int) -> dict[str, Any] | None:
        application = self._find_application(application_id)
        if application is None:
            return None
        return self._application_payload(application, self._notices())

    def _application_payload(
        self, application: dict[str, Any], notices: list[dict[str, Any]]
    ) -> dict[str, Any]:
        scope_view = self._scope_view(application.get("范围", []), notices)
        included = [s for s in scope_view if s["纳入"]]
        return {
            "id": application["id"],
            "kind": "application",
            "申请编号": application["申请编号"],
            "报告编号": application["报告编号"],
            "状态": application["状态"],
            "创建时间": application["创建时间"],
            "重新确认说明": application.get("重新确认说明", ""),
            "已发目标": list(application.get("已发目标", [])),
            "范围": scope_view,
            "纳入数量": len(included),
            "可签发数量": sum(1 for s in included if s["可签发"]),
            "已发数量": len(application.get("已发目标", [])),
        }

    def confirm_scope(self, application_id: int) -> tuple[dict[str, Any] | None, str]:
        """范围核对无误后确认，补正组进入待签发。"""
        with store.edit(MODULE):
            application = self._find_application(application_id)
            if application is None:
                return None, f"补正申请 {application_id} 不存在或已归档"
            if application["状态"] not in (APP_DRAFT, APP_READY):
                return None, f"申请处于{application['状态']}，不能再确认范围"
            application["状态"] = APP_READY
            return self._application_payload(application, self._notices()), "范围已确认，补正组进入待签发"

    def reopen_scope(
        self,
        application_id: int,
        included_ids: list[int],
        reasons: dict[Any, str] | None = None,
        note: str = "",
    ) -> tuple[dict[str, Any] | None, str]:
        """范围变化需要重新确认时重开范围。

        保留每个责任主体原有的选择及原因：未在本次列表里出现的历史选择保留原
        纳入标记与原因；只对本次提交的目标更新纳入标记，资格在签发时再核实。
        """
        reason_map = {int(key): value for key, value in (reasons or {}).items()}
        wanted = {int(i) for i in included_ids}
        with store.edit(MODULE):
            application = self._find_application(application_id)
            if application is None:
                return None, f"补正申请 {application_id} 不存在或已归档"
            if application["状态"] not in (APP_DRAFT, APP_READY):
                return None, f"申请处于{application['状态']}，范围不能重开"
            existing = {int(item["目标id"]): item for item in application.get("范围", [])}
            for tid, item in existing.items():
                if tid in wanted:
                    item["纳入"] = True
                    if tid in reason_map:
                        item["选择原因"] = reason_map[tid]
                # 未提交的历史选择：保留原纳入标记与原因，不被整批重送清掉。
            for tid in wanted - set(existing):
                target = self._find_target(tid)
                if target is None:
                    continue
                existing[tid] = {"目标id": tid, "纳入": True, "选择原因": reason_map.get(tid, ""),
                                 "资格说明": ""}
            application["范围"] = list(existing.values())
            application["状态"] = APP_DRAFT
            application["重新确认说明"] = note.strip() or "范围已重开，等待重新确认"
            return self._application_payload(application, self._notices()), "范围已重开并保留原选择及原因"

    # ---- 签发：逐项核实、去重、凭据留痕 --------------------------------
    def issue_application(self, application_id: int) -> tuple[dict[str, Any] | None, str]:
        with store.edit(MODULE):
            rows = self._rows()
            application = next(
                (r for r in rows if r.get("kind") == "application" and int(r["id"]) == int(application_id)),
                None,
            )
            if application is None:
                return None, f"补正申请 {application_id} 不存在或已归档"
            # 已签发申请允许再次提交（整批重送）：按目标去重后不会重复发通知。
            if application["状态"] not in (APP_READY, APP_DRAFT, APP_DONE):
                return None, f"申请处于{application['状态']}，无可签发清单"
            notices = [r for r in rows if r.get("kind") == "notice"]
            issued_targets = [int(i) for i in application.get("已发目标", [])]
            results: list[dict[str, Any]] = []
            created = 0
            for item in application.get("范围", []):
                if not item.get("纳入", True):
                    continue  # 未选事项不发通知
                tid = int(item["目标id"])
                target = next((t for t in rows if t.get("kind") == "target" and int(t["id"]) == tid), None)
                if target is None:
                    continue
                eligible, reason = self._eligible(target, notices)
                if not eligible:
                    results.append({"目标id": tid, "目标编号": target["目标编号"], "签发": False,
                                    "说明": reason})
                    continue
                seq = sum(1 for r in rows if r.get("kind") == "notice") + 1
                notice = {
                    "id": _next_id(rows),
                    "kind": "notice",
                    "通知编号": f"RECT-NOTICE-{seq:03d}",
                    "申请id": application["id"],
                    "申请编号": application["申请编号"],
                    "报告编号": application["报告编号"],
                    "目标id": tid,
                    "目标编号": target["目标编号"],
                    "合同编号": target["合同编号"],
                    # 凭据保留签发当时的义务与证据，后续目标变更不影响已签凭据。
                    "义务编号": target["义务编号"],
                    "模板义务编号": target["模板义务编号"],
                    "责任主体": target["责任主体"],
                    "义务内容": target["义务内容"],
                    "原证据": target["原证据"],
                    "选择原因": item.get("选择原因", ""),
                    "签发时间": _now(),
                }
                rows.append(notice)
                notices.append(notice)
                issued_targets.append(tid)
                created += 1
                results.append({"目标id": tid, "目标编号": target["目标编号"], "签发": True,
                                "通知编号": notice["通知编号"], "说明": "已签发"})
            application["已发目标"] = issued_targets
            payload = self._application_payload(application, notices)
            still_pending = payload["可签发数量"]
            if still_pending == 0:
                application["状态"] = APP_DONE
            else:
                application["状态"] = APP_READY
            payload = self._application_payload(application, notices)
            payload["本次签发"] = results
            if created == 0:
                return payload, "没有可签发的有效义务：已补齐、未选或已签发事项均未重复发通知"
            return payload, f"本次签发 {created} 张补正通知，其余事项按资格保留"

    # ---- 通知查询与报告回查 --------------------------------------------
    def list_notices(self, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
        rows = self._notices()
        for field, expected in (filters or {}).items():
            if expected.strip() and field in ("通知编号", "合同编号", "责任主体", "义务编号", "报告编号", "申请编号"):
                rows = [r for r in rows if self._match(r, field, expected.strip())]
        return rows

    def get_notice(self, notice_id: int) -> dict[str, Any] | None:
        return next((n for n in self._notices() if int(n["id"]) == int(notice_id)), None)

    def report_view(self, report_no: str) -> dict[str, Any]:
        """审核报告视角：从待补正范围核对本次所选合同、义务和曾查证据。"""
        notices = self._notices()
        targets = [t for t in self._targets() if self._match(t, "合同编号", report_no)
                   or report_no.strip() in str(t.get("原证据", ""))]
        # 报告编号在申请/证据上体现，优先按关联申请聚合。
        applications = [
            self._application_payload(app, notices)
            for app in self._applications()
            if app.get("报告编号", "").strip() == report_no.strip()
        ]
        target_cards = []
        for target in targets:
            notice = next((n for n in notices if int(n.get("目标id", 0)) == int(target["id"])), None)
            target_cards.append(
                {
                    "目标id": target["id"],
                    "目标编号": target["目标编号"],
                    "合同编号": target["合同编号"],
                    "义务编号": target["义务编号"],
                    "责任主体": target["责任主体"],
                    "原证据": target["原证据"],
                    "目标状态": target["状态"],
                    "附件状态": target.get("附件状态", ""),
                    "已发通知编号": notice["通知编号"] if notice else "",
                    "处理说明": ("已发通知 " + notice["通知编号"]) if notice
                    else ("已确认补齐，未发通知" if target.get("状态") == TARGET_FILLED else "仍在待补正范围"),
                }
            )
        return {
            "报告编号": report_no,
            "补正对象": target_cards,
            "关联申请": applications,
            "通知数量": sum(1 for n in notices if n.get("报告编号", "").strip() == report_no.strip()),
        }


rectify_service = RectifyService()
