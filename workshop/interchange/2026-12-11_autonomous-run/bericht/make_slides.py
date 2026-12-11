"""Slides from BERICHT.md (state after B4). No model run; figures from plot_bericht.py.

    pixi run python workshop/interchange/2026-12-11_autonomous-run/bericht/make_slides.py
"""

from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

OUT = Path(__file__).parent
FONT = "Libre Franklin"
INK, GREY, FAINT, BLUE = (RGBColor.from_string(c) for c in ("222222", "666666", "AAAAAA", "0072B2"))
NO_GRID = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"  # "No Style, No Grid"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
L, W = Inches(0.6), Inches(12.1)


def text(slide, x, y, w, h, paras, size=18, color=INK, bold=False):
    """paras: list of str or (str, dict(size, bold, color, bullet))."""
    tf = slide.shapes.add_textbox(x, y, w, h).text_frame
    tf.word_wrap = True
    for i, p in enumerate(paras):
        s, o = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        bullet = o.get("bullet", False)
        para.space_after = Pt(o.get("space", 8))
        r = para.add_run()
        r.text = ("•  " if bullet else "") + s
        f = r.font
        f.name, f.size = FONT, Pt(o.get("size", size))
        f.bold, f.color.rgb = o.get("bold", bold), o.get("color", color)
    return tf


def slide(title, sub=None, notes=None):
    s = prs.slides.add_slide(BLANK)
    text(s, L, Inches(0.4), W, Inches(0.8), [title], size=28, bold=True)
    if sub:
        text(s, L, Inches(1.1), W, Inches(0.5), [sub], size=16, color=GREY)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    foot = "Backcast DE 2025 · Stand nach B4 · 11.12.2026 · Quelle: autonomous-run/BERICHT.md"
    text(s, L, Inches(7.0), W, Inches(0.3), [foot], size=9, color=FAINT)
    return s


def table(s, rows, x, y, w, col_w=None, size=13, bold_rows=(), row_h=0.38):
    nr, nc = len(rows), len(rows[0])
    shp = s.shapes.add_table(nr, nc, x, y, w, Inches(row_h * nr))
    tbl = shp.table
    tbl._tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId").text = NO_GRID
    if col_w:
        tot = sum(col_w)
        for j, cw in enumerate(col_w):
            tbl.columns[j].width = Emu(int(w * cw / tot))
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_top = c.margin_bottom = Inches(0.04)
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor.from_string("F2F2F2" if i == 0 else "FFFFFF")
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT if _num(v) else PP_ALIGN.LEFT
            r = p.add_run()
            r.text = v
            r.font.name, r.font.size = FONT, Pt(size)
            r.font.bold = i == 0 or i in bold_rows
            r.font.color.rgb = INK if i else RGBColor.from_string("333333")
            _bottom_line(c, "DCDCDC" if i else "222222")
    return tbl


def _num(v):
    return v.replace(",", "").replace("+", "").replace("−", "").replace(" ", "").replace("/", "").isdigit()


def _bottom_line(cell, hexcol):
    ns = "http://schemas.openxmlformats.org/drawingml/2006/main"
    tcPr = cell._tc.get_or_add_tcPr()
    ln = etree.SubElement(tcPr, f"{{{ns}}}lnB", w="9525")
    fill = etree.SubElement(ln, f"{{{ns}}}solidFill")
    etree.SubElement(fill, f"{{{ns}}}srgbClr", val=hexcol)


def picture(s, name, y=Inches(1.6), h=Inches(4.9)):
    pic = s.shapes.add_picture(str(OUT / name), L, y, height=h)
    pic.left = int((prs.slide_width - pic.width) / 2)
    return pic


B = {"bullet": True}

# 1 Title
s = prs.slides.add_slide(BLANK)
text(s, L, Inches(2.0), W, Inches(1.4), ["Backcast des deutschen Stromsystems 2025"], size=40, bold=True)
text(s, L, Inches(3.7), W, Inches(0.8),
     ["Methode und Ergebnisse der Kalibrierung, Stand nach Schritt B4"], size=22, color=GREY)
text(s, L, Inches(4.6), W, Inches(0.5), ["PyPSA x AI Workshop 2 · Workshop-Gruppe · 11. Dezember 2026"],
     size=16, color=GREY)

# 2 Kernaussagen
s = slide("Auf einen Blick: Wind besser, Preis noch nicht",
          notes="Zwischenstand, kein Abschluss. B3, B4b-B8, Wind-Übernahme und Abgabe fehlen noch.")
