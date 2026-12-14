"""Django system checks — warn about settings that were removed or renamed."""
from django.conf import settings
from django.core.checks import Warning, register

REMOVED_SETTINGS = {
    "PRBLM_BUILDER_SEED_NEW_BLOCKS": (
        "Removed in prblm-builder 0.3.0: new blocks always start with content, and the "
        "canvas marks sections that haven't been edited yet. Delete this setting."
    ),
}


@register()
def removed_settings(app_configs, **kwargs):
    return [
        Warning(f"{name} is no longer used.", hint=hint, id="prblm_builder.W001")
        for name, hint in REMOVED_SETTINGS.items()
        if hasattr(settings, name)
    ]


@register()
def renamed_settings(app_configs, **kwargs):
    """A renamed setting still works under its old name until 2.0 — with this warning."""
    from .settings import RENAMED_SETTINGS
    return [
        Warning(f"{old} was renamed to {new} in prblm-builder {version}.",
                hint=f"Rename it to {new}; the old name stops working in 2.0.",
                id="prblm_builder.W002")
        for old, (new, version) in RENAMED_SETTINGS.items()
        if hasattr(settings, old)
    ]
