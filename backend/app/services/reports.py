from io import BytesIO
from xml.sax.saxutils import escape

import numpy as np
from fastapi.responses import Response
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .missions import decimate, statistics
from .telemetry import SENSORS


def attachment(content, filename, media_type):
    return Response(content, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def make_pdf(title, flights, alerts, model_results, mission=None):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, title=f"AeroSense AI | {title}")
    styles = getSampleStyleSheet()

    def paragraph(value, style="BodyText"):
        return Paragraph(escape(str(value)), styles[style])

    def table(rows):
        result = Table(rows, repeatRows=1, hAlign="LEFT")
        result.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#deeee8")),
                                    ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#f1f5f9")]),
                                    ("FONTSIZE", (0,0), (-1,-1), 8),
                                    ("VALIGN", (0,0), (-1,-1), "TOP")]))
        return result

    story = [paragraph("AeroSense AI", "Title"), paragraph(title, "Heading1"),
             paragraph("Seeded telemetry is synthetic. MQ response scores and alerts are educational. "
                       "Synthetic evaluation does not establish accuracy on real drone telemetry."), Spacer(1, 12)]
    if mission:
        story.extend([paragraph(f"{mission['name']} | {mission['location']}"),
                      paragraph(f"{mission['started_at']} UTC | {mission['count']} readings | "
                                f"{mission['distance_km']:.2f} km | {mission['duration_seconds']:.0f} seconds")])
    for name, frame in flights:
        stats = statistics(frame, SENSORS)
        story.extend([paragraph(name, "Heading2"), table(
            [["Sensor", "Minimum", "Maximum", "Mean", "Readings"]] +
            [[key, f"{s['min']:.2f}", f"{s['max']:.2f}", f"{s['mean']:.2f}", s["count"]] for key,s in stats.items()])])
        sensor = next((key for key in ("mq135", "temperature", *SENSORS) if key in stats), None)
        if sensor:
            points = decimate(frame[["elapsed_seconds", sensor]].dropna(), 100)
            if len(points) > 1:
                chart = LinePlot()
                chart.x, chart.y, chart.width, chart.height = 45, 25, 380, 120
                chart.data = [list(zip(points.elapsed_seconds/60, points[sensor]))]
                chart.lines[0].strokeColor = colors.HexColor("#007e65")
                drawing = Drawing(440, 160)
                drawing.add(chart)
                story += [paragraph(f"{sensor.upper()} over mission time in minutes"), drawing]
    if flights:
        story.append(paragraph("Detected hotspots and alerts", "Heading2"))
        story.append(table([["Sensor", "Level", "Value", "Timestamp (UTC)", "Latitude", "Longitude"]] +
                           [[a.sensor, a.level, f"{a.value:.1f}", a.timestamp[:19], f"{a.latitude:.5f}",
                             f"{a.longitude:.5f}"] for a in alerts]) if alerts else paragraph("No matching alerts."))
    if model_results:
        story.append(paragraph("Held-out model performance", "Heading2"))
        results = model_results if not flights else [m for m in model_results if m["algorithm"] == "xgboost"]
        story.append(table([["Target", "Minutes", "Algorithm", "MAE", "MSE", "RMSE", "R²", "Baseline RMSE"]] +
                           [[m["target"], m["horizon"], m["algorithm"], *(f"{m['test'][k]:.3f}"
                              for k in ("mae", "mse", "rmse", "r2")), f"{m['baseline']['test']['rmse']:.3f}"]
                            for m in results]))
        if not flights:
            example = next((m for m in model_results if len(m["evaluation"]) > 1), None)
            if example:
                chart = LinePlot()
                chart.x, chart.y, chart.width, chart.height = 45, 25, 380, 120
                chart.data = [[(i, p[key]) for i,p in enumerate(example["evaluation"])] for key in ("actual", "predicted")]
                chart.lines[0].strokeColor = colors.HexColor("#007e65")
                chart.lines[1].strokeColor = colors.HexColor("#285ecf")
                drawing = Drawing(440, 160)
                drawing.add(chart)
                story += [paragraph(f"{example['id']} | held-out observations (green), predictions (blue)"), drawing]
    doc.build(story)
    return buffer.getvalue()
