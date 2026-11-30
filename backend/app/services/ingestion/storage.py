"""Local file storage shared by the API and the Celery worker"""

import os
import re
from uuid import UUID

from app.core.config import settings

_SAFE_SUFFIX = re.compile(r"^\.[A-Za-z0-9]{1,8}$")


def storage_path_for(organization_id: UUID | str, document_id: UUID | str, filename: str) -> str:
    """
    Deterministic on-disk path for an uploaded document.

    The user-supplied filename is never used as a path component (it could contain
    "../"); only a sanitised extension is kept. Both the upload route and the
    reprocess route derive the same path from the same inputs.
    """
    suffix = os.path.splitext(os.path.basename(filename or ""))[1].lower()
    if not _SAFE_SUFFIX.match(suffix):
        suffix = ""
    return os.path.join(settings.UPLOAD_DIR, str(organization_id), f"{document_id}{suffix}")


def ensure_parent_dir(path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
