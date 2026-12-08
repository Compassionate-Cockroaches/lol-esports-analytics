# 🎮 LoL Esports Tournament & Match Analytics System

[![MySQL](https://img.shields.io/badge/MySQL-8.0+-blue.svg)](https://www.mysql.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.124-green.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6.svg)](https://www.typescriptlang.org/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> A full-stack database application for browsing and analysing League of Legends esports tournaments, teams, players and match statistics, built on historical data from Oracle's Elixir.

---

## 📄 Overview

The esports industry produces a large volume of historical match data, but it is scattered across raw CSV dumps that are hard to query and harder to browse.
This project normalises that data into a relational MySQL schema and puts a typed REST API and a React dashboard on top of it.

What the system does:

- Ingests Oracle's Elixir match data into a staging table, then normalises it into six related tables through SQL transformations.
- Exposes full CRUD over teams, players, tournaments and matches through a FastAPI REST API.
- Serves filterable leaderboards for players, teams and tournaments across metrics such as KDA, DPM, CS/min, vision score and win rate.
- Renders the data in a React single-page app with sortable and paginated tables, detail pages and Recharts visualisations.
- Enforces role-based access control with JWT authentication, so reads are public while writes are admin-only.

The instance shown below was loaded with 174 tournaments, 9,804 matches, 426 teams and 2,933 players.

---

## 🖼️ Showcase

### Dashboard

Totals across the loaded dataset, with quick actions into each section.

![Dashboard showing platform totals and quick actions](docs/screenshots/dashboard.png)

### Analytics

Player, team and tournament leaderboards, filterable by year, league, split, position and playoffs, with the ranking metric selectable between KDA, DPM, CS/min, vision and win rate.

![Analytics dashboard with player leaderboard and charts](docs/screenshots/analytics.png)

### Entity lists

Every entity list shares the same table component, with search, sorting and pagination. Players, matches and tournaments look the same, with filters appropriate to each.

![Teams list with search, sorting and pagination](docs/screenshots/teams-list.png)

### Team detail

Aggregated win rate and KDA, win/loss distribution, tournament history, the roster with per-player splits, and recent match results.

![Team detail page for T1](docs/screenshots/team-detail.png)

### Match detail

Both sides of a single game with the full per-player scoreboard: champion, K/D/A, CS, gold, damage, vision and kill participation.

![Match detail page with per-player scoreboard for both teams](docs/screenshots/match-detail.png)

### Tournament detail

Tournament summary with team standings ranked by wins and win rate.

![Tournament detail page for Worlds 2024 with team standings](docs/screenshots/tournament-detail.png)

### User administration

Admin-only account management. Email addresses are masked in this screenshot.

![Users administration page listing accounts and roles](docs/screenshots/users-list.png)

---

## 🏗️ Architecture

```text
Oracle's Elixir CSV
        │
        ▼
  raw_match_data  ──(Data_Insertion.sql)──►  normalised MySQL schema
                                                     │
                                                     ▼
                                          FastAPI + SQLModel  ──►  /api/*
                                                     │
                                                     ▼
                                    React 19 + TanStack Query (Vite SPA)
```

```text
lol-esports-analytics/
├── backend/            # FastAPI application
│   ├── app/
│   │   ├── main.py             # App factory, CORS, router registration
│   │   ├── core/               # Settings, engine/session, JWT + password hashing
│   │   ├── models/             # SQLModel table definitions
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   └── api/
│   │       ├── deps.py         # Auth dependencies and role guards
│   │       └── routes/         # auth, users, teams, players, tournaments, matches, analytics
│   ├── tests/                  # pytest suite: authorization and registration
│   └── requirements.txt
├── frontend/           # React + TypeScript + Vite SPA
│   └── src/
│       ├── pages/              # Route-level pages (list + detail per entity)
│       ├── components/         # Layout, shared table/dialog/state, shadcn/ui primitives
│       ├── hooks/              # TanStack Query hooks, generic useCRUD
│       ├── services/           # Axios API clients over a shared baseService
│       ├── contexts/           # AuthContext
│       └── types/              # Shared TypeScript types
└── database/           # SQL deliverables
    ├── Table_create.sql             # Staging table + normalised DDL
    ├── Data_Insertion.sql           # Staging to normalised ETL
    ├── Store_Procedures.sql         # Stored procedures
    ├── Triggers.sql                 # Validation trigger
    ├── View.sql                     # Reporting view
    └── Performance_optimization.sql # Indexes
```

---

## 🧱 Database Schema

The schema normalises the flat Oracle's Elixir export into six entities, plus a `users` table for application accounts.
Every entity table's primary key is a `CHAR(36)` UUID, with the source identifiers preserved as `external_id` so imports can be re-run without duplicating rows.

| Table                | Key                        | Purpose                                                               |
| -------------------- | -------------------------- | --------------------------------------------------------------------- |
| `teams`              | `id`                       | Team identity and display name                                        |
| `players`            | `id`                       | Player identity and position (Top, Jungle, Mid, Bot, Support)         |
| `tournaments`        | `id`                       | League, year, split and playoff flag, unique per combination          |
| `matches`            | `id`                       | One game: tournament, date, patch, duration, source URL               |
| `team_tournaments`   | `(team_id, tournament_id)` | Many-to-many participation of teams in tournaments                    |
| `match_player_stats` | `(match_id, player_id)`    | Per-player performance in a match: combat, gold, damage, vision, farm |
| `users`              | `id`                       | Application accounts with role and Argon2 password hash               |

`raw_match_data` is a staging table matching the Oracle's Elixir CSV column for column.
It is loaded first, then `Data_Insertion.sql` populates the normalised tables with `INSERT IGNORE ... SELECT DISTINCT`, so the import is idempotent.
Keeping ingestion in a staging table means the raw export is never written directly into the production tables, and a reload can be replayed without corrupting them.

### Normalisation to 3NF

The flat export was decomposed into entity, relationship and fact tables in three steps:

- **1NF:** every column is atomic, and repeating groups are eliminated. The ten players in a game are ten rows in `match_player_stats` rather than ten sets of columns on the match.
- **2NF:** `match_player_stats` has the composite key `(match_id, player_id)`, and every non-key attribute depends on the whole key. A stat line is meaningless given only a match or only a player.
- **3NF:** no transitive dependencies remain. `team_name` lives only in `teams`, the tournament descriptors (`league`, `year`, `split`, `playoffs`) live only in `tournaments`, and player identity lives only in `players`. Everything else references them by foreign key.

The result splits cleanly into dimension-like tables (`teams`, `players`, `tournaments`, `matches`) for identity and context, and one fact table (`match_player_stats`) for metrics, which is what makes the leaderboard `GROUP BY` aggregations cheap.

### Database programmability

- **Stored procedures:** `get_champion_stats(min_games)` aggregates champion win rates and average KDA above a game threshold; `get_player_performance(external_id)` returns a player's averages for gold spent, damage per minute and wards placed.
- **Trigger:** `validate_match_player` rejects rows on `match_player_stats` that have no `player_id` or a `side` outside `BLUE`/`RED`.
- **View:** `player_match_summary` flattens player, team and match data into one reporting row per player-match.
- **Indexes:** `Performance_optimization.sql` adds composite indexes covering team/result lookups, player stat aggregation, tournament filtering and champion queries.

---

## 🔧 Tech Stack

### Backend

- **FastAPI 0.124** with automatic OpenAPI documentation
- **SQLModel 0.0.27** over SQLAlchemy for typed models and queries
- **MySQL 8.0+** via **PyMySQL**, with SSL required on the connection
- **PyJWT** for HS256 access tokens
- **pwdlib[argon2]** for password hashing
- **pydantic-settings** for environment-driven configuration

### Frontend

- **React 19** and **TypeScript 5.9**, bundled with **Vite 7**
- **TanStack Query v5** for server state, caching and invalidation
- **TanStack Form** for form state and validation
- **Tailwind CSS v4** with **shadcn/ui**, **Radix UI** and **Base UI** primitives
- **Recharts 3** for charts on the analytics and detail pages
- **React Router 7** for routing, **Axios** for HTTP, **Sonner** for toasts

### Data source

- [Oracle's Elixir](https://oracleselixir.com/tools/downloads) historical LoL esports match data (CSV)

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- A MySQL 8.0+ database reachable over SSL

### 1. Database

Create the database, then run the SQL files in order:

```bash
mysql -u <user> -p -e "CREATE DATABASE lol_esports_DB;"
mysql -u <user> -p lol_esports_DB < database/Table_create.sql
# Load the Oracle's Elixir CSV into raw_match_data, then:
mysql -u <user> -p lol_esports_DB < database/Data_Insertion.sql
mysql -u <user> -p lol_esports_DB < database/Store_Procedures.sql
mysql -u <user> -p lol_esports_DB < database/Triggers.sql
mysql -u <user> -p lol_esports_DB < database/View.sql
mysql -u <user> -p lol_esports_DB < database/Performance_optimization.sql
```

### 2. Backend

Create `backend/.env`:

```env
DATABASE_URL=mysql+pymysql://<user>:<password>@<host>:<port>/lol_esports_DB
SECRET_KEY=<random-secret>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:5173
```

Then install and run:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000`, with interactive docs at `/api/docs` and ReDoc at `/api/redoc`.

To run the tests, which need no database:

```bash
pip install -r requirements-dev.txt
pytest
```

### 3. Frontend

Create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000/api
```

Then install and run:

```bash
cd frontend
npm install
npm run dev
```

The app runs at `http://localhost:5173`.

---

## 🔌 API

All routes are mounted under `/api`.
Read endpoints are public; create, update and delete require an admin account.

| Group       | Endpoints                                                                                                  |
| ----------- | ---------------------------------------------------------------------------------------------------------- |
| Auth        | `POST /auth/register`, `POST /auth/login`                                                                  |
| Users       | `GET /users/me`, `GET /users`, `GET /users/{id}`, `PUT /users/{id}`, `DELETE /users/{id}`                  |
| Teams       | CRUD on `/teams`, plus `/teams/{id}/tournaments`, `/matches`, `/players`, `/stats`                         |
| Players     | CRUD on `/players`, plus `/players/{id}/matches`, `/champions`, `/teams`                                   |
| Tournaments | CRUD on `/tournaments`, plus `/tournaments/{id}/teams`, `/matches`, `/stats`                               |
| Matches     | CRUD on `/matches`, plus `/matches/{id}/details` and `/matches/{id}/player-stats`                          |
| Analytics   | `/analytics/leaderboard/players`, `/leaderboard/teams`, `/leaderboard/tournaments`, `/analytics/dashboard` |

List endpoints support `skip`/`limit` pagination, `search`, and `sort_by`/`sort_order`.
Leaderboard endpoints additionally filter by year, league, split, playoffs, patch, position, champion and side, with a configurable `metric` and a `min_games` threshold.

### Authentication and roles

Login returns a JWT bearer token carrying the username.
`app/api/deps.py` resolves that token to a user, rejects disabled accounts, and exposes `require_admin` and `require_analyst` guards, where an `admin` satisfies any role requirement.

| Role      | Access                                                                             |
| --------- | ---------------------------------------------------------------------------------- |
| `admin`   | Full CRUD on all entities, plus user management                                    |
| `analyst` | Read access, including analytics endpoints                                         |
| `public`  | Read access to public data; every account made through registration gets this role |

---

## 🖥️ Application Pages

| Route                              | Description                                                                      |
| ---------------------------------- | -------------------------------------------------------------------------------- |
| `/welcome`, `/login`, `/register`  | Public entry, authentication and sign-up                                         |
| `/`                                | Dashboard with total teams, players, tournaments and matches, plus quick actions |
| `/teams`, `/teams/:id`             | Team list with search and sorting; detail page with roster, matches and stats    |
| `/players`, `/players/:id`         | Player list; detail page with champion pool and performance charts               |
| `/tournaments`, `/tournaments/:id` | Tournament list; detail page with participating teams and match history          |
| `/matches`, `/matches/:id`         | Match list; detail page with the full per-player scoreboard                      |
| `/analytics`                       | Filterable player, team and tournament leaderboards with charts                  |
| `/users`                           | User administration                                                              |

Every entity list is built on a shared `DataTable` component with filtering, sorting and pagination, and a generic `useCRUD` hook wires mutations to TanStack Query cache invalidation.

---

## ☁️ Deployment

The system was deployed as three tiers:

| Tier     | Host                 |
| -------- | -------------------- |
| Frontend | Render (static site) |
| Backend  | Render (web service) |
| Database | Aiven managed MySQL  |

Because Aiven requires TLS on every connection, `app/core/database.py` passes `ssl_mode: REQUIRED` through to PyMySQL.
Any MySQL host used in its place must accept SSL connections, or the engine will refuse to connect.

> **Note:** the hosted demo ran on Render's free tier and the backend instance is no longer responding, so the deployed frontend at `project-database-frontend.onrender.com` loads but cannot fetch data. Follow the setup steps above to run the system locally.

---

## ✅ Testing

The backend has a pytest suite that runs against in-memory SQLite, so it needs no MySQL server.
It covers the authorization rules and the authentication flow:

- Every write endpoint rejects anonymous callers, malformed tokens, tokens for deleted users, analysts, public accounts and disabled admins, and accepts a real admin.
- Reads such as the team list and analytics need no token.
- Registration always creates a public account, even when the request asks for admin, and that account cannot write.
- Login rejects wrong passwords and disabled accounts, and the token it returns works on admin routes.

The tests use the application's own token signing and role checks rather than mocks.
GitHub Actions runs the suite on every push to `main` and on every pull request, alongside a frontend typecheck and build.
The analytics SQL is not covered by assertions.

### Course test plan

The original course submission was tested manually against this plan, covering authentication, CRUD, database-level validation, permissions and analytics.

| ID  | Area             | Case                                            | Expected                     |
| --- | ---------------- | ----------------------------------------------- | ---------------------------- |
| T1  | Auth             | Register then log in                            | JWT token returned           |
| T2  | Teams CRUD       | Create team                                     | Team appears in list         |
| T3  | Players CRUD     | Create player                                   | Player appears in list       |
| T4  | Tournaments CRUD | Create tournament                               | Tournament appears in list   |
| T5  | Matches CRUD     | Create match                                    | Match appears in list        |
| T6  | Analytics        | Open leaderboard page                           | Top rows and charts load     |
| T7  | View             | Query `player_match_summary`                    | Returns joined rows          |
| T8  | Stored procedure | Call `get_champion_stats(...)`                  | Returns aggregated stats     |
| T9  | Trigger          | Insert invalid `side` into `match_player_stats` | Insert blocked with an error |
| T10 | RBAC             | Analyst attempts an admin-only action           | `403 Forbidden`              |

All ten cases passed.

---

## 👥 Team

| Name                     | Student ID | Role                     | Responsibilities                                                                  |
| ------------------------ | ---------- | ------------------------ | --------------------------------------------------------------------------------- |
| **Luu Nguyen Chi Duc**   | V202200664 | Project Lead & Developer | Database design, ingestion, FastAPI, stored procedures, triggers, dashboard pages |
| **Nguyen Dai Nghia**     | V202200779 | Full Stack Developer     | React UI, data visualisation, responsive design                                   |
| **Nguyen Tuan Minh**     | V202401627 | Database Admin           | Data import, indexing, query optimisation, security configuration                 |
| **Nguyen Pham Tuan Anh** | V202401425 | QA & Documentation       | Testing, documentation, presentation                                              |

---

## 📝 License

Released under the [MIT License](LICENSE).
Built as the final project for Database Systems (Fall 2025) at VinUniversity, instructed by Dr. Le Duy Dung.

---

## 🙏 Acknowledgments

- **Oracle's Elixir** for the historical esports dataset
- **Riot Games** for League of Legends esports data
- **VinUniversity CECS Department**
