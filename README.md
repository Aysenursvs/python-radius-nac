# 🛡️ Modern Network Access Control (NAC) System & SOC Dashboard

A containerized, microservices-based Network Access Control (NAC) platform that externalizes AAA decision logic from FreeRADIUS into a policy-driven FastAPI service.

## Overview

This project demonstrates a modern NAC pipeline with:
- Centralized authentication and authorization logic
- Role-based VLAN assignment
- Real-time session visibility
- Accounting for forensics
- Brute-force protection with rate limiting

Traditional RADIUS deployments embed decision logic directly in FreeRADIUS policies. Here, FreeRADIUS acts as a protocol gateway while business logic runs in a dedicated FastAPI policy engine, improving maintainability, extensibility, and observability.

## Key Features

- ✅ Decoupled AAA architecture with REST-driven policy decisions
- ✅ Dynamic RBAC-based VLAN assignment by user group
- ✅ Real-time active session tracking in Redis
- ✅ Persistent accounting logs in PostgreSQL
- ✅ Redis-backed brute-force protection
- ✅ Streamlit SOC dashboard for operations and monitoring
- ✅ Docker Compose orchestration with health checks

### 🎓 Campus Network Use-Case
While the backend API is completely generic and can support any group/VLAN configuration, the Streamlit SOC Dashboard is intentionally pre-configured for a typical University Campus scenario to provide a concrete demonstration. 

The UI includes predefined RBAC drop-downs for:
* **IT_Admin:** Mapped to VLAN 10 (Full Access)
* **Academics:** Mapped to VLAN 20 (Priority Network)
* **Students:** Mapped to VLAN 30 (Restricted Internet)

*Note: In a production environment, these UI parameters can be dynamically fetched from the PostgreSQL `radgroupreply` table via a dedicated API endpoint.*

## Technology Stack

- FreeRADIUS 3.2
- FastAPI (Python)
- PostgreSQL
- Redis
- Streamlit
- Docker Compose

## Architecture

```
Supplicant → NAS (Switch/AP) → FreeRADIUS → FastAPI → PostgreSQL/Redis
                                                ↓
                                          Streamlit Dashboard
```

![Architecture Diagram](architectureuml.png)

## Project Structure

```
.
├── freeradius/          # FreeRADIUS configuration
├── api/                 # FastAPI policy engine
├── db/                  # PostgreSQL schema & seed data
├── ui/                  # Streamlit dashboard
└── docker-compose.yml   # Service orchestration
```

## Quick Start

### Prerequisites
- Docker & Docker Compose

### Installation

1. **Clone the repository**
2. **Create `.env` file** in project root with required credentials
3. **Start services:**
   ```bash
   docker-compose up -d
   ```
4. **Verify health:**
   ```bash
   docker-compose ps
   ```

## Configuration

### Default Ports
| Service | Port |
|---------|------|
| FreeRADIUS (auth) | 1812/udp |
| FreeRADIUS (acct) | 1813/udp |
| PostgreSQL | 5432 |
| FastAPI | 8000 |
| Streamlit UI | 8501 |
| Redis | 6379 |

### User Groups
Ensure consistency across database, UI, and policies:
- `Management`
- `BlueTeam`
- `Guest`

## Usage

### SOC Dashboard
Access at `http://localhost:8501`
- View registered users and session status
- Add/manage users and RBAC groups
- Monitor active sessions
- Run brute-force simulations

### API Documentation
Access Swagger UI at `http://localhost:8000/docs`

### Test with radclient
```bash
echo "User-Name=testuser,User-Password=testpass" | radclient 127.0.0.1 auth testing123
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| POST | `/users` | Create user |
| GET | `/users` | List users |
| POST | `/auth` | Authenticate user |
| POST | `/authorize` | Resolve group policy |
| POST | `/accounting` | Process accounting events |
| GET | `/sessions/active` | List active sessions |

## Security Notes

- ⚠️ Passwords hashed with SHA-256 (upgrade to Argon2id for production)
- ⚠️ Brute-force protection via Redis rate limiting
- ⚠️ Service orchestration with health checks
- ⚠️ PostgreSQL data persistence

## Troubleshooting

| Issue | Solution |
|-------|----------|
| API unhealthy | Verify `.env` credentials; check PostgreSQL/Redis |
| Login rejected | Confirm user exists; verify auth payload format |
| VLAN not assigned | Check user-group mapping; verify group naming consistency |
| Rate limit triggered | Clear Redis counters or wait for lock window |


## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit with clear messages
4. Open a pull request with testing notes

## License

MIT License (or your chosen license)

## Author

Ayşenur Sivaslıgil
aysenursivasligil966@gmail.com

