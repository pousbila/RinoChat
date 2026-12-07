"""Génération de QR Codes SVG en mémoire (partage de profil @pseudo & 2FA TOTP)."""

import io

import qrcode
import qrcode.image.svg


def generate_qr_svg(data: str) -> str:
    """Retourne un SVG inline propre représentant le QR Code de `data`."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    factory = qrcode.image.svg.SvgPathImage
    img = qr.make_image(image_factory=factory)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode("utf-8")
