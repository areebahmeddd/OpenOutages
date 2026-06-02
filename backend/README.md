# Backend

FastAPI backend for OpenOutages. Handles outage report ingestion, status aggregation, DISCOM outage scraping, historical uptime tracking, and a live Server-Sent Events (SSE) feed.

## Requirements

* Python 3.11+
* uv

## Getting Started

### Configuration

Copy the example environment file:

```bash
cp .env.example .env
```

Fill in the required values:

* `DATABASE_URL` - Neon connection string from [console.neon.tech](https://console.neon.tech)
* `REDIS_URL` - Upstash Redis URL from [console.upstash.com](https://console.upstash.com)
* `REPORTER_SALT` - generate with `python -c "import secrets; print(secrets.token_hex(32))"`

### Install Dependencies

```bash
uv sync
```

### Run Migrations

```bash
uv run python migrate.py
```

### Seed the Database

```bash
uv run python seed.py
```

### Run the API

```bash
uv run python run.py
```

Available at `http://127.0.0.1:8000`. Interactive docs at `http://127.0.0.1:8000/api/docs`.

## Configuration Reference

All settings are loaded from `.env`.

| Variable                      | Default    | Description                                               |
| ----------------------------- | ---------- | --------------------------------------------------------- |
| `DATABASE_URL`                | Required   | asyncpg connection string (Neon, `?ssl=require`)          |
| `REDIS_URL`                   | Required   | Upstash Redis URL (`rediss://` with TLS)                  |
| `REPORTER_SALT`               | Required   | 64-char hex secret for reporter fingerprinting            |
| `STATE`                       | `Karnataka`| State to scope scraping and seeding                       |
| `RATE_LIMIT_MINUTES`          | `10`       | Per-type report cooldown per reporter                     |
| `AGGREGATOR_INTERVAL_SECONDS` | `60`       | Aggregation job interval                                  |
| `SCRAPER_INTERVAL_SECONDS`    | `21600`    | Planned outage scraper interval (6 hours)                 |
| `CORS_ORIGINS`                | `*`        | Allowed CORS origins                                      |

## API

All endpoints are prefixed with `/api/v1`.

### Endpoints

| Method | Path                                | Description                               |
| ------ | ----------------------------------- | ----------------------------------------- |
| `GET`  | `/api/health`                       | Health check                              |
| `GET`  | `/api/v1/districts`                 | District summaries and health percentages |
| `GET`  | `/api/v1/status/district/{name}`    | District details and affected pincodes    |
| `GET`  | `/api/v1/status/pincode/{pincode}`  | Live pincode status                       |
| `POST` | `/api/v1/reports`                   | Submit outage or availability reports     |
| `GET`  | `/api/v1/history/pincode/{pincode}` | Pincode uptime history                    |
| `GET`  | `/api/v1/history/district/{name}`   | District uptime history                   |
| `GET`  | `/api/v1/planned`                   | Planned outages from DISCOMs              |
| `GET`  | `/api/v1/stream`                    | Live SSE event stream                     |

Interactive documentation is available at `/api/docs`.

### Report Payload

```json
{
  "pincode": "560001",
  "type": "OUTAGE",
  "reason": "maintenance"
}
```

Supported values:

* `type`: `OUTAGE`, `AVAILABLE`
* `reason`: `weather`, `maintenance`, `unknown` (optional)

### Status Classification

| Status            | Condition                                                      |
| ----------------- | -------------------------------------------------------------- |
| `OUTAGE`          | 4+ outage reports from 3+ distinct reporters within 30 minutes |
| `POSSIBLE_OUTAGE` | 2+ outage reports                                              |
| `AVAILABLE`       | At least 1 availability report and no outage reports           |
| `NO_DATA`         | No reports within the last 30 minutes                          |

## Coverage

### Karnataka DISCOMs

| DISCOM | Districts                                                                                        |
| ------ | ------------------------------------------------------------------------------------------------ |
| BESCOM | Bengaluru Urban, Bengaluru Rural, Chikkaballapura, Kolar, Ramanagara, Tumakuru                   |
| MESCOM | Dakshina Kannada, Udupi, Shivamogga, Chikkamagaluru, Hassan, Kodagu                              |
| GESCOM | Kalaburagi, Bidar, Yadgir, Raichur, Koppal, Ballari                                              |
| HESCOM | Vijayapura, Bagalkote, Belagavi, Dharwad, Gadag, Haveri, Uttara Kannada, Davanagere, Chitradurga |
| CESC   | Mysuru, Chamarajanagar, Mandya                                                                   |

### Planned Outage Scrapers

* [x] GESCOM
* [x] MESCOM
* [ ] BESCOM
* [ ] HESCOM
* [ ] CESC

## Testing

The API server must be running before executing tests.

```bash
# Terminal 1
uv run python run.py

# Terminal 2
uv run python test_api.py
```

## Development

### Linting

Install hooks:

```bash
uv run pre-commit install
```

Run manually:

```bash
uv run pre-commit run --all-files
```

## Project Structure

```text
backend/
├── run.py                  # Development server entrypoint
├── migrate.py              # One-shot migration runner (Neon)
├── seed.py                 # Initial database seeding
├── test_api.py             # End-to-end API tests
├── pyproject.toml          # Project dependencies and tooling
├── data/
│   └── karnataka_pincodes.csv   # Pincode and district mapping data
└── app/
    ├── main.py             # FastAPI application and lifespan hooks
    ├── config.py           # Application settings
    ├── database.py         # SQLAlchemy engine and session factory
    ├── models.py           # Database models
    ├── schemas.py          # Request and response schemas
    ├── deps.py             # Shared FastAPI dependencies
    ├── routers/
    │   ├── reports.py      # Report submission endpoints
    │   ├── status.py       # Status and district endpoints
    │   ├── history.py      # Historical uptime endpoints
    │   ├── planned.py      # Planned outage endpoints
    │   └── stream.py       # SSE event stream
    └── jobs/
        ├── aggregator.py   # Status aggregation jobs
        ├── scraper.py      # DISCOM outage scrapers
        └── scheduler.py    # APScheduler configuration
```


## API

All endpoints are prefixed with `/api/v1`.

### Endpoints

| Method | Path                                | Description                               |
| ------ | ----------------------------------- | ----------------------------------------- |
| `GET`  | `/api/health`                       | Health check                              |
| `GET`  | `/api/v1/districts`                 | District summaries and health percentages |
| `GET`  | `/api/v1/status/district/{name}`    | District details and affected pincodes    |
| `GET`  | `/api/v1/status/pincode/{pincode}`  | Live pincode status                       |
| `POST` | `/api/v1/reports`                   | Submit outage or availability reports     |
| `GET`  | `/api/v1/history/pincode/{pincode}` | Pincode uptime history                    |
| `GET`  | `/api/v1/history/district/{name}`   | District uptime history                   |
| `GET`  | `/api/v1/planned`                   | Planned outages from DISCOMs              |
| `GET`  | `/api/v1/stream`                    | Live SSE event stream                     |

Interactive documentation is available at `/api/docs`.

### Report Payload

```json
{
  "pincode": "560001",
  "type": "OUTAGE",
  "reason": "maintenance"
}
```

Supported values:

* `type`: `OUTAGE`, `AVAILABLE`
* `reason`: `weather`, `maintenance`, `unknown` (optional)

### Status Classification

| Status            | Condition                                                      |
| ----------------- | -------------------------------------------------------------- |
| `OUTAGE`          | 4+ outage reports from 3+ distinct reporters within 30 minutes |
| `POSSIBLE_OUTAGE` | 2+ outage reports                                              |
| `AVAILABLE`       | At least 1 availability report and no outage reports           |
| `NO_DATA`         | No reports within the last 30 minutes                          |

## Coverage

### Karnataka DISCOMs

| DISCOM | Districts                                                                                        |
| ------ | ------------------------------------------------------------------------------------------------ |
| BESCOM | Bengaluru Urban, Bengaluru Rural, Chikkaballapura, Kolar, Ramanagara, Tumakuru                   |
| MESCOM | Dakshina Kannada, Udupi, Shivamogga, Chikkamagaluru, Hassan, Kodagu                              |
| GESCOM | Kalaburagi, Bidar, Yadgir, Raichur, Koppal, Ballari                                              |
| HESCOM | Vijayapura, Bagalkote, Belagavi, Dharwad, Gadag, Haveri, Uttara Kannada, Davanagere, Chitradurga |
| CESC   | Mysuru, Chamarajanagar, Mandya                                                                   |

### Planned Outage Scrapers

* [x] GESCOM
* [x] MESCOM
* [ ] BESCOM
* [ ] HESCOM
* [ ] CESC

## Testing

The API server must be running before executing tests.

```bash
# Terminal 1
uv run python run.py

# Terminal 2
uv run python test_api.py
```

## Development

### Linting

Install hooks:

```bash
uv run pre-commit install
```

Run manually:

```bash
uv run pre-commit run --all-files
```

## Project Structure

```text
backend/
├── run.py                  # Development server launcher
├── seed.py                 # Initial database seeding
├── test_api.py             # End-to-end API tests
├── pyproject.toml          # Project dependencies and tooling
├── data/
│   └── karnataka_pincodes.csv   # Pincode and district mapping data
└── app/
    ├── main.py             # FastAPI application and lifespan hooks
    ├── config.py           # Application settings
    ├── database.py         # SQLAlchemy engine and session factory
    ├── models.py           # Database models
    ├── schemas.py          # Request and response schemas
    ├── deps.py             # Shared FastAPI dependencies
    ├── routers/
    │   ├── reports.py      # Report submission endpoints
    │   ├── status.py       # Status and district endpoints
    │   ├── history.py      # Historical uptime endpoints
    │   ├── planned.py      # Planned outage endpoints
    │   └── stream.py       # SSE event stream
    └── jobs/
        ├── aggregator.py   # Status aggregation jobs
        ├── scraper.py      # DISCOM outage scrapers
        └── scheduler.py    # APScheduler configuration
```
