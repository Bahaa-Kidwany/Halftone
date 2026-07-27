from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


OUT = "docs/software-development-service-agreement-signed-version.docx"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in {"top": top, "start": start, "bottom": bottom, "end": end}.items():
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_width(table, widths):
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    tbl_pr = table._tbl.tblPr
    tbl_w = tbl_pr.first_child_found_in("w:tblW")
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(sum(widths)))
    tbl_w.set(qn("w:type"), "dxa")

    tbl_ind = tbl_pr.first_child_found_in("w:tblInd")
    if tbl_ind is None:
        tbl_ind = OxmlElement("w:tblInd")
        tbl_pr.append(tbl_ind)
    tbl_ind.set(qn("w:w"), "120")
    tbl_ind.set(qn("w:type"), "dxa")

    grid = table._tbl.tblGrid
    if grid is None:
        grid = OxmlElement("w:tblGrid")
        table._tbl.insert(0, grid)
    for child in list(grid):
        grid.remove(child)
    for w in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(w))
        grid.append(col)

    for row in table.rows:
        for idx, cell in enumerate(row.cells):
            cell.width = Inches(widths[idx] / 1440)
            tc_pr = cell._tc.get_or_add_tcPr()
            tc_w = tc_pr.first_child_found_in("w:tcW")
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(widths[idx]))
            tc_w.set(qn("w:type"), "dxa")
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_margins(cell)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def style_text(paragraph, bold=False, color=None):
    for run in paragraph.runs:
        run.font.name = "Calibri"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        run.font.size = Pt(11)
        run.bold = bold
        if color:
            run.font.color.rgb = RGBColor.from_string(color)


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    return p


def add_body(doc, text="", bold_prefix=None):
    p = doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        r = p.add_run(bold_prefix)
        r.bold = True
        p.add_run(text[len(bold_prefix):])
    else:
        p.add_run(text)
    return p


def add_bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    p.add_run(text)
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.add_run(text)
    return p


def add_table(doc, headers, rows, widths):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr = table.rows[0]
    set_repeat_table_header(hdr)
    for idx, title in enumerate(headers):
        cell = hdr.cells[idx]
        cell.text = title
        set_cell_shading(cell, "F2F4F7")
        for p in cell.paragraphs:
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            style_text(p, bold=True, color="1F4D78")
    for row_values in rows:
        row = table.add_row()
        for idx, value in enumerate(row_values):
            cell = row.cells[idx]
            cell.text = value
            for p in cell.paragraphs:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                style_text(p)
    set_table_width(table, widths)
    doc.add_paragraph()
    return table


