import io
from PIL import Image

MAX_BYTES = 1_500_000
MAX_DIM = 1200


def compress_image(data: bytes) -> tuple[bytes, str]:
    img = Image.open(io.BytesIO(data))

    if img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    if max(img.size) > MAX_DIM:
        img.thumbnail((MAX_DIM, MAX_DIM), Image.LANCZOS)

    for quality in (85, 75, 65, 55, 45, 35):
        buf = io.BytesIO()
        img.save(buf, format="WEBP", quality=quality, method=6)
        if buf.tell() <= MAX_BYTES:
            return buf.getvalue(), "image/webp"

    return buf.getvalue(), "image/webp"
