import io
import os
import re
import secrets
import warnings
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_DIMENSION = 6000
MAX_IMAGE_PIXELS = 24_000_000
ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
SAFE_FILENAME = re.compile(r"^[a-f0-9]{48}\.(?:jpg|png|webp)$")


class InvalidProfileImage(ValueError):
    """The uploaded bytes are not an acceptable still raster image."""


def upload_root(category: str = "profile") -> Path:
    if category not in {"profile", "post"}:
        raise ValueError("Invalid image storage category.")
    repository_root = Path(__file__).resolve().parents[2]
    configured_root = os.getenv("VIBLY_UPLOAD_DIR")
    root = Path(configured_root).expanduser() if configured_root else repository_root / "data" / "profile_uploads"
    if not root.is_absolute():
        root = repository_root / root
    if category == "post":
        root = root / "posts"
    return root.resolve()


def sanitize_image(raw: bytes) -> tuple[bytes, str, str]:
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise InvalidProfileImage("Image must be between 1 byte and 5 MB.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as probe:
                image_format = probe.format
                if image_format not in ALLOWED_FORMATS:
                    raise InvalidProfileImage("Upload a JPEG, PNG, or WebP image.")
                width, height = probe.size
                if (
                    width < 1
                    or height < 1
                    or width > MAX_IMAGE_DIMENSION
                    or height > MAX_IMAGE_DIMENSION
                    or width * height > MAX_IMAGE_PIXELS
                    or getattr(probe, "n_frames", 1) != 1
                ):
                    raise InvalidProfileImage("Image dimensions or animation are not supported.")
                probe.verify()

            with Image.open(io.BytesIO(raw)) as source:
                image = ImageOps.exif_transpose(source)
                image.load()
                if image_format == "JPEG":
                    clean = image.convert("RGB")
                elif image.mode not in {"RGB", "RGBA"}:
                    clean = image.convert("RGBA" if "transparency" in image.info else "RGB")
                else:
                    clean = image.copy()
                clean.info.clear()
                output = io.BytesIO()
                if image_format == "JPEG":
                    clean.save(output, format="JPEG", quality=88, optimize=True)
                    media_type = "image/jpeg"
                elif image_format == "PNG":
                    clean.save(output, format="PNG", optimize=True)
                    media_type = "image/png"
                else:
                    clean.save(output, format="WEBP", quality=88, method=4)
                    media_type = "image/webp"
                clean.close()
        sanitized = output.getvalue()
        if not sanitized or len(sanitized) > MAX_IMAGE_BYTES:
            raise InvalidProfileImage("Processed image exceeds the 5 MB limit.")
        return sanitized, ALLOWED_FORMATS[image_format], media_type
    except InvalidProfileImage:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise InvalidProfileImage("The uploaded image is malformed or too large to process.") from None


def store_image(contents: bytes, suffix: str, *, category: str = "profile") -> str:
    root = upload_root(category)
    root.mkdir(parents=True, exist_ok=True)
    for _ in range(3):
        filename = f"{secrets.token_hex(24)}{suffix}"
        destination = (root / filename).resolve()
        if destination.parent != root:
            raise OSError("Invalid upload destination.")
        try:
            with destination.open("xb") as target:
                target.write(contents)
            return filename
        except FileExistsError:
            continue
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    raise OSError("Could not allocate image storage.")


def resolve_stored_image(filename: str | None, *, category: str = "profile") -> Path | None:
    if not filename or not SAFE_FILENAME.fullmatch(filename):
        return None
    root = upload_root(category)
    path = (root / filename).resolve()
    if path.parent != root:
        return None
    return path


def remove_stored_image(filename: str | None, *, category: str = "profile") -> None:
    path = resolve_stored_image(filename, category=category)
    if path is None:
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # Keep a stale orphan rather than failing a profile update after commit.
        pass
