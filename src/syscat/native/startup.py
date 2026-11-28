import sys
from pathlib import Path


def available():
    return bool(
        getattr(sys, "frozen", False)
        and any(p.suffix == ".app" for p in Path(sys.executable).parents)
    )


def set_login(enabled):
    if not available():
        if enabled:
            raise RuntimeError("Launch at login is available only in the packaged app")
        return
    from ServiceManagement import SMAppService  # pyright: ignore[reportAttributeAccessIssue]

    service = SMAppService.mainAppService()
    # SMAppServiceStatusEnabled == 1, RequiresApproval == 2.
    status = int(service.status())
    if enabled and status in (1, 2):
        return
    if not enabled and status not in (1, 2):
        return
    success, error = (
        service.registerAndReturnError_(None)
        if enabled
        else service.unregisterAndReturnError_(None)
    )
    if not success:
        raise RuntimeError(str(error))
