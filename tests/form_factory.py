from pathlib import Path

import pymupdf


def _widget(
    page: pymupdf.Page,
    name: str,
    kind: int,
    rect: tuple[float, float, float, float],
    *,
    flags: int = 0,
    options: tuple[str, ...] = (),
) -> int:
    widget = pymupdf.Widget()
    widget.field_name = name
    widget.field_type = kind
    widget.rect = pymupdf.Rect(rect)
    widget.field_flags = flags
    widget.border_width = 1
    widget.border_color = (0.45, 0.48, 0.52)
    widget.choice_values = list(options)
    return int(page.add_widget(widget).xref)


def _radio_group(page: pymupdf.Page) -> None:
    pdf = page.parent
    for index, label in enumerate(("First", "Second", "Third")):
        x = 40 + 130 * index
        page.insert_text((x + 25, 365), label)
        radio = pymupdf.Widget()
        radio.field_type = pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON
        radio.field_name = "Pick one"
        radio.field_value = label
        radio.rect = pymupdf.Rect(x, 350, x + 20, 370)
        xref = page.add_widget(radio).xref
        pdf.xref_set_key(xref, "AS", "/Off")
    _, parent = pdf.xref_get_key(xref, "Parent")
    pdf.xref_set_key(int(parent.split()[0]), "V", "/Off")


def build_form_pdf(path: Path, *, rotation: int = 0) -> None:
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=480, height=580)
        text = pymupdf.PDF_WIDGET_TYPE_TEXT
        page.insert_text((40, 40), "Sample form", fontsize=20)
        for y, name, height, flags in (
            (65, "Single line", 25, 0),
            (125, "Multiple lines", 70, pymupdf.PDF_TX_FIELD_IS_MULTILINE),
            (230, "Five characters", 25, 0),
            (290, "Read-only text", 25, pymupdf.PDF_FIELD_IS_READ_ONLY),
        ):
            page.insert_text((40, y), name)
            xref = _widget(
                page, name, text, (40, y + 6, 440, y + 6 + height), flags=flags
            )
            if y == 230:
                _, parent = pdf.xref_get_key(xref, "Parent")
                pdf.xref_set_key(int(parent.split()[0]), "MaxLen", "5")
        _radio_group(page)
        page.insert_text((65, 409), "Check box")
        _widget(page, "Check box", pymupdf.PDF_WIDGET_TYPE_CHECKBOX, (40, 394, 60, 414))
        page.insert_text((40, 445), "List")
        _widget(
            page,
            "List",
            pymupdf.PDF_WIDGET_TYPE_LISTBOX,
            (40, 452, 440, 530),
            options=("Alpha", "Beta", "Gamma"),
        )
        page.set_rotation(rotation)
        _choice_page(pdf.new_page(width=480, height=580))
        pdf.save(path, garbage=3, deflate=True)


def _choice_page(page: pymupdf.Page) -> None:
    page.insert_text((40, 40), "Rotated page", fontsize=20)
    for y, name, flags in (
        (75, "Choose an option", 0),
        (145, "Choose or type", pymupdf.PDF_CH_FIELD_IS_EDIT),
    ):
        page.insert_text((40, y), name)
        _widget(
            page,
            name,
            pymupdf.PDF_WIDGET_TYPE_COMBOBOX,
            (40, y + 6, 440, y + 34),
            flags=flags,
            options=("One", "Two", "Three"),
        )
    page.insert_text((40, 220), "Signature field")
    _widget(page, "Signature", pymupdf.PDF_WIDGET_TYPE_SIGNATURE, (40, 226, 440, 270))
    page.set_rotation(90)