def configure_styles(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.10

    for name, size, color, before, after in [
        ("Heading 1", 16, "2E74B5", 16, 8),
        ("Heading 2", 13, "2E74B5", 12, 6),
        ("Heading 3", 12, "1F4D78", 8, 4),
    ]:
        style = styles[name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.bold = True
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    title = styles["Title"]
    title.font.name = "Calibri"
    title._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    title.font.size = Pt(22)
    title.font.color.rgb = RGBColor.from_string("0B2545")
    title.font.bold = True
    title.paragraph_format.space_after = Pt(6)

    for name in ["List Bullet", "List Number"]:
        style = styles[name]
        style.font.name = "Calibri"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        style.font.size = Pt(11)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.line_spacing = 1.167


def main():
    doc = Document()
    configure_styles(doc)

    header = doc.sections[0].header.paragraphs[0]
    header.text = "Software Development Service Agreement"
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    style_text(header, color="555555")

    footer = doc.sections[0].footer.paragraphs[0]
    footer.text = "Initials: Developer 1 ____  Developer 2 ____  Client ____"
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_text(footer, color="555555")

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("Software Development Service Agreement")

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.add_run("Binding contract for the Halftone software project")
    style_text(subtitle, color="555555")

    add_body(doc, "Effective Date: ____________________")
    add_body(doc, "This agreement is intended to be signed by the parties and to define the agreed commercial and technical terms of the project.")

    add_heading(doc, "1. Parties", 1)
    add_table(
        doc,
        ["Party", "Details"],
        [
            ["Developer 1", "Name: ____________________\nNational ID / Passport: ____________________\nAddress: ____________________"],
            ["Developer 2", "Name: ____________________\nNational ID / Passport: ____________________\nAddress: ____________________"],
            ["Client", "Name / Company: ____________________\nCommercial registration / ID: ____________________\nAddress: ____________________"],
        ],
        [2500, 6860],
    )

    add_heading(doc, "2. Project", 1)
    add_body(
        doc,
        "The Developers will provide software development services for the Client's Halftone software project, including implementation of the agreed feature requests, developer-suggested improvements accepted by the Client, GitHub delivery, and comprehensive documentation.",
    )

    add_heading(doc, "3. Scope of Work", 1)
    add_body(doc, "The included scope is limited to the items listed in Schedule A and Schedule B of this agreement.")
    add_bullet(doc, "The Developers may suggest user-interface, performance, workflow, and maintainability improvements during implementation.")
    add_bullet(doc, "Any additional feature, redesign, integration, deployment requirement, support period, or major change not listed in Schedule A or Schedule B requires written approval and may affect the price and timeline.")

    add_heading(doc, "4. Timeline", 1)
    add_body(doc, "The project duration is seven (7) working days starting from the later of: signature of this agreement, receipt of all required project files/access, and receipt of any agreed advance payment.")
    add_body(doc, "Working days exclude Fridays, Saturdays, Egyptian public holidays, and any day delayed by missing approvals, access, files, clarifications, or payment from the Client.")

    add_heading(doc, "5. Fees and Payment", 1)
    add_table(
        doc,
        ["Item", "Amount / Term"],
        [
            ["Total project fee", "EGP 6,000 (six thousand Egyptian pounds)."],
            ["Payment before delivery", "20% of the total project fee, equal to EGP 1,200, payable before delivery."],
            ["Payment after delivery", "80% of the total project fee, equal to EGP 4,800, payable after delivery."],
        ],
        [2500, 6860],
    )

    add_heading(doc, "6. Delivery", 1)
    add_bullet(doc, "The project will be delivered through a GitHub repository or GitHub transfer/invitation agreed by the parties.")
    add_bullet(doc, "The Developers will provide comprehensive documentation covering setup, running the project, feature usage, and relevant technical notes.")
    add_bullet(doc, "Unless otherwise agreed, delivery does not include publishing to app stores, server hosting, paid third-party services, hardware installation, or long-term maintenance.")

    add_heading(doc, "7. Client Responsibilities", 1)
    add_bullet(doc, "Provide the current project source code, assets, requirements, examples, credentials, and any required test files before the start date.")
    add_bullet(doc, "Review questions and deliverables promptly so the seven-working-day timeline is not delayed.")
    add_bullet(doc, "Confirm whether suggested improvements from the Developers are accepted, deferred, or excluded.")
    add_bullet(doc, "Back up any existing production files or data before using the delivered version.")

    add_heading(doc, "8. Acceptance and Revisions", 1)
    add_body(doc, "The Client will review the delivered project within three (3) working days after delivery.")
    add_bullet(doc, "If the Client identifies a defect against the agreed scope, the Developers will correct it without additional charge.")
    add_bullet(doc, "If the Client requests new functionality, a changed behavior, or a change not included in Schedule A or Schedule B, it will be treated as a change request.")
    add_bullet(doc, "If the Client does not report scope-related issues within the review period, the project is considered accepted.")

    add_heading(doc, "9. Intellectual Property and Reuse", 1)
    add_body(doc, "After full payment, the Client receives ownership or usage rights in the final project files specifically developed for the Client under this agreement, subject to the limitations below.")
    add_bullet(doc, "The Developers retain ownership of pre-existing tools, reusable code, know-how, general techniques, templates, and development methods not created exclusively for the Client.")
    add_bullet(doc, "Open-source libraries, third-party packages, and external tools remain governed by their own licenses.")
    add_bullet(doc, "The Developers may keep a private archival copy of the work for legal, portfolio, and maintenance reference, unless the parties agree otherwise in writing.")

    add_heading(doc, "10. Confidentiality", 1)
    add_body(doc, "Each party must keep non-public business, technical, financial, source-code, and project information confidential and use it only for the purposes of this project.")

    add_heading(doc, "11. Warranty and Limitation of Liability", 1)
    add_body(doc, "The Developers will perform the services with reasonable professional care. Except for the specific scope and acceptance obligations in this agreement, the project is provided without any guarantee that it will be error-free, uninterrupted, or suitable for every future use case.")
    add_body(doc, "To the maximum extent permitted by applicable law, the Developers' total liability under this agreement is limited to the amount actually paid by the Client under this agreement.")

    add_heading(doc, "12. Termination", 1)
    add_body(doc, "Either party may terminate this agreement by written notice if the other party materially breaches the agreement and does not correct the breach within three (3) working days after written notice.")
    add_body(doc, "If the Client terminates for convenience after work has started, the Developers are entitled to payment for work completed up to the termination date and any non-refundable costs already incurred.")

    add_heading(doc, "13. Governing Law and Disputes", 1)
    add_body(doc, "This agreement is intended to be governed by the laws of the Arab Republic of Egypt, unless the parties write a different governing law before signature. The parties should try to resolve disputes amicably before filing any claim.")

    doc.add_page_break()
    add_heading(doc, "Schedule A - Client Requested Scope", 1)
    add_body(doc, "The following items translate and organize the Client's requested changes so they can be identified, implemented, and tested.")
    add_table(
        doc,
        ["No.", "Scope Item", "Acceptance Check"],
        [
            ["A1", "Improve and reorganize the program interface, including layout/order improvements and reasonable color adjustments.", "The interface is visually cleaner and agreed screens reflect the accepted layout/color changes."],
            ["A2", "Add an option in the Facecade page to choose which part of the image will be used based on the dimensions entered there, avoiding slow manual movement after perforation.", "User can select/crop/position the image area before processing according to Facecade dimensions."],
            ["A3", "Unify measurement units across the program to millimeters, including changing edge shifting in Panels and edge margin in Halftone, except facade dimensions and panel dimensions.", "Relevant controls display and calculate in mm, with stated exceptions preserved."],
            ["A4", "In Halftone, prevent maximum hole size from exceeding cell size.", "Input validation or calculation rule stops hole size from exceeding the cell size."],
            ["A5", "Add drawing shapes: star, pentagon, and hexagon.", "The added shapes are selectable and usable in the relevant drawing/halftone workflow."],
            ["A6", "For the solid value/indicator, add direct numeric entry beside mouse-based slider control.", "User can adjust solid by slider or by typing a number directly."],
            ["A7", "Fix Mounting page calculations so mounting distribution uses the net usable panel size after side cutouts, not the full panel size, for both length and width.", "Mounting division is calculated on the net size, e.g., 1.90m usable length instead of 2.00m when 5cm cutouts apply."],
            ["A8", "Add L-shape slot as a mounting shape with controls for length, width, and path/channel width.", "L-shape slot can be selected and its dimensions can be controlled."],
        ],
        [700, 5600, 3060],
    )

    add_heading(doc, "Schedule B - Developer Suggested Improvements", 1)
    add_body(doc, "These items are included only to the extent technically feasible within the seven-working-day timeline and the agreed fee, unless the parties mark any item as excluded or deferred before signature.")
    add_table(
        doc,
        ["No.", "Suggested Improvement", "Acceptance Check"],
        [
            ["B1", "Improve the nesting algorithm by using a 2D nesting/bin-packing approach instead of the current algorithm.", "Nesting behavior is improved compared with the current implementation, subject to project constraints and available time."],
            ["B2", "Make the program updatable and support pushing updates to end users.", "A practical update mechanism or update-ready structure is added/documented as agreed."],
            ["B3", "Add drag-and-drop support for inserting images.", "User can drag and drop supported image files into the relevant image input area."],
            ["B4", "Improve performance and speed.", "Obvious performance bottlenecks addressed where feasible; no guarantee of a specific benchmark unless separately agreed."],
            ["B5", "Make settings changes update the image instantly.", "Supported setting changes trigger immediate image refresh where feasible without destabilizing the app."],
        ],
        [700, 5600, 3060],
    )

    add_heading(doc, "Schedule C - Signatures", 1)
    add_body(doc, "By signing below, the parties confirm that they have read, understood, and accepted this agreement.")
    add_table(
        doc,
        ["Developer 1", "Developer 2", "Client"],
        [
            ["Name: ____________________\nSignature: ____________________\nDate: ____________________", "Name: ____________________\nSignature: ____________________\nDate: ____________________", "Name: ____________________\nSignature: ____________________\nDate: ____________________"],
        ],
        [3120, 3120, 3120],
    )

    doc.save(OUT)


if __name__ == "__main__":
    main()
