#!/usr/bin/env bash
# Least-privilege database roles (Issue #6). Idempotent: safe to run again.
#
#   MTS_DB_OWNER_USER  owns the databases and runs Alembic (DDL in schema public)
#   MTS_DB_APP_USER    used by the application: DML only (SELECT/INSERT/UPDATE/DELETE)
#
# Neither role is SUPERUSER, CREATEDB, CREATEROLE, REPLICATION or BYPASSRLS.
# POSTGRES_USER (the image's bootstrap superuser) is for administration only.
#
# New volume: the postgres image runs this once, after 01-create-test-db.sql.
# Existing volume, or after changing a password in .env:
#   docker compose up -d --wait
#   docker compose exec postgres bash /docker-entrypoint-initdb.d/02-roles.sh
#
# Values reach SQL only through psql variables (:'x' literal, :"x" identifier), never by
# shell interpolation; passwords are read with \getenv so they are not on a command line.
#
# The body runs in a subshell: the image's entrypoint sources *.sh files that are not
# executable, so `exit` and `set` must not leak into it. A failure still fails the init.
(
    set -euo pipefail

    : "${POSTGRES_USER:?POSTGRES_USER is not set}"
    : "${MTS_DB_OWNER_USER:?MTS_DB_OWNER_USER is not set (see .env.example)}"
    : "${MTS_DB_OWNER_PASSWORD:?MTS_DB_OWNER_PASSWORD is not set (see .env.example)}"
    : "${MTS_DB_APP_USER:?MTS_DB_APP_USER is not set (see .env.example)}"
    : "${MTS_DB_APP_PASSWORD:?MTS_DB_APP_PASSWORD is not set (see .env.example)}"

    if [ "$MTS_DB_OWNER_USER" = "$MTS_DB_APP_USER" ] \
        || [ "$MTS_DB_OWNER_USER" = "$POSTGRES_USER" ] \
        || [ "$MTS_DB_APP_USER" = "$POSTGRES_USER" ]; then
        echo "02-roles.sh: POSTGRES_USER, MTS_DB_OWNER_USER and MTS_DB_APP_USER must all differ" >&2
        exit 1
    fi

    main_db="${POSTGRES_DB:-$POSTGRES_USER}"
    test_db="manga_translation_test" # created by 01-create-test-db.sql

    run_psql() {
        # Local socket as the bootstrap superuser (trust auth inside the container).
        psql --no-psqlrc --no-password -v ON_ERROR_STOP=1 --quiet \
            --username "$POSTGRES_USER" \
            -v owner="$MTS_DB_OWNER_USER" -v app="$MTS_DB_APP_USER" \
            "$@"
    }

    echo "02-roles.sh: roles $MTS_DB_OWNER_USER (owner/migrations), $MTS_DB_APP_USER (app)"
    run_psql --dbname "$main_db" <<'SQL'
\getenv owner_password MTS_DB_OWNER_PASSWORD
\getenv app_password MTS_DB_APP_PASSWORD
SELECT format('CREATE ROLE %I', :'owner')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'owner') \gexec
SELECT format('CREATE ROLE %I', :'app')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'app') \gexec
ALTER ROLE :"owner" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD :'owner_password';
ALTER ROLE :"app" LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
    PASSWORD :'app_password';
SQL

    for db in "$main_db" "$test_db"; do
        echo "02-roles.sh: privileges on database $db"
        run_psql --dbname "$db" -v db="$db" <<'SQL'
ALTER DATABASE :"db" OWNER TO :"owner";
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO :"app";

-- PG15+: schema public belongs to pg_database_owner, so the database owner has DDL there.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO :"app";

-- Volumes created before Issue #6: alembic_version belonged to the bootstrap superuser.
ALTER TABLE IF EXISTS public.alembic_version OWNER TO :"owner";

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"app";
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO :"app";
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app";
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO :"app";
SQL
    done

    echo "02-roles.sh: done"
)
