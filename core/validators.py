"""Validateurs de fichiers (taille, MIME réel par magic bytes, renommage UUID)."""

import mimetypes
import os
import uuid

from django.core.exceptions import ValidationError

MAX_AVATAR_BYTES = 5 * 1024 * 1024  # 5 Mo (PRD §2.5)
MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024  # 25 Mo (PRD §2.2)
MAX_STATUS_IMAGE_BYTES = 10 * 1024 * 1024  # 10 Mo (PRD §2.3)
MAX_STATUS_VIDEO_BYTES = 50 * 1024 * 1024  # 50 Mo (PRD §2.3)

AVATAR_MIMES = {"image/jpeg", "image/png"}
STATUS_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
STATUS_VIDEO_MIMES = {"video/mp4", "video/webm"}
ATTACHMENT_MIMES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/gif",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "audio/mpeg",
    "audio/ogg",
    "audio/mp4",
    "audio/x-m4a",
    "audio/webm",
    "audio/wav",
    "video/webm",
    "video/mp4",
}

FORBIDDEN_EXTENSIONS = {".html", ".htm", ".svg", ".js", ".exe", ".sh", ".bat", ".php", ".py"}


def detect_mime_from_header(uploaded_file) -> str:
    """Détecte le type MIME réel à partir des magic bytes du fichier."""
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(32)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        return "image/gif"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp"
    if header.startswith(b"%PDF-"):
        return "application/pdf"
    if header.startswith(b"OggS"):
        return "audio/ogg"
    if header.startswith(b"ID3") or header[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "audio/mpeg"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        ctype = (getattr(uploaded_file, "content_type", "") or "").lower()
        if ctype.startswith("audio/"):
            return "audio/webm"
        return "video/webm"
    if header.startswith(b"RIFF") and header[8:12] == b"WAVE":
        return "audio/wav"
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12]
        if brand.startswith(b"M4A"):
            return "audio/mp4"
        return "video/mp4"
    if header.startswith(b"PK\x03\x04"):
        ext = os.path.splitext(getattr(uploaded_file, "name", "") or "")[1].lower()
        if ext == ".docx":
            return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    # Repli sécurisé pour texte brut uniquement (vérifie absence d'octets nuls et de balises HTML/SVG)
    ext = os.path.splitext(getattr(uploaded_file, "name", "") or "")[1].lower()
    if ext == ".txt" and b"\x00" not in header:
        lower = header.lstrip().lower()
        if not lower.startswith((b"<html", b"<!doctype", b"<svg", b"<script")):
            return "text/plain"

    guessed, _ = mimetypes.guess_type(getattr(uploaded_file, "name", "") or "")
    content_type = getattr(uploaded_file, "content_type", "") or ""
    if content_type == "text/plain" and ext == ".txt" and b"\x00" not in header:
        return "text/plain"
    return guessed or content_type or "application/octet-stream"


def validate_uploaded_file(uploaded_file, *, allowed_mimes: set[str], max_bytes: int) -> tuple[str, str]:
    """Valide taille, extension interdite et MIME réel. Retourne (mime, safe_ext)."""
    filename = getattr(uploaded_file, "name", "") or ""
    ext = os.path.splitext(filename)[1].lower()
    if ext in FORBIDDEN_EXTENSIONS:
        raise ValidationError({"file": "Type de fichier interdit pour des raisons de sécurité."})

    size = getattr(uploaded_file, "size", None)
    if size is not None and size > max_bytes:
        max_mo = max_bytes // (1024 * 1024)
        raise ValidationError({"file": f"Fichier trop volumineux (maximum {max_mo} Mo)."})

    mime = detect_mime_from_header(uploaded_file)
    if mime not in allowed_mimes:
        raise ValidationError({"file": f"Format de fichier non autorisé ({mime})."})

    safe_ext = mimetypes.guess_extension(mime) or ext or ".bin"
    if safe_ext == ".jpe":
        safe_ext = ".jpg"
    return mime, safe_ext


def build_uuid_storage_path(folder: str, safe_ext: str) -> str:
    """Génère un chemin de stockage sécurisé renommé en UUID."""
    clean_ext = safe_ext if safe_ext.startswith(".") else f".{safe_ext}"
    return f"{folder.strip('/')}/{uuid.uuid4().hex}{clean_ext}"
