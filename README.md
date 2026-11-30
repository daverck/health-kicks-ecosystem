# HealthKicks Ecosystem

Connected platform for real-time biomechanical gait monitoring, activity analysis, and autonomous fall detection.

The **HealthKicks** ecosystem combines edge artificial intelligence at the sensor source (*ESP32-S3 Firmware*), an emergency field mobile companion gateway (*Flutter Mobile*), a high-performance analytical cloud backend (*FastAPI / PostgreSQL / DynamoDB*), and a clinical tele-surveillance web interface (*Angular 22 Frontend*).

---

## 1. System Architecture & Data Flow

```mermaid
flowchart TD
    subgraph Edge["Edge Footwear"]
        ESP["ESP32-S3-N16R8<br/>MPU-6050 (19 Hz) + Edge AI (C++)<br/>PWM Haptic Actuator"]
    end

    subgraph MobileApp["Mobile Gateway (Flutter)"]
        MOB["health-kicks-mobile<br/>LESC BLE GATT Client<br/>Active Surveillance (Foreground Service)<br/>60s Fall Alert Countdown & GSM SMS Relay<br/>AWS IoT Core (SigV4 MQTT WebSockets)"]
    end

    subgraph CloudBackend["Cloud Backend & Storage (FastAPI / AWS)"]
        API["health-kicks (FastAPI REST API)<br/>User & Emergency Contact Management<br/>Fall Escalation Engine (SMS/Email/Ack)<br/>MLOps C Transpilation Pipelines"]
        PG[(PostgreSQL / Aurora<br/>Accounts, Contacts, Fall History)]
        DDB[(AWS DynamoDB<br/>High-Frequency Telemetry Time Series)]
        IOT["AWS IoT Core<br/>MQTT Broker & Haptic Downlink"]
    end

    subgraph WebApp["Clinical Dashboard (Angular 22)"]
        FE["health-kicks-frontend<br/>Reactive Signals, Tailwind CSS v4<br/>Live Telemetry Visualization<br/>Fall Alerts & Public Acknowledgment Page"]
    end

    ESP -- "LESC BLE GATT (Encrypted)" --> MOB
    MOB -- "Haptic Commands (BLE)" --> ESP
    MOB -- "Fall Telemetry & Ingestion (REST / MQTT)" --> IOT
    IOT --> API
    MOB -- "Direct GSM SMS Relay (Emergency)" --> MOB_SMS["Emergency Contacts (GSM)"]
    MOB -- "REST Synchronization" --> API
    API --> PG
    API --> DDB
    API -- "Downlink MQTT (Haptic Stop/Start)" --> IOT
    IOT -- "MQTT Downlink" --> MOB
    FE -- "REST API / WebSockets" --> API
    FE -- "Acknowledgment (/fall-alerts/ack)" --> API
```

---

## 2. Repositories & Submodules Mapping

The ecosystem is structured as a multi-root workspace with independent Git submodules:

| Directory / Submodule | Domain & Role | Tech Stack | Validation & Tests |
| :--- | :--- | :--- | :--- |
| [**`health-kicks-esp32-s3/`**](./health-kicks-esp32-s3/) | **Embedded Firmware**: 19 Hz activity inference, embedded multiclass fall detection, LESC BLE GATT server, PWM haptics, OTA bootloader. | C++20, FreeRTOS, PlatformIO, Arduino-ESP32, NimBLE | `uv tool run --from platformio pio run` |
| [**`health-kicks-mobile/`**](./health-kicks-mobile/) | **Mobile Application**: BLE GATT client, background Active Surveillance, 60s fall alert screen, GPS geolocation, local SMS relay, Health Connect sync, SigV4 AWS IoT Core. | Flutter 3.47+, Dart 3.13+, `flutter_blue_plus`, `health`, `sentry_flutter`, native Android `MethodChannel` | `flutter analyze && flutter test` |
| [**`health-kicks/`**](./health-kicks/) | **Analytical Backend & API**: Emergency escalation engine, RBAC & alert contact management, OpenAPI REST API, compliance audit logs, MLOps pipelines (Random Forest -> C transpilation). | Python 3.11–3.12, FastAPI, SQLAlchemy, Alembic, uv, AWS SDK, Sentry | `uv run ruff check . && uv run pytest` |
| [**`health-kicks-frontend/`**](./health-kicks-frontend/) | **Clinical Web Interface**: Real-time kinematic visualization, fall alert tracking, Studio model registry, GDPR privacy & deletion, public emergency acknowledgment interface. | Angular 22, TypeScript 5.9, Tailwind CSS v4, Vitest 5, `@sentry/angular` | `pnpm lint && pnpm test` |
| [**`infra/tofu/`**](./infra/tofu/) | **Infrastructure as Code**: AWS `eu-west-1` provisioning (ECS Fargate, Aurora Serverless v2, DynamoDB, S3 + CloudFront SPA, IoT Core, OIDC IAM). | OpenTofu (`>= 1.6`), AWS Provider | `tofu fmt -check -recursive infra/tofu` |
| [**`contracts/`**](./contracts/) | **Shared Exchange Contracts**: LESC BLE GATT specs, OpenAPI, MQTT channels, event and telemetry schemas. | Markdown, JSON Schema, OpenAPI | Spec-First Review |
| [**`docs/`**](./docs/) | **System Documentation**: Architectural invariants, overall system design, infrastructure and AWS IoT integration guides. | Markdown, Mermaid | Global Consistency |

