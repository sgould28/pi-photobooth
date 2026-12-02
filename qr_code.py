
from pathlib import Path
import qrcode


def generate_qr_code(download_url):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4
    )

    qr.add_data(download_url)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    return image.convert("RGB")


def save_qr_code(download_url, output_path):
    image = generate_qr_code(download_url)

    output_path = Path(output_path)
    image.save(output_path)

    return output_path
