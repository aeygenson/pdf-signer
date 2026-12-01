"""Write editable OpenDocument text and spreadsheet packages."""

from io import BytesIO
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from .model import ExportContent, ImageBlock, Paragraph, TableBlock
from .text_clean import PARAGRAPH_LIMIT, clean_text
from .write_odf_xml import NAMESPACES, table_xml

ODF_MIME = "application/vnd.oasis.opendocument"


def _build_package(body: str, kind: str, images: list[tuple[str, str, bytes]]) -> bytes:
    mime = f"{ODF_MIME}.{kind}"
    entries = [
        ("/", mime),
        ("content.xml", "text/xml"),
        ("styles.xml", "text/xml"),
        ("meta.xml", "text/xml"),
    ]
    entries.extend((name, media) for name, media, _ in images)
    manifest = "".join(
        f"<manifest:file-entry manifest:full-path={quoteattr(name)} "
        f"manifest:media-type={quoteattr(media)}/>"
        for name, media in entries
    )
    with BytesIO() as output:
        with ZipFile(output, "w", ZIP_DEFLATED) as package:
            package.writestr("mimetype", mime, compress_type=ZIP_STORED)
            package.writestr(
                "META-INF/manifest.xml",
                '<manifest:manifest manifest:version="1.3" '
                'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0">'
                f"{manifest}</manifest:manifest>",
            )
            package.writestr(
                "content.xml",
                f"<office:document-content {NAMESPACES}><office:body>"
                f"<office:{kind}>{body}</office:{kind}>"
                "</office:body></office:document-content>",
            )
            for part in ("styles", "meta"):
                package.writestr(
                    f"{part}.xml", f"<office:document-{part} {NAMESPACES}/>"
                )
            for name, _, data in images:
                package.writestr(name, data)
        return output.getvalue()


def _image_xml(block: ImageBlock, name: str) -> str:
    return (
        '<text:p><draw:frame text:anchor-type="as-char" '
        f'svg:width="{block.width_pt:.2f}pt" svg:height="{block.height_pt:.2f}pt">'
        f'<draw:image xlink:href={quoteattr(name)} xlink:type="simple" '
        'xlink:show="embed" xlink:actuate="onLoad"/></draw:frame></text:p>'
    )


def build_odt(content: ExportContent) -> bytes:
    """Build a Writer package with paragraphs, images, and tables."""
    body = []
    images: list[tuple[str, str, bytes]] = []
    table_number = 0
    for page in content.pages:
        for block in page.blocks:
            if isinstance(block, Paragraph):
                text = clean_text("".join(run.text for run in block.runs))
                body.append(f"<text:p>{escape(text[:PARAGRAPH_LIMIT])}</text:p>")
            elif isinstance(block, ImageBlock):
                ext = "jpeg" if block.ext == "jpeg" else "png"
                name = f"Pictures/image{len(images) + 1}.{ext}"
                images.append((name, f"image/{ext}", block.data))
                body.append(_image_xml(block, name))
            else:
                table_number += 1
                body.append(table_xml(f"Table{table_number}", (block,)))
    return _build_package("".join(body), "text", images)


def build_ods(content: ExportContent, sheet_prefix: str) -> bytes:
    """Build a Calc package with one sheet per page containing tables."""
    body = []
    for number, page in enumerate(content.pages, start=1):
        tables = tuple(block for block in page.blocks if isinstance(block, TableBlock))
        if tables:
            name = clean_text(sheet_prefix.replace("{n}", str(number)))
            body.append(table_xml(name, tables))
    return _build_package("".join(body), "spreadsheet", [])