text(s, L, Inches(1.5), W, Inches(5.2), [
    ("Wind stimmt jetzt mit der TSO-Prognose überein (M2): offshore war doppelt so hoch wie gemessen", B),
    ("Netzlauf als Redispatch des Marktlaufs (C2): Januar-Abregelung 224 statt 16 GWh (beob. 322), "
     "Verlauf passt (Korrelation 0,93)", B),
    ("Veröffentlichte NTC zu CH und DK (B4): Juni-Abregelung 693 → 577 GWh (beob. 230), "
     "Gegenhandel 1,38 → 0,87 TWh", B),
    ("Preisfehler 25,2 (Jan) und 19,0 EUR/MWh (Jun), Baseline 22,2 / 18,7", B),
    ("Weiterhin keine negative Preisstunde, beobachtet 32 im Juni: "
     "Mindestbetrieb und Bietverhalten der Erneuerbaren fehlen noch", B),
], size=20)

# 3 Aufgabe
s = slide("Aufgabe: zwei beobachtete Größen nachbilden", "Bewertung nach scripts/backcast/compute_metrics.py, unverändert")
table(s, [
    ["Lauf", "Netz", "Liefert"],
    ["Marktlauf", "DE-LU als eine Preiszone, Grenzen zu den Nachbarn begrenzt", "Day-Ahead-Preis, MAE in EUR/MWh"],
    ["Netzlauf", "alle Leitungsgrenzen; seit C2 Redispatch des Marktfahrplans",
     "Abregelung Netz − Markt, MAE der Tagessummen in GWh/Tag"],
], L, Inches(1.8), W, col_w=[2, 6, 5], size=15, row_h=0.5)
text(s, L, Inches(3.8), W, Inches(3), [
    ("PyPSA-Eur mit 100 Knoten in Deutschland und 9 Nachbarländern, stündlich je eine Woche", B),
    ("Training: 6.–12. Januar und 23.–29. Juni 2025", B),
    ("Test: 15.–21. September 2025, nur die Organisatoren bewerten", B),
    ("Jede Änderung muss für jede Woche von 2025 gelten", B),
], size=18)

# 4 Ausgangslage
s = slide("Ausgangslage: Preis zu flach, Juni-Abregelung dreimal zu hoch",
          "Baseline, Diagnose M1 (2026-12-11_diagnostics/BERICHT_M1.md)")
table(s, [
    ["Baseline", "Januar", "Juni"],
    ["Preis-MAE, EUR/MWh", "22,2", "18,7"],
    ["Negative Preisstunden, Modell / beob.", "0 / 0", "0 / 32"],
    ["Abregelung-MAE, GWh/Tag", "20,4", "72,5"],
    ["Abregelung je Woche, Modell / beob., GWh", "237 / 322", "736 / 230"],
], L, Inches(1.8), Inches(6.2), col_w=[4, 1.6, 1.6], size=15, row_h=0.48)
text(s, Inches(7.3), Inches(1.8), Inches(5.4), Inches(4.8), [
    ("Fünf Ursachen", {"bold": True, "size": 18}),
    ("Zu viel Wind und Solar (offshore ×2,1)", B),
    ("Braunkohle teurer als Steinkohle: falsche Reihenfolge", B),
    ("Keine Mindestlast, kein Mindestbetrieb", B),
    ("Zu viel Export über die Grenzen", B),
    ("Solar im Netzlauf abgeregelt, was die Übertragungsnetzbetreiber kaum tun", B),
], size=17)

# 5 Methode
s = slide("Methode: Regeln gegen Überanpassung", "Auftrag D_auftrag_autonom.md, overall_plan.md")
table(s, [
    ["Regel", "Umsetzung"],
    ["Werte aus Quellen oder Physik, nicht aus Probieren", "Register assumptions.csv, A001–A140, jede Annahme mit Quelle"],
    ["Methode vor dem Ergebnis festlegen", "Methodenblätter committet vor dem ersten Lauf (M2c, B3/B6, B4/B4b)"],
    ["Alternativen außerhalb der Trainingswochen entscheiden",
     "Wind: stündliche Kreuzvalidierung, je ein Monat ausgelassen · Modell: Preis auf 3 Validierungswochen (21 Tage)"],
    ["Eine Änderung je Schritt", "Schalter STEPS in calibration.py, ein Commit je Schritt"],
    ["Nichts aus der Testwoche", "Abrufskripte verweigern September; nur vor der Auktion bekannte Größen"],
    ["Unabhängige Prüfung vor dem Push", "Subagent review, Befunde in HANDOFF.md und NOTES je Schritt"],
], L, Inches(1.7), W, col_w=[4.5, 7.5], size=14, row_h=0.62)

