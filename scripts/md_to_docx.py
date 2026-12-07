"""
零第三方依赖的 Markdown -> Word (.docx) 转换器
支持：标题 (H1-H3)、正文加粗/行内代码、无序/有序列表、引用块、代码块、Markdown 表格（带边框和表头底纹）
"""

from __future__ import annotations

from pathlib import Path
import re
import zipfile
from xml.sax.saxutils import escape


CONTENT_TYPES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOC_RELS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="宋体"/>
        <w:sz w:val="22"/>
        <w:szCs w:val="22"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:spacing w:line="320" w:lineRule="auto" w:after="100"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
</w:styles>"""


def _render_inline_runs(text: str, base_rpr: str = "") -> str:
    """解析行内 **粗体** 和 `行内代码`"""
    tokens = re.split(r"(\*\*.*?\*\*|`[^`]+`)", text)
    runs = []
    for tok in tokens:
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**") and len(tok) > 4:
            inner = escape(tok[2:-2])
            rpr = f"<w:rPr>{base_rpr}<w:b/></w:rPr>"
            runs.append(f'<w:r>{rpr}<w:t xml:space="preserve">{inner}</w:t></w:r>')
        elif tok.startswith("`") and tok.endswith("`") and len(tok) > 2:
            inner = escape(tok[1:-1])
            rpr = (
                f'<w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="宋体"/>'
                f'<w:color w:val="1E40AF"/><w:shd w:val="clear" w:color="auto" w:fill="EFF6FF"/>'
                f'<w:sz w:val="20"/></w:rPr>'
            )
            runs.append(f'<w:r>{rpr}<w:t xml:space="preserve">{inner}</w:t></w:r>')
        else:
            inner = escape(tok)
            rpr = f"<w:rPr>{base_rpr}</w:rPr>" if base_rpr else ""
            runs.append(f'<w:r>{rpr}<w:t xml:space="preserve">{inner}</w:t></w:r>')
    return "".join(runs)


def _make_paragraph(text: str, ppr: str = "", base_rpr: str = "") -> str:
    ppr_xml = f"<w:pPr>{ppr}</w:pPr>" if ppr else ""
    return f"<w:p>{ppr_xml}{_render_inline_runs(text, base_rpr)}</w:p>"


def _make_code_block(lines: list[str]) -> str:
    xml_parts = []
    for line in lines:
        safe = escape(line)
        xml_parts.append(
            '<w:p><w:pPr>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>'
            '<w:ind w:left="240" w:right="240"/>'
            '<w:spacing w:before="20" w:after="20" w:line="260" w:lineRule="auto"/>'
            '</w:pPr>'
            '<w:r><w:rPr>'
            '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:eastAsia="宋体"/>'
            '<w:sz w:val="18"/><w:color w:val="0F172A"/>'
            f'</w:rPr><w:t xml:space="preserve">{safe}</w:t></w:r></w:p>'
        )
    return "".join(xml_parts)


def _make_table(table_lines: list[str]) -> str:
    parsed_rows = []
    for idx, raw in enumerate(table_lines):
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        # 跳过分隔行 | :--- | :---: |
        if idx == 1 and all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        parsed_rows.append(cells)

    if not parsed_rows:
        return ""

    col_count = max(len(r) for r in parsed_rows)
    col_w = int(9000 / max(col_count, 1))
    tbl_pr = (
        '<w:tblPr>'
        '<w:tblW w:w="9000" w:type="dxa"/>'
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '</w:tblBorders>'
        '</w:tblPr>'
    )

    tr_xml = []
    for r_idx, row in enumerate(parsed_rows):
        is_header = r_idx == 0
        padded = row + [""] * (col_count - len(row))
        tc_xml = []
        for cell in padded:
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="E2E8F0"/>' if is_header else ""
            base_rpr = '<w:b/><w:sz w:val="20"/>' if is_header else '<w:sz w:val="20"/>'
            p = _make_paragraph(cell, ppr='<w:spacing w:before="40" w:after="40" w:line="260" w:lineRule="auto"/>', base_rpr=base_rpr)
            tc_xml.append(
                f'<w:tc><w:tcPr><w:tcW w:w="{col_w}" w:type="dxa"/>{shd}'
                f'<w:tcMar><w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tcMar>'
                f'</w:tcPr>{p}</w:tc>'
            )
        tr_xml.append(f"<w:tr>{''.join(tc_xml)}</w:tr>")

    return f"<w:tbl>{tbl_pr}{''.join(tr_xml)}</w:tbl><w:p/>"


def markdown_to_docx(md_path: Path, docx_path: Path) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    body_xml: list[str] = []

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()

        # 空行
        if not stripped:
            i += 1
            continue

        # 分隔线 ---
        if stripped == "---":
            body_xml.append(
                '<w:p><w:pPr><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="CBD5E1"/></w:pBdr></w:pPr></w:p>'
            )
            i += 1
            continue

        # 代码块 ```
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            body_xml.append(_make_code_block(code_lines))
            continue

        # 表格
        if stripped.startswith("|") and "|" in stripped[1:]:
            tbl_lines = []
            while i < n and lines[i].strip().startswith("|"):
                tbl_lines.append(lines[i])
                i += 1
            body_xml.append(_make_table(tbl_lines))
            continue

        # H1
        if stripped.startswith("# "):
            body_xml.append(
                _make_paragraph(
                    stripped[2:].strip(),
                    ppr='<w:jc w:val="center"/><w:spacing w:before="160" w:after="200"/>',
                    base_rpr='<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="黑体"/><w:b/><w:sz w:val="36"/><w:color w:val="0F172A"/>',
                )
            )
            i += 1
            continue

        # H2
        if stripped.startswith("## "):
            body_xml.append(
                _make_paragraph(
                    stripped[3:].strip(),
                    ppr='<w:spacing w:before="220" w:after="100"/><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="4" w:color="DBEAFE"/></w:pBdr>',
                    base_rpr='<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="黑体"/><w:b/><w:sz w:val="28"/><w:color w:val="1D4ED8"/>',
                )
            )
            i += 1
            continue

        # H3
        if stripped.startswith("### "):
            body_xml.append(
                _make_paragraph(
                    stripped[4:].strip(),
                    ppr='<w:spacing w:before="160" w:after="80"/>',
                    base_rpr='<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="黑体"/><w:b/><w:sz w:val="24"/><w:color w:val="1E293B"/>',
                )
            )
            i += 1
            continue

        # 引用块 >
        if stripped.startswith("> "):
            quote_text = stripped[2:].strip()
            body_xml.append(
                _make_paragraph(
                    quote_text,
                    ppr=(
                        '<w:shd w:val="clear" w:color="auto" w:fill="F8FAFC"/>'
                        '<w:pBdr><w:left w:val="single" w:sz="18" w:space="8" w:color="2563EB"/></w:pBdr>'
                        '<w:ind w:left="240" w:right="120"/>'
                    ),
                    base_rpr='<w:color w:val="334155"/><w:sz w:val="20"/>',
                )
            )
            i += 1
            continue

        # 无序列表 - / *
        if re.match(r"^[-*]\s+", stripped):
            indent = 420 if line.startswith("  ") else 240
            item_text = "•  " + re.sub(r"^[-*]\s+", "", stripped)
            body_xml.append(_make_paragraph(item_text, ppr=f'<w:ind w:left="{indent}"/>'))
            i += 1
            continue

        # 有序列表 1.
        if re.match(r"^\d+\.\s+", stripped):
            body_xml.append(_make_paragraph(stripped, ppr='<w:ind w:left="240"/>'))
            i += 1
            continue

        # 普通段落
        body_xml.append(_make_paragraph(stripped))
        i += 1

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        "<w:body>"
        + "".join(body_xml)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>'
        "</w:body></w:document>"
    )

    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES_XML)
        zf.writestr("_rels/.rels", RELS_XML)
        zf.writestr("word/_rels/document.xml.rels", DOC_RELS_XML)
        zf.writestr("word/styles.xml", STYLES_XML)
        zf.writestr("word/document.xml", document_xml)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    deliv = root / "deliverables"
    targets = [
        deliv / "《人工智能基础与应用》实验报告.md",
        deliv / "AI交互记录.md",
    ]
    for src in targets:
        dst = src.with_suffix(".docx")
        markdown_to_docx(src, dst)
        print(f"[OK] 已生成 Word 文档：{dst} ({dst.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
