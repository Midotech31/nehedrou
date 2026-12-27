#!/bin/sh
# The official postgres image sources non-executable init files.
(
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -d postgres <<'SQL'
\getenv role_password APP_DB_PASSWORD
CREATE ROLE nehedrou LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'role_password';
CREATE DATABASE nehedrou OWNER nehedrou;
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
SQL
)
