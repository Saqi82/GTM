"""CSV, text, and image exports for bilti and application data."""

import csv
import io
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

from brand import APP_NAME, TAGLINE
from db import execute
from services import bilti_service, settings_service
from strings_ur import (
    DETAIL_ADVANCE,
    DETAIL_BILTI_NO,
    DETAIL_DATE,
    DETAIL_GOODS,
    DETAIL_KIRAYA,
    DETAIL_PARTY_BAQI,
    DETAIL_ROUTE,
    DETAIL_TITLE,
    DETAIL_VEHICLE,
    DETAIL_WEIGHT,
    LIST_ROUTE_ARROW,
)
from ui.format import format_date, format_money

_CSV_COLUMNS = (
    "record_type",
    "id",
    "bilti_id",
    "bilti_no",
    "date",
    "vehicle_no",
    "goods",
    "from_stop",
    "to_stop",
    "weight_ton",
    "broker_id",
    "broker_name",
    "kiraya",
    "advance",
    "commission",
    "gari_milega",
    "party_baqaya",
    "gari_baqaya",
    "adda_cash",
    "bilti_note",
    "bilti_deleted",
    "payment_amount",
    "payment_direction",
    "payment_note",
    "broker_phone",
    "broker_is_own",
    "vehicle_owner",
    "vehicle_driver",
    "vehicle_mobile",
    "setting_key",
    "setting_value",
    "audit_entity",
    "audit_entity_id",
    "audit_action",
    "audit_old_value",
    "audit_new_value",
    "audit_time",
)


