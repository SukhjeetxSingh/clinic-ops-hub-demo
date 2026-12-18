"""Pure data logic for the demo: validation, summaries and Excel exports. No Streamlit imports."""
from io import BytesIO

import pandas as pd

OPD_COLS = ["date", "bill_no", "patient_id", "patient", "doctor", "department", "referral_source",
            "referral_name", "gross", "discount", "net", "payment_mode"]
IPD_COLS = ["admit_date", "discharge_date", "ipd_no", "patient", "doctor", "department", "ward",
            "stay_days", "referral_source", "gross", "discount", "net", "professional_fee"]
DOC_COLS = ["doctor", "department", "type", "share_pct"]
SOURCES = ["SELF", "COMPANY", "EXTERNAL DOCTOR", "INTERNAL DOCTOR"]


def validate(df: pd.DataFrame, required: list, label: str) -> list:
    """Return a list of plain-language problems (empty list = file is fine)."""
    problems = []
    missing = [c for c in required if c not in df.columns]
    if missing:
        problems.append(f"{label}: missing columns {', '.join(missing)}. Expected: {', '.join(required)}.")
        return problems
    if df.empty:
        problems.append(f"{label}: the file has no rows.")
    numeric = [c for c in ("gross", "discount", "net", "share_pct") if c in required]
    for col in numeric:
        if pd.to_numeric(df[col], errors="coerce").isna().any():
            problems.append(f"{label}: column '{col}' must be numbers only.")
    return problems


