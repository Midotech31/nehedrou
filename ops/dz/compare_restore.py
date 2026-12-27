"""Compare the isolated pilot databases without printing rows or identifiers."""
import hashlib
import os
import re
import sys
from pathlib import Path

import psycopg
from psycopg import sql


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def inventory(database):
    tables = {}
    with psycopg.connect(host='db', dbname=database, user=os.environ['POSTGRES_USER'],
                         password=os.environ['POSTGRES_PASSWORD'], connect_timeout=8) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout='30s'")
        names = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1").fetchall()
        for (name,) in names:
            query = sql.SQL('SELECT to_jsonb(t)::text FROM {} AS t ORDER BY to_jsonb(t)::text COLLATE "C"').format(
                sql.Identifier('public', name))
            digest = hashlib.sha256()
            with conn.cursor(name='restore_rows') as rows:
                count = 0
                rows.execute(query)
                for (row,) in rows:
                    digest.update(row.encode('utf-8') + b'\n')
                    count += 1
            tables[name] = (count, digest.digest())
        sequences = conn.execute("SELECT sequencename, last_value FROM pg_sequences "
                                 "WHERE schemaname='public' ORDER BY 1").fetchall()
        constraints = conn.execute("SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid), convalidated "
                                   "FROM pg_constraint WHERE contype='f' AND connamespace='public'::regnamespace "
                                   "ORDER BY 1, 2").fetchall()
    require('core_user' in tables and 'django_migrations' in tables, 'Missing application tables')
    return tables, sequences, constraints


def media(root):
    require(root.is_dir() and not root.is_symlink(), 'Invalid media root')
    files = {}
    for entry in root.rglob('*'):
        require(not entry.is_symlink(), 'Symlinks not supported')
        if entry.is_file():
            with entry.open('rb') as stream:
                files[entry.relative_to(root)] = hashlib.file_digest(stream, 'sha256').digest()
    return files


def compare(target):
    require(re.fullmatch(r'restore_[0-9]{14}', target), 'Incorrect name for disposable restore')
    require(os.environ.get('POSTGRES_DB') == 'nehedrou' and os.environ.get('DEMO_MODE') == '1'
            and os.environ.get('POSTGRES_HOST') == 'db', 'Dedicated demo containers only')
    original = inventory('nehedrou')
    require(original == inventory(target), 'Database comparison failed or source changed')
    source_files = media(Path('/private/media'))
    require(source_files == media(Path('/private') / target), 'Media comparison failed or source changed')
    print(f'PASS: matched {len(original[0])} tables, {len(original[1])} sequence values, '
          f'{len(original[2])} foreign keys, {len(source_files)} media files')


if __name__ == '__main__':
    try:
        compare(sys.argv[1])
    except Exception as exc:
        sys.exit('Restore comparison failed: ' + type(exc).__name__)
