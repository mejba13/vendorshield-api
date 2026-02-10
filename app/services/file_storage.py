"""File storage service for handling document uploads in VendorShield AI."""
import os
import uuid
import aiofiles
from pathlib import Path
from typing import Optional

from fastapi import UploadFile, HTTPException

from app.config import settings


class FileStorageService:
    """File storage service - local for dev, S3 for production.

    Handles secure file uploads with validation for extension, size,
    and organised sub-directory storage (documents, evidence, logos).
    """

    UPLOAD_DIR: str = getattr(settings, "UPLOAD_DIR", "uploads")
    MAX_FILE_SIZE: int = getattr(settings, "MAX_FILE_SIZE", 50 * 1024 * 1024)  # 50 MB
    ALLOWED_EXTENSIONS: set = {
        ".pdf", ".doc", ".docx", ".xlsx", ".csv",
        ".png", ".jpg", ".jpeg", ".txt",
    }

    def __init__(self) -> None:
        """Create the required upload sub-directories if they do not exist."""
        for subdir in ("documents", "evidence", "logos"):
            os.makedirs(os.path.join(self.UPLOAD_DIR, subdir), exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def save_file(
        self,
        file: UploadFile,
        category: str = "documents",
    ) -> dict:
        """Save an uploaded file to the local storage directory.

        Parameters
        ----------
        file:
            The incoming ``UploadFile`` from FastAPI.
        category:
            Storage sub-directory. One of ``documents``, ``evidence``,
            or ``logos``.

        Returns
        -------
        dict
            Metadata about the saved file::

                {
                    "file_url": "uploads/documents/<uuid>_<name>",
                    "file_size": 12345,
                    "mime_type": "application/pdf",
                    "original_name": "report.pdf",
                }

        Raises
        ------
        HTTPException 400
            If the file extension is not allowed or the file exceeds the
            maximum permitted size.
        """
        # --- Validate extension ---
        original_name = file.filename or "unknown"
        _, ext = os.path.splitext(original_name)
        ext_lower = ext.lower()

        if ext_lower not in self.ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"File type '{ext_lower}' is not allowed. "
                    f"Permitted types: {', '.join(sorted(self.ALLOWED_EXTENSIONS))}"
                ),
            )

        # --- Read content and validate size ---
        content = await file.read()
        file_size = len(content)

        if file_size > self.MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"File size ({file_size} bytes) exceeds the maximum "
                    f"allowed size of {self.MAX_FILE_SIZE} bytes."
                ),
            )

        # --- Generate unique filename and persist ---
        unique_filename = f"{uuid.uuid4()}_{original_name}"
        category_dir = os.path.join(self.UPLOAD_DIR, category)
        os.makedirs(category_dir, exist_ok=True)
        file_path = os.path.join(category_dir, unique_filename)

        async with aiofiles.open(file_path, "wb") as out_file:
            await out_file.write(content)

        # Build a portable URL-style path (relative to project root)
        file_url = f"{self.UPLOAD_DIR}/{category}/{unique_filename}"

        return {
            "file_url": file_url,
            "file_size": file_size,
            "mime_type": file.content_type or "application/octet-stream",
            "original_name": original_name,
        }

    async def delete_file(self, file_url: str) -> bool:
        """Delete a previously saved file by its URL path.

        Parameters
        ----------
        file_url:
            The ``file_url`` value returned from :meth:`save_file`.

        Returns
        -------
        bool
            ``True`` if the file was found and deleted, ``False`` if the
            file did not exist on disk.
        """
        file_path = self._resolve_path(file_url)
        if file_path and os.path.isfile(file_path):
            os.remove(file_path)
            return True
        return False

    async def get_file_path(self, file_url: str) -> Optional[str]:
        """Resolve a file URL to an absolute filesystem path.

        Parameters
        ----------
        file_url:
            The ``file_url`` value returned from :meth:`save_file`.

        Returns
        -------
        Optional[str]
            The absolute path if the file exists, otherwise ``None``.
        """
        resolved = self._resolve_path(file_url)
        if resolved and os.path.isfile(resolved):
            return resolved
        return None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _resolve_path(self, file_url: str) -> Optional[str]:
        """Convert a file URL to a safe absolute path.

        Ensures the resolved path is still within ``UPLOAD_DIR`` to
        prevent directory-traversal attacks.
        """
        # Normalise and resolve
        abs_upload = os.path.realpath(self.UPLOAD_DIR)
        candidate = os.path.realpath(file_url)

        # Ensure the candidate is beneath the upload root
        if candidate.startswith(abs_upload):
            return candidate
        return None
