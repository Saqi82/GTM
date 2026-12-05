import csv
import io

from PIL import Image

from conftest import mk
from services import bilti_service, export_service, settings_service
from brand import APP_NAME, TAGLINE
from strings_ur import DETAIL_WEIGHT


def test_all_data_csv_has_bom_and_exports_records_without_pin_hash(con, own):
    bilti_data = mk(18, goods="کپاس", broker=own)
    bilti_data["note"] = "خاص نوٹ"
    bilti_id = bilti_service.create_bilti(
        con,
        bilti_data,
    )
    bilti_service.add_payment(con, bilti_id, 1000, "from_party", "2023-07-19")
    settings_service.set_pin(con, "1234")

    data = export_service.build_all_data_csv(con)
    assert data.startswith(b"\xef\xbb\xbf")
    text = data.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))

    assert any(row["record_type"] == "bilti" and row["goods"] == "کپاس" for row in rows)
    bilti_row = next(row for row in rows if row["record_type"] == "bilti")
    assert bilti_row["bilti_note"] == "خاص نوٹ"
    assert bilti_row["bilti_deleted"] == "0"
    assert any(
        row["record_type"] == "payment"
        and row["payment_amount"] == "1000"
        and row["bilti_id"] == str(bilti_id)
        for row in rows
    )
    assert any(row["record_type"] == "broker" for row in rows)
    assert "app_pin" not in text
    assert "pbkdf2_sha256" not in text


def test_bilty_share_text_contains_required_header_fields_and_footer(con, own):
    bilti_id = bilti_service.create_bilti(con, mk(18, broker=own))
    bilti = bilti_service.get_bilti(con, bilti_id)

    text = export_service.bilti_share_text(bilti)

    assert text.startswith(APP_NAME)
    assert f"{DETAIL_WEIGHT}: 25" in text
    assert "18" in text
    assert "18.07.23" in text
    assert "Faisalabad → Karachi" in text
    assert "61,000" in text
    assert "51,000" in text
    assert "10,000" in text
    assert text.endswith(TAGLINE)


def test_bilty_image_is_png_with_expected_dimensions(con, own):
    bilti_id = bilti_service.create_bilti(con, mk(18, broker=own))
    bilti = bilti_service.get_bilti(con, bilti_id)

    image_bytes = export_service.bilti_image_png(bilti)

    with Image.open(io.BytesIO(image_bytes)) as image:
        assert image.format == "PNG"
        assert image.size == (1080, 1440)


def test_bilty_image_grows_to_fit_long_goods_text(con, own):
    bilti_id = bilti_service.create_bilti(
        con,
        mk(18, goods=("اردو " * 120), broker=own),
    )
    bilti = bilti_service.get_bilti(con, bilti_id)

    image_bytes = export_service.bilti_image_png(bilti)

    with Image.open(io.BytesIO(image_bytes)) as image:
        assert image.width == 1080
        assert image.height > 1440
