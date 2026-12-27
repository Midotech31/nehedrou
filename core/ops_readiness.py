"""Private operator checks: no messages, credentials, patient content or network by default."""
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from email.utils import getaddresses
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, DatabaseError, transaction
from core.operator_acceptance import OperatorAcceptanceCheck
from core.storage_health import STORAGE_ERRORS

MAX_PROBE_BYTES = 1024 * 1024
OPERATOR_ACCEPTANCE_REQUIRED = tuple(OperatorAcceptanceCheck.values)


def operator_acceptance_report():
    """These requirements are independent of the application's technical gates."""
    return {'status': 'not_evaluated', 'required': list(OPERATOR_ACCEPTANCE_REQUIRED)}


def sender_checks():
    checks = {'sender_address': False, 'sender_not_reserved': False}
    value = settings.DEFAULT_FROM_EMAIL
    try:
        if not isinstance(value, str) or any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValidationError('invalid sender')
        addresses = getaddresses([value])
        if len(addresses) != 1:
            raise ValidationError('invalid sender')
        sender = addresses[0][1]
        validate_email(sender)
    except (ValidationError, ValueError):
        return checks
    checks['sender_address'] = True
    domain = sender.rsplit('@', 1)[-1].lower()
    reserved = ('localhost', 'example.com', 'example.net', 'example.org')
    checks['sender_not_reserved'] = not (any(domain == item or domain.endswith('.' + item) for item in reserved) or
        domain.endswith(('.example', '.test', '.invalid', '.localhost')))
    return checks


def smtp_configuration():
    # Historical v1 section retained, including its explicit backend-selection test.
    checks = {
        'smtp_backend': settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend',
        'host_present': bool(settings.EMAIL_HOST.strip()),
        'port_valid': isinstance(settings.EMAIL_PORT, int) and 1 <= settings.EMAIL_PORT <= 65535,
        'one_transport_security_mode': bool(settings.EMAIL_USE_TLS) != bool(getattr(settings, 'EMAIL_USE_SSL', False)),
        'bounded_timeout': isinstance(getattr(settings, 'EMAIL_TIMEOUT', None), (int, float)) and 0 < settings.EMAIL_TIMEOUT <= 60,
        'credentials_present': bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD),
        **sender_checks(),
    }
    return {'configured': all(checks.values()), 'checks': checks, 'network_attempted': False,
        'delivery_verified': False, 'missing': [name for name, ok in checks.items() if not ok],
        'scope': 'Configuration only. TLS/authentication, DNS sender policy, actual delivery and recovery/invitation receipt require an authorized live acceptance test.'}


def email_configuration(*, smtp=None):
    """Describe the selected supported transport without constructing it or sending mail."""
    selected = settings.EMAIL_BACKEND
    if selected == 'django.core.mail.backends.smtp.EmailBackend':
        legacy = smtp if smtp is not None else smtp_configuration()
        backend, transport, checks = 'smtp', 'smtp', dict(legacy['checks'])
    elif selected == 'core.email_backends.ResendEmailBackend':
        from core.email_backends import resend_configuration_checks
        declared = resend_configuration_checks()
        checks = {'resend_backend': True,
            **{('https_email_enabled' if key == 'enabled' else key): value for key, value in declared.items()}}
        backend, transport = 'resend', 'https'
    else:
        # Never echo an arbitrary backend setting into reports or the UI.
        backend = {'django.core.mail.backends.console.EmailBackend':'console',
            'core.email_backends.DisabledEmailBackend':'disabled'}.get(selected, 'unsupported')
        transport, checks = 'none', {'delivery_backend_selected': False}
    return {'backend': backend, 'transport': transport, 'configured': all(checks.values()),
        'checks': checks, 'network_attempted': False, 'delivery_verified': False,
        'missing': [name for name, ok in checks.items() if not ok],
        'scope': 'Selected transport configuration only. No network, domain verification, API authentication, message submission or recipient delivery has been tested.'}


def database_probe():
    started = time.perf_counter()
    try:
        # SET LOCAL is transaction-scoped: no timeout leaks to later clinical queries.
        with transaction.atomic(), connection.cursor() as cursor:
            previous_timeout = None
            if connection.vendor == 'postgresql':
                cursor.execute('SHOW statement_timeout')
                previous_timeout = cursor.fetchone()[0]
                cursor.execute("SET LOCAL statement_timeout = '2000ms'")
            cursor.execute('SELECT 1')
            valid = cursor.fetchone()[0] == 1
            if previous_timeout is not None:
                # Also restore a caller's setting when running inside a larger transaction.
                # A query error exits atomic and restores the setting through rollback.
                cursor.execute("SELECT set_config('statement_timeout', %s, true)", [previous_timeout])
    except DatabaseError:
        valid = False
    return {'requested': True, 'ok': valid, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 3),
            'operation': 'SELECT 1', 'engine': connection.vendor,
            'statement_timeout_ms': 2000 if connection.vendor == 'postgresql' else None,
            'timeout_scope': 'PostgreSQL server statement timeout only; elapsed time includes connection and transport. Not an end-to-end network deadline.'}


