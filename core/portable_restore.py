"""Opt-in import of a trusted pilot dump into an empty loopback PostgreSQL cluster."""
import os
from pathlib import Path
import re
import shutil
import subprocess

from django.core.management.base import CommandError


_COLUMN_METADATA = re.compile(
    rb"(?m)^ALTER TABLE ONLY public\.[a-z0-9_]+ ALTER COLUMN [a-z_0-9]+ SET \(pg_attver=[0-9]+\);\r?$"
)


def adapt_schema(schema):
    cleaned, count = _COLUMN_METADATA.subn(b"", schema)
    if not count or b"pg_attver" in cleaned or b"COPY " in schema:
        raise CommandError("Unrecognized metadata or no conversion needed. Use a standard restore for native dumps.")
    return cleaned, count


def validate_destination(config, host, target):
    if (host != "127.0.0.1" or config.get("HOST") != host
            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", target or "")
            or target == str(config.get("NAME"))):
        raise CommandError("Portable import requires a separate local database on 127.0.0.1.")


def _binary(name):
    root = os.environ.get("NEHEDROU_PG_BIN")
    path = str(Path(root) / (name + (".exe" if os.name == "nt" else ""))) if root else shutil.which(name)
    if not path or not Path(path).is_file():
        raise CommandError("Install the matching PostgreSQL clients including pg_restore and psql.")
    return path


def _run(args, env, **streams):
    try:
        result = subprocess.run(args, env=env, stderr=subprocess.DEVNULL, timeout=180, **streams)
    except (OSError, subprocess.TimeoutExpired):
        raise CommandError("Local database client unavailable or timed out.") from None
    if result.returncode:
        raise CommandError("Local PostgreSQL operation failed. Check the private local server log.")


def prepare_import(archive, config, host, target):
    """Prepare SQL on the private staging filesystem. Never interpret or edit the data section."""
    validate_destination(config, host, target)
    restore, psql = _binary("pg_restore"), _binary("psql")
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL", "LD_LIBRARY_PATH"}}
    output = archive.with_suffix(".sql")
    with output.open("xb") as stream:
        for part in ("pre-data", "data", "post-data"):
            args = [restore, "--section=" + part, "--no-owner", "--no-acl",
                    "--exit-on-error", "--file=-", str(archive)]
            if part == "data":
                stream.flush()
                _run(args, env, stdout=stream)
            else:
                section = archive.parent / (part + ".sql")
                with section.open("xb") as dest:
                    _run(args, env, stdout=dest)
                if section.stat().st_size > 16 * 1024 * 1024:
                    raise CommandError("Schema exceeds the pilot limit.")
                ddl = section.read_bytes()
                if part == "pre-data":
                    ddl, count = adapt_schema(ddl)
                elif b"pg_attver" in ddl:
                    raise CommandError("Unexpected metadata after the data section.")
                stream.write(ddl)
            stream.write(b"\n")
    args = [psql, "-X", "-w", "--host", host, "--port", str(config.get("PORT") or 5432),
            "--username", str(config.get("USER") or ""), "--dbname", target, "--single-transaction",
            "--set=ON_ERROR_STOP=1", "--file=-"]

    def execute():
        local = dict(env, PGPASSWORD=str(config.get("PASSWORD") or ""), PGPASSFILE=os.devnull,
                     PGCONNECT_TIMEOUT="5")
        mode = config.get("OPTIONS", {}).get("sslmode")
        if mode:
            local["PGSSLMODE"] = mode
        with output.open("rb") as stream:
            _run(args, local, stdin=stream, stdout=subprocess.DEVNULL)

    return execute, count
