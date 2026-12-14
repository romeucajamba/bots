from .models import AuditEvent

# Keys that must never be written to audit metadata, whatever the caller passes.
FORBIDDEN_KEYS = {"password", "token", "secret", "authorization"}


def record(actor, action: str, obj, **metadata) -> AuditEvent:
    clean = {k: v for k, v in metadata.items() if k.lower() not in FORBIDDEN_KEYS}
    return AuditEvent.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action,
        object_type=type(obj).__name__,
        object_id=str(obj.pk),
        metadata=clean,
    )


def changes(form) -> dict:
    """Old/new values of changed form fields, minus anything sensitive."""
    out = {}
    for name in form.changed_data:
        if name.lower() in FORBIDDEN_KEYS or "password" in name.lower():
            continue
        out[name] = {"from": _plain(form.initial.get(name)), "to": _plain(form.cleaned_data[name])}
    return out


def _plain(value):
    if hasattr(value, "pk"):
        return str(value.pk)
    if isinstance(value, (list, tuple, set)) or hasattr(value, "all"):
        items = value.all() if hasattr(value, "all") else value
        return sorted(str(getattr(v, "pk", v)) for v in items)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)
