"""Admin role groups for Django staff users."""

from django.contrib.auth.models import Group, Permission

GROUP_ADMIN = 'TauSense Admin'
GROUP_VIEWER = 'TauSense Viewer'

TAUSENSE_APP_LABELS = (
    'sensors',
    'readings',
    'municipalities',
    'alerts',
    'devices',
    'analytics',
)

HIDDEN_ADMIN_APPS_FOR_STAFF = (
    'auth',
    'contenttypes',
    'sessions',
    'admin',
)


def tausense_permissions():
    return Permission.objects.filter(
        content_type__app_label__in=TAUSENSE_APP_LABELS,
    )


def ensure_admin_groups() -> tuple[Group, Group]:
    from django.contrib.contenttypes.models import ContentType

    from core.models import ExportLog

    admin_group, _ = Group.objects.get_or_create(name=GROUP_ADMIN)
    viewer_group, _ = Group.objects.get_or_create(name=GROUP_VIEWER)

    all_perms = tausense_permissions()
    export_content_type = ContentType.objects.get_for_model(ExportLog)
    export_perms = Permission.objects.filter(content_type=export_content_type)

    admin_group.permissions.set(all_perms | export_perms)
    viewer_group.permissions.set(
        all_perms.filter(codename__startswith='view_') | export_perms
    )

    return admin_group, viewer_group


def user_is_viewer(user) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return False
    return user.groups.filter(name=GROUP_VIEWER).exists()


def user_is_tausense_admin(user) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name=GROUP_ADMIN).exists()


def user_has_write_access(user) -> bool:
    """Write in admin: superuser or group «TauSense Admin» only."""
    if not user.is_authenticated or not user.is_staff:
        return False
    if user.is_superuser:
        return True
    return user.groups.filter(name=GROUP_ADMIN).exists()


def user_can_run_data_export(user) -> bool:
    if not user.is_authenticated or not user.is_staff:
        return False
    if user.is_superuser:
        return True
    return user.has_perm('core.run_data_export')