# 6 Schritte
s = slide("Was geändert wurde", "Heute aktiv: M2.1, M2.3, C1, C2, B2, B4")
table(s, [
    ["Schritt", "Änderung", "Quelle", "Status"],
    ["M2.1", "Offshore in die richtige See (Ostsee 4,9 → 1,9 GW)", "WindGuard 2024", "aktiv"],
    ["M2.2/2.3", "Kurve f(p_max_pu) je Technologie, an Prognose 2025 ohne Sep.", "Energy-Charts", "aktiv"],
    ["B1", "Solar im Netzlauf nicht abregeln", "Gruppe nach M1", "in C2"],
    ["C1", "Keine Leitungsverluste (Last enthält sie)", "–", "aktiv"],
    ["C2", "Netzlauf = Redispatch; Abregelkosten Solar +1000, Wind +300 EUR/MWh", "Plan M5", "aktiv"],
    ["B2", "Laufkosten aus Brennstoff-/CO2-Preisen des Vormonats", "D3/D4", "aktiv"],
    ["B2a", "Müllverbrennung als Must-run (G2)", "–", "aus, neu rechnen"],
    ["B3", "Kostenstufen innerhalb eines Knotens", "Anlagenliste", "offen"],
    ["B4", "NTC je Richtung: CH 1146 / 3867 MW, DK 3500 MW, nur Marktlauf", "ElCom, Energistyrelsen", "aktiv"],
], L, Inches(1.6), W, col_w=[1.4, 7, 2.4, 1.8], size=13, row_h=0.47)

# 7 Kalibrierpfad
s = slide("Kalibrierpfad: Abregelung bewegt sich, Preis kaum",
          notes="Werte aus bericht/score_path.csv. Ab C1+C2 ist der Netzlauf ein Redispatch, "
                "deshalb springt die Abregelung dort.")
picture(s, "fig_scores.png", y=Inches(1.35), h=Inches(5.4))

# 8 Abregelung
s = slide("Abregelung: Januar zu niedrig, Juni noch 2,5-mal zu hoch")
picture(s, "fig_curtailment.png", y=Inches(1.2), h=Inches(4.6))
text(s, L, Inches(5.95), W, Inches(1), [
    ("M2 nahm die Abregelung, die aus nicht vorhandenem Wind kam. C2 bringt sie im Januar mit dem richtigen "
     "Verlauf zurück, im Juni aber zu hoch, weil der Marktlauf alle Grenzleitungen gleichzeitig nutzt.", {"size": 15}),
], size=15, color=GREY)

# 9 Wind
s = slide("Wind (M2): Angebot auf dem Niveau der Prognose", "2026-12-11_wind-calibration/NOTES.md")
table(s, [
    ["GWh je Woche", "vorher", "nach M2.3", "Prognose", "gemessen"],
    ["Onshore Januar", "4962", "4193", "3961", "3934"],
    ["Onshore Juni", "3001", "2808", "2756", "2771"],
    ["Offshore Januar", "1077", "698", "549", "518"],
    ["Offshore Juni", "1130", "594", "558", "539"],
], L, Inches(1.8), Inches(7.2), col_w=[2.6, 1.4, 1.6, 1.5, 1.6], size=14, row_h=0.5)
text(s, Inches(8.2), Inches(1.8), Inches(4.6), Inches(4.8), [
    ("Monatsfehler, Kreuzvalidierung: onshore 10,9 → 4,5 %, offshore 15,4 → 7,7 %", B),
    ("Zeitverlauf offshore bleibt schwach (Korrelation 0,85): die Profile sind gesättigt", B),
    ("Physikalische Ketten aus der Windgeschwindigkeit (M2c S0, S6) nach der Regel verworfen", B),
    ("Trainingswochen sind Teil der Stichprobe, sie prüfen den Wind nicht unabhängig", B),
], size=16)

# 10 B4
s = slide("B4: NTC begrenzen den Export, CH-Handel kehrt sich um",
          "B4_ntc/NOTES.md, B4_ntc/diag/summary.csv")
