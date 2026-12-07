"""Implémentations concrètes des ports applicatifs."""
import logging
import mimetypes
import secrets
from pathlib import Path

from sqlalchemy.orm import Session

from app.application.interfaces import services as ports
from app.core import security
from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationFailedError

logger = logging.getLogger("darmate.mail")

# Signatures (magic bytes) pour ne pas se fier au seul type MIME déclaré.
_MAGIC = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
    "application/pdf": (b"%PDF-",),
}


class SqlUnitOfWork(ports.UnitOfWork):
    def __init__(self, session: Session) -> None:
        self.s = session

    def commit(self) -> None:
        self.s.commit()

    def rollback(self) -> None:
        self.s.rollback()


class Argon2PasswordHasher(ports.PasswordHasher):
    def hash(self, password): return security.hash_password(password)
    def verify(self, password, password_hash): return security.verify_password(password, password_hash)


class JwtTokenService(ports.TokenService):
    def create_access_token(self, user_id, roles): return security.create_access_token(user_id, roles)
    def new_opaque_token(self): return security.new_opaque_token()
    def hash_token(self, raw): return security.hash_token(raw)


def _validate_upload(file: ports.UploadedFile, allowed_mimes: dict[str, str], max_bytes: int) -> str:
    """Valide taille, MIME, extension et magic bytes ; retourne l'extension autorisée."""
    if len(file.data) == 0:
        raise ValidationFailedError("Le fichier est vide.")
    if len(file.data) > max_bytes:
        raise ValidationFailedError(f"Fichier trop volumineux (maximum {max_bytes // (1024 * 1024)} Mo).")
    mime = file.content_type
    ext = allowed_mimes.get(mime)
    if ext is None:
        raise ValidationFailedError("Type de fichier non autorisé.")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (ext, ".jpeg" if ext == ".jpg" else ext):
        raise ValidationFailedError("L'extension du fichier ne correspond pas à son type.")
    magic = _MAGIC.get(mime)
    if magic and not any(file.data.startswith(m) for m in magic):
        raise ValidationFailedError("Le contenu du fichier ne correspond pas à son type.")
    if mime == "image/webp" and file.data[8:12] != b"WEBP":
        raise ValidationFailedError("Le contenu du fichier ne correspond pas à son type.")
    return ext


def _build_relative_key(folder: str, ext: str, private: bool) -> str:
    return f"{'private' if private else 'public'}/{folder}/{secrets.token_hex(16)}{ext}"


def _clean_s3_key(path: str) -> str:
    clean = path.lstrip("/")
    if not clean or ".." in Path(clean).parts:
        raise NotFoundError("Fichier introuvable.")
    return clean


class LocalFileStorage(ports.FileStorage):
    """Stockage disque hors racine web. Les fichiers privés ne sont jamais exposés par URL statique."""

    def __init__(self, base_dir: str | None = None) -> None:
        self.base = Path(base_dir or settings.upload_dir).resolve()

    def save(self, folder, file, allowed_mimes, max_bytes, private):
        ext = _validate_upload(file, allowed_mimes, max_bytes)
        rel = _build_relative_key(folder, ext, private)
        target = self.base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(file.data)
        return rel

    def _resolve(self, path: str) -> Path:
        full = (self.base / path).resolve()
        if self.base not in full.parents:  # anti path-traversal
            raise NotFoundError("Fichier introuvable.")
        return full

    def read(self, path):
        full = self._resolve(path)
        if not full.is_file():
            raise NotFoundError("Fichier introuvable.")
        return full.read_bytes()

    def delete(self, path):
        try:
            self._resolve(path).unlink(missing_ok=True)
        except NotFoundError:
            pass


class S3FileStorage(ports.FileStorage):
    """Stockage objet sur Amazon S3 (privé par défaut ; photos servies via l'API)."""

    def __init__(self, bucket: str | None = None, region: str | None = None, client=None) -> None:
        self.bucket = bucket or settings.s3_bucket_name
        if not self.bucket:
            raise ValidationFailedError("S3_BUCKET_NAME n'est pas configuré.")
        if client is not None:
            self._s3 = client
        else:
            import boto3
            self._s3 = boto3.client("s3", region_name=region or settings.aws_region)

    def save(self, folder, file, allowed_mimes, max_bytes, private):
        ext = _validate_upload(file, allowed_mimes, max_bytes)
        key = _build_relative_key(folder, ext, private)
        self._s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=file.data,
            ContentType=file.content_type,
            ServerSideEncryption="AES256",
        )
        return key

    def read(self, path):
        key = _clean_s3_key(path)
        try:
            resp = self._s3.get_object(Bucket=self.bucket, Key=key)
            return resp["Body"].read()
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404", "NotFound") or isinstance(exc, FileNotFoundError):
                raise NotFoundError("Fichier introuvable.")
            raise

    def delete(self, path):
        try:
            key = _clean_s3_key(path)
            self._s3.delete_object(Bucket=self.bucket, Key=key)
        except NotFoundError:
            pass


class ConsoleEmailSender(ports.EmailSender):
    """Envoi simulé : journalise l'e-mail (remplacer par SES/SMTP en production)."""

    def send(self, to, subject, body):
        logger.warning("EMAIL à=%s sujet=%s\n%s", to, subject, body)


class SesEmailSender(ports.EmailSender):
    """Envoi d'e-mails transactionnels via Amazon SES."""

    def __init__(self, sender: str | None = None, region: str | None = None, client=None) -> None:
        self.sender = sender or settings.ses_sender_email
        if not self.sender:
            raise ValidationFailedError("SES_SENDER_EMAIL n'est pas configuré.")
        if client is not None:
            self._ses = client
        else:
            import boto3
            self._ses = boto3.client("ses", region_name=region or settings.aws_region)

    def send(self, to, subject, body):
        try:
            self._ses.send_email(
                Source=self.sender,
                Destination={"ToAddresses": [to]},
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
                },
            )
        except Exception:
            logger.exception("Échec d'envoi SES vers=%s", to)


def guess_mime(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"
