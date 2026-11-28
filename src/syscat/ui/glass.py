import logging
from types import ModuleType

import objc
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget

log = logging.getLogger(__name__)


class GlassWindow(QWidget):
    def __init__(self, enabled=True, flags=Qt.WindowType.Window):
        super().__init__(None, flags)
        self.use_glass = enabled
        self.prepared = False
        self.applied = False
        self.effect_id = None
        self.glass: ModuleType | None = None
        self.setObjectName("syscatGlassWindow")
        if enabled:
            try:
                import pyqt_liquidglass as glass

                self.glass = glass
                # The upstream prepare helper calls show() internally. Do not
                # expose a partially constructed subclass or create its panel
                # before its focus attributes and layout are configured.
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
                self.setStyleSheet(
                    "QWidget#syscatGlassWindow { background: transparent; }"
                )
                self.prepared = True
            except Exception:
                log.exception("Glass preparation failed")
        if not self.prepared:
            self.use_solid_background()

    def use_solid_background(self):
        self.setAutoFillBackground(True)
        self.setStyleSheet("QWidget#syscatGlassWindow { background: palette(window); }")

    def showEvent(self, event):
        super().showEvent(event)
        if self.prepared:
            QTimer.singleShot(0, self, self.apply_glass)

    def apply_glass(self):
        if not self.isVisible() or not self.prepared or self.glass is None:
            return
        if not self.applied:
            try:
                view = objc.objc_object(c_void_p=int(self.winId()))  # pyright: ignore[reportAttributeAccessIssue]
                window = view.window()
                if (
                    window is not None
                    and self.windowFlags() & Qt.WindowType.FramelessWindowHint
                ):
                    window.setHasShadow_(False)
                result = self.glass.apply_glass_to_window(
                    self, options=self.glass.GlassOptions(corner_radius=24.0)
                )
                if result is None or result is False:
                    raise RuntimeError("Native glass unavailable")
                self.effect_id = result
                self.applied = True
            except Exception:
                log.exception("Glass application failed")
                self.prepared = False
                self.use_solid_background()
                return
        self.sync_glass_geometry()

    def sync_glass_geometry(self):
        if not self.applied or not self.isVisible():
            return
        # Upstream exposes the installed NSView as _glass_view. The explicit
        # frame sync is a compatibility workaround for mismatched Qt panels.
        effect = getattr(self, "_glass_view", None)
        if effect is None:
            return
        try:
            root = objc.objc_object(c_void_p=int(self.winId()))  # pyright: ignore[reportAttributeAccessIssue]
            parent = effect.superview()
            if parent is None or root.window() != effect.window():
                log.warning("Glass view detached from its Qt window")
                return
            frame = root.convertRect_toView_(root.bounds(), parent)
            effect.setFrame_(frame)
        except Exception:
            log.exception("Glass geometry sync failed")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.applied:
            QTimer.singleShot(0, self, self.sync_glass_geometry)

    def release_glass(self):
        if self.effect_id is not None and self.glass is not None:
            try:
                self.glass.remove_glass_effect(self.effect_id)
            except Exception:
                log.exception("Glass cleanup failed")
            self.effect_id = None
            self.applied = False

    def closeEvent(self, event):
        self.release_glass()
        super().closeEvent(event)
