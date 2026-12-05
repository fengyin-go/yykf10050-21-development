"""端到端验收脚本：按业务叙述逐步打 HTTP 接口核对。

运行：python -I verify_rectify.py
"""
import json
import sys
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8011"
PASS = 0


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())


def check(name, condition, detail=""):
    global PASS
    assert condition, f"[失败] {name} {detail}"
    PASS += 1
    print(f"  ✓ {name}")


# 1. 按乙方通知义务筛两个合同，甲方义务不能混入
res = call("GET", "/api/rectify/targets?" + urllib.parse.urlencode({"责任主体": "乙方"}))
items = res["data"]["items"]
check("乙方筛选只返回乙方义务", all(i["责任主体"] == "乙方" for i in items))
check("乙方筛选覆盖两个合同", {i["合同编号"] for i in items} == {"CONT-A101", "CONT-B202"})
check("甲方义务未混入", all(i["目标编号"] != "RECT-A101-A01" for i in items))

# 2. 定位甲、乙两个补正对象
all_targets = call("GET", "/api/rectify/targets")["data"]["items"]
party_a = next(t for t in all_targets if t["目标编号"] == "RECT-A101-A01")
party_b = next(t for t in all_targets if t["目标编号"] == "RECT-A101-B01")

# 3. 甲提交尚未审批的附件：仍显示需办及审批原因
r = call("POST", f"/api/rectify/targets/{party_a['id']}/attachments",
         {"attachment_name": "技术附件v2.pdf", "reason": "甲方补提附件，待核验"})
check("附件登记成功", r["ok"], r.get("message"))
view = call("GET", "/api/rectify/targets")["data"]["items"]
a_now = next(t for t in view if t["id"] == party_a["id"])
check("在途附件仍为待补正（需办）", a_now["状态"] == "待补正")
check("附件状态为待审批", a_now["附件状态"] == "待审批")
check("保留审批原因", a_now["附件原因"] == "甲方补提附件，待核验")

# 4. 勾选甲、乙 → 让甲附件先获批 → 再提交这组选择
r = call("POST", f"/api/rectify/targets/{party_a['id']}/approve")
check("甲附件获批", r["ok"] and r["data"]["状态"] == "已补齐")
r = call("POST", "/api/rectify/applications", {
    "target_ids": [party_a["id"], party_b["id"]],
    "report_no": "REPO-A101",
    "reasons": {str(party_a["id"]): "附件补正", str(party_b["id"]): "通知义务补正"},
})
check("补正申请建立", r["ok"], r.get("message"))
app = r["data"]
scope = {s["目标编号"]: s for s in app["范围"]}
check("甲获批后不纳入待签发", scope["RECT-A101-A01"]["纳入"] is False
      and scope["RECT-A101-A01"]["资格说明"] == "已确认补齐")
check("乙的有效义务仍可选且可单独核对", scope["RECT-A101-B01"]["纳入"] is True
      and scope["RECT-A101-B01"]["可签发"] is True)
app_id = app["id"]

# 5. 确认范围并签发
call("POST", f"/api/rectify/applications/{app_id}/confirm")
r = call("POST", f"/api/rectify/applications/{app_id}/issue")
issued = r["data"]
sent = [n for n in issued["本次签发"] if n["签发"]]
check("仅乙收到一张通知", len(sent) == 1 and sent[0]["目标编号"] == "RECT-A101-B01")
check("甲无新通知", not any(n["目标编号"] == "RECT-A101-A01" for n in issued["本次签发"]))
b_notice_no = sent[0]["通知编号"]

# 6. 从报告查：乙实际签发一件、甲显示已补齐未发
report = call("GET", "/api/rectify/reports/REPO-A101")["data"]
cards = {c["目标编号"]: c for c in report["补正对象"]}
check("报告显示乙已实际签发", cards["RECT-A101-B01"]["已发通知编号"] == b_notice_no)
check("报告解释甲已补齐未发", cards["RECT-A101-A01"]["处理说明"] == "已确认补齐，未发通知")

# 7. 乙通知回查当时义务编号与原证据
notices = call("GET", "/api/rectify/notices?" + urllib.parse.urlencode({"报告编号": "REPO-A101"}))["data"]["items"]
check("该报告通知仅一件", len(notices) == 1)
notice = notices[0]
check("通知为原编号", notice["通知编号"] == b_notice_no)
check("凭据保留当时义务编号", notice["义务编号"] == "OBLI-A101-B01")
check("凭据保留原证据", "gap#1" in notice["原证据"])

# 8. 再点击一次原申请：报告列表页乙的通知仍为一件（去重）
r = call("POST", f"/api/rectify/applications/{app_id}/issue")
again = r["data"]
check("重送不产生新通知", all(n["签发"] is False for n in again["本次签发"]))
notices2 = call("GET", "/api/rectify/notices?" + urllib.parse.urlencode({"合同编号": "CONT-A101"}))["data"]["items"]
check("乙通知仍为一件且编号不变", len(notices2) == 1 and notices2[0]["通知编号"] == b_notice_no)

# 9. 范围重开：保留乙选择及原因，沿原范围继续，无需重选甲
b202 = next(t for t in all_targets if t["目标编号"] == "RECT-B202-B01")
r = call("POST", "/api/rectify/applications", {
    "target_ids": [party_b["id"], b202["id"]],
    "report_no": "REPO-A101",
    "reasons": {str(party_b["id"]): "乙违约通知", str(b202["id"]): "乙催告通知"},
})
app2 = r["data"]
app2_id = app2["id"]
call("POST", f"/api/rectify/applications/{app2_id}/confirm")
# 范围变化重开：只提交乙的一项，另一项应保留
r = call("POST", f"/api/rectify/applications/{app2_id}/reopen", {
    "included_ids": [party_b["id"]],
    "reasons": {str(party_b["id"]): "乙违约通知"},
    "note": "甲附件冲突，先办乙",
})
reopened = r["data"]
kept = {s["目标编号"]: s for s in reopened["范围"]}
check("重开保留另一项选择", kept["RECT-B202-B01"]["纳入"] is True)
check("重开保留另一项原因", kept["RECT-B202-B01"]["选择原因"] == "乙催告通知")
check("重开回到待确认", reopened["状态"] == "待确认")
call("POST", f"/api/rectify/applications/{app2_id}/confirm")
r = call("POST", f"/api/rectify/applications/{app2_id}/issue")
# 甲从未被重选；乙两项各发一张（其中 A101-B01 已在申请1发过，按目标去重不重发）
lines = r["data"]["本次签发"]
new_sent = [n for n in lines if n["签发"]]
check("第二个申请仅补发 B202 一张", [n["目标编号"] for n in new_sent] == ["RECT-B202-B01"])
check("同一项未跨申请重复发出",
      not any(n["目标编号"] == "RECT-A101-B01" and n["签发"] for n in lines))

# 10. 待审批附件与已确认补齐分开筛选
pending = call("GET", "/api/rectify/targets?" + urllib.parse.urlencode({"附件状态": "待审批"}))["data"]["items"]
approved = call("GET", "/api/rectify/targets?" + urllib.parse.urlencode({"附件状态": "已确认补齐"}))["data"]["items"]
check("两类附件可分开筛选", len(pending) == 0 and len(approved) == 1
      and approved[0]["目标编号"] == "RECT-A101-A01")

print(f"\n全部 {PASS} 项验收通过")
