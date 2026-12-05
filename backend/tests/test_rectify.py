# 补正工作台端到端测试：覆盖附件审批冲突、范围重开与通知去重。
import os
import tempfile

import pytest

# 每个测试进程使用独立 sqlite，避免与开发库互相污染。
_tmp = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
_tmp.close()
os.environ["WORKBENCH_DB"] = _tmp.name

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.rectify import (  # noqa: E402
    ATTACH_APPROVED,
    ATTACH_PENDING,
    TARGET_FILLED,
    TARGET_OPEN,
    rectify_service,
)
from app.store import store  # noqa: E402

client = TestClient(app)


def _targets(filters=None):
    return rectify_service.list_targets(filters or {})


def _by_no(targets, no):
    return next(t for t in targets if t["目标编号"] == no)


@pytest.fixture(autouse=True)
def _clean_rectify():
    """每个用例前把补正模块恢复为种子状态（保留 4 个补正对象，清空申请/通知）。"""
    with store.edit("rectify"):
        rows = store.rows("rectify")
        for row in rows:
            if row.get("kind") == "target":
                row["状态"] = TARGET_OPEN
                row["附件状态"] = ""
                row["附件名称"] = ""
                row["附件原因"] = ""
                row["附件提交时间"] = ""
                row["附件审批时间"] = ""
        rows[:] = [r for r in rows if r.get("kind") == "target"]
    yield


class TestTargetFilter:
    def test_party_filter_excludes_other_party(self):
        # 按乙方通知义务筛两个合同，甲方义务不能混入。
        items = _targets({"责任主体": "乙方"})
        assert items, "乙方补正对象不应为空"
        assert all(item["责任主体"] == "乙方" for item in items)
        contracts = {item["合同编号"] for item in items}
        assert contracts == {"CONT-A101", "CONT-B202"}

    def test_contract_template_party_combined_filter(self):
        items = _targets({"合同编号": "CONT-B202", "责任主体": "乙方",
                          "模板义务编号": "TMPL-NOTICE-02"})
        assert len(items) == 1
        assert items[0]["目标编号"] == "RECT-B202-B02"

    def test_pending_attachment_still_needs_action_with_reason(self):
        targets = _targets()
        first = targets[0]
        rectify_service.submit_attachment(first["id"], "技术附件v2.pdf", "甲方补提，等待核验")
        again = _by_no(_targets(), first["目标编号"])
        # 在途审批：仍显示需办（状态仍待补正），并带审批原因与待审批标记。
        assert again["状态"] == TARGET_OPEN
        assert again["附件状态"] == ATTACH_PENDING
        assert again["附件原因"] == "甲方补提，等待核验"
        assert again["附件名称"] == "技术附件v2.pdf"


class TestAttachmentConflict:
    def test_approved_target_never_gets_notice(self):
        targets = _targets()
        party_a = _by_no(targets, "RECT-A101-A01")
        party_b = _by_no(targets, "RECT-A101-B01")

        rectify_service.submit_attachment(party_a["id"], "技术附件v2.pdf", "甲方补提附件")
        # 勾选甲、乙后，让甲附件先获批，再提交这组选择。
        entry, message = rectify_service.approve_attachment(party_a["id"])
        assert entry["状态"] == TARGET_FILLED
        assert entry["附件状态"] == ATTACH_APPROVED

        app, msg = rectify_service.create_application(
            [party_a["id"], party_b["id"]], "REPO-A101",
            reasons={party_a["id"]: "附件补正", party_b["id"]: "通知义务补正"})
        assert app is not None, msg
        # 甲已获批：不纳入待签发；乙的有效义务仍在，可单独核对。
        scope = {s["目标编号"]: s for s in app["范围"]}
        assert scope["RECT-A101-A01"]["纳入"] is False
        assert scope["RECT-A101-A01"]["资格说明"] == "已确认补齐"
        assert scope["RECT-A101-B01"]["纳入"] is True
        assert scope["RECT-A101-B01"]["可签发"] is True

        rectify_service.confirm_scope(app["id"])
        issued, _ = rectify_service.issue_application(app["id"])
        notices = issued["本次签发"]
        assert [n["目标编号"] for n in notices if n["签发"]] == ["RECT-A101-B01"]
        # 甲获批后没有新通知。
        assert not any(n["目标编号"] == "RECT-A101-A01" and n["签发"] for n in notices)


