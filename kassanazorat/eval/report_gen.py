UNMEASURED = "o'lchanmagan"
"""Generates eval_report.md and eval_report.pdf with FP/FN frame gallery and reason tags."""

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_eval_reports(
    metrics: Dict[str, Any],
    error_analysis: Dict[str, Any],
    ablation: Dict[str, Any],
    gallery_items: Sequence[Dict[str, Any]] = (),
    out_dir: str = "eval",
) -> Dict[str, str]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    md_path = out / "eval_report.md"
    pdf_path = out / "eval_report.pdf"

    lines: List[str] = [
        "# KassaNazorat — Aniqlik va Xato Tahlili Hisoboti (`eval_report`)",
        "",
        "## 1. Umumiy metrikalar",
        f"- Holat: **{metrics.get('status', UNMEASURED)}**",
        f"- Precision: `{metrics.get('precision', UNMEASURED)}` (95% CI: `{metrics.get('precision_ci95', UNMEASURED)}`)",
        f"- Recall: `{metrics.get('recall', UNMEASURED)}` (95% CI: `{metrics.get('recall_ci95', UNMEASURED)}`)",
        f"- F1: `{metrics.get('f1', UNMEASURED)}`",
        f"- Soxta signal / kassa-soat: `{metrics.get('false_alarms_per_register_hour', UNMEASURED)}`",
        "",
        "## 2. Eng katta ta'sirli 5 xato sababi",
    ]
    if error_analysis.get("top_5_causes"):
        for i, c in enumerate(error_analysis["top_5_causes"], 1):
            lines.append(f"{i}. **{c['reason_tag']}** ({c['count']} ta, {c['share_pct']}%) — *Reja:* {c['remediation_plan']}")
    else:
        lines.append("- Hali real FP/FN namunalar yo'q (`o'lchanmagan`).")

    lines.extend(["", "## 3. Ablation tahlili (belgilar hissasi)"])
    if ablation.get("configs"):
        for k, v in ablation["configs"].items():
            lines.append(f"- `{k}`: P={v['precision']}, R={v['recall']}, F1={v['f1']}")
    else:
        lines.append("- `o'lchanmagan`")

    lines.extend(["", "## 4. FP / FN Kadr galereyasi"])
    if gallery_items:
        for g in gallery_items:
            lines.append(f"- `{g.get('kind', 'FP')}` | Sabab: `{g.get('reason_tag', 'boshqa')}` | Manba: `{g.get('frame_path', '-')}` | Izoh: {g.get('note', '')}")
    else:
        lines.append("- Kadrlar rozilik bilan yig'ilgandan keyin bu yerda ko'rsatiladi.")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Build PDF
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
    styles = getSampleStyleSheet()
    story: List[Any] = [
        Paragraph("KassaNazorat - Baholash Hisoboti (eval_report)", styles["Title"]),
        Spacer(1, 8),
        Paragraph(f"Holat: {metrics.get('status', UNMEASURED)}", styles["Normal"]),
        Paragraph(
            f"Precision: {metrics.get('precision', UNMEASURED)} | Recall: {metrics.get('recall', UNMEASURED)} | F1: {metrics.get('f1', UNMEASURED)}",
            styles["Normal"],
        ),
        Spacer(1, 10),
    ]

    if error_analysis.get("top_5_causes"):
        tbl_data = [["Sabab", "Soni", "Ulushi", "Tuzatish rejasi"]]
        for c in error_analysis["top_5_causes"]:
            tbl_data.append([c["reason_tag"], str(c["count"]), f"{c['share_pct']}%", c["remediation_plan"][:75]])
        tbl = Table(tbl_data, colWidths=[75, 45, 55, 290])
        tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
        story.append(tbl)
        story.append(Spacer(1, 10))

    for g in gallery_items[:6]:
        fp = g.get("frame_path")
        story.append(Paragraph(f"{g.get('kind', 'FP')} | Sabab: {g.get('reason_tag', 'boshqa')} | {g.get('note', '')}", styles["Normal"]))
        if fp and Path(fp).exists():
            story.append(RLImage(str(fp), width=220, height=125))
            story.append(Spacer(1, 6))

    doc.build(story)
    return {"md_path": str(md_path), "pdf_path": str(pdf_path)}
