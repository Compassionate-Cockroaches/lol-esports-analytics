# Deploying a public read-only instance

The goal is a URL someone can click and browse without an account of their own, and without being able to change anything.

The API already separates this correctly: reads are public, writes require the admin role. The only reason a visitor needs a session at all is that the frontend renders its pages behind `ProtectedRoute`. So a public instance is a normal deployment plus one read-only account.

Everything in this file needs credentials, so it is a task for the repository owner. The configuration is already committed.

## 1. Database

Any managed MySQL 8 works. Free tiers that fit this dataset: Aiven, Railway, PlanetScale.

Create the schema and load the data in the order the SQL files expect:

```bash
mysql -h <host> -u <user> -p <db> < database/Table_create.sql
mysql -h <host> -u <user> -p <db> < database/Data_Insertion.sql
mysql -h <host> -u <user> -p <db> < database/View.sql
mysql -h <host> -u <user> -p <db> < database/Store_Procedures.sql
mysql -h <host> -u <user> -p <db> < database/Triggers.sql
mysql -h <host> -u <user> -p <db> < database/Performance_optimization.sql
```

## 2. Backend

Deploy `backend/` to any Python host (Render, Railway, Fly). It needs:

```
DATABASE_URL=mysql+pymysql://<user>:<password>@<host>:3306/<db>
SECRET_KEY=<a fresh random secret, not the local one>
CORS_ORIGINS=https://<your-frontend-domain>
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

Start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Then seed the read-only account and an admin for yourself:

```bash
python scripts/seed_demo_user.py                 # role: public
# create your own admin directly in the database; registration never grants roles
```

## 3. Frontend

Deploy `frontend/` to Vercel. `vercel.json` already sets the SPA rewrite and the build command. Set one environment variable:

```
VITE_API_BASE_URL=https://<your-backend-domain>
```

## 4. Make the demo obvious

Put the demo credentials where a visitor will see them: the login page, the repository README, and the portfolio case study that links here. A visitor who has to guess how to get in will leave.

## Why not a fixture-only deployment

A frontend-only deploy with baked-in JSON would avoid hosting a database, but the numbers on the page would then be a snapshot rather than a query result, and the leaderboards are the part worth showing precisely because the database computes them. If hosting becomes a problem, the honest fallback is a short screen recording of the running app rather than a static copy dressed up as one.
