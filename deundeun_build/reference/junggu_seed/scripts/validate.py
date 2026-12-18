import csv, sys, os, datetime
D = sys.argv[1]
def rd(n):
    with open(os.path.join(D, n), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
errs = []
src = {r["source_id"] for r in rd("09_sources.csv")}
for fn in os.listdir(D):
    if not fn.endswith(".csv"): continue
    rows = rd(fn)
    for i, r in enumerate(rows, 2):
        for sid in filter(None, (r.get("source_ids") or "").split(";")):
            if sid not in src: errs.append(f"{fn}:{i} unknown source {sid}")
        if "certainty" in r and r["certainty"] not in ("확인", "추정", "미확인"):
            errs.append(f"{fn}:{i} bad certainty {r['certainty']}")
pol = {r["policy_key"] for r in rd("05_policies.csv")}
for i, r in enumerate(rd("06_policy_requirements.csv"), 2):
    if r["policy_key"] not in pol: errs.append(f"req:{i} unknown policy {r['policy_key']}")
    if r["group_logic"] not in ("ALL", "ANY", "BENEFIT"): errs.append(f"req:{i} bad logic")
    if r["operator"] not in ("eq", "lt", "lte", "gt", "gte"): errs.append(f"req:{i} bad op")
inst = {r["institution_key"] for r in rd("03_institutions.csv")}
days_ok = {"MON","TUE","WED","THU","FRI","SAT","SUN"}
for i, r in enumerate(rd("04_institution_services.csv"), 2):
    if r["institution_key"] not in inst: errs.append(f"svc:{i} unknown inst")
    if r["service_type"] not in ("LUNCHBOX","FREE_MEAL","MEAL_CARD"): errs.append(f"svc:{i} bad type")
    if r["operating_days"] and not set(r["operating_days"].split(",")) <= days_ok: errs.append(f"svc:{i} bad days")
    if r["info_status"] not in ("CONFIRMED","DEFAULT","UNKNOWN"): errs.append(f"svc:{i} bad info_status")
wk = "월화수목금토일"
for i, r in enumerate(rd("02_holidays.csv"), 2):
    d = datetime.date.fromisoformat(r["holiday_date"])
    if wk[d.weekday()] != r["weekday"]: errs.append(f"hol:{i} weekday mismatch")
dg = rd("01_admin_dongs.csv")
if len(dg) != 15 or len({r["adm_dong_code_8"] for r in dg}) != 15: errs.append("dong count/unique fail")
if not all(r["adm_dong_code_8"].startswith("11140") and len(r["adm_dong_code_8"]) == 8 for r in dg): errs.append("dong code format")
used = set()
for fn in os.listdir(D):
    if fn.endswith(".csv") and fn != "09_sources.csv":
        for r in rd(fn): used |= set(filter(None, (r.get("source_ids") or "").split(";")))
print("unused sources:", sorted(src - used))
print("ERRORS:" if errs else "OK", *errs, sep="\n")