class TestScopeReopen:
    def test_reopen_keeps_other_selection_and_reason(self):
        targets = _targets()
        b1 = _by_no(targets, "RECT-A101-B01")
        b2 = _by_no(targets, "RECT-B202-B01")
        app, _ = rectify_service.create_application(
            [b1["id"], b2["id"]], "REPO-A101",
            reasons={b1["id"]: "乙违约通知", b2["id"]: "乙催告通知"})
        rectify_service.confirm_scope(app["id"])

        # 范围变化需要重新确认：只沿原范围处理乙的一项，保留另一项选择及原因。
        reopened, msg = rectify_service.reopen_scope(
            app["id"], [b1["id"]], reasons={b1["id"]: "乙违约通知"}, note="甲附件冲突，先办乙")
        assert reopened is not None, msg
        kept = {s["目标编号"]: s for s in reopened["范围"]}
        assert kept["RECT-B202-B01"]["纳入"] is True
        assert kept["RECT-B202-B01"]["选择原因"] == "乙催告通知"
        assert reopened["状态"] == "待确认"

        rectify_service.confirm_scope(app["id"])
        issued, _ = rectify_service.issue_application(app["id"])
        sent = [n for n in issued["本次签发"] if n["签发"]]
        # 另一项（B202）沿原保留的选择继续办理，两项各发一张、互不重复。
        assert {n["目标编号"] for n in sent} == {"RECT-A101-B01", "RECT-B202-B01"}
        # 重开确认后再签发，已发项不会因整批重送重复发出。
        again, _ = rectify_service.issue_application(app["id"])
        assert all(n["签发"] is False for n in again["本次签发"])


class TestIdempotentIssue:
    def test_reissue_does_not_duplicate_notice(self):
        targets = _targets()
        b = _by_no(targets, "RECT-B202-B01")
        app, _ = rectify_service.create_application([b["id"]], "REPO-B202",
                                                    reasons={b["id"]: "乙催告通知"})
        rectify_service.confirm_scope(app["id"])
        first, _ = rectify_service.issue_application(app["id"])
        notice_no = first["本次签发"][0]["通知编号"]
        assert first["状态"] == "已签发"

        # 再点击一次原申请（整批重送）：同一项不能重复发出。
        again, message = rectify_service.issue_application(app["id"])
        assert again is not None
        assert all(item["签发"] is False for item in again["本次签发"])
        notices = rectify_service.list_notices({"合同编号": "CONT-B202"})
        assert [n["通知编号"] for n in notices] == [notice_no]

    def test_report_lists_single_notice_and_traceback(self):
        targets = _targets()
        b = _by_no(targets, "RECT-B202-B01")
        app, _ = rectify_service.create_application([b["id"]], "REPO-B202",
                                                    reasons={b["id"]: "乙催告通知"})
        rectify_service.confirm_scope(app["id"])
        issued, _ = rectify_service.issue_application(app["id"])
        notice_no = issued["本次签发"][0]["通知编号"]

        # 从报告查：乙为实际签发的一件；通知保留当时义务编号与原证据。
        view = rectify_service.report_view("REPO-B202")
        assert view["通知数量"] == 1
        notice = rectify_service.list_notices({"报告编号": "REPO-B202"})[0]
        assert notice["通知编号"] == notice_no
        assert notice["义务编号"] == "OBLI-B202-B01"
        assert "gap#2" in notice["原证据"]


class TestHttpApi:
    def test_full_flow_over_http(self):
        targets = client.get("/api/rectify/targets", params={"责任主体": "乙方"}).json()
        assert all(item["责任主体"] == "乙方" for item in targets["data"]["items"])

        party_a = _by_no(_targets(), "RECT-A101-A01")
        party_b = _by_no(_targets(), "RECT-A101-B01")
        r = client.post(f"/api/rectify/targets/{party_a['id']}/attachments",
                        json={"attachment_name": "技术附件v2.pdf", "reason": "甲方补提"})
        assert r.json()["ok"]
        r = client.post(f"/api/rectify/targets/{party_a['id']}/approve")
        assert r.json()["ok"]
        assert r.json()["data"]["状态"] == TARGET_FILLED

        r = client.post("/api/rectify/applications", json={
            "target_ids": [party_a["id"], party_b["id"]],
            "report_no": "REPO-A101",
            "reasons": {str(party_a["id"]): "附件", str(party_b["id"]): "通知"}})
        body = r.json()
        assert body["ok"]
        app_id = body["data"]["id"]
        assert body["data"]["可签发数量"] == 1

        client.post(f"/api/rectify/applications/{app_id}/confirm")
        issued = client.post(f"/api/rectify/applications/{app_id}/issue").json()["data"]
        sent = [n for n in issued["本次签发"] if n["签发"]]
        assert len(sent) == 1 and sent[0]["目标编号"] == "RECT-A101-B01"

        # 重送不重复。
        again = client.post(f"/api/rectify/applications/{app_id}/issue").json()["data"]
        assert all(n["签发"] is False for n in again["本次签发"])

        # 报告回查：乙一件、甲显示已补齐且未发。
        view = client.get("/api/rectify/reports/REPO-A101").json()["data"]
        cards = {c["目标编号"]: c for c in view["补正对象"]}
        assert cards["RECT-A101-B01"]["已发通知编号"]
        assert cards["RECT-A101-A01"]["处理说明"] == "已确认补齐，未发通知"
