from django.core.management.commands.migrate import Command as DjangoMigrate

from apps.common.tenant import (
    TENANT_APPS,
    reset_schema,
    run_tenant_migrations,
)


class Command(DjangoMigrate):
    help = (
        "Django's standard migrate extended with multi-tenant support.\n\n"
        "  manage.py migrate                   → public schema only (default)\n"
        "  manage.py migrate --all             → public schema + every tenant schema\n"
        "  manage.py migrate --schema <name>   → one tenant schema only\n"
    )

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.add_argument(
            "--all",
            action="store_true",
            dest="migrate_all",
            default=False,
            help="Migrate public schema then every tenant schema.",
        )
        parser.add_argument(
            "--schema",
            type=str,
            dest="schema_name",
            default=None,
            help="Migrate only this tenant schema (skip public).",
        )

    def handle(self, *args, **options):
        migrate_all = options.pop("migrate_all", False)
        schema_name = options.pop("schema_name", None)

        if schema_name:
            self._migrate_tenants(schemas=[schema_name], verbosity=options["verbosity"])
            return

        super().handle(*args, **options)

        if migrate_all:
            self.stdout.write(self.style.MIGRATE_HEADING("\nApplying tenant migrations…"))
            schemas = self._all_tenant_schemas()
            if schemas:
                self._migrate_tenants(schemas=schemas, verbosity=options["verbosity"])
            else:
                self.stdout.write("  No tenant schemas found — skipping.")

    def _all_tenant_schemas(self) -> list[str]:
        from apps.account.models import Organization

        return list(
            Organization.objects
            .filter(is_active=True)
            .exclude(schema_name="")
            .values_list("schema_name", flat=True)
        )

    def _migrate_tenants(self, schemas: list[str], verbosity: int) -> None:
        for schema in schemas:
            self.stdout.write(f"  Schema '{schema}'…")
            try:
                run_tenant_migrations(schema, verbosity=verbosity)
                self.stdout.write(self.style.SUCCESS(f"    ✓ {schema}"))
            except Exception as exc:
                self.stderr.write(self.style.ERROR(f"    ✗ {schema}: {exc}"))
            finally:
                reset_schema()
