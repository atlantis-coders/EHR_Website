"""Patient photo upload: check, store and delete.

File:   backend/photos.py
"""

import os
import secrets

from flask import current_app


def image_type(data):
    """Find the real type from the first bytes, not from the file name."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_photo(upload):
    """Return (filename, error). With no file selected, both are None."""
    if not upload or not upload.filename:
        return None, None
    limit = current_app.config["MAX_PHOTO_BYTES"]
    data = upload.read(limit + 1)
    if len(data) > limit:
        return None, "The photo is larger than 5 MB."
    kind = image_type(data)
    if kind is None:
        return None, "The photo must be a JPG, PNG, GIF or WEBP image."
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    filename = f"{secrets.token_hex(16)}.{kind}"
    with open(os.path.join(folder, filename), "wb") as out:
        out.write(data)
    return filename, None


def delete_photo(filename):
    if filename:
        try:
            os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
        except OSError:
            pass