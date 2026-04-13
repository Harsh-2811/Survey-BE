import logging
import re

from django.db import connection

logger = logging.getLogger(__name__)

TENANT_APPS = {"survey", "guest"}

PUBLIC_SCHEMA = "public"


def _sanitize_schema_name(name: str) -> str:
    return re.sub(r"[^a-z0-9_]", "", name.lower())


def schema_name_for_slug(slug: str) -> str:
    return f"tenant_{_sanitize_schema_name(slug)}"


def set_tenant_schema(schema_name: str) -> None:
    safe = _sanitize_schema_name(schema_name)
    with connection.cursor() as cursor:
        cursor.execute("SET search_path TO %s, public", [safe])


def reset_schema() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SET search_path TO public")


def get_tenant_model_classes() -> list:
    from django.apps import apps

    return [
        model
        for model in apps.get_models()
        if model._meta.app_label in TENANT_APPS
    ]


def _record_existing_tenant_migrations() -> None:
    """
    Mark every current tenant-app migration as applied inside the
    *tenant* schema's own ``django_migrations`` table.  Called right
    after creating the tables with SchemaEditor so that a later
    ``migrate_tenant_schemas`` won't try to re-apply them.
    """
    from django.db.migrations.loader import MigrationLoader
    from django.db.migrations.recorder import MigrationRecorder

    recorder = MigrationRecorder(connection)
    recorder.ensure_schema()

    loader = MigrationLoader(connection, ignore_no_migrations=True)
    applied = recorder.applied_migrations()

    for key in loader.graph.leaf_nodes():
        app_label, _ = key
        if app_label not in TENANT_APPS:
            continue
        for app, name in loader.graph.forwards_plan(key):
            if app in TENANT_APPS and (app, name) not in applied:
                recorder.record_applied(app, name)


def create_tenant_schema(schema_name: str) -> None:
    """
    Provision a brand-new tenant schema: CREATE SCHEMA, create all
    tenant tables via SchemaEditor, and stamp every tenant migration
    as applied so future ``migrate_tenant_schemas`` runs are no-ops.
    """
    safe = _sanitize_schema_name(schema_name)
    logger.info("Creating tenant schema: %s", safe)

    with connection.cursor() as cursor:
        cursor.execute(f'CREATE SCHEMA IF NOT EXISTS "{safe}"')
        cursor.execute("SET search_path TO %s, public", [safe])

    try:
        with connection.schema_editor() as editor:
            for model in get_tenant_model_classes():
                try:
                    editor.create_model(model)
                except Exception:
                    logger.debug(
                        "Table %s already exists in %s, skipping.",
                        model._meta.db_table,
                        safe,
                    )
        _record_existing_tenant_migrations()
    finally:
        reset_schema()


def run_tenant_migrations(schema_name: str, verbosity: int = 1) -> None:
    """
    Run Django ``migrate`` for tenant apps inside *schema_name*.
    Uses the router's tenant-migration mode so only tenant-app
    migrations are executed, and the per-schema ``django_migrations``
    table tracks what has been applied.
    """
    from io import StringIO

    from django.core.management import call_command

    from apps.common.routers import set_tenant_migration_mode

    safe = _sanitize_schema_name(schema_name)
    set_tenant_schema(safe)
    set_tenant_migration_mode(True)
    try:
        out = StringIO()
        for app in sorted(TENANT_APPS):
            call_command(
                "migrate",
                app,
                verbosity=verbosity,
                interactive=False,
                stdout=out,
                stderr=out,
            )
        if verbosity >= 2:
            logger.info(out.getvalue())
    finally:
        set_tenant_migration_mode(False)
        reset_schema()


def drop_tenant_schema(schema_name: str) -> None:
    safe = _sanitize_schema_name(schema_name)
    logger.warning("Dropping tenant schema: %s", safe)
    with connection.cursor() as cursor:
        cursor.execute(f'DROP SCHEMA IF EXISTS "{safe}" CASCADE')