def storage_probe(key, *, expected_sha256=None):
    """Bounded read of one selected existing object; no key, body or hash returned."""
    from core.storage_io import read_bounded, StorageLimitExceeded
    import hashlib
    result = {'requested': True, 'ok': False, 'expected_content_verified': False}
    if not isinstance(key, str) or not key or len(key) > 300 or ':' in key or '\x00' in key or key.startswith(('/', '\\')) or '\\' in key or any(part in ['', '.', '..'] for part in key.split('/')):
        return {**result, 'reason': 'invalid_relative_storage_key'}
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or re.fullmatch(r'[0-9a-f]{64}', expected_sha256) is None):
        return {**result, 'reason': 'invalid_expected_content'}
    from django.core.files.storage import default_storage
    started = time.perf_counter()
    try:
        data = read_bounded(default_storage, key, MAX_PROBE_BYTES)
        verified = expected_sha256 is not None and hashlib.sha256(data).hexdigest() == expected_sha256
        valid = expected_sha256 is None or verified
        result.update(ok=valid, bytes_read=len(data), reason='ok' if valid else 'content_mismatch',
                      expected_content_verified=verified)
    except StorageLimitExceeded as error:
        result.update(bytes_read=min(error.bytes_read, MAX_PROBE_BYTES), reason='sample_exceeds_1_mib')
    except STORAGE_ERRORS:
        result.update(reason='storage_unavailable')
    result.update(elapsed_ms=round((time.perf_counter() - started) * 1000, 3),
                  backend=settings.MEDIA_STORAGE_BACKEND, operation='one bounded object read')
    return result


def canonical_https_origin(value):
    """Use the same bare-origin rule in both operator reports."""
    try:
        origin = urlsplit(value)
        return bool(origin.scheme == 'https' and origin.hostname and origin.username is None
                    and origin.password is None and origin.path in ('', '/') and not origin.fragment
                    and not origin.query and (origin.port is None or origin.port > 0)
                    and not origin.netloc.endswith(':') and not any(c.isspace() for c in value))
    except (ValueError, TypeError):
        return False


def private_storage_configured():
    """Check configuration only. Durability, permissions and recovery still need a site test."""
    if settings.DEMO_EPHEMERAL or not settings.MEDIA_STORAGE_DURABLE:
        return False
    if settings.MEDIA_STORAGE_BACKEND == 's3':
        return True
    if settings.MEDIA_STORAGE_BACKEND != 'filesystem':
        return False
    try:
        media = Path(settings.MEDIA_ROOT)
        if not media.is_absolute() or not media.is_dir():
            return False
        media = media.resolve(strict=True)
        excluded = [settings.BASE_DIR, settings.STATIC_ROOT, *settings.STATICFILES_DIRS]
        roots = [Path(root).resolve() for root in excluded if root]
        return all(not media.is_relative_to(root) and not root.is_relative_to(media) for root in roots)
    except (OSError, RuntimeError, ValueError):
        return False


def operations_report(*, probe_database=False, storage_object=None, storage_expected_sha256=None):
    configuration = {
        'debug_disabled': not settings.DEBUG,
        'postgresql_configured': settings.DATABASES['default']['ENGINE'].endswith('postgresql'),
        'ephemeral_database_disabled': not settings.DEMO_EPHEMERAL,
        'durability_declared': settings.MEDIA_STORAGE_DURABLE,
        'private_durable_media_configured': private_storage_configured(),
        'https_canonical_origin': canonical_https_origin(settings.PUBLIC_ORIGIN),
    }
    smtp = smtp_configuration()
    email = email_configuration(smtp=smtp)
    return {'schema': 'nehedrou-operations-readiness-v1', 'execution': execution_context(), 'configuration': configuration,
        'smtp': smtp, 'email': email, 'configuration_ready': all(configuration.values()) and email['configured'],
        'database': database_probe() if probe_database else {'requested': False},
        'storage': storage_probe(storage_object, expected_sha256=storage_expected_sha256) if storage_object else {'requested': False},
        'scope': 'Technical preparation only. Configuration and timing samples do not establish clinical release, durable operation, an S3 latency benchmark, or verified email delivery.',
        'operator_acceptance_required': list(OPERATOR_ACCEPTANCE_REQUIRED)}


def execution_context():
    """Describe this process, without pretending a workstation is the deployed service."""
    candidate = os.getenv('RENDER_GIT_COMMIT', '') if settings.IS_RENDER else ''
    commit = candidate.lower() if re.fullmatch(r'[a-fA-F0-9]{40}', candidate) else None
    return {
        'observed_at': timezone.now().isoformat(),
        'process': 'render' if settings.IS_RENDER else 'operator_or_local_process',
        'build_commit': commit,
        'demonstration_mode': settings.DEMO_MODE,
        'privileged_mfa_required': settings.MFA_REQUIRED,
        'scope': 'Values come from this running Django process. Configuration does not prove delivery, retention, restoration or clinical qualification.',
    }
