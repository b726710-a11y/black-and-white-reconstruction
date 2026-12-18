"""Optional Qt creator tools. All operations go through sdk.packages."""

import json
from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QCompleter, QFileDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QPlainTextEdit,
    QPushButton, QSpinBox, QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from . import packages


def _spin(maximum, empty="Keep original"):
    item = QSpinBox()
    item.setRange(0, maximum)
    item.setSpecialValueText(empty)
    return item


class Editor(QMainWindow):
    """Inspect an explicit list of active packages. Every write uses a new path."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Offline package creator · SDK 1")
        QShortcut(QKeySequence.StandardKey.Quit,self,activated=self.close)
        self.resize(990, 720)
        self.source = None
        self.manifests = {}
        self.actions = {}
        self.packages = QListWidget()
        self.packages.setMinimumWidth(270)
        self.packages.currentItemChanged.connect(self._select)
        self.packages.itemChanged.connect(self._changed)
        self.tabs = QTabWidget()
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Open a package or create an independent project. Changes always use a new path.")
        self.output.setMinimumHeight(155)

        left, right = QWidget(), QWidget()
        library = QVBoxLayout(left)
        library.addWidget(QLabel("Check packages to activate them for preview or export."))
        library.addLayout(self._row(("Open folder", self._folder), ("Open ZIP", self._zip)))
        library.addWidget(self.packages)
        library.addLayout(self._row(("Validate", self._validate), ("Pack ZIP", self._pack), ("Install copy", self._install)))

        creator = QWidget()
        form = QFormLayout(creator)
        self.mode = QLabel()
        self.mode.setTextFormat(Qt.TextFormat.PlainText)
        self.identifier = QLineEdit()
        self.author = QLineEdit()
        self.license = QLineEdit()
        self.version = QLineEdit()
        self.state = _spin(2147483647)
        self.step = _spin(1000, "Default or unchanged")
        self.height = _spin(1000, "Original model")
        self.amount = _spin(100, "None or unchanged")
        self.provider = QLineEdit()
        self.provider.setPlaceholderText("Leave blank for an independent package")
        self.model = QLineEdit()
        self.model.setPlaceholderText("Optional external .gltf")
        form.addRow(self._row(("New package", self._new), ("Save to new folder", self._save)))
        form.addRow(self.mode)
        for label, field in (
            ("Package ID", self.identifier), ("Author", self.author), ("License", self.license),
            ("Version", self.version), ("State version", self.state), ("Patch provider", self.provider),
            ("Counter step", self.step), ("Triangle height", self.height), ("Reward amount", self.amount),
        ):
            form.addRow(label, field)
        model_row = self._row(("Browse", self._model))
        model_row.insertWidget(0, self.model, 1)
        form.addRow("Model", model_row)
        self.model.textChanged.connect(lambda text: self.height.setEnabled(self.model.isEnabled() and not text))

        inspect = QWidget()
        settings = QFormLayout(inspect)
        self.profile = QComboBox()
        self.profile.addItems(packages.PROFILES)
        self.object_id = QComboBox()
        self.object_id.addItems(["All objects", *packages.FIELDS])
        self.choices = QLineEdit()
        self.choices.setPlaceholderText("sample.counter.step=org.example.preferred")
        settings.addRow("Profile", self.profile)
        settings.addRow("Inspector", self.object_id)
        settings.addRow("Conflict choices", self.choices)
        hint = QLabel("Separate choices with commas. Clear a choice to reconsider it. "
                      "Uncheck a package to disable it. Export to a new folder and restart the client to apply changes.")
        hint.setWordWrap(True)
        settings.addRow(hint)
        settings.addRow(self._row(("Preview", self._preview), ("Export runtime", self._export)))
        self.tabs.addTab(creator, "Create or duplicate")
        self.tabs.addTab(inspect, "Preview and export")
        main = QVBoxLayout(right)
        main.addWidget(self.tabs)
        main.addWidget(self.output, 1)
        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)
        self._new()

    def _row(self, *buttons):
        row = QHBoxLayout()
        for label, action in buttons:
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, func=action: self._run(func))
            self.actions[label] = button
            row.addWidget(button)
        return row

    def _run(self, action):
        try:
            result = action()
            if result is not None:
                self.output.setPlainText(json.dumps(result, indent=2, ensure_ascii=False))
        except (ValueError, OSError) as exc:
            self.output.setPlainText(f"Could not complete the operation.\n{exc}")

    def _folder(self):
        path = QFileDialog.getExistingDirectory(self, "Open package folder")
        if path:
            return self.open_path(path)

    def _zip(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open package ZIP", "", "ZIP archives (*.zip)")
        if path:
            return self.open_path(path)

    def _model(self):
        path, _ = QFileDialog.getOpenFileName(self, "Use an inline-buffer model", "", "Geometry (*.gltf)")
        if path:
            self.model.setText(path)

    def _target(self, label, pattern="New directory (*)"):
        path, _ = QFileDialog.getSaveFileName(self, label, "", pattern,
                                             options=QFileDialog.Option.DontConfirmOverwrite)
        return path

    def _changed(self):
        self.output.clear()
        providers = sorted({data["id"] for data in self.manifests.values()})
        self.provider.setCompleter(QCompleter(providers, self.provider))
        candidates = [f"{oid}.{key}={pid}" for pid in providers for oid, keys in packages.FIELDS.items()
                      for key in (*keys, "*")]
        self.choices.setCompleter(QCompleter(candidates, self.choices))

    def open_path(self, path):
        path = str(Path(path).absolute())
        data = packages.validate(path)
        # Reopening refreshes the form and identity after a text editor change.
        for i in range(self.packages.count()):
            if self.packages.item(i).data(Qt.ItemDataRole.UserRole) == path:
                self.packages.takeItem(i)
                break
        self.manifests[path] = data
        item = QListWidgetItem(f"{data['id']}  {data['version']}\n{Path(path).name}")
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setCheckState(Qt.CheckState.Checked)
        item.setToolTip(path)
        self.packages.addItem(item)
        self.packages.setCurrentItem(item)
        self._changed()
        return data

    def _new(self):
        self.packages.setCurrentRow(-1)
        self._select(None)
        self.tabs.setCurrentIndex(0)
        self.output.clear()

    def _select(self, item):
        self.source = item.data(Qt.ItemDataRole.UserRole) if item else None
        data = self.manifests.get(self.source, {})
        changes = {c["id"]: c.get("fields") for c in data.get("changes", [])}
        self.mode.setText("Editing a copy of " + data["id"] if data else "New data package")
        self.identifier.setText(data.get("id", "org.example.counter"))
        self.author.setText(data.get("author", ""))
        self.license.setText(data.get("license", "LicenseRef-Unassigned"))
        self.version.setText(data.get("version", "1.0.0"))
        self.state.setValue(data.get("state_version", 1))
        self.state.setEnabled(bool(data))
        self.version.setEnabled(bool(data))
        self.provider.clear()
        self.provider.setEnabled(not data)
        counter = changes.get("sample.counter") or {}
        self.step.setValue(counter.get("step", 0))
        self.amount.setValue((changes.get("sample.reward") or {}).get("amount", 0))
        self.amount.setEnabled(not data or bool(changes.get("sample.reward")))
        self.model.clear()
        self.height.setValue(0)
        for widget in (self.step, self.height, self.model, self.actions["Browse"]):
            widget.setEnabled(not data or bool(counter))
        if data:
            self.output.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))

    def _selected(self):
        if not self.source:
            raise packages.PackageError("Select one source package first.")
        return self.source

    def _save(self):
        target = self._target("Create a new package directory")
        if not target:
            return
        kwargs = dict(package_id=self.identifier.text(), author=self.author.text(), license=self.license.text(),
                      step=self.step.value() or None, model=self.model.text() or None,
                      height=None if self.model.text() else (self.height.value() or None))
        if self.source:
            result = packages.duplicate(self.source, target, version=self.version.text(),
                                        state_version=self.state.value() or None, amount=self.amount.value() or None, **kwargs)
            # Keep the source in the list for rollback. Activate only the new copy.
            self.packages.currentItem().setCheckState(Qt.CheckState.Unchecked)
        else:
            result = packages.create(target, patch=self.provider.text() or None,
                                     reward=self.amount.value() or None, **kwargs)
        self.open_path(target)
        return result

    def _validate(self):
        return packages.validate(self._selected())

    def _pack(self):
        source = self._selected()
        dest = self._target("Create a new ZIP", "ZIP archives (*.zip)")
        if dest:
            return packages.pack(source, dest)

    def _install(self):
        source = self._selected()
        dest = self._target("Install to a new local directory")
        if dest:
            return packages.install(source, dest)

    def _plan(self):
        paths = []
        for i in range(self.packages.count()):
            item = self.packages.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                paths.append(item.data(Qt.ItemDataRole.UserRole))
        choices = {}
        if self.choices.text().strip():
            for pair in self.choices.text().split(","):
                key, sep, value = pair.strip().partition("=")
                if not key or not sep or not value or key in choices:
                    raise packages.PackageError("Use unique object.field=package entries.")
                choices[key] = value
        return dict(paths=paths, profile=self.profile.currentText(), choices=choices)

    def _preview(self):
        result = packages.resolve(**self._plan())
        if self.object_id.currentIndex():
            oid = self.object_id.currentText()
            if oid not in result["trace"]:
                raise packages.PackageError(f"No active package declares {oid}.")
            return result["trace"][oid]
        return result

    def _export(self):
        options = self._plan()
        target = self._target("Export to a new runtime directory")
        if target:
            return packages.export_runtime(dest=target, **options)


def run():
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = Editor()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
