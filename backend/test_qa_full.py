import json
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8899/api"
RESULTS = []


def call(method, path, body=None, token=None, expect_error=False):
    path = urllib.parse.quote(path, safe="/?=&:")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read()), r.status
    except urllib.error.HTTPError as e:
        if expect_error:
            return json.loads(e.read() or b"{}"), e.code
        raise


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (" | " + detail if detail else ""))


def close(a, b):
    return abs(float(a) - float(b)) < 0.02


def main():
    phone = "139" + str(int(time.time()))[-8:]
    code = call("POST", "/auth/sms/send", {"phone": phone, "scene": "register"})[0].get("mock_code")
    reg = call(
        "POST",
        "/auth/register",
        {
            "company_name": "杭州星辰科技有限公司",
            "name": "张三",
            "phone": phone,
            "sms_code": code or "123456",
            "password": "Test123456",
        },
    )[0]
    tid, tok = reg["tenant_id"], reg["token"]

    accounts = call("GET", f"/tenants/{tid}/accounts", token=tok)[0]
    acc = {a["code"]: a for a in accounts}

    # 期初余额
    opening = {
        "1001": (3000, 0), "1002": (285000, 0), "1122": (68000, 0), "1601": (120000, 0),
        "1602": (0, 28000), "2202": (0, 35000), "2221": (0, 2400),
        "4001": (0, 300000), "4104": (0, 110600),
    }
    balances = [
        {"account_id": acc[code]["id"], "debit": d, "credit": c} for code, (d, c) in opening.items()
    ]
    res = call("PUT", f"/tenants/{tid}/opening-balances", {"balances": balances}, tok)[0]
    check("TC-INIT-002 期初余额平衡", res.get("balanced") is True, json.dumps(res, ensure_ascii=False))

    # 员工（含 1-6 月累计基数）
    emps = [
        ("张三", 20000, 2000, 4000, 1500, 69000, 4380),
        ("李四", 15000, 1500, 3000, 1500, 42000, 1680),
        ("王五", 13000, 1300, 2600, 1000, 34200, 1026),
        ("赵六", 12000, 1200, 2400, 1500, 25800, 774),
    ]
    for name, salary, sp, sc, special, cume, paid in emps:
        call(
            "POST",
            f"/tenants/{tid}/employees",
            {
                "tenant_id": tid, "name": name, "salary_base": salary,
                "social_personal": sp, "social_company": sc, "special_monthly": special,
                "cume_taxable": cume, "cume_tax_paid": paid,
            },
            tok,
        )
    check("TC-INIT-003 4 名员工建档", len(call("GET", f"/tenants/{tid}/employees", token=tok)[0]) == 4)

    # 固定资产（一次性税前扣除）
    call(
        "POST",
        f"/tenants/{tid}/assets",
        {
            "tenant_id": tid, "name": "办公电脑2台", "category": "fixed",
            "original_value": "9000", "residual_rate": "0", "useful_life_months": 60,
            "one_time_deduction": True,
        },
        tok,
    )

    # 业务流水（不含结转凭证，结转由月末结账生成）
    V = [
        ("T001", "2026-07-01", "缴纳6月应交税费", [("2221", "debit", 2400), ("1002", "credit", 2400)]),
        ("T002", "2026-07-02", "收到杭州蓝海贸易6月货款", [("1002", "debit", 45000), ("1122", "credit", 45000)]),
        ("T002-1", "2026-07-02", "从银行提取现金备用", [("1001", "debit", 10000), ("1002", "credit", 10000)]),
        ("T003", "2026-07-03", "购买办公用品", [("6602", "debit", 1200), ("1001", "credit", 1200)]),
        ("T004", "2026-07-05", "支付Q3办公室租金", [("1123", "debit", 36000), ("1002", "credit", 36000)]),
        ("T005", "2026-07-08", "开具技术服务发票给杭州蓝海贸易", [("1002", "debit", 50500), ("6001", "credit", 50000), ("2221", "credit", 500)]),
        ("T006", "2026-07-10", "支付深圳华强电子6月货款", [("2202", "debit", 25000), ("1002", "credit", 25000)]),
        ("T007", "2026-07-12", "报销差旅费", [("6602", "debit", 2860), ("1001", "credit", 2860)]),
        ("T008", "2026-07-15", "支付云服务器服务费", [("6602", "debit", 6360), ("1002", "credit", 6360)]),
        ("T009", "2026-07-20", "计提7月工资", [("6602", "debit", 60000), ("2211", "credit", 60000)]),
        ("T010", "2026-07-20", "计提7月社保单位部分", [("6602", "debit", 12000), ("2211", "credit", 12000)]),
        ("T011", "2026-07-25", "发放7月工资", [("2211", "debit", 60000), ("1002", "credit", 51577), ("2241", "credit", 6000), ("2221", "credit", 2423)]),
        ("T012", "2026-07-25", "缴纳7月社保", [("2211", "debit", 12000), ("2241", "debit", 6000), ("1002", "credit", 18000)]),
        ("T013", "2026-07-31", "计提7月折旧", [("6602", "debit", 2000), ("1602", "credit", 2000)]),
        ("T014", "2026-07-31", "摊销7月房租", [("6602", "debit", 12000), ("1123", "credit", 12000)]),
        ("T017", "2026-08-02", "收到宁波云创科技6月货款", [("1002", "debit", 23000), ("1122", "credit", 23000)]),
        ("T018", "2026-08-05", "开具技术服务发票给宁波云创科技", [("1122", "debit", 56560), ("6001", "credit", 56000), ("2221", "credit", 560)]),
        ("T019", "2026-08-08", "购买办公电脑2台", [("1601", "debit", 9000), ("1002", "credit", 9000)]),
        ("T020", "2026-08-10", "支付杭州办公家具6月货款", [("2202", "debit", 10000), ("1002", "credit", 10000)]),
        ("T021", "2026-08-12", "报销业务招待费", [("6602", "debit", 3500), ("1001", "credit", 3500)]),
        ("T022", "2026-08-18", "开具技术服务发票给苏州星辰制造", [("1002", "debit", 30300), ("6001", "credit", 30000), ("2221", "credit", 300)]),
        ("T023", "2026-08-20", "计提8月工资", [("6602", "debit", 60000), ("2211", "credit", 60000)]),
        ("T024", "2026-08-20", "计提8月社保单位部分", [("6602", "debit", 12000), ("2211", "credit", 12000)]),
        ("T025", "2026-08-25", "发放8月工资", [("2211", "debit", 60000), ("1002", "credit", 51451), ("2241", "credit", 6000), ("2221", "credit", 2549)]),
        ("T026", "2026-08-25", "缴纳8月社保", [("2211", "debit", 12000), ("2241", "debit", 6000), ("1002", "credit", 18000)]),
        ("T027", "2026-08-31", "计提8月折旧", [("6602", "debit", 2150), ("1602", "credit", 2150)]),
        ("T028", "2026-08-31", "摊销8月房租", [("6602", "debit", 12000), ("1123", "credit", 12000)]),
        ("T031", "2026-09-01", "收到宁波云创科技8月服务费", [("1002", "debit", 56560), ("1122", "credit", 56560)]),
        ("T032", "2026-09-03", "支付云服务费", [("6602", "debit", 6360), ("1002", "credit", 6360)]),
        ("T033", "2026-09-05", "开具技术服务发票给杭州蓝海贸易", [("1122", "debit", 62620), ("6001", "credit", 62000), ("2221", "credit", 620)]),
        ("T034", "2026-09-08", "支付合同违约金", [("6711", "debit", 1000), ("1001", "credit", 1000)]),
        ("T035", "2026-09-10", "收到政府补助", [("1002", "debit", 10000), ("6301", "credit", 10000)]),
        ("T036", "2026-09-12", "开具技术服务发票给浙江恒星集团", [("1002", "debit", 121200), ("6001", "credit", 120000), ("2221", "credit", 1200)]),
        ("T037", "2026-09-15", "收到客户预收款", [("1002", "debit", 20000), ("2203", "credit", 20000)]),
        ("T038", "2026-09-20", "计提9月工资", [("6602", "debit", 60000), ("2211", "credit", 60000)]),
        ("T039", "2026-09-20", "计提9月社保单位部分", [("6602", "debit", 12000), ("2211", "credit", 12000)]),
        ("T040", "2026-09-25", "发放9月工资", [("2211", "debit", 60000), ("1002", "credit", 51262), ("2241", "credit", 6000), ("2221", "credit", 2738)]),
        ("T041", "2026-09-25", "缴纳9月社保", [("2211", "debit", 12000), ("2241", "debit", 6000), ("1002", "credit", 18000)]),
        ("T042", "2026-09-28", "计提Q3税金及附加", [("6403", "debit", 190.80), ("2221", "credit", 190.80)]),
        ("T043", "2026-09-28", "计提Q3印花税", [("6403", "debit", 50.70), ("2221", "credit", 50.70)]),
        ("T044", "2026-09-30", "计提9月折旧", [("6602", "debit", 2150), ("1602", "credit", 2150)]),
        ("T045", "2026-09-30", "摊销9月房租", [("6602", "debit", 12000), ("1123", "credit", 12000)]),
        ("T048", "2026-09-30", "计提Q3企业所得税", [("6801", "debit", 2144.43), ("2221", "credit", 2144.43)]),
    ]
    for no, d, summary, entries in V:
        payload = {
            "tenant_id": tid, "voucher_no": no, "period": d[:7], "voucher_date": d,
            "summary": summary,
            "entries": [
                {"account_id": acc[code]["id"], "direction": dr, "amount": str(amt), "summary": summary}
                for code, dr, amt in entries
            ],
        }
        _, status = call("POST", "/vouchers", payload, tok)
        if status != 201:
            check(f"凭证 {no} 创建", False, f"status={status}")

    # 月末结账 7/8/9，生成结转凭证
    for p in ("2026-07", "2026-08", "2026-09"):
        r = call("POST", f"/tenants/{tid}/periods/close", {"period": p}, tok)[0]
        check(f"TC-CLOSE-002 结账 {p}", r.get("status") == "closed", str(r.get("closing_entries")))

    # 利润表
    inc = call("GET", f"/tenants/{tid}/reports/income-statement?start=2026-07&end=2026-09", token=tok)[0]
    print("INCOME", json.dumps(inc, ensure_ascii=False))
    check("TC-RPT-002 营业收入", close(inc["revenue"], 318000), str(inc["revenue"]))
    check("TC-RPT-002 管理费用", close(inc["admin"], 278580), str(inc["admin"]))
    check("TC-RPT-002 利润总额", close(inc["total_profit"], 48178.50), str(inc["total_profit"]))
    check("TC-RPT-002 净利润", close(inc["net_profit"], 46034.07), str(inc["net_profit"]))

    # 资产负债表
    bs = call("GET", f"/tenants/{tid}/reports/balance-sheet?period=2026-09", token=tok)[0]
    print("BALANCE", json.dumps(bs, ensure_ascii=False))
    check("TC-RPT-001 资产合计", close(bs["assets_total"], 489910), str(bs["assets_total"]))
    check("TC-RPT-001 负债合计", close(bs["liabilities_total"], 33275.93), str(bs["liabilities_total"]))
    check("TC-RPT-001 权益合计", close(bs["equity_total"], 456634.07), str(bs["equity_total"]))
    check("TC-RPT-001 报表平衡", bs["balanced"] is True and close(bs["liabilities_equity_total"], 489910), str(bs["liabilities_equity_total"]))

    # 现金流量表
    cf = call("GET", f"/tenants/{tid}/reports/cashflow?start=2026-07&end=2026-09", token=tok)[0]
    print("CASHFLOW", json.dumps(cf, ensure_ascii=False))
    check("TC-RPT-003 经营净现金流", close(cf["operating"]["net"], 53590), str(cf["operating"]["net"]))
    check("TC-RPT-003 投资净现金流", close(cf["investing"]["net"], -9000), str(cf["investing"]["net"]))
    check("TC-RPT-003 现金净增加", close(cf["net_increase"], 44590), str(cf["net_increase"]))
    check("TC-RPT-003 期末现金", close(cf["closing_cash"], 332590), str(cf["closing_cash"]))

    # 税务
    tax = call("POST", "/tax/calc", {"tenant_id": tid, "period": "2026-09"}, tok)[0]
    print("TAX", json.dumps(tax, ensure_ascii=False))
    check("TC-TAX-002 增值税 1%", close(tax["taxes"]["vat"], 3180), str(tax["taxes"]["vat"]))
    check("TC-TAX-003 附加税减半", close(tax["taxes"]["surcharge"], 190.80), str(tax["taxes"]["surcharge"]))
    check("TC-TAX-004 印花税减半", close(tax["taxes"]["stamp"], 50.70), str(tax["taxes"]["stamp"]))
    check("TC-TAX-006 招待费调增", close(tax["adjustments"]["entertainment_addback"], 1910), str(tax["adjustments"]["entertainment_addback"]))
    check("TC-FA-003 一次性扣除", close(tax["adjustments"]["one_time_deduction"], 7200), str(tax["adjustments"]["one_time_deduction"]))
    check("TC-TAX-006 应纳所得税", close(tax["taxes"]["cit"], 2144.43), str(tax["taxes"]["cit"]))

    # 个税
    payroll_cases = [
        ("张三", 20000, 2000, 1500, 69000, 4380, 1150),
        ("李四", 15000, 1500, 1500, 42000, 1680, 700),
        ("王五", 13000, 1300, 1000, 34200, 1026, 444),
        ("赵六", 12000, 1200, 1500, 25800, 774, 129),
    ]
    total_tax = 0
    for name, gross, sp, special, cume, paid, expected in payroll_cases:
        r = call(
            "POST",
            f"/tenants/{tid}/payrolls/calc",
            {
                "gross_salary": gross, "social_personal": sp, "provident_personal": 0,
                "special_deduct": special, "prior_cumulative_taxable": cume, "prior_tax_paid": paid,
            },
            tok,
        )[0]
        total_tax += r["tax"]
        check(f"TC-TAX-005 {name} 7月个税", close(r["tax"], expected), f"{r['tax']} vs {expected}")
    check("TC-PAY-003 7月个税合计", close(total_tax, 2423), str(total_tax))

    # 负库存现金拦截
    r, status = call(
        "POST",
        "/vouchers",
        {
            "tenant_id": tid, "voucher_no": "NEG-001", "period": "2026-10",
            "voucher_date": "2026-10-01", "summary": "测试负现金",
            "entries": [
                {"account_id": acc["6602"]["id"], "direction": "debit", "amount": "100000"},
                {"account_id": acc["1001"]["id"], "direction": "credit", "amount": "100000"},
            ],
        },
        tok,
        expect_error=True,
    )
    check("TC-EDGE-002 负库存现金拦截", status == 400, f"status={status} {r.get('detail')}")

    # 已结账期间禁止录凭证
    r, status = call(
        "POST",
        "/vouchers",
        {
            "tenant_id": tid, "voucher_no": "LOCK-001", "period": "2026-07",
            "voucher_date": "2026-07-20", "summary": "测试跨期",
            "entries": [
                {"account_id": acc["6602"]["id"], "direction": "debit", "amount": "1"},
                {"account_id": acc["1002"]["id"], "direction": "credit", "amount": "1"},
            ],
        },
        tok,
        expect_error=True,
    )
    check("TC-VOUCHER-007 已结账期间拦截", status == 400, f"status={status} {r.get('detail')}")

    # 反结账
    r = call("POST", f"/tenants/{tid}/periods/reopen", {"period": "2026-09"}, tok)[0]
    check("TC-CLOSE-003 反结账", r.get("status") == "open", json.dumps(r, ensure_ascii=False))

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\n===== {passed}/{len(RESULTS)} PASSED =====")
    for name, ok, detail in RESULTS:
        if not ok:
            print("FAILED:", name, detail)


if __name__ == "__main__":
    main()
