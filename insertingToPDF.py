import io
from pathlib import Path
from datetime import datetime
import pdfplumber
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PyPDF2 import PdfReader, PdfWriter

TEMPLATE_PDF = "przyklad.pdf"
DATA_TXT = "dane.txt"
OUTPUT_PDF = "umowa_wypelniona.pdf"
FONT_PATH = r"C:\Windows\Fonts\arialbd.ttf"   # Arial Bold

def load_data(txt_path):
    with open(txt_path, "r", encoding="utf-8") as f:
        line = f.readline().strip()
    date_str, city, name, address, postal ,IDs, wydany_przez, pesel, nip, kupujacy, kupujacy_ulica, kupujacy_kod, kupujacy_dokument, kupujacy_dokument_wydany, kupujacy_pesel, kupujacy_nip, marka,rok_prod, nr_silnika, nr_podwozia, nr_rejestracyjny, dodatkowe_ustalenia, blank, kwota, kowta_slownie = (line.split(";") + [""]*25)[:25]
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    return {
        "data": f"{date_obj.day}-{date_obj.month}-{date_obj.year}",
        "miasto": city,
        "sprzedajacy": name,
        "adres": address,
        "kod": postal,
        "dokument_toz" : IDs,
        "wydany_przez" : wydany_przez,
        "pesel" : pesel,
        "nip" : nip,
        "kupujacy" : kupujacy,
        "kupujacy_ulica" : kupujacy_ulica,
        "kupujacy_kod" : kupujacy_kod,
        "kupujacy_dokument" : kupujacy_dokument,
        "kupujacy_dokument_wydany" : kupujacy_dokument_wydany,
        "kupujacy_pesel" : kupujacy_pesel,
        "kupujacy_nip" : kupujacy_nip,
        "marka" : marka,
        "rok_prod": rok_prod,
        "nr_silnika" : nr_silnika,
        "nr_podwozia" : nr_podwozia,
        "nr_rejestracyjny" : nr_rejestracyjny,
        "dodatkowe_ustalenia" : dodatkowe_ustalenia,
        "blank" : blank,
        "kwota" : kwota,
        "kowta_slownie" : kowta_slownie,
    }




def detect_dot_runs(pdf_path):
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[0]
        page_width, page_height = page.width, page.height
        chars = page.chars

        def group_chars_by_line(chars, tol=3):
            lines = []
            for ch in sorted(chars, key=lambda c: c['top']):
                for line in lines:
                    if abs(line['top'] - ch['top']) <= tol:
                        line['chars'].append(ch)
                        break
                else:
                    lines.append({'top': ch['top'], 'chars': [ch]})
            return lines

        lines = group_chars_by_line(chars)
        dot_chars = {'.', '·', '•', '․', '\u2022'}
        runs = []
        for line in lines:
            sorted_chars = sorted(line['chars'], key=lambda c: c['x0'])
            run = None
            prev_x1 = None
            for ch in sorted_chars:
                if ch['text'] in dot_chars:
                    if run is None:
                        run = {'x0': ch['x0'], 'x1': ch['x1'],
                               'top': ch['top'], 'bottom': ch['bottom']}
                        prev_x1 = ch['x1']
                    else:
                        gap = ch['x0'] - prev_x1
                        if gap < 5:
                            run['x1'] = ch['x1']
                            run['bottom'] = max(run['bottom'], ch['bottom'])
                            run['top'] = min(run['top'], ch['top'])
                            prev_x1 = ch['x1']
                        else:
                            runs.append(run)
                            run = {'x0': ch['x0'], 'x1': ch['x1'],
                                   'top': ch['top'], 'bottom': ch['bottom']}
                            prev_x1 = ch['x1']
            if run:
                runs.append(run)

        return sorted(runs, key=lambda r: (r['top'], r['x0'])), page_width, page_height

def create_overlay(data, runs, page_w, page_h):
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(page_w, page_h))

    pdfmetrics.registerFont(TTFont("DejaVu", FONT_PATH))
    c.setFont("DejaVu", 11)

    def top_to_y(top): return page_h - top
    c.setFillColorRGB(0, 0, 0)

    fields_map = {
        0: "data",
        1: "miasto",
        2: "sprzedajacy",
        3: "adres",
        4: "kod",
        5: "dokument_toz",
        6: "wydany_przez",
        7: "pesel",
        8: "nip",
        9: "kupujacy",
        10: "kupujacy_ulica",
        11: "kupujacy_kod",
        12: "kupujacy_dokument",
        13: "kupujacy_dokument_wydany",
        14: "kupujacy_pesel",
        15: "kupujacy_nip",
        16: "marka",
        17: "rok_prod",
        18: "nr_silnika",
        19: "nr_podwozia",
        20: "nr_rejestracyjny",
        21: "dodatkowe_ustalenia",
        22: "blank",
        23: "kwota",
        24: "kowta_slownie",

    }
    #pad = 2
    pad = 0
    for idx, key in fields_map.items():
        if idx >= len(runs):
            continue
        run = runs[idx]

        c.setFillColorRGB(1, 1, 1)
        c.rect(run['x0'] - pad,
               top_to_y(run['bottom'] + pad),
               (run['x1'] - run['x0']) + 2*pad,
               (run['bottom'] - run['top']) + 2*pad,
               stroke=0, fill=1)

        c.setFillColorRGB(0, 0, 0)
        value = data.get(key, "")
        c.drawString(run['x0'], top_to_y(run['bottom']) + 2, value)

    c.save()
    packet.seek(0)
    return PdfReader(packet)

def fill_pdf(template_pdf, output_pdf, txt_data):
    data = load_data(txt_data)
    runs, pw, ph = detect_dot_runs(template_pdf)
    overlay = create_overlay(data, runs, pw, ph)

    reader = PdfReader(template_pdf)
    writer = PdfWriter()

    page = reader.pages[0]
    page.merge_page(overlay.pages[0])
    writer.add_page(page)

    for i in range(1, len(reader.pages)):
        writer.add_page(reader.pages[i])

    with open(output_pdf, "wb") as f:
        writer.write(f)

if __name__ == "__main__":
    fill_pdf(TEMPLATE_PDF, OUTPUT_PDF, DATA_TXT)
    print(f"Wygenerowano: {OUTPUT_PDF}")