def load_opd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    for c in ("gross", "discount", "net"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    return df.dropna(subset=["date"])


def load_ipd(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("admit_date", "discharge_date"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    for c in ("gross", "discount", "net", "professional_fee", "stay_days"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    return df.dropna(subset=["admit_date"])


# ------------------------------------------------------------------ daily report
def daily_summary(opd: pd.DataFrame, ipd: pd.DataFrame, day) -> dict:
    day = pd.Timestamp(day)
    o = opd[opd["date"] == day]
    i = ipd[ipd["admit_date"] == day]
    inhouse = ipd[(ipd["admit_date"] <= day) & (ipd["discharge_date"] > day)]
    by_dept = (o.groupby("department").agg(OPD_patients=("bill_no", "count"), OPD_revenue=("net", "sum"))
               .join(i.groupby("department").agg(IPD_admissions=("ipd_no", "count"), IPD_revenue=("net", "sum")),
                     how="outer").fillna(0))
    by_dept["Total_revenue"] = by_dept["OPD_revenue"] + by_dept["IPD_revenue"]
    by_mode = o.groupby("payment_mode")["net"].sum().sort_values(ascending=False)
    return dict(
        opd_patients=len(o), opd_revenue=o["net"].sum(),
        ipd_admissions=len(i), ipd_revenue=i["net"].sum(),
        in_house=len(inhouse), discount=o["discount"].sum() + i["discount"].sum(),
        total_revenue=o["net"].sum() + i["net"].sum(),
        by_dept=by_dept.reset_index().sort_values("Total_revenue", ascending=False),
        by_mode=by_mode.reset_index(), opd=o, ipd=i)


def trend(opd: pd.DataFrame, ipd: pd.DataFrame) -> pd.DataFrame:
    a = opd.groupby("date")["net"].sum().rename("OPD")
    b = ipd.groupby("admit_date")["net"].sum().rename("IPD")
    t = pd.concat([a, b], axis=1).fillna(0)
    t.index.name = "date"
    return t


def daily_workbook(res: dict, day) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        pd.DataFrame({"Measure": ["Date", "OPD patients", "OPD revenue", "IPD admissions", "IPD revenue",
                                  "Patients in house", "Discounts given", "Total revenue"],
                      "Value": [pd.Timestamp(day).strftime("%d/%m/%Y"), res["opd_patients"], res["opd_revenue"],
                                res["ipd_admissions"], res["ipd_revenue"], res["in_house"],
                                res["discount"], res["total_revenue"]]}).to_excel(xw, sheet_name="Summary", index=False)
        res["by_dept"].to_excel(xw, sheet_name="By department", index=False)
        res["by_mode"].to_excel(xw, sheet_name="OPD by payment mode", index=False)
        res["opd"].to_excel(xw, sheet_name="OPD bills", index=False)
        res["ipd"].to_excel(xw, sheet_name="IPD admissions", index=False)
    return buf.getvalue()


# ------------------------------------------------------------------ doctor insights
def doctor_insights(opd, ipd, sources, d_from, d_to) -> pd.DataFrame:
    o = opd[(opd["date"] >= pd.Timestamp(d_from)) & (opd["date"] <= pd.Timestamp(d_to))
            & opd["referral_source"].isin(sources)]
    i = ipd[(ipd["admit_date"] >= pd.Timestamp(d_from)) & (ipd["admit_date"] <= pd.Timestamp(d_to))
            & ipd["referral_source"].isin(sources)]
    out = (o.groupby("doctor").agg(OPD_bills=("bill_no", "count"), OPD_revenue=("net", "sum"))
           .join(i.groupby("doctor").agg(IPD_cases=("ipd_no", "count"), IPD_revenue=("net", "sum")), how="outer")
           .fillna(0))
    out["Total_revenue"] = out["OPD_revenue"] + out["IPD_revenue"]
    out["Revenue_share_%"] = (out["Total_revenue"] / out["Total_revenue"].sum() * 100).round(1) \
        if out["Total_revenue"].sum() else 0
    return out.reset_index().sort_values("Total_revenue", ascending=False)


def source_mix(opd, ipd, d_from, d_to) -> pd.DataFrame:
    o = opd[(opd["date"] >= pd.Timestamp(d_from)) & (opd["date"] <= pd.Timestamp(d_to))]
    i = ipd[(ipd["admit_date"] >= pd.Timestamp(d_from)) & (ipd["admit_date"] <= pd.Timestamp(d_to))]
    m = pd.concat([o.groupby("referral_source")["net"].sum(), i.groupby("referral_source")["net"].sum()], axis=1,
                  keys=["OPD", "IPD"]).fillna(0)
    return m.reset_index().rename(columns={"referral_source": "Referral source"})


def insights_workbook(table: pd.DataFrame, opd, ipd, sources, d_from, d_to) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        table.to_excel(xw, sheet_name="Summary", index=False)
        for doc in table["doctor"]:
            rows = opd[(opd["doctor"] == doc) & (opd["date"] >= pd.Timestamp(d_from))
                       & (opd["date"] <= pd.Timestamp(d_to)) & opd["referral_source"].isin(sources)]
            rows[["date", "bill_no", "patient", "referral_source", "gross", "discount", "net"]] \
                .to_excel(xw, sheet_name=doc[:31].replace(".", ""), index=False)
    return buf.getvalue()


# ------------------------------------------------------------------ doctor fees
def fee_statement(opd, ipd, docs: pd.DataFrame, month: str) -> pd.DataFrame:
    """Professional fee per doctor for one month. OPD fee = net bill; IPD fee = professional_fee column.
    Doctor's payable = fee x sharing %. Full-time doctors (0%) are on salary and shown for reference."""
    o = opd[opd["date"].dt.strftime("%Y-%m") == month]
    i = ipd[ipd["admit_date"].dt.strftime("%Y-%m") == month]
    t = (o.groupby("doctor")["net"].sum().rename("OPD_fee")
         .to_frame().join(i.groupby("doctor")["professional_fee"].sum().rename("IPD_fee"), how="outer").fillna(0))
    t["Total_fee"] = t["OPD_fee"] + t["IPD_fee"]
    t = t.join(docs.set_index("doctor")[["department", "type", "share_pct"]], how="left").reset_index()
    t["share_pct"] = t["share_pct"].fillna(0)
    t["Payable_to_doctor"] = (t["Total_fee"] * t["share_pct"] / 100).round(0)
    t["Retained_by_clinic"] = t["Total_fee"] - t["Payable_to_doctor"]
    return t[["doctor", "department", "type", "OPD_fee", "IPD_fee", "Total_fee", "share_pct",
              "Payable_to_doctor", "Retained_by_clinic"]]


def fees_workbook(stmt: pd.DataFrame, month: str) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        stmt.to_excel(xw, sheet_name="Summary", index=False)
        for _, r in stmt[stmt["share_pct"] > 0].iterrows():
            pd.DataFrame({"Item": ["Month", "Doctor", "OPD fee", "IPD fee", "Total fee", "Sharing %", "Payable"],
                          "Value": [month, r["doctor"], r["OPD_fee"], r["IPD_fee"], r["Total_fee"],
                                    r["share_pct"], r["Payable_to_doctor"]]}) \
                .to_excel(xw, sheet_name=r["doctor"][:31].replace(".", ""), index=False)
    return buf.getvalue()
