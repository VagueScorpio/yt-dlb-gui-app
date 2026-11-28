"""Batch download queue tab widget."""

from __future__ import annotations

import uuid
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from yt_dlp_gui.core.models import QueueItem, QueueItemStatus

_STATUS_COLORS_DARK: dict[QueueItemStatus, QColor] = {
    QueueItemStatus.QUEUED: QColor("#9ca3af"),
    QueueItemStatus.DOWNLOADING: QColor("#60a5fa"),
    QueueItemStatus.COMPLETED: QColor("#4ade80"),
    QueueItemStatus.FAILED: QColor("#f87171"),
    QueueItemStatus.STOPPED: QColor("#fbbf24"),
}

_STATUS_COLORS_LIGHT: dict[QueueItemStatus, QColor] = {
    QueueItemStatus.QUEUED: QColor("#4b5563"),
    QueueItemStatus.DOWNLOADING: QColor("#1d4ed8"),
    QueueItemStatus.COMPLETED: QColor("#15803d"),
    QueueItemStatus.FAILED: QColor("#b91c1c"),
    QueueItemStatus.STOPPED: QColor("#b45309"),
}


_MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MiB guard against accidentally picking binary/media files


class BatchQueuePanel(QWidget):
    """Multi-URL input, .txt file import, queue table, and concurrency controls."""

    start_queue_requested = Signal(list, int)  # list[QueueItem], concurrency
    stop_queue_requested = Signal()
    queue_changed = Signal()

    COL_URL = 0
    COL_TITLE = 1
    COL_STATUS = 2
    COL_PROGRESS = 3

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: dict[str, QueueItem] = {}
        self._row_by_id: dict[str, int] = {}
        self._theme: str = "dark"
        self._running: bool = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Multi-line URL input area
        input_label = QLabel("Paste URLs (1 URL per line) or import from a .txt file:")
        input_label.setObjectName("MutedLabel")
        root.addWidget(input_label)

        self.urls_input = QPlainTextEdit()
        self.urls_input.setPlaceholderText(
            "https://www.youtube.com/watch?v=...\n"
            "https://www.instagram.com/reel/...\n"
            "https://x.com/user/status/..."
        )
        self.urls_input.setFixedHeight(78)
        root.addWidget(self.urls_input)

        # Input action buttons
        input_actions = QHBoxLayout()
        input_actions.setSpacing(8)

        self.add_to_queue_btn = QPushButton("Add to Queue")
        self.add_to_queue_btn.clicked.connect(self.add_urls_from_input)
        input_actions.addWidget(self.add_to_queue_btn)

        self.import_txt_btn = QPushButton("Import from .txt File...")
        self.import_txt_btn.clicked.connect(self.import_from_txt)
        input_actions.addWidget(self.import_txt_btn)

        self.clear_input_btn = QPushButton("Clear Input")
        self.clear_input_btn.clicked.connect(self.urls_input.clear)
        input_actions.addWidget(self.clear_input_btn)

        input_actions.addStretch(1)

        input_actions.addWidget(QLabel("Simultaneous Downloads:"))
        self.concurrency_spin = QSpinBox()
        self.concurrency_spin.setRange(1, 3)
        self.concurrency_spin.setValue(2)
        self.concurrency_spin.setFixedWidth(64)
        self.concurrency_spin.setToolTip("Number of concurrent downloads (1 to 3).")
        input_actions.addWidget(self.concurrency_spin)

        root.addLayout(input_actions)

        # Queue status table
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["URL", "Detected Title", "Status", "Progress"])
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setMinimumHeight(140)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(self.COL_URL, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_TITLE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_STATUS, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_PROGRESS, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(self.COL_PROGRESS, 175)
        root.addWidget(self.table, 1)

        # Queue control bar
        controls = QHBoxLayout()
        controls.setSpacing(8)

        self.start_queue_btn = QPushButton("Start Queue")
        self.start_queue_btn.setObjectName("PrimaryButton")
        self.start_queue_btn.clicked.connect(self._on_start_clicked)
        controls.addWidget(self.start_queue_btn)

        self.stop_queue_btn = QPushButton("Stop Queue")
        self.stop_queue_btn.setObjectName("DangerButton")
        self.stop_queue_btn.setEnabled(False)
        self.stop_queue_btn.clicked.connect(self._on_stop_clicked)
        controls.addWidget(self.stop_queue_btn)

        self.retry_failed_btn = QPushButton("Retry Failed")
        self.retry_failed_btn.clicked.connect(self.retry_failed)
        controls.addWidget(self.retry_failed_btn)

        controls.addStretch(1)

        self.clear_completed_btn = QPushButton("Clear Completed")
        self.clear_completed_btn.clicked.connect(self.clear_completed)
        controls.addWidget(self.clear_completed_btn)

        self.clear_all_btn = QPushButton("Clear Queue")
        self.clear_all_btn.clicked.connect(self.clear_all)
        controls.addWidget(self.clear_all_btn)

        root.addLayout(controls)

    def _status_color(self, status: QueueItemStatus) -> QColor | None:
        palette = _STATUS_COLORS_LIGHT if self._theme == "light" else _STATUS_COLORS_DARK
        return palette.get(status)

    def set_theme(self, theme: str) -> None:
        self._theme = "light" if theme == "light" else "dark"
        for item_id, row in self._row_by_id.items():
            item = self._items.get(item_id)
            status_cell = self.table.item(row, self.COL_STATUS)
            if item is not None and status_cell is not None:
                color = self._status_color(item.status)
                if color is not None:
                    status_cell.setForeground(color)

    def add_urls(self, urls: list[str]) -> int:
        """Append valid non-empty URLs to the queue table. Returns count added."""
        added = 0
        for raw in urls:
            url = raw.strip().lstrip("\ufeff").strip()
            if not url or url.startswith("#"):
                continue
            item = QueueItem(id=uuid.uuid4().hex[:12], url=url)
            self._append_item(item)
            added += 1
        if added > 0:
            self.queue_changed.emit()
        return added

    def add_urls_from_input(self) -> int:
        lines = self.urls_input.toPlainText().splitlines()
        count = self.add_urls(lines)
        if count > 0:
            self.urls_input.clear()
        return count

    def import_from_txt(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import URLs from .txt File",
            str(Path.home()),
            "Text Files (*.txt);;All Files (*)",
        )
        if not file_path:
            return
        path_obj = Path(file_path)
        try:
            file_size = path_obj.stat().st_size
        except OSError as exc:
            QMessageBox.warning(self, "Import Failed", f"Could not inspect file:\n{exc}")
            return
        if file_size > _MAX_IMPORT_BYTES:
            QMessageBox.warning(
                self,
                "File Too Large",
                f"The selected file is {file_size / (1024 * 1024):.1f} MB "
                f"(limit: {_MAX_IMPORT_BYTES // (1024 * 1024)} MB).\n"
                "Please select a plain-text URL list (.txt).",
            )
            return
        try:
            content = path_obj.read_text(encoding="utf-8-sig", errors="ignore")
        except OSError as exc:
            QMessageBox.warning(self, "Import Failed", f"Could not read file:\n{exc}")
            return
        added = self.add_urls(content.splitlines())
        if added == 0:
            QMessageBox.information(
                self, "No URLs Found", "The selected file did not contain any URLs."
            )

    def _append_item(self, item: QueueItem) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self._items[item.id] = item
        self._row_by_id[item.id] = row

        url_cell = QTableWidgetItem(item.url)
        url_cell.setToolTip(item.url)
        self.table.setItem(row, self.COL_URL, url_cell)

        title_cell = QTableWidgetItem(item.title or "—")
        if item.title:
            title_cell.setToolTip(item.title)
        self.table.setItem(row, self.COL_TITLE, title_cell)

        status_cell = QTableWidgetItem(item.status.value)
        status_cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        color = self._status_color(item.status)
        if color is not None:
            status_cell.setForeground(color)
        self.table.setItem(row, self.COL_STATUS, status_cell)

        pbar = QProgressBar()
        pbar.setRange(0, 100)
        pbar.setValue(0)
        pbar.setFormat("Queued")
        self.table.setCellWidget(row, self.COL_PROGRESS, pbar)

    def update_item_status(
        self, item_id: str, status: QueueItemStatus, detail: str = ""
    ) -> None:
        item = self._items.get(item_id)
        row = self._row_by_id.get(item_id)
        if item is None or row is None:
            return
        item.status = status
        if detail:
            item.detail = detail
        status_cell = self.table.item(row, self.COL_STATUS)
        if status_cell is not None:
            status_cell.setText(status.value)
            status_cell.setToolTip(detail or status.value)
            color = self._status_color(status)
            if color is not None:
                status_cell.setForeground(color)

        pbar = self.table.cellWidget(row, self.COL_PROGRESS)
        if isinstance(pbar, QProgressBar):
            if status is QueueItemStatus.COMPLETED:
                item.progress = 100.0
                pbar.setValue(100)
                pbar.setFormat("100% - Done")
            elif status is QueueItemStatus.DOWNLOADING:
                item.progress = 0.0
                pbar.setValue(0)
                pbar.setFormat(detail[:26] if detail else "Downloading...")
            elif status is QueueItemStatus.FAILED:
                pbar.setFormat("Failed")
            elif status is QueueItemStatus.STOPPED:
                pbar.setFormat("Stopped")
            elif status is QueueItemStatus.QUEUED:
                item.progress = 0.0
                pbar.setValue(0)
                pbar.setFormat("Queued")

    def update_item_progress(self, item_id: str, percent: float, detail: str = "") -> None:
        item = self._items.get(item_id)
        row = self._row_by_id.get(item_id)
        if item is None or row is None:
            return
        pbar = self.table.cellWidget(row, self.COL_PROGRESS)
        if isinstance(pbar, QProgressBar):
            if percent >= 0:
                item.progress = percent
                pbar.setValue(round(percent))
                pbar.setFormat(f"{percent:.1f}%")
            elif detail:
                pbar.setFormat(detail[:26])
            if detail:
                pbar.setToolTip(detail)

    def update_item_title(self, item_id: str, title: str) -> None:
        item = self._items.get(item_id)
        row = self._row_by_id.get(item_id)
        if item is None or row is None:
            return
        item.title = title
        title_cell = self.table.item(row, self.COL_TITLE)
        if title_cell is not None:
            title_cell.setText(title)
            title_cell.setToolTip(title)

    def mark_items_queued(self, items: list[QueueItem], detail: str = "Queued") -> None:
        """Reset given items to QUEUED only after pre-flight start validation succeeds."""
        for item in items:
            self.update_item_status(item.id, QueueItemStatus.QUEUED, detail)

    def set_running(self, running: bool) -> None:
        self._running = running
        self.start_queue_btn.setEnabled(not running)
        self.stop_queue_btn.setEnabled(running)
        self.stop_queue_btn.setText("Stop Queue")
        self.retry_failed_btn.setEnabled(not running)
        self.clear_completed_btn.setEnabled(not running)
        self.clear_all_btn.setEnabled(not running)
        self.add_to_queue_btn.setEnabled(not running)
        self.import_txt_btn.setEnabled(not running)
        self.concurrency_spin.setEnabled(not running)

    def set_external_busy(self, busy: bool) -> None:
        """Disable queue start controls when a single download is active."""
        if self._running:
            return
        self.start_queue_btn.setEnabled(not busy)
        self.retry_failed_btn.setEnabled(not busy)

    def get_runnable_items(self) -> list[QueueItem]:
        """Return queued or stopped items in table order."""
        ordered: list[QueueItem] = []
        for item_id, _row in sorted(self._row_by_id.items(), key=lambda kv: kv[1]):
            item = self._items[item_id]
            if item.status in (QueueItemStatus.QUEUED, QueueItemStatus.STOPPED):
                ordered.append(item)
        return ordered

    def selected_or_first_url(self) -> str:
        """Return the currently selected row URL or the first queued URL for preview."""
        selected = self.table.selectedItems()
        if selected:
            row = selected[0].row()
            cell = self.table.item(row, self.COL_URL)
            if cell is not None and cell.text().strip():
                return cell.text().strip()
        if self.table.rowCount() > 0:
            cell = self.table.item(0, self.COL_URL)
            if cell is not None and cell.text().strip():
                return cell.text().strip()
        return ""

    def _on_start_clicked(self) -> None:
        if self._running:
            return
        # Auto-add any pasted URLs still sitting in the text box
        if self.urls_input.toPlainText().strip():
            self.add_urls_from_input()
        items = self.get_runnable_items()
        if not items:
            QMessageBox.information(
                self,
                "Queue Empty",
                "Add one or more URLs to the queue before starting.",
            )
            return
        self.start_queue_requested.emit(items, self.concurrency_spin.value())

    def _on_stop_clicked(self) -> None:
        self.stop_queue_btn.setEnabled(False)
        self.stop_queue_btn.setText("Stopping...")
        self.stop_queue_requested.emit()

    def retry_failed(self) -> None:
        if self._running:
            return
        failed_items: list[QueueItem] = []
        for item_id, _row in sorted(self._row_by_id.items(), key=lambda kv: kv[1]):
            item = self._items[item_id]
            if item.status in (QueueItemStatus.FAILED, QueueItemStatus.STOPPED):
                failed_items.append(item)
        if not failed_items:
            QMessageBox.information(
                self, "No Failed Items", "There are no failed or stopped items to retry."
            )
            return
        self.start_queue_requested.emit(failed_items, self.concurrency_spin.value())

    def clear_completed(self) -> None:
        if self._running:
            return
        completed_rows = sorted(
            (
                (row, item_id)
                for item_id, row in self._row_by_id.items()
                if self._items[item_id].status is QueueItemStatus.COMPLETED
            ),
            reverse=True,
        )
        for row, item_id in completed_rows:
            self.table.removeRow(row)
            self._items.pop(item_id, None)
            self._row_by_id.pop(item_id, None)

        # Re-index surviving rows in place without recreating widgets or clobbering status labels
        ordered_ids = [
            item_id
            for item_id, _old_row in sorted(self._row_by_id.items(), key=lambda kv: kv[1])
        ]
        self._row_by_id = {item_id: idx for idx, item_id in enumerate(ordered_ids)}
        if completed_rows:
            self.queue_changed.emit()

    def clear_all(self) -> None:
        if self._running:
            return
        had_items = bool(self._items)
        self.table.setRowCount(0)
        self._items.clear()
        self._row_by_id.clear()
        if had_items:
            self.queue_changed.emit()

    def total_items(self) -> int:
        return len(self._items)
