import logging

log = logging.getLogger(__name__)


def set_dock_visible(visible):
    try:
        from AppKit import (
            NSApplication,  # pyright: ignore[reportAttributeAccessIssue]
            NSApplicationActivationPolicyAccessory,  # pyright: ignore[reportAttributeAccessIssue]
            NSApplicationActivationPolicyRegular,  # pyright: ignore[reportAttributeAccessIssue]
        )

        native = NSApplication.sharedApplication()
        if not native.setActivationPolicy_(
            NSApplicationActivationPolicyRegular
            if visible
            else NSApplicationActivationPolicyAccessory
        ):
            log.warning("macOS declined activation policy change")
        if visible:
            native.activateIgnoringOtherApps_(True)
    except Exception:
        log.exception("Could not set Dock visibility")
