from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, ListFlowable, ListItem
from xml.sax.saxutils import escape

def create_pdf(data, path):
    doc = SimpleDocTemplate(path, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=11))
    def para(s, style="BodyText"):
        return Paragraph(escape(str(s)), styles[style])
    story = [Paragraph("PROJECT PROPOSAL & QUOTATION", styles["Title"]),
             Paragraph(escape(data.get("project_title","Project proposal")), styles["Heading1"]),
             Paragraph("Prepared from the client brief • Draft for review", styles["Italic"]),
             Spacer(1, 8)]
    budget = data.get("budget_amount")
    deadline = data.get("deadline_text")
    commercial = []
    if budget is not None: commercial.append(f"Client-stated budget: ₹{float(budget):,.2f}")
    if deadline: commercial.append(f"Client-stated target: {deadline}")
    if commercial:
        story.append(para(" | ".join(commercial), "Heading3"))
        story.append(Spacer(1, 5))
    sections = [
        ("Client requirement summary", [data.get("client_summary","")]),
        ("Deliverables", data.get("deliverables", [])),
        ("Features", data.get("features", [])),
        ("Milestones", [f"{m.get('name','')} — {m.get('duration','')}: {m.get('description','')}" for m in data.get("milestones",[])]),
        ("Timeline", [data.get("timeline","To be confirmed")]),
        ("Out of scope", data.get("out_of_scope", [])),
        ("Assumptions", data.get("assumptions", [])),
        ("Clarifications required", data.get("clarification_questions", []))
    ]
    for heading, items in sections:
        story += [para(heading, "Heading2")]
        for item in items or ["To be confirmed"]:
            story.append(para("• " + str(item), "Small"))
        story.append(Spacer(1, 4))
    story.append(para("Quotation (calculated only from the agency rate card)", "Heading2"))
    rows = [["Service", "Qty", "Unit", "Rate (INR)", "Calculation", "Amount (INR)"]]
    for line in data.get("quote",{}).get("lines",[]):
        rows.append([line["service"], str(line["quantity"]), line["unit"], f'{line["rate"]:,.2f}', line.get("calculation", f'{line["quantity"]} × {line["rate"]} = {line["amount"]}'), f'{line["amount"]:,.2f}'])
    rows.append(["", "", "", "", "Subtotal", f'{data.get("quote",{}).get("subtotal",0):,.2f}'])
    table = Table(rows, colWidths=[43*mm, 12*mm, 17*mm, 23*mm, 42*mm, 25*mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#18243A")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#D6DCE5")),
        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,-1),8),
        ("ALIGN",(1,1),(-1,-1),"RIGHT"),
        ("BACKGROUND",(0,-1),(-1,-1),colors.HexColor("#EEF2F7")),
        ("BOTTOMPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),7)
    ]))
    story += [table, Spacer(1,5), para("Each amount = confirmed quantity × rate-card rate. Zero quantity means pending confirmation.", "Small"), para(data.get("quote",{}).get("tax_note","Taxes excluded."), "Small"),
              Spacer(1,10), para("WhatsApp-ready summary", "Heading2"), para(data.get("whatsapp_summary",""), "Small"),
              Spacer(1,12), para("This is a draft proposal. Final scope, schedule, taxes and commercial terms require client and agency approval.", "Small")]
    doc.build(story)