table(s, [
    ["", "B2", "B4", "beobachtet"],
    ["Preis-MAE Juni, EUR/MWh", "20,5", "19,0", ""],
    ["Abregelung Juni, GWh", "693", "577", "230"],
    ["Gegenhandel Juni, TWh", "1,38", "0,87", ""],
    ["DK-Nettoimport Juni (Markt), GWh", "577", "432", "221"],
    ["CH-Nettoimport Januar (Markt), GWh", "−111", "+227", "−86"],
], L, Inches(1.8), Inches(7.2), col_w=[4, 1.4, 1.4, 1.6], size=15, row_h=0.5)
text(s, Inches(8.2), Inches(1.8), Inches(4.6), Inches(4.8), [
    ("Grenzen binden: CH Juni 60 h Export / 145 h Import, Januar 80 / 78 h; DK Januar 76 h", B),
    ("Januarpreis unverändert", B),
    ("Zu prüfen: Die Richtung DE→CH 1146 MW ist von einer Karte abgelesen (A127)", {"bullet": True, "bold": True}),
    ("DK 3500 MW enthält DK2, das Modell hat keinen DK2-Zweig (A140)", B),
], size=16)

# 11 Validierung
s = slide("Validierung: Preis auf drei Wochen außerhalb des Trainings",
          "Tages-MAE in EUR/MWh, 21 Tage; validation/ und B3_classes/")
table(s, [
    ["Stand", "März", "Mai", "August", "Mittel"],
    ["Start M2.3", "18,4", "23,6", "17,1", "19,7"],
    ["Start C1+C2", "18,6", "22,8", "17,0", "19,5"],
    ["B3 „Klassen“ (vor C1/C2)", "17,5", "30,4", "21,0", "23,0"],
    ["Negative Preisstunden beob. / Modell", "0 / 0", "41 / 0", "6 / 0", ""],
], L, Inches(1.8), Inches(8.5), col_w=[4, 1.3, 1.3, 1.3, 1.3], size=15, bold_rows=(2,), row_h=0.5)
text(s, L, Inches(4.8), W, Inches(1.8), [
    ("B2 und B4 sind auf den Validierungswochen noch nicht gerechnet (erst nach B9 und Wind-Übernahme)", B),
    ("B3 „Klassen“ verschlechtert vor allem den Mai: Variante „Einzelanlagen“ steht aus", B),
], size=16)

# 12 Offen
s = slide("Nächste Schritte bis zur Abgabe")
text(s, L, Inches(1.4), Inches(7.4), Inches(5.4), [
    ("1  B2a neu rechnen (Müll läuft mit 3,1 GW Dauerleistung, zu hoch)", {"size": 17}),
    ("2  B3 Einzelanlagen gegen Klassen auf der Validierung", {"size": 17}),
    ("3  B4b stündliches Flow-based Market Coupling gegen B4", {"size": 17}),
    ("4  B5–B8 Biomasse, KWK-Mindestbetrieb, Braunkohle-Mindestlast, Bietverhalten EE", {"size": 17}),
    ("5  Wind: Offshore-Kette S1–S5, onshore S6d", {"size": 17}),
    ("6  Validierung, dann M7: Testwoche rechnen und abgeben", {"size": 17}),
], size=17)
text(s, Inches(8.4), Inches(1.4), Inches(4.4), Inches(5), [
    ("Fragen an die Gruppe", {"bold": True, "size": 18}),
    ("Abregelkosten Wind im Redispatch: 300 (C2) oder 595 EUR/MWh (G5)?", B),
    ("Richtung des CH-NTC bestätigen (A127)", B),
], size=16)

# 13 Einschränkungen
s = slide("Einschränkungen")
text(s, L, Inches(1.5), W, Inches(5), [
    ("Trainingswochen liegen in der Stichprobe der Windkurve", B),
    ("Beobachtete Abregelung = Übertragungsnetzbetreiber; Verteilnetze und Solar fehlen darin", B),
    ("Norwegen und Schweden fehlen, Nachbarn mit 1–4 Knoten", B),
    ("NTC nur für CH und DK veröffentlicht, die übrigen Grenzen bleiben bei 0,7", B),
    ("Keine Daten der Testwoche verwendet", B),
], size=20)

prs.save(OUT / "praesentation_B4.pptx")
print("slides:", len(prs.slides))
