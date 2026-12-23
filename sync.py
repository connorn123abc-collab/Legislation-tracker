"""Pull NYC Council bills from the Legistar API into data/bills.json."""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

API = "https://webapi.legistar.com/v1/nyc"
TOKEN = os.environ.get("LEGISTAR_TOKEN") or sys.exit("Set LEGISTAR_TOKEN")
SINCE = os.environ.get("SINCE", "2026-01-01")   # start of the current Council term
PATH = "data/bills.json"

def get(path, **params):
    url = f"{API}/{path}?" + urllib.parse.urlencode({"token": TOKEN, **params})
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; NYCBillTracker/1.0)", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            if attempt == 3:
                # never print the URL: it contains the token
                detail = e.read().decode(errors="replace")[:500].replace(TOKEN, "***") if hasattr(e, "read") else ""
                raise RuntimeError(f"{path} failed: {type(e).__name__} {getattr(e, 'code', '')} {detail}") from None
            time.sleep(2 ** attempt)

def day(s): return (s or "")[:10]

def matters():
    skip = 0
    while True:
        page = get("matters", **{
            "$filter": f"MatterTypeName eq 'Introduction' and MatterIntroDate ge datetime'{SINCE}'",
            "$orderby": "MatterId", "$top": 1000, "$skip": skip})
        yield from page
        if len(page) < 1000: return
        skip += 1000

def details(m):
    mid = m["MatterId"]
    sponsors = sorted(get(f"matters/{mid}/sponsors"), key=lambda s: s.get("MatterSponsorSequence") or 0)
    history, votes = [], {}
    for h in sorted(get(f"matters/{mid}/histories"), key=lambda h: h.get("MatterHistoryActionDate") or ""):
        action = h.get("MatterHistoryActionName") or ""
        history.append({"date": day(h.get("MatterHistoryActionDate")), "action": action,
                        "body": h.get("MatterHistoryActionBodyName"),
                        "result": h.get("MatterHistoryPassedFlagName")})
        if "Approved by Council" in action or "Overrid" in action:
            for v in get(f"eventitems/{h['MatterHistoryId']}/votes"):
                votes[v["VotePersonName"]] = v.get("VoteValueName")
    return {"sponsors": list(dict.fromkeys(s["MatterSponsorName"] for s in sponsors)),
            "history": history, "votes": votes}

def main():
    try:
        with open(PATH) as f: db = json.load(f)
    except FileNotFoundError:
        db = {"bills": {}}
    first_run = not db["bills"]
    today = datetime.now(timezone.utc).date().isoformat()
    for m in matters():
        key = str(m["MatterId"])
        old = db["bills"].get(key)
        status = m.get("MatterStatusName") or "Unknown"
        version = m.get("MatterVersion")
        if old and old["modified"] == m["MatterLastModifiedUtc"] and old["status"] == status:
            continue
        changes = old["changes"] if old else []
        if not old and not first_run:
            changes.append({"date": today, "text": "Introduced or newly listed"})
        if old and old["status"] != status:
            changes.append({"date": today, "text": f"Status: {old['status']} → {status}"})
        if old and old["version"] != version:
            changes.append({"date": today, "text": f"Amended: now version {version}"})
        db["bills"][key] = {
            "id": m["MatterId"], "file": m.get("MatterFile"),
            "name": m.get("MatterName") or m.get("MatterTitle"),
            "title": m.get("MatterTitle"), "committee": m.get("MatterBodyName"),
            "introduced": day(m.get("MatterIntroDate")), "status": status,
            "version": version, "law": m.get("MatterEnactmentNumber"),
            "modified": m["MatterLastModifiedUtc"], "changes": changes, **details(m)}
    db["synced"] = today
    os.makedirs("data", exist_ok=True)
    with open(PATH + ".tmp", "w") as f: json.dump(db, f, separators=(",", ":"))
    os.replace(PATH + ".tmp", PATH)
    print(len(db["bills"]), "bills saved")

main()