---

## 3. Spec-First Methodology & Governance Rules

1. **Spec-First & Contract-Driven**: Any interface evolution across subsystems (BLE GATT, REST API, MQTT, model formats) begins strictly with a validated contract update in [`contracts/`](./contracts/).
2. **Strict Confinement**: Each subproject maintains its own lifecycle, dependencies, and test suite. Source code edits are confined to the targeted subsystem directory.
3. **100% Green Tests**: No commit or submodule pointer update is performed without passing all local unit and integration test suites.
4. **Granular Atomic Commits**: Changes are validated and committed step-by-step using Conventional Commits (`feat`, `fix`, `test`, `docs`, `refactor`).

---

## 4. Quick Start

### Global Prerequisites
- [Git](https://git-scm.com/)
- [Docker](https://www.docker.com/) & Docker Compose
- [uv](https://github.com/astral-sh/uv) (for backend Python environment)
- [Node.js](https://nodejs.org/) & [pnpm](https://pnpm.io/) (for frontend)
- [Flutter SDK](https://flutter.dev/) (for mobile application)
- [PlatformIO Core](https://platformio.org/) (for ESP32-S3 firmware)

### Clone Ecosystem
```bash
git clone --recurse-submodules https://github.com/daverck/healthkicks-ecosystem.git
cd healthkicks-ecosystem
```

If cloned without submodules:
```bash
git submodule update --init --recursive
```

---

## 5. Running with Docker Compose

The ecosystem provides a containerized development environment with PostgreSQL 16, LocalStack 4.14.0 (DynamoDB, S3, IoT, STS, IAM — auto-initialized via `infra/localstack/init-aws.sh`), Eclipse Mosquitto, and Mailpit (local SMTP catch-all).

### A. One-Command Local Stack + Seeded Data (Recommended)
```bash
pnpm dev:full
```
This runs `docker compose up -d --wait` and executes `python -m scripts.seed_dev_data` inside the backend container (seeding admin `serckdavid@gmail.com`, a trainer account, 3 test devices, 5 activity events, 8 Studio sessions, and 160 DynamoDB IMU readings).

Other root convenience scripts in `package.json`:
- `pnpm dev:up` / `pnpm dev:down`: Start or stop Docker Compose services.
- `pnpm dev:seed`: Re-run the idempotent database & DynamoDB seeder.
- `pnpm dev:logs`: Tail backend container logs.
- `pnpm frontend:local`: Start the Angular dev server wired to `http://localhost:8000` (real Google OAuth).
- `pnpm frontend:mock`: Start the Angular dev server in offline mock mode (no backend required).

Available Services:
- **FastAPI Backend**: http://localhost:8000 (Interactive docs: http://localhost:8000/docs)
- **PostgreSQL**: `localhost:5432` (Database: `healthkicks`, User: `postgres`)
- **LocalStack**: `localhost:4566` (DynamoDB, S3, IoT, STS, IAM)
- **Mosquitto MQTT**: `localhost:1883` (WebSockets: `localhost:9001`)
- **Mailpit (SMTP Web UI)**: http://localhost:8025 (SMTP: `localhost:1025`)

### B. Start Complete Stack (Including Nginx Frontend Container)
```bash
docker compose --profile full up -d
```
- **Angular 22 Frontend**: http://localhost:4200

---

## 6. Local Component Development

### FastAPI Backend (`health-kicks/`)
```bash
cd health-kicks
uv sync
uv run alembic upgrade head
uv run pytest
uv run uvicorn app.main:app --reload --port 8000
```

### Angular 22 Frontend (`health-kicks-frontend/`)
```bash
cd health-kicks-frontend
pnpm install
pnpm test
pnpm start:local   # Connect to local backend (http://localhost:8000)
# or:
pnpm start:mock    # Offline mock mode (MockAuthService + mock Studio sessions)
```

### Flutter Mobile App (`health-kicks-mobile/`)
```bash
cd health-kicks-mobile
flutter pub get
flutter analyze
flutter test
flutter run
```

### ESP32-S3 Firmware (`health-kicks-esp32-s3/`)
```bash
cd health-kicks-esp32-s3
pio run
pio run --target upload
pio run --target monitor
```

---

## 7. Additional Documentation

- [LESC BLE GATT Specifications](./contracts/ble_gatt_specs.md)
- [Exchange Contracts & REST API Overview](./contracts/README.md)
- [Architecture & System Invariants](./docs/architecture/invariants.md)
- [Overall System Overview & Flows](./docs/architecture/system_overview.md)
- [AWS IoT & Lambda Integration](./docs/aws-iot-lambdas.md)
