"""Envio de arquivos para um Volume do Unity Catalog pela Files API (databricks-sdk)."""

from __future__ import annotations

import io
import logging

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

log = logging.getLogger(__name__)


class VolumeWriter:
    def __init__(self, client: WorkspaceClient, root: str):
        self.client = client
        self.root = root.rstrip("/")
        self._listing: dict[str, set[str]] = {}

    def existing(self, directory: str) -> set[str]:
        """Nomes de arquivo já presentes em <root>/<directory> (vazio se a pasta não existe)."""
        if directory not in self._listing:
            try:
                entries = self.client.files.list_directory_contents(f"{self.root}/{directory}")
                self._listing[directory] = {e.name for e in entries if e.name and not e.is_directory}
            except NotFound:
                self._listing[directory] = set()
        return self._listing[directory]

    def write(self, relative_path: str, data: bytes) -> None:
        directory, _, name = relative_path.rpartition("/")
        self.client.files.create_directory(f"{self.root}/{directory}")
        self.client.files.upload(f"{self.root}/{relative_path}", io.BytesIO(data), overwrite=False)
        self.existing(directory).add(name)
