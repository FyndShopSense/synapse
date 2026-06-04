# Synapse Database Migrations

This directory contains Alembic migrations for Synapse database schemas.

## Setup

1. Set the database URL:
```bash
export DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/synapse"
```

2. Run migrations:
```bash
# Upgrade to latest
alembic upgrade head

# Downgrade one version
alembic downgrade -1

# Show current version
alembic current

# Show migration history
alembic history
```

## Creating New Migrations

### Auto-generate from model changes:
```bash
alembic revision --autogenerate -m "Add new field to Thread"
```

### Create empty migration:
```bash
alembic revision -m "Custom migration"
```

## Migration Files

- `001_initial_schema.py` - Creates Thread, ThreadMessage, and Task tables

## Notes

- Migrations use async PostgreSQL (asyncpg)
- The `DATABASE_URL` environment variable is required
- All timestamps use Unix epoch (BigInteger)