def build_all_data_csv(con) -> bytes:
    """Export all operational records while excluding the stored PIN hash."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=_CSV_COLUMNS)
    writer.writeheader()

    bilti_ids = [
        row["id"]
        for row in execute(con, "SELECT id FROM bilti ORDER BY id", context="CSV ڈیٹا پڑھنا")
    ]
    for bilti_id in bilti_ids:
        row = bilti_service.get_bilti(con, bilti_id)
        writer.writerow(
            {
                "record_type": "bilti",
                "id": row["id"],
                "bilti_no": row["bilti_no"],
                "date": row["date"],
                "vehicle_no": row["vehicle_no"],
                "goods": row["goods"],
                "from_stop": row["from_stop"],
                "to_stop": row["to_stop"],
                "weight_ton": row["weight_ton"],
                "broker_id": row["broker_id"],
                "broker_name": row["broker_name"],
                "kiraya": row["kiraya"],
                "advance": row["advance"],
                "commission": row["commission"],
                "gari_milega": row["gari_milega"],
                "party_baqaya": row["party_baqaya"],
                "gari_baqaya": row["gari_baqaya"],
                "adda_cash": row["adda_cash"],
                "bilti_note": row["note"],
                "bilti_deleted": row["deleted"],
            }
        )

    for row in execute(con,
        "SELECT p.*, b.bilti_no FROM payment p "
        "JOIN bilti b ON b.id=p.bilti_id ORDER BY p.id",
        context="CSV ادائیگیوں کا ڈیٹا پڑھنا"
    ):
        writer.writerow(
            {
                "record_type": "payment",
                "id": row["id"],
                "bilti_id": row["bilti_id"],
                "bilti_no": row["bilti_no"],
                "payment_amount": row["amount"],
                "payment_direction": row["direction"],
                "date": row["date"],
                "payment_note": row["note"],
            }
        )

    for row in execute(con, "SELECT * FROM broker ORDER BY id", context="CSV بروکر ڈیٹا پڑھنا"):
        writer.writerow(
            {
                "record_type": "broker",
                "id": row["id"],
                "broker_name": row["name"],
                "broker_phone": row["phone"],
                "broker_is_own": row["is_own"],
            }
        )

    for row in execute(con, "SELECT * FROM vehicle ORDER BY id", context="CSV گاڑی ڈیٹا پڑھنا"):
        writer.writerow(
            {
                "record_type": "vehicle",
                "id": row["id"],
                "vehicle_no": row["number"],
                "vehicle_owner": row["owner_name"],
                "vehicle_driver": row["driver_name"],
                "vehicle_mobile": row["mobile"],
            }
        )

    for row in execute(con,
        "SELECT * FROM settings WHERE key<>? ORDER BY key",
        (settings_service.PIN_KEY,),
        "CSV ترتیبات کا ڈیٹا پڑھنا",
    ):
        writer.writerow(
            {
                "record_type": "setting",
                "setting_key": row["key"],
                "setting_value": row["value"],
            }
        )

    for row in execute(con, "SELECT * FROM audit_log ORDER BY id", context="CSV تاریخ کا ڈیٹا پڑھنا"):
        writer.writerow(
            {
                "record_type": "audit",
                "id": row["id"],
                "audit_entity": row["entity"],
                "audit_entity_id": row["entity_id"],
                "audit_action": row["action"],
                "audit_old_value": row["old_value"],
                "audit_new_value": row["new_value"],
                "audit_time": row["time"],
            }
        )

    return output.getvalue().encode("utf-8-sig")


def bilti_share_text(bilti: dict) -> str:
    route = (
        f"{bilti.get('from_stop') or ''} {LIST_ROUTE_ARROW} "
        f"{bilti.get('to_stop') or ''}"
    ).strip()
    weight = f"{bilti['weight_ton']:g}"
    return "\n".join(
        (
            APP_NAME,
            f"{DETAIL_BILTI_NO}: {bilti['bilti_no']}",
            f"{DETAIL_DATE}: {format_date(bilti['date'])}",
            f"{DETAIL_VEHICLE}: {bilti.get('vehicle_no') or ''}",
            f"{DETAIL_GOODS}: {bilti.get('goods') or ''}",
            f"{DETAIL_ROUTE}: {route}",
            f"{DETAIL_WEIGHT}: {weight}",
            f"{DETAIL_KIRAYA}: {format_money(bilti['kiraya'])}",
            f"{DETAIL_ADVANCE}: {format_money(bilti['advance'])}",
            f"{DETAIL_PARTY_BAQI}: {format_money(bilti['party_baqaya'])}",
            TAGLINE,
        )
    )


def _shaped_rtl(text: str) -> str:
    return get_display(arabic_reshaper.reshape(text))


def _wrap_rtl(text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and font.getlength(_shaped_rtl(candidate)) > width:
            lines.append(_shaped_rtl(current))
            current = ""
        if not current and font.getlength(_shaped_rtl(word)) > width:
            part = ""
            for character in word:
                if part and font.getlength(_shaped_rtl(part + character)) > width:
                    lines.append(_shaped_rtl(part))
                    part = character
                else:
                    part += character
            current = part
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(_shaped_rtl(current))
    return lines


def bilti_image_png(bilti: dict) -> bytes:
    """Render a bilti PNG using explicit Urdu reshaping and bidirectional layout."""
    font_path = (
        Path(__file__).resolve().parents[1]
        / "assets"
        / "fonts"
        / "NotoSansArabic[wdth,wght].ttf"
    )
    title_font = ImageFont.truetype(
        str(font_path), 52, layout_engine=ImageFont.Layout.BASIC
    )
    body_font = ImageFont.truetype(
        str(font_path), 42, layout_engine=ImageFont.Layout.BASIC
    )
    small_font = ImageFont.truetype(
        str(font_path), 34, layout_engine=ImageFont.Layout.BASIC
    )

    width = 1080
    text_width = width - 144
    route = (
        f"{bilti.get('from_stop') or ''} {LIST_ROUTE_ARROW} "
        f"{bilti.get('to_stop') or ''}"
    ).strip()
    rows = (
        (DETAIL_BILTI_NO, str(bilti["bilti_no"])),
        (DETAIL_DATE, format_date(bilti["date"])),
        (DETAIL_VEHICLE, bilti.get("vehicle_no") or ""),
        (DETAIL_GOODS, bilti.get("goods") or ""),
        (DETAIL_ROUTE, route),
        (DETAIL_WEIGHT, f"{bilti['weight_ton']:g}"),
        (DETAIL_KIRAYA, format_money(bilti["kiraya"])),
        (DETAIL_ADVANCE, format_money(bilti["advance"])),
        (DETAIL_PARTY_BAQI, format_money(bilti["party_baqaya"])),
    )
    wrapped_rows = [
        _wrap_rtl(f"{label}: {value}", small_font, text_width)
        for label, value in rows
    ]
    height = max(1440, 300 + sum(len(lines) * 52 + 30 for lines in wrapped_rows) + 160)
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 18), fill="#1B6B3A")
    draw.text((width // 2, 72), APP_NAME, fill="#1B6B3A", font=title_font, anchor="mt")
    draw.text(
        (width - 72, 196),
        _shaped_rtl(DETAIL_TITLE),
        fill="#173B27",
        font=body_font,
        anchor="ra",
    )

    y = 300
    for lines in wrapped_rows:
        for line in lines:
            draw.text(
                (width - 72, y),
                line,
                fill="#202820",
                font=small_font,
                anchor="ra",
            )
            y += 52
        draw.line((72, y + 4, width - 72, y + 4), fill="#E4ECE6", width=2)
        y += 30

    draw.rectangle((0, height - 122, width, height), fill="#1B6B3A")
    draw.text(
        (width // 2, height - 64),
        TAGLINE,
        fill="#ffffff",
        font=small_font,
        anchor="mm",
    )
    result = io.BytesIO()
    image.save(result, format="PNG")
    return result.getvalue()
