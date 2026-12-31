from PySide6.QtCore import QPauseAnimation, QPoint, QPropertyAnimation, QSequentialAnimationGroup, QSize
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

SPEED = 60
START_PAUSE_MS = 2000
END_PAUSE_MS = 1500


class Marquee(QWidget):
    def __init__(self, label: QLabel) -> None:
        super().__init__()
        self._label = label
        self._overflow = 0
        self._text = ""
        self._animation = None
        self.setProperty("dragRegion", True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        label.setParent(self)
        label.show()

    def sizeHint(self) -> QSize:
        return self._label.sizeHint()

    def minimumSizeHint(self) -> QSize:
        return QSize(0, self._label.sizeHint().height())

    def release(self) -> QLabel:
        self._stop()
        label, self._label = self._label, None
        label.setParent(None)
        return label

    def sync(self) -> None:
        if self._label is None:
            return
        hint = self._label.sizeHint()
        overflow = max(0, hint.width() - self.width())
        self._label.resize(max(hint.width(), self.width()), self.height())
        if overflow != self._overflow or self._label.text() != self._text:
            self._overflow, self._text = overflow, self._label.text()
            self._stop()
            self._start()
        self.updateGeometry()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.sync()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._start()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._stop()

    def _start(self) -> None:
        if self._animation is not None or not self._overflow or not self.isVisible():
            return
        group = QSequentialAnimationGroup(self)
        group.addAnimation(QPauseAnimation(START_PAUSE_MS))
        group.addAnimation(self._slide(0, -self._overflow))
        group.addAnimation(QPauseAnimation(END_PAUSE_MS))
        group.addAnimation(self._slide(-self._overflow, 0))
        group.setLoopCount(-1)
        group.start()
        self._animation = group

    def _slide(self, start: int, end: int) -> QPropertyAnimation:
        animation = QPropertyAnimation(self._label, b"pos")
        animation.setStartValue(QPoint(start, 0))
        animation.setEndValue(QPoint(end, 0))
        animation.setDuration(round(abs(end - start) / SPEED * 1000))
        return animation

    def _stop(self) -> None:
        if self._animation is not None:
            self._animation.stop()
            self._animation.deleteLater()
            self._animation = None
        if self._label is not None:
            self._label.move(0, 0)
