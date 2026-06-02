# OpenOutages: Research and MVP Plan

## Part 1: Research Findings

### 1.1 How CurrentUndo Works

[CurrentUndo](https://currentundo.com) launched on April 26, 2026 (about a month before this document) and covers Kerala (KSEB distribution territory) exclusively. Based on their live site, terms of service, and API documentation, their architecture is as follows:

**Data Sources (confirmed):**

| Source               | Type       | Details                                                                |
|----------------------|------------|------------------------------------------------------------------------|
| User web/app reports | Primary    | Outage or "power available" tap, per-pincode                           |
| Developer API        | Secondary  | Smart home/office/EV charger integrations submit power status          |
| ChargeMOD EV API     | Tertiary   | Charging station power status signals (labeled distinctly in the feed) |
| Open-Meteo           | Contextual | Weather correlation (rain, storm tagging alongside outage reports)     |
| OSM Nominatim        | Geocoding  | Pincode → area name, coordinate lookup                                 |

**Trust and Anti-abuse Model:**

- One outage report + one availability report per user per 10-minute cooldown window
- Rate limiting keyed to anonymous browser cookie (`cu_id`) + salted IP hash
- Coordinates coarsened before storage (not exact GPS)
- No official KSEB data integration; fully crowdsourced + EV telemetry
- Chat rooms rate-limited separately

**Data Model (inferred):**

- Reports stored with: district, pincode, area name, report type (outage/available), approximate timestamp, coarsened coordinates, weather tags
- Reports older than 30 min drop off live feed but stay in DB for analytics
- Uptime calculated as: `(areas with ≥1 "available" signal) / (total known pincodes)` per district
- 90-day timeline rendered as a heatmap per district

**Tech Stack (confirmed via terms):**

- **Database + Realtime + Auth**: Supabase (self-hostable via `supabase/supabase`)
- **Geocoding**: OpenStreetMap Nominatim (free, self-hostable)
- **Weather**: Open-Meteo (free, open-source API)
- **Push Notifications**: Firebase Cloud Messaging (Android) + APNs (iOS)
- **Analytics**: Rybbit (privacy-friendly, open-source)
- **Payments**: Cashfree (voluntary donations only)
- **EV data**: ChargeMOD API (third-party)
- **Hosting**: Unspecified (likely Cloudflare + VPS)
- **Frontend**: PWA + native app shell (Capacitor-style wrapper inferred)

**Gaps in CurrentUndo's coverage:**

1. Kerala-only; no other Indian state covered
2. No map view of outages (only list + district health)
3. No feeder-level or transformer-level granularity
4. No scheduled/planned outage notice integration
5. No multi-language support beyond English/Malayalam
6. No public historical data export
7. No multi-source signal fusion (only user reports + EV)

---

### 1.2 How Downdetector Works

Downdetector (downdetector.in, acquired by Accenture in March 2026) is the closest global analog for service outage tracking.

**Signal collection:**

- User-submitted reports on the service page
- Historical baseline comparison: if current report rate significantly exceeds the rolling 30-day average for that service + time-of-day, an incident is flagged
- Three status tiers: No problems / Possible problems (>2× baseline) / Problems (>>baseline)
- Geographic heatmap built from IP geolocation of reporters

**What Downdetector does NOT do:**

- Does not integrate with service status pages
- Does not use ISP or BGP data for electricity specifically
- Does not verify reports; purely crowdsourced
- Does not provide feeder/transformer level data (not applicable to its use case)

The core algorithm is a statistical anomaly detector: a rolling Z-score or threshold over a seasonal baseline. Straightforward to implement with standard tools.

---

### 1.3 Global Electricity Outage Tracking Approaches

**US: PowerOutage.us**

- Scrapes utility outage map websites (most US utilities have public ESRI/ArcGIS or custom OMS maps)
- Aggregates data from 1,000+ utilities automatically
- Data is available because US NERC regulations mandate public outage reporting

**EU: Utility-integrated systems**

- Most major European utilities expose real-time outage maps via REST APIs
- ENTSOe (European Network of TSOs) has a public data platform with outage event data at transmission level

**Australia: Ausgrid, AusGrid, Endeavour Energy**

- All have public outage APIs with suburb/postcode level granularity
- Data refreshes every 5 minutes

India's situation is covered in section 1.4.

---

### 1.4 India Electricity Data Landscape

**What is available publicly:**

| Source                               | Data Type                              | Granularity                  | Usability                                      |
|--------------------------------------|----------------------------------------|------------------------------|------------------------------------------------|
| WRLDC / NRLDC / SRLDC               | Transmission outage notices (PDFs)     | Inter-state line/substation  | Not real-time; not consumer-level              |
| NLDC Vidyut Pravah (vidyutpravah.in) | Generation, demand, frequency          | State-level                  | Real-time but not distribution outages         |
| data.gov.in                          | Misc government datasets               | Variable                     | Mostly static; no live outage feed             |
| BESCOM (Karnataka)                   | DT Management Software URL, GIS app    | Transformer-level (internal) | Not publicly queryable                         |
| MSEDCL (Maharashtra)                 | Consumer app, demand stats on homepage | State-level                  | No outage API                                  |
| KSEB (Kerala)                        | Complaint number 1912                  | None public                  | No data API                                    |
| TSSPDCL (Telangana)                  | Website + app                          | Complaint-based              | No outage API                                  |
| UPPCL (UP)                           | Website + app                          | District (planned outages)   | Occasionally publishes planned outages         |

**What does NOT exist in India (unlike US/EU):**

- No mandatory public outage reporting standard
- No unified national consumer-level outage API
- No real-time DMS/OMS data exposed publicly by any DISCOM
- No feeder-level telemetry accessible without official partnership

**What partially exists and can be scraped:**

- Planned outage notices posted as PDFs or HTML pages by many DISCOMs (BESCOM, MSEDCL, KSEB, TSSPDCL, APEPDCL, JVVNL, etc.)
- Complaint portals (BESCOM PGRS, Urja Mitra app, etc.) show logged complaints but not aggregated stats
- Social media signals: X (Twitter), Facebook; consumers post outage complaints with location tags
- WhatsApp groups: community-reported outages in most Indian localities

**Urja Mitra (Central Government App):**

- Originally `urjamitra.com`; the domain is currently parked by a third party
- The real Urja Mitra is an app by Ministry of Power for registering complaints
- Complaint data is internal and not exposed as a public API

India has no reliable real-time utility data pipeline at the distribution level. OpenOutages will be primarily crowdsourced, supplemented by planned-outage scraping and alternative signal sources.

---

### 1.5 Alternative Signal Sources

These are indirect signals that correlate with electricity outages:

| Signal                           | Mechanism                                                                            | Reliability              | Complexity                                 |
|----------------------------------|--------------------------------------------------------------------------------------|--------------------------|--------------------------------------------|
| EV charging station status       | Chargers go offline during outages; open APIs from ChargeMOD, Statiq, Tata Power EV | High correlation         | Medium (requires partnerships or scraping) |
| UPS/inverter IoT heartbeats      | Devices on grid go offline; cheap ESP32-based reporter                               | Very high                | High (requires device install base)        |
| Mobile network congestion        | Outages cause 4G voice-call spike; telecom data not public                           | Medium                   | Very High (not actionable for MVP)         |
| Router/gateway online checks     | If user's home gateway sends heartbeat, loss = likely power outage                   | High                     | Medium (requires app on device)            |
| Open-Meteo severe weather        | Storm/wind correlates with outages; adds context                                     | Medium                   | Low (trivially available)                  |
| Social media (X/Twitter, Reddit) | Keyword search for "light gone", "current nahi hai", "bijli gayi"                   | Medium                   | Medium (free tier of X API is limited)     |
| Planned outage PDFs from DISCOMs | Scraped and parsed; shows scheduled maintenance outages                              | High for planned outages | Medium                                     |

---

### 1.6 Indian Electricity Distribution Structure

Understanding the hierarchy is critical for the data model:

```
Central Grid (NLDC)
  └── Regional Grids (WRLDC, NRLDC, SRLDC, ERLDC, NERLDC)
       └── State Grids (SLDC per state)
            └── STUs (State Transmission Utilities)
                 └── DISCOMs (Distribution Companies, 50+ across India)
                      └── Circles / Zones
                           └── Divisions
                                └── Sub-Divisions
                                     └── Sections / Feeders (11kV)
                                          └── Distribution Transformers (DTs)
                                               └── LT Lines → Consumer meters
```

**Key Indian DISCOMs by state:**

| State          | DISCOM(s)                                                     |
|----------------|---------------------------------------------------------------|
| Maharashtra    | MSEDCL (rural/urban), Adani Electricity (Mumbai), BEST (Mumbai) |
| Karnataka      | BESCOM, MESCOM, HESCOM, GESCOM, CESC (Mysuru)                 |
| Tamil Nadu     | TANGEDCO                                                      |
| Kerala         | KSEB                                                          |
| Andhra Pradesh | APEPDCL, APSPDCL                                              |
| Telangana      | TSSPDCL, TSNPDCL                                              |
| Delhi          | BSES Rajdhani, BSES Yamuna, TPDDL                             |
| Uttar Pradesh  | UPPCL (via DVVNL, MVVNL, PVVNL, PuVVNL)                      |
| Rajasthan      | JVVNL, AVVNL, JdVVNL                                          |
| Gujarat        | UGVCL, MGVCL, DGVCL, PGVCL                                    |
| West Bengal    | WBSEDCL, CESC (Kolkata)                                       |
| Odisha         | TPCODL, TPNODL, TPWODL, TPSODL                                |

---

### 1.7 Crowdsourced Reporting: Validation

**Cold-start problem:** A crowdsourced platform needs users before it can show useful data. Approaches:

- Seed with planned outage data from scraping (shows value even with 0 users)
- Focus on one state/city first to achieve density
- Incentivize early reporters (streaks, contribution badges)

**Signal validation techniques used by mature platforms:**

1. **Quorum confirmation**: Require N reports from different IP ranges/cookies within radius R before showing as confirmed outage
2. **Temporal clustering**: Reports within 15-minute windows from same pincode cluster into a single incident
3. **Geographic clustering**: Reports within 1km radius aggregate; wider cluster = larger outage
4. **Anti-spam rate limiting**: Cookie + IP hash + user-agent fingerprint; 10-min cooldown
5. **Availability confirmation**: "Power is back" reports auto-resolve outage after quorum confirmation
6. **Reporter trust scoring**: Users who consistently report correctly (balanced ratio of outage/restoration) get higher weight
7. **Cross-signal verification**: A user report corroborated by an EV station going offline gets boosted trust score

**Spam patterns to defend against:**

- Coordinated fake reporting from single IP range → IP-level rate limiting
- Bot submissions with headless browser → CSRF tokens, behavioral analysis
- Bulk API abuse → Bearer token rate limits + progressive backoff

---

### 1.8 Real-time Architecture Patterns

**What outage platforms actually do for real-time:**

- **Short-poll (every 30s)**: Simple, works for most users. Low infra cost.
- **Server-Sent Events (SSE)**: One-directional push, great for live feeds. Low overhead vs WebSockets.
- **WebSockets**: Bidirectional, needed only for chat/interactive features.
- **Postgres LISTEN/NOTIFY**: DB triggers events on insert; backend fans out to SSE subscribers.

**For a pincode-scale real-time feed:**

```
User submits report → API validates → INSERT into reports table
  → Postgres NOTIFY trigger fires → SSE broadcaster receives
  → Pushes delta to all subscribers watching that district
  → Frontend updates live feed without full page reload
```

---

## Part 2: MVP Plan

---

### 2.1 Data Acquisition Strategy

**Tier 1 (Core MVP):** Crowdsourced user reports

- Report types: OUTAGE, AVAILABLE, RESTORED
- Input: pincode (6-digit), optional reason tag (weather/maintenance/unknown)
- Rate limit: 1 outage + 1 restore per 10 min per fingerprint (cookie + IP hash)
- No login required for reporting; reduces submission friction

**Tier 2 (Early Enhancement):** Planned outage scraping

- Target DISCOMs with public planned outage pages:
  - BESCOM: `bescom.karnataka.gov.in` (planned outage section)
  - MSEDCL: `mahadiscom.in` (maintenance notices)
  - TSSPDCL: `tssouthernpower.com`
  - APEPDCL: `apepdcl.in`
  - TANGEDCO: planned outage notices
- Build a lightweight Python scraper (BeautifulSoup + schedule) per DISCOM
- Parse PDF/HTML notices → extract date, time, affected areas, reason
- Store as `planned_outages` table; surface to users as "Scheduled: maintenance 10am–2pm today"

**Tier 3 (Post-MVP):** IoT/device signals

- Self-hosted IoT agent (ESP32/Raspberry Pi) that pings the API as a heartbeat
- EV charger API integration (ChargeMOD if API available, else scrape public status)
- Outage confirmed automatically when device stops pinging; restored when heartbeat resumes
- This creates high-confidence automated signals independent of human reporting

**Tier 4 (Future):** Social media signals

- X (Twitter) free API: search `"light gone" OR "current nahi" OR "bijli gayi" OR "power cut"` with geo filter
- Parse tweet coordinates or location bio → map to pincode
- Apply NLP intent filter (complaint vs. other); a lightweight model works fine

---

### 2.2 Reliability and Validation Model

**Report lifecycle:**

```
SUBMITTED → PENDING (1 report) → UNCONFIRMED (2-3 reports)
  → CONFIRMED (≥4 reports from ≥3 IP ranges within 30 min)
  → RESOLVED (quorum of "available" reports)
  → ARCHIVED (>4 hours old)
```

**Pincode status calculation:**

```sql
-- Effective status for a pincode at query time
SELECT
  pincode,
  CASE
    WHEN COUNT(*) FILTER (WHERE type='OUTAGE' AND created_at > NOW() - INTERVAL '30 min')
         >= 3 THEN 'OUTAGE'
    WHEN COUNT(*) FILTER (WHERE type='OUTAGE' AND created_at > NOW() - INTERVAL '30 min')
         >= 1 THEN 'POSSIBLE_OUTAGE'
    WHEN COUNT(*) FILTER (WHERE type='AVAILABLE' AND created_at > NOW() - INTERVAL '30 min')
         >= 1 THEN 'AVAILABLE'
    ELSE 'NO_DATA'
  END AS status
FROM reports
GROUP BY pincode;
```

**Outage severity scoring:**

- LOCAL: 1–3 pincodes affected in same locality
- NEIGHBOURHOOD: 4–10 pincodes within 5km radius
- AREA: 10–30 pincodes in same sub-division
- DISTRICT-WIDE: >30 pincodes across district
- STATEWIDE: Multiple districts showing simultaneous spikes

**Uptime calculation (for historical analytics):**

```
daily_uptime(pincode) = hours_with_available_signal / 24
monthly_uptime(district) = avg(daily_uptime) across all pincodes in district
```

**Trust scoring (post-MVP refinement):**

- New reporter: weight = 1.0
- Reporter with >10 confirmed reports and <20% false rate: weight = 1.5
- Reporter with >50 confirmed reports and <10% false rate: weight = 2.0
- Automated IoT device: weight = 3.0 (highly trusted)
- Suspicious reporter (coordinated patterns): weight = 0.1

---

### 2.3 Crowdsourced Reporting Architecture

**Report submission flow:**

```
Browser/App → POST /api/reports
  Headers: Cookie (cu_id for rate limiting), CSRF token
  Body: { pincode, type: "OUTAGE"|"AVAILABLE", reason?, lat?, lon? }

Server:
  1. Validate pincode format (6-digit, known Indian pincode)
  2. Check rate limit (Redis: key=hash(cookie+IP), TTL=600s)
  3. Resolve pincode → district, state, area name (via pincode table)
  4. Coarsen coordinates (round to ±0.01°) if provided
  5. INSERT into reports table
  6. Trigger Postgres NOTIFY for realtime fan-out
  7. Return: { status: "accepted", cooldown_remaining: Xs }
```

**Pincode database:**

- Use the free `pincode-india` dataset from data.gov.in
- ~155,000 pincodes with district, state, taluka, office name
- Load into PostgreSQL; index on pincode, district, state
- No external geocoding call needed for pincode → area

**Rate limiting (Redis-backed):**

```
Key: ratelimit:{sha256(cookie_id + ip_subnet)}:outage
Value: 1 (SET with NX, EX=600)
If key exists → reject with 429 + cooldown_remaining
```

**Anti-abuse layers:**

1. Rate limit per cookie (primary)
2. Rate limit per /24 IP subnet (secondary, allows shared IPs like campus networks)
3. Sliding window per pincode: if >50 outage reports in 5 min from same subnet → flag for review
4. CSRF token required for web form submissions
5. Honeypot field in form (bots fill it; humans don't)

**Community confirmation prompt:**

- When a pincode reaches "POSSIBLE_OUTAGE" status, push a notification to opted-in users in that pincode: "Power out near you? Tap to confirm or report power is available."
- This crowdsources confirmation without requiring proactive visits to the site

---

### 2.4 Government and Utility Integrations

**Planned outage scraper architecture:**

```python
# One scraper per DISCOM, runs on cron
class BESCOMOutageScraper:
    def fetch(self) -> list[PlannedOutage]:
        # Fetch HTML/PDF from BESCOM planned outage page
        # Parse date, time, affected area strings
        # Fuzzy-match area strings to known pincodes
        # Return structured PlannedOutage objects

    def run(self):
        outages = self.fetch()
        upsert_to_db(outages)  # Upsert by (discom, date, area) to avoid duplicates
```

**Planned outage data model:**

```sql
CREATE TABLE planned_outages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  discom TEXT NOT NULL,          -- 'BESCOM', 'MSEDCL', etc.
  state TEXT NOT NULL,
  district TEXT,
  affected_areas TEXT[],         -- Raw text from notice
  pincodes TEXT[],               -- Resolved pincodes
  start_time TIMESTAMPTZ,
  end_time TIMESTAMPTZ,
  reason TEXT,                   -- 'maintenance', 'feeder work', etc.
  source_url TEXT,
  raw_text TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

**DISCOM scraper priority list for MVP:**

1. BESCOM (Karnataka): structured planned outage page
2. MSEDCL (Maharashtra): large coverage, active website
3. TSSPDCL (Telangana): publishes PDF notices
4. APEPDCL (Andhra Pradesh): has outage notice section
5. TANGEDCO (Tamil Nadu): publishes area-wise notices

**Integration with national portals:**

- `vidyutpravah.in` (NLDC): Grid frequency, state-wise generation/demand; useful for detecting grid stress events that often precede load shedding
- Scrape daily frequency deviation data to flag "grid stress" as a contextual indicator

---

### 2.5 Geospatial and Mapping Architecture

**Pincode-to-geography resolution:**

The free India pincode dataset from data.gov.in provides:

- Pincode, office name, taluka, district, state
- Some entries have latitude/longitude (not all)

For pincodes without coordinates, use OSM Nominatim to batch-resolve (one-time, cached):

```python
def resolve_pincode_coords(pincode: str) -> tuple[float, float]:
    result = nominatim.geocode(f"{pincode}, India")
    return result.latitude, result.longitude
```

**Map rendering:**

Use **Leaflet.js** (open-source) with **OpenStreetMap** tiles (free, no API key):

```javascript
const map = L.map('map').setView([20.5937, 78.9629], 5); // Center on India
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map);

// Outage heat overlay using Leaflet.heat plugin
const heat = L.heatLayer(outagePoints, { radius: 25 }).addTo(map);
```

**Alternative free tile providers (no attribution worries):**

- OpenStreetMap standard: `https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`
- CartoDB Positron (light, clean): `https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png`
- Stadia Maps: Free tier available

**Geographic filtering (state → district → city → pincode):**

```sql
-- State-level: get all distinct states with outage count
SELECT state, COUNT(*) as outage_count
FROM reports
WHERE type = 'OUTAGE' AND created_at > NOW() - INTERVAL '1 hour'
GROUP BY state;

-- District-level: filter by state
SELECT district, COUNT(*) as outage_count
FROM reports
WHERE state = 'Karnataka' AND type = 'OUTAGE'
GROUP BY district;

-- Pincode-level: filter by district
SELECT pincode, area_name, COUNT(*) as report_count
FROM reports
WHERE district = 'Bengaluru Urban' AND type = 'OUTAGE'
GROUP BY pincode, area_name;
```

**PostGIS for radius queries (post-MVP):**

```sql
-- Find all reports within 5km of a point
SELECT * FROM reports
WHERE ST_DWithin(
  location::geography,
  ST_MakePoint(77.5946, 12.9716)::geography,
  5000  -- meters
)
AND type = 'OUTAGE'
AND created_at > NOW() - INTERVAL '30 min';
```

**Clustering for scalability:**

- At zoom levels < 10, cluster nearby pincode markers using `leaflet.markercluster`
- Show count badges on clusters, not individual pins
- Expand to individual pins at zoom > 12

---

### 2.6 Real-Time Outage Detection and Aggregation

**Real-time pipeline:**

```
Report INSERT
  → Postgres trigger fires NOTIFY on channel 'new_report'
  → Go/Python SSE server listens on NOTIFY
  → Fans out to all SSE subscribers watching {district}
  → Frontend JavaScript EventSource receives and appends to live feed

Outage aggregation (runs every 60s via pg_cron or background worker):
  → For each pincode: count outage reports in last 30 min
  → Compare to rolling baseline (same pincode, same hour, rolling 30 days)
  → If count > baseline × 2 → set status = 'POSSIBLE_OUTAGE'
  → If count > baseline × 5 OR absolute count >= 3 → set status = 'OUTAGE'
  → Write to pincode_status materialized view
```

**Baseline anomaly detection:**

```python
def is_anomaly(pincode: str, current_count: int) -> bool:
    baseline = get_rolling_baseline(pincode)  # avg count for this hour over 30 days
    if baseline == 0:
        return current_count >= 2  # absolute threshold for new pincodes
    z_score = (current_count - baseline) / max(sqrt(baseline), 1)
    return z_score > 2.5  # ~2.5 standard deviations above normal
```

**Outage incident lifecycle:**

```
State machine per pincode:
  NORMAL → POSSIBLE_OUTAGE (2+ reports, 15 min window)
  POSSIBLE_OUTAGE → CONFIRMED_OUTAGE (4+ reports, 3+ unique IPs, 30 min)
  CONFIRMED_OUTAGE → RESOLVING (quorum of AVAILABLE reports received)
  RESOLVING → NORMAL (no new OUTAGE reports for 20 min)
```

**SSE (Server-Sent Events) endpoint:**

```http
GET /api/stream?district=Bengaluru+Urban
Content-Type: text/event-stream
Cache-Control: no-cache

data: {"type":"report","pincode":"560001","status":"OUTAGE","area":"Shivajinagar","time":"11:42:03"}

data: {"type":"status_update","district":"Bengaluru Urban","health_pct":94.2,"outage_count":12}
```

---

### 2.7 Historical Analytics and Reporting

**Time-series storage:**

Use **TimescaleDB** (open-source PostgreSQL extension) for efficient time-series queries:

```sql
-- Create hypertable for reports (partitioned by time automatically)
SELECT create_hypertable('reports', 'created_at');

-- Create continuous aggregate for hourly pincode uptime
CREATE MATERIALIZED VIEW hourly_pincode_uptime
WITH (timescaledb.continuous) AS
SELECT
  time_bucket('1 hour', created_at) AS bucket,
  pincode,
  COUNT(*) FILTER (WHERE type = 'AVAILABLE') as available_count,
  COUNT(*) FILTER (WHERE type = 'OUTAGE') as outage_count
FROM reports
GROUP BY bucket, pincode;
```

**Historical analytics endpoints:**

```
GET /api/history?pincode=560001&range=90d
→ Returns daily uptime % for last 90 days

GET /api/history?district=Bengaluru+Urban&range=30d
→ Returns district-level health timeline

GET /api/history?state=Karnataka&range=7d
→ Returns state-level aggregate
```

**90-day timeline visualization:**

- Render as a GitHub-style contribution grid (heatmap)
- Green = 95-100% available, Yellow = 70-95%, Red = <70%, Gray = no data
- One cell per day per district, or per week per state
- Generate as SVG server-side (fast, cacheable)

**Incident reports:**

- When an outage is confirmed, an `incident` record is created
- Track: start time, end time (resolved), affected pincodes, max severity
- Public incident log: "Yesterday 14:32–17:05: Outage in Jayanagar, BTM Layout (8 pincodes)"

**Export:**

- CSV export of all reports for a date range and region (researcher-friendly)
- Public API for anonymous read-access to aggregate data

---

### 2.8 Recommended Open-Source Stack

**Stack (all free and open-source, except Neon DB which has a generous free tier):**

| Layer                 | Technology                                  | Justification                                             |
|-----------------------|---------------------------------------------|-----------------------------------------------------------|
| Database              | Neon DB (PostgreSQL) + TimescaleDB          | Managed serverless Postgres; time-series and PostGIS      |
| Realtime layer        | SSE + Postgres NOTIFY                       | Native pub/sub, no extra service needed                   |
| Cache / Rate limit    | Redis (Valkey)                              | Fast TTL-based rate limiting, pub/sub                     |
| API backend           | FastAPI (Python) or Go (net/http)           | FastAPI: fast to build; Go: high throughput               |
| Frontend              | SvelteKit or Next.js                        | SvelteKit: lightweight, great for PWA                     |
| Mapping               | Leaflet.js + OpenStreetMap                  | Free tiles, no API key                                    |
| Geocoding             | OSM Nominatim (self-hosted)                 | Batch pincode resolution, then cache                      |
| Weather               | Open-Meteo API                              | Completely free, no key required                          |
| Background jobs       | pg_cron + Python workers (APScheduler)      | Cron jobs for scraping, aggregation                       |
| Scraping              | Python + BeautifulSoup / Playwright         | Planned outage page parsing                               |
| Analytics             | Umami (self-hosted) or Plausible CE         | Privacy-friendly, open-source                             |
| Push notifications    | ntfy.sh (self-hosted) or Gotify             | Open-source push, no Firebase needed                      |
| Search                | PostgreSQL full-text search                 | No need for Elasticsearch at MVP scale                    |
| Auth (API keys)       | Custom JWT                                  | For developer API keys                                    |
| Container             | Docker + Docker Compose                     | Single-command deployment                                 |
| Reverse proxy         | Caddy                                       | Automatic HTTPS, zero-config                              |
| Monitoring            | Prometheus + Grafana                        | Self-hosted metrics and alerting                          |

**Minimal server requirements for MVP:**

- 1× VPS: 4 vCPU, 8GB RAM, 50GB SSD (handles ~10k reports/day easily)
- PostgreSQL + Redis + API backend + frontend all on same server initially
- Caddy handles HTTPS via Let's Encrypt automatically

**Estimated monthly cost (self-hosted):**

- VPS (Hetzner CX31 or similar): ~₹1,200/month
- Domain: ~₹800/year
- Total: ~₹1,300/month

---

### 2.9 Scalability Considerations

**Phase 1 (MVP, 0–10k daily active users):**

- Single VPS, all services on one machine
- PostgreSQL handles all queries
- Redis for rate limiting
- No CDN needed; Caddy caches static assets

**Phase 2 (10k–100k DAU):**

- Separate database server
- Add read replicas for heavy SELECT queries
- Move static assets to object storage (MinIO, self-hosted)
- Add CDN in front (Cloudflare free tier handles this perfectly)
- Horizontal API server scaling (Docker Swarm or simple load balancer)

**Phase 3 (100k+ DAU):**

- TimescaleDB continuous aggregates reduce query load on hot data
- Partition reports table by month (TimescaleDB automatic)
- Consider NATS or Kafka for event streaming if SSE bottlenecks
- Dedicated Nominatim geocoding cache (pre-resolve all 155k pincodes once)
- Separate write path (report submission) from read path (status display)

**Key scalability bottlenecks and mitigations:**

| Bottleneck             | At                | Mitigation                                                   |
|------------------------|-------------------|--------------------------------------------------------------|
| DB write contention    | >1k reports/min   | Batch INSERT with pg_cron aggregation                        |
| SSE connection count   | >10k concurrent   | Move to Redis pub/sub fan-out, multiple SSE servers          |
| Pincode lookup         | Every request     | Pre-cache all 155k pincodes in Redis at startup              |
| Map tile serving       | >100k pageviews/day | Use Cloudflare CDN in front of OSM tiles                   |
| Rate limit check       | Every request     | Redis O(1) lookup, no bottleneck                             |

**Design for poor connectivity (India-specific):**

- All critical data embedded in initial HTML (SSR); works without JavaScript
- Progressive enhancement: SSE live updates layer on top of static snapshot
- PWA with service worker caches last-known status for offline viewing
- Tiny API payloads: send only delta updates, not full state
- Compress all responses with Brotli (Caddy does this automatically)

---

### 2.10 MVP Scope and Future Roadmap

#### MVP (Phase 0: 4 to 8 weeks)

**Goal:** Launch in one state. Karnataka or Maharashtra are good starting points: high urban population, English literacy, strong tech adoption.

**Features:**

- [ ] Pincode-based outage reporting (no login required)
- [ ] Rate limiting (cookie + IP, 10-min cooldown)
- [ ] Live feed of reports (state/district level)
- [ ] District health dashboard (% areas available today)
- [ ] 30-day uptime history per district (heatmap)
- [ ] Filter by state → district → pincode
- [ ] Pincode status check ("Is power available in 560001 right now?")
- [ ] Basic map view with outage heatmap (Leaflet + OSM)
- [ ] Planned outage scraper for 2–3 DISCOMs
- [ ] PWA support (installable, works offline with cached last-state)
- [ ] API endpoint for developer integrations

**NOT in MVP:**

- Multi-state coverage (start focused, build density)
- Push notifications (add in Phase 1)
- IoT device API (add in Phase 1)
- Social media signal ingestion
- Native mobile apps

---

#### Phase 1 (Weeks 8–20)

- Expand to 5 states
- Push notifications (ntfy.sh or Gotify) for opted-in users in outage pincodes
- Developer API with bearer token auth
- IoT heartbeat API (ESP32/Raspberry Pi agent)
- Community confirmation prompts ("Power still out near you?")
- Reporter trust scoring system
- Weather correlation badges on reports
- District/city chat (simple, rate-limited)
- Open-Meteo severe weather alert integration

---

#### Phase 2 (Months 5–12)

- Nationwide coverage (all Indian states)
- Multi-language support (Hindi, Tamil, Telugu, Kannada, Marathi, Bengali)
- Mobile apps (Android + iOS via Capacitor wrapper of the PWA)
- Feeder-level outage prediction (ML model on historical patterns)
- Automated planned outage parsing from 15+ DISCOMs
- EV charging network integration (ChargeMOD, Statiq, Tata Power)
- Public REST API with documented rate limits and versioning
- Embeddable widget (for news sites, local WhatsApp groups)
- Data export (CSV/JSON) for researchers
- Historical incident database

---

#### Phase 3 (Year 2+)

- Partnership with DISCOMs for official data integration
- Integration with smart meter data (where DISCOMs expose it)
- Load shedding schedule predictions based on grid frequency data
- Community reporting for water supply, gas supply (extend beyond electricity)
- Municipal corporation partnerships for planned outage announcements
- Insurance/SLA compliance reporting for commercial users

---

## Part 3: Architecture Diagrams

### 3.1 System Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                         OPENOUTAGES                              │
├──────────────────┬─────────────────────┬────────────────────────┤
│   Data Inputs    │    Core Platform     │     Data Outputs       │
│                  │                      │                        │
│ ┌──────────────┐ │ ┌────────────────┐  │ ┌────────────────────┐ │
│ │ User Reports │─┼─│  FastAPI/Go    │  │ │  Web Dashboard     │ │
│ │ (web/app)    │ │ │  REST API      │  │ │  (SvelteKit PWA)   │ │
│ └──────────────┘ │ └───────┬────────┘  │ └────────────────────┘ │
│                  │         │            │                        │
│ ┌──────────────┐ │ ┌───────▼────────┐  │ ┌────────────────────┐ │
│ │ IoT Devices  │─┼─│  PostgreSQL    │  │ │  SSE Live Feed     │ │
│ │ (heartbeat)  │ │ │  +TimescaleDB  │  │ │  /api/stream       │ │
│ └──────────────┘ │ │  +PostGIS      │  │ └────────────────────┘ │
│                  │ └───────┬────────┘  │                        │
│ ┌──────────────┐ │         │            │ ┌────────────────────┐ │
│ │ DISCOM Page  │─┼─┐ ┌─────▼──────┐   │ │  REST API (public) │ │
│ │ Scrapers     │ │ │ │   Redis    │   │ │  /api/v1/status    │ │
│ └──────────────┘ │ │ │  (rate     │   │ └────────────────────┘ │
│                  │ │ │  limiting, │   │                        │
│ ┌──────────────┐ │ │ │  pub/sub)  │   │ ┌────────────────────┐ │
│ │ Open-Meteo   │─┼─┘ └────────────┘   │ │  Push Notifs       │ │
│ │ Weather API  │ │                     │ │  (ntfy.sh)         │ │
│ └──────────────┘ │ ┌────────────────┐  │ └────────────────────┘ │
│                  │ │   pg_cron +    │  │                        │
│ ┌──────────────┐ │ │   Workers      │  │ ┌────────────────────┐ │
│ │ EV Charger   │─┼─│   (scraping,  │  │ │  Embed Widget      │ │
│ │ Status APIs  │ │ │   aggregation) │  │ │  (iframe/JS)       │ │
│ └──────────────┘ │ └────────────────┘  │ └────────────────────┘ │
└──────────────────┴─────────────────────┴────────────────────────┘
```

### 3.2 Data Model (Core Tables)

```sql
-- Pincode master (seeded from data.gov.in, 155k rows)
CREATE TABLE pincodes (
  pincode      CHAR(6) PRIMARY KEY,
  area_name    TEXT NOT NULL,
  district     TEXT NOT NULL,
  state        TEXT NOT NULL,
  lat          DOUBLE PRECISION,
  lon          DOUBLE PRECISION,
  discom       TEXT,
  location     GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
                 ST_MakePoint(lon, lat)::geography
               ) STORED
);

-- User-submitted reports (hypertable via TimescaleDB)
CREATE TABLE reports (
  id           UUID DEFAULT gen_random_uuid(),
  pincode      CHAR(6) NOT NULL REFERENCES pincodes(pincode),
  type         TEXT NOT NULL CHECK (type IN ('OUTAGE', 'AVAILABLE', 'RESTORED')),
  reason       TEXT CHECK (reason IN ('weather', 'maintenance', 'unknown', NULL)),
  reporter_id  TEXT NOT NULL,  -- salted hash of cookie+IP
  location     GEOGRAPHY(POINT, 4326),  -- coarsened
  source       TEXT DEFAULT 'web',  -- 'web', 'app', 'api', 'iot'
  weight       NUMERIC DEFAULT 1.0,  -- reporter trust score
  created_at   TIMESTAMPTZ DEFAULT NOW()
);
SELECT create_hypertable('reports', 'created_at');
CREATE INDEX ON reports (pincode, created_at DESC);
CREATE INDEX ON reports (reporter_id, created_at DESC);

-- Materialized pincode status (refreshed every 60s)
CREATE TABLE pincode_status (
  pincode         CHAR(6) PRIMARY KEY REFERENCES pincodes(pincode),
  status          TEXT NOT NULL DEFAULT 'NO_DATA',
  outage_count    INTEGER DEFAULT 0,
  available_count INTEGER DEFAULT 0,
  last_report_at  TIMESTAMPTZ,
  confirmed_outage_since TIMESTAMPTZ,
  updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- District health aggregate (refreshed every 60s)
CREATE TABLE district_health (
  district        TEXT NOT NULL,
  state           TEXT NOT NULL,
  total_pincodes  INTEGER,
  available_count INTEGER,
  outage_count    INTEGER,
  no_data_count   INTEGER,
  health_pct      NUMERIC(5,2),
  status          TEXT,  -- 'OPERATIONAL', 'PARTIAL_OUTAGE', 'MAJOR_OUTAGE'
  updated_at      TIMESTAMPTZ DEFAULT NOW(),
  PRIMARY KEY (district, state)
);

-- Planned outages (scraped from DISCOM websites)
CREATE TABLE planned_outages (
  id           UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  discom       TEXT NOT NULL,
  state        TEXT NOT NULL,
  district     TEXT,
  pincodes     TEXT[],
  affected_areas TEXT[],
  start_time   TIMESTAMPTZ,
  end_time     TIMESTAMPTZ,
  reason       TEXT,
  source_url   TEXT,
  created_at   TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE (discom, start_time, ARRAY_TO_STRING(pincodes, ','))
);

-- Confirmed incidents (auto-created from outage clusters)
CREATE TABLE incidents (
  id           UUID DEFAULT gen_random_uuid() PRIMARY KEY,
  state        TEXT NOT NULL,
  district     TEXT NOT NULL,
  pincodes     TEXT[],
  severity     TEXT,  -- 'LOCAL', 'NEIGHBOURHOOD', 'AREA', 'DISTRICT_WIDE'
  report_count INTEGER,
  started_at   TIMESTAMPTZ NOT NULL,
  resolved_at  TIMESTAMPTZ,
  duration_min INTEGER GENERATED ALWAYS AS (
    EXTRACT(EPOCH FROM (resolved_at - started_at)) / 60
  ) STORED
);
```

### 3.3 API Design

```
# Report submission
POST /api/reports
Body: { "pincode": "560001", "type": "OUTAGE", "reason": "weather" }
Headers: Cookie: cu_id=<anon_id>; X-CSRF-Token: <token>
Rate limit: 1/10min per cookie+IP

# Pincode status
GET /api/status?pincode=560001
GET /api/status?district=Bengaluru+Urban&state=Karnataka

# Live stream (SSE)
GET /api/stream?district=Bengaluru+Urban
Content-Type: text/event-stream

# Historical data
GET /api/history?pincode=560001&days=90
GET /api/history?district=Bengaluru+Urban&days=30

# Planned outages
GET /api/planned?state=Karnataka&date=2026-06-01

# Public aggregate (no auth)
GET /api/v1/districts?state=Karnataka
GET /api/v1/incidents?state=Karnataka&limit=20

# Developer API (bearer token)
POST /api/v1/events  (IoT device heartbeat)
Body: { "pincode": "560001", "type": "AVAILABLE", "device_id": "esp32-abc123" }
Headers: Authorization: Bearer <api_key>
Rate limit: 1/min per device
```

---

## Part 4: Key Engineering Decisions

### 4.1 Why Neon DB

- Managed serverless PostgreSQL with no provisioning or maintenance overhead
- Built-in connection pooling (PgBouncer), autoscaling, and database branching
- Scales to zero during idle periods, keeping costs low
- Standard PostgreSQL with no proprietary APIs; straightforward to migrate if needed

### 4.2 Why pincode-first (not GPS-first)

- Most Indian users know their 6-digit pincode; GPS is less universally understood
- Pincode granularity (covers ~1–5km area) is appropriate for outage reporting
- Avoids privacy concerns of exact GPS collection
- Reduces report-submission friction dramatically (no permission prompts)
- All 155k Indian pincodes can be pre-loaded as a lookup table

### 4.3 Why crowdsourced-first (not utility API-first)

- No Indian DISCOM publicly exposes a real-time outage API
- CurrentUndo proved the crowdsourced model works even with small user base
- Planned outage scraping is a high-value supplement that can operate independently
- Utility API integration can be added later if partnerships emerge

### 4.4 Why SSE over WebSockets

- SSE is one-directional: server pushes to client. Perfect for live feeds.
- WebSockets add bidirectional complexity; only needed for chat (Phase 1 feature)
- SSE reconnects automatically on connection drop (critical in India's spotty connections)
- SSE works through HTTP proxies and CDNs without special configuration
- Standard HTTP/2 multiplexing handles thousands of SSE connections efficiently

### 4.5 Why start with one state

- CurrentUndo proved this: dense, reliable data in one state > sparse data nationwide
- Easier to recruit initial reporters in one focused community
- Allows rapid iteration on data model before scaling
- Recommended state: **Karnataka** (Bengaluru tech community, English-savvy, BESCOM has structured outage notices to scrape, high smartphone penetration)

---

## Part 5: Comparison with CurrentUndo

| Feature             | CurrentUndo       | OpenOutages MVP             | OpenOutages Phase 2    |
|---------------------|-------------------|-----------------------------|------------------------|
| Geographic scope    | Kerala only       | 1 state                     | All India              |
| Map view            | No                | Yes (Leaflet)               | Yes (advanced)         |
| Planned outages     | No                | Yes (scraped)               | Yes (15+ DISCOMs)      |
| Multi-language      | EN + ML           | EN + regional               | 10+ languages          |
| Filter granularity  | District          | State→District→Pincode      | +Feeder, +Colony       |
| IoT integration     | Yes (via API)     | MVP: No; Phase 1: Yes       | Yes                    |
| EV data             | Yes (ChargeMOD)   | Phase 1                     | Yes                    |
| Data export         | No                | Yes (CSV/JSON)              | Yes                    |
| Historical data     | 90 days           | 90 days                     | 365 days               |
| Incident log        | No                | Yes                         | Yes                    |
| Embed widget        | No                | No                          | Yes                    |
| Open source         | No                | Yes (self-hostable)         | Yes                    |

---

## Part 6: Implementation Checklist for MVP

### Week 1–2: Foundation

- [ ] Set up VPS (Hetzner, DigitalOcean, or AWS Lightsail)
- [ ] Install PostgreSQL 16 + TimescaleDB extension
- [ ] Install Redis (Valkey)
- [ ] Set up Caddy reverse proxy with automatic HTTPS
- [ ] Load 155k pincode dataset into PostgreSQL
- [ ] Batch-resolve pincode coordinates via OSM Nominatim; cache in DB

### Week 2–3: API Backend

- [ ] FastAPI app with /api/reports POST endpoint
- [ ] Rate limiting middleware (Redis-backed)
- [ ] CSRF protection for web form submissions
- [ ] Pincode validation and lookup (local DB, no external call)
- [ ] Realtime SSE endpoint (/api/stream)
- [ ] Postgres NOTIFY trigger on reports INSERT
- [ ] Background worker: pincode_status refresh (every 60s)
- [ ] Background worker: district_health refresh (every 60s)
- [ ] /api/status GET endpoint (pincode + district level)
- [ ] /api/history GET endpoint (90-day heatmap data)

### Week 3–4: Frontend

- [ ] SvelteKit app with SSR for initial data (works without JS)
- [ ] Home page: district health grid for initial state
- [ ] State → District → Pincode drill-down filter
- [ ] Live feed component (SSE EventSource)
- [ ] Report submission form (pincode entry + outage/available buttons)
- [ ] 30-day heatmap timeline (district-level)
- [ ] Pincode status checker ("Check your area")
- [ ] Leaflet.js map with outage heatmap overlay
- [ ] PWA manifest + service worker (offline last-state caching)

### Week 4–5: Data Enrichment

- [ ] BESCOM planned outage scraper (BeautifulSoup)
- [ ] MSEDCL planned outage scraper
- [ ] Open-Meteo weather context (display rain/storm badge on reports)
- [ ] Planned outage display on map and district page

### Week 5–6: Polish and Launch

- [ ] Mobile-responsive design
- [ ] Rate limit UI feedback (cooldown timer)
- [ ] Error handling and graceful degradation
- [ ] Basic analytics (Umami self-hosted)
- [ ] API documentation page (developer API)
- [ ] Terms of service / privacy policy
- [ ] Load testing (verify SSE with 1000 concurrent connections)
- [ ] Deploy and announce (Reddit r/india, r/bangalore, Twitter, local tech communities)

---

## Part 7: Risks and Mitigations

| Risk                                          | Likelihood | Impact  | Mitigation                                                                                          |
|-----------------------------------------------|------------|---------|-----------------------------------------------------------------------------------------------------|
| Low initial user adoption                     | High       | High    | Seed with planned outage data; launch in Bengaluru specifically; post in local communities          |
| Coordinated spam attacks                      | Medium     | High    | Multi-layer rate limiting; IP-range blocking; report flagging                                       |
| DISCOM website restructuring breaks scrapers  | High       | Medium  | Monitor scraper health; alert on failure; multiple DISCOMs as fallback                              |
| VPS goes down during major outage event       | Medium     | High    | Set up uptime monitoring (UptimeRobot free); secondary VPS as failover                              |
| Data accuracy questioned publicly             | Low        | High    | Clear disclaimer ("crowdsourced, not official"); always link to official DISCOM number             |
| Legal challenge from utility                  | Very Low   | High    | Clear disclaimer of non-affiliation; no scraping of private systems; user-generated data only       |
| Indian data localization laws                 | Low        | Medium  | Host in India (Hetzner or AWS ap-south-1)                                                           |
