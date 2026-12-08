from collections.abc import Sequence
from datetime import datetime
from math import ceil

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from history.statistics import intervals, usable_pair
from history.store import Sample
from ui.styles import DARK, Theme


class TelemetryChart(QWidget):
    def __init__(
        self,
        title: str,
        series: tuple[tuple[str, str, str], ...] = (),
        unit: str = "",
    ):
        super().__init__(objectName="chartArea")
        self.title = title
        self.series = series
        self.unit = unit
        self.samples: Sequence[Sample] = ()
        self.start, self.end = 0.0, 1.0
        self.theme = DARK
        self.setAccessibleName(title)
        self.setMinimumHeight(170 if series else 105)

    def set_samples(self, samples: Sequence[Sample], start: float, end: float) -> None:
        self.samples, self.start, self.end = samples, start, end
        self.update()

    def set_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.update()

    def x_for(self, timestamp: float, area: QRectF) -> float:
        return area.left() + area.width() * (timestamp - self.start) / (self.end - self.start)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(self.theme.text))
        heading = painter.font()
        heading.setBold(True)
        painter.setFont(heading)
        painter.drawText(QRectF(9, 1, self.width() - 18, 21), Qt.AlignmentFlag.AlignVCenter, self.title)
        heading.setBold(False)
        painter.setFont(heading)

        area = QRectF(60, 34, self.width() - 83, self.height() - 77)
        if not self.series:
            area.setHeight(20)
        if self.series:
            self.paint_lines(painter, area)
        else:
            self.paint_activity(painter, area)

        painter.setPen(QColor(self.theme.muted))
        extent = self.end - self.start
        time_format = "%d %b" if extent >= 86400 else "%H:%M"
        for fraction, align in (
            (0, Qt.AlignmentFlag.AlignLeft),
            (0.5, Qt.AlignmentFlag.AlignHCenter),
            (1, Qt.AlignmentFlag.AlignRight),
        ):
            label = datetime.fromtimestamp(self.start + extent * fraction).strftime(time_format)
            painter.drawText(
                QRectF(area.left(), area.bottom() + 4, area.width(), 17), align, label
            )

    def paint_lines(self, painter: QPainter, area: QRectF) -> None:
        visible = [
            value
            for sample in self.samples
            if self.start <= sample.timestamp <= self.end
            for field, _caption, _color in self.series
            if (value := getattr(sample, field)) is not None
        ]
        if self.unit == "%":
            low, high = 0, 100
        elif self.unit == "W":
            low, high = 0, max(10, ceil(max(visible, default=0) / 10) * 10)
        else:
            low, high = min(visible, default=0) - 2, max(visible, default=30) + 2

        for fraction in (0, 0.5, 1):
            y = area.bottom() - fraction * area.height()
            painter.setPen(QColor(self.theme.border))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(
                QRectF(1, y - 8, area.left() - 6, 16),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{low + fraction * (high - low):.0f} {self.unit}",
            )

        painter.save()
        painter.setClipRect(area.adjusted(-2, -2, 2, 2))
        for field, _caption, color in self.series:
            path = QPainterPath()
            starts = []
            previous = None
            for sample in self.samples:
                value = getattr(sample, field)
                if value is None:
                    previous = None
                    continue
                point = QPointF(
                    self.x_for(sample.timestamp, area),
                    area.bottom() - area.height() * (value - low) / (high - low),
                )
                if previous is not None and usable_pair(previous, sample):
                    path.lineTo(point)
                else:
                    path.moveTo(point)
                    starts.append(point)
                previous = sample

            pen = QPen(QColor(getattr(self.theme, color)))
            pen.setWidthF(2)
            painter.setPen(pen)
            painter.drawPath(path)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setWidthF(4)
            painter.setPen(pen)
            for point in starts:
                painter.drawPoint(point)
        painter.restore()

        if not visible:
            self.paint_empty(painter, area)
        self.paint_legend(painter, [(caption, color) for _, caption, color in self.series])

    def paint_activity(self, painter: QPainter, area: QRectF) -> None:
        painter.setPen(QColor(self.theme.border))
        painter.drawRect(area)
        colors = {"charging": "teal", "discharging": "gold", "idle": "muted"}
        runs: list[tuple[float, float, str]] = []
        for interval in intervals(self.samples, self.start, self.end):
            mode = interval.mode()
            if mode is None:
                continue
            if runs and runs[-1][2] == mode and runs[-1][1] == interval.start:
                runs[-1] = runs[-1][0], interval.end, mode
            else:
                runs.append((interval.start, interval.end, mode))

        for start, end, mode in runs:
            left, right = self.x_for(start, area), self.x_for(end, area)
            painter.fillRect(
                QRectF(left, area.top() + 2, right - left, area.height() - 4),
                QColor(getattr(self.theme, colors[mode])),
            )

        if not runs:
            self.paint_empty(painter, area)
        self.paint_legend(painter, [(name.title(), color) for name, color in colors.items()])

    def paint_legend(self, painter: QPainter, entries: list[tuple[str, str]]) -> None:
        x = 9
        y = self.height() - 13
        for label, color in entries:
            painter.fillRect(QRectF(x, y - 7, 7, 7), QColor(getattr(self.theme, color)))
            painter.setPen(QColor(self.theme.muted))
            painter.drawText(QPointF(x + 13, y), label)
            x += 24 + painter.fontMetrics().horizontalAdvance(label)

    def paint_empty(self, painter: QPainter, area: QRectF) -> None:
        painter.setPen(QColor(self.theme.muted))
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "No observations")
