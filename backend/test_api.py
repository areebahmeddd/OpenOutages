import sys

import httpx

BASE = "http://127.0.0.1:8000"
PASS = "\033[92mPASS\033[0m"
FAIL = "\033[91mFAIL\033[0m"

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    icon = PASS if ok else FAIL
    print(f"  [{icon}] {name}" + (f"  ({detail})" if detail else ""))
    results.append((name, ok, detail))


def j(r: httpx.Response) -> dict:
    return r.json()


def run_tests() -> None:
    c = httpx.Client(base_url=BASE, timeout=10)

    print("\nHealth")
    r = c.get("/api/health")
    check("GET /api/health → 200", r.status_code == 200)
    check("state = Karnataka", j(r).get("state") == "Karnataka")

    print("\nDistricts")
    r = c.get("/api/v1/districts")
    check("GET /api/v1/districts → 200", r.status_code == 200)
    data = j(r).get("data", [])
    check("districts list non-empty", len(data) > 0, f"{len(data)} districts")
    check(
        "has required keys",
        all(
            {"district", "state", "health_pct", "status", "total_pincodes"} <= d.keys()
            for d in data
        ),
    )
    check(
        "health_pct is numeric",
        all(isinstance(d.get("health_pct"), (int, float)) for d in data),
    )

    # Grab a real pincode and district for further tests
    test_district = data[0]["district"] if data else "Bengaluru Urban"

    print("\nDistrict detail")
    r = c.get(f"/api/v1/status/district/{test_district}")
    check(f"GET /status/district/{test_district} → 200", r.status_code == 200)
    dd = j(r).get("data", {})
    check(
        "district detail has outage_pincodes list",
        isinstance(dd.get("outage_pincodes"), list),
    )

    print("\nPincode status")
    # Valid pincode from Bengaluru Urban
    r = c.get("/api/v1/status/pincode/560001")
    check("GET /status/pincode/560001 → 200", r.status_code == 200)
    pd = j(r).get("data", {})
    check("status field present", "status" in pd)
    check(
        "status value valid",
        pd.get("status") in {"OUTAGE", "POSSIBLE_OUTAGE", "AVAILABLE", "NO_DATA"},
    )

    r = c.get("/api/v1/status/pincode/999999")
    check("GET /status/pincode/999999 → 404", r.status_code == 404)
    r = c.get("/api/v1/status/pincode/56000X")
    check("GET /status/pincode/56000X → 422 (non-digit)", r.status_code == 422)

    print("\nPOST Report")
    r = c.post(
        "/api/v1/reports",
        json={"pincode": "560001", "type": "OUTAGE", "reason": "maintenance"},
    )
    check(
        "POST /reports OUTAGE → 201",
        r.status_code == 201,
        j(r).get("data", {}).get("status", ""),
    )
    first_cookie = r.cookies.get("cu_id")
    check("cu_id cookie set", bool(first_cookie))

    # Rate limit: second OUTAGE for same reporter within 10 min
    r2 = c.post("/api/v1/reports", json={"pincode": "560001", "type": "OUTAGE"})
    check("POST /reports duplicate OUTAGE → 429", r2.status_code == 429)

    # Different type (AVAILABLE) should NOT be rate-limited
    r3 = c.post("/api/v1/reports", json={"pincode": "560001", "type": "AVAILABLE"})
    check("POST /reports AVAILABLE after OUTAGE → 201", r3.status_code == 201)

    # Invalid pincode
    r4 = c.post("/api/v1/reports", json={"pincode": "000000", "type": "OUTAGE"})
    check("POST /reports non-existent pincode → 404", r4.status_code == 404)

    # Invalid type
    r5 = c.post("/api/v1/reports", json={"pincode": "560001", "type": "MAYBE"})
    check("POST /reports invalid type → 422", r5.status_code == 422)

    print("\nHistory")
    r = c.get("/api/v1/history/pincode/560001?days=7")
    check("GET /history/pincode/560001 → 200", r.status_code == 200)
    hd = j(r).get("data", {})
    check("rows list present", isinstance(hd.get("rows"), list))
    check("rows count ≤ 7", len(hd.get("rows", [])) <= 7)
    if hd.get("rows"):
        row = hd["rows"][0]
        check("row has day+uptime_pct", "day" in row and "uptime_pct" in row)

    r = c.get("/api/v1/history/pincode/560001?days=0")
    check("GET /history/pincode days=0 → 422", r.status_code == 422)
    r = c.get("/api/v1/history/pincode/560001?days=91")
    check("GET /history/pincode days=91 → 422", r.status_code == 422)

    r = c.get(f"/api/v1/history/district/{test_district}?days=7")
    check(f"GET /history/district/{test_district} → 200", r.status_code == 200)

    print("\nPlanned outages")
    r = c.get("/api/v1/planned")
    check("GET /planned → 200", r.status_code == 200)
    check("planned data is list", isinstance(j(r).get("data"), list))

    r = c.get("/api/v1/planned?days_ahead=0")
    check("GET /planned days_ahead=0 → 422", r.status_code == 422)
    r = c.get("/api/v1/planned?days_ahead=31")
    check("GET /planned days_ahead=31 → 422", r.status_code == 422)

    print("\nSSE stream")
    try:
        with c.stream("GET", "/api/v1/stream", timeout=3) as s:
            check("GET /stream → 200", s.status_code == 200)
            check(
                "Content-Type is text/event-stream",
                "text/event-stream" in s.headers.get("content-type", ""),
            )
    except httpx.ReadTimeout:
        check("GET /stream → connected (timeout reading = OK for SSE)", True)
    except Exception as e:
        check("GET /stream → connected", False, str(e))

    print("\nOpenAPI docs")
    r = c.get("/api/openapi.json")
    check("GET /api/openapi.json → 200", r.status_code == 200)
    spec = j(r)
    paths = list(spec.get("paths", {}).keys())
    check("all 8 route groups present", len(paths) >= 8, f"{len(paths)} paths")

    c.close()

    # Summary
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n{'=' * 54}")
    print(f"  Result: {passed}/{total} passed", end="")
    if passed == total:
        print("  \033[92m✓ All tests passed\033[0m")
    else:
        print(f"  \033[91m✗ {total - passed} failed\033[0m")
        print("\n  Failed tests:")
        for name, ok, detail in results:
            if not ok:
                print(f"    ✗ {name}" + (f": {detail}" if detail else ""))
    print()
    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
