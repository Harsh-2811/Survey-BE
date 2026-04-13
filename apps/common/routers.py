import threading

from apps.common.tenant import TENANT_APPS

_state = threading.local()


def set_tenant_migration_mode(enabled: bool) -> None:
    """Toggle whether the router allows tenant-app migrations."""
    _state.migrating_tenant = enabled


class TenantRouter:
    """
    Controls which apps Django will migrate depending on context:

    * Normal ``migrate`` (default):
        Shared/public apps only — tenant apps are blocked.
    * ``migrate_tenant_schemas`` command (sets the thread-local flag):
        Tenant apps only — shared apps are blocked so they aren't
        duplicated inside tenant schemas.
    """

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        migrating_tenant = getattr(_state, "migrating_tenant", False)

        if migrating_tenant:
            return app_label in TENANT_APPS
        if app_label in TENANT_APPS:
            return False
        return None
