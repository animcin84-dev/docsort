#!/usr/bin/env python3
"""Generate realistic Russian test PDFs for the classifier smoke test.

Requires: reportlab, pillow (pip install reportlab pillow).

Creates in test-data/:
  contract.pdf      - text-based PDF, expected type: Договор
  invoice.pdf       - text-based PDF, expected type: Счет на оплату
  report.pdf        - text-based PDF, expected type: Отчет
  scan_invoice.pdf  - image-only PDF (no text layer), expected type: Счет на оплату
                      Used to verify Russian OCR (Tesseract rus).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "test-data"
OUT.mkdir(exist_ok=True)

FONT_REGULAR = r"C:\Windows\Fonts\arial.ttf"
FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"
if not (os.path.exists(FONT_REGULAR) and os.path.exists(FONT_BOLD)):
    raise SystemExit("Arial fonts not found in C:\\Windows\\Fonts")

pdfmetrics.registerFont(TTFont("Arial", FONT_REGULAR))
pdfmetrics.registerFont(TTFont("Arial-Bold", FONT_BOLD))


def draw_lines(c: canvas.Canvas, lines: list[tuple[str, int, bool]], x: float, y: float) -> float:
    """lines: (text, font_size, bold). Returns next y."""
    for text, size, bold in lines:
        c.setFont("Arial-Bold" if bold else "Arial", size)
        c.drawString(x, y, text)
        y -= size * 1.55
    return y


def make_text_pdf(path: Path, title: str, lines: list[tuple[str, int, bool]]) -> None:
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle(title)
    c.setAuthor("pdf-doc-classifier smoke test")
    y = A4[1] - 24 * mm
    y = draw_lines(c, lines, 20 * mm, y)
    c.setFont("Arial", 9)
    c.drawString(20 * mm, 15 * mm, "Документ сформирован для проверки классификации. Не является офертой.")
    c.showPage()
    c.save()


contract = [
    ("ДОГОВОР ПОСТАВКИ № 14/2026-П", 16, True),
    ("г. Москва                                                                                    12 января 2026 г.", 10, False),
    ("", 8, False),
    ("ООО «Северный Ветер», именуемое в дальнейшем «Поставщик», в лице генерального директора", 11, False),
    ("Иванова Сергея Петровича, действующего на основании Устава, и ООО «Гранит-Строй»,", 11, False),
    ("именуемое в дальнейшем «Покупатель», в лице директора Смирновой Анны Викторовны,", 11, False),
    ("действующей на основании Устава, заключили настоящий договор о нижеследующем.", 11, False),
    ("", 8, False),
    ("1. ПРЕДМЕТ ДОГОВОРА", 12, True),
    ("1.1. Поставщик обязуется передать Покупателю строительные материалы (цемент, песок,", 11, False),
    ("арматуру, кирпич) в ассортименте и количестве согласно заявкам Покупателя, а Покупатель —", 11, False),
    ("принять и оплатить товар в порядке и сроки, предусмотренные настоящим договором.", 11, False),
    ("1.2. Общая стоимость поставляемого товара определяется совокупностью выставленных счетов.", 11, False),
    ("", 8, False),
    ("2. ПРАВА И ОБЯЗАННОСТИ СТОРОН", 12, True),
    ("2.1. Поставщик обязан поставить товар в течение 10 рабочих дней с момента получения заявки.", 11, False),
    ("2.2. Покупатель обязан оплатить товар в течение 5 банковских дней с даты выставления счёта.", 11, False),
    ("2.3. За нарушение сроков поставки Поставщик уплачивает пеню 0,1% от стоимости товара за каждый день.", 11, False),
    ("", 8, False),
    ("3. СРОК ДЕЙСТВИЯ И РАСТОРЖЕНИЕ", 12, True),
    ("3.1. Договор вступает в силу с 12.01.2026 и действует до 31.12.2026.", 11, False),
    ("3.2. Договор может быть расторгнут по соглашению сторон или в судебном порядке.", 11, False),
    ("", 10, False),
    ("РЕКВИЗИТЫ И ПОДПИСИ СТОРОН", 12, True),
    ("Поставщик: ООО «Северный Ветер», ИНН 7701234567, КПП 770101001,", 10, False),
    ("адрес: 127015, г. Москва, ул. Лесная, д. 7, офис 405. Подпись: ___________ / С.П. Иванов /", 10, False),
    ("Покупатель: ООО «Гранит-Строй», ИНН 7707654321, КПП 770701001,", 10, False),
    ("адрес: 125040, г. Москва, Ленинградский пр-т, д. 12, офис 310. Подпись: ___________ / А.В. Смирнова /", 10, False),
]

invoice = [
    ("СЧЕТ НА ОПЛАТУ № 208", 16, True),
    ("от 18 февраля 2026 г.", 11, False),
    ("", 8, False),
    ("Поставщик: ООО «Северный Ветер»", 11, True),
    ("ИНН 7701234567  КПП 770101001", 10, False),
    ("Р/с 40702810900000012345 в ПАО «Банк Открытие», БИК 044525999, к/с 30101810900000000999", 10, False),
    ("", 6, False),
    ("Покупатель: ООО «Гранит-Строй», ИНН 7707654321, КПП 770701001", 11, False),
    ("Адрес доставки: 125040, г. Москва, Ленинградский пр-т, д. 12, стр. 1", 10, False),
    ("", 8, False),
    ("№    Наименование товара, работ, услуг                 Кол-во      Цена, руб.      Сумма, руб.", 11, True),
    ("1    Цемент М500, мешок 50 кг                                  120         540,00          64 800,00", 11, False),
    ("2    Песок строительный мытый, тонна                            30       1 200,00          36 000,00", 11, False),
    ("3    Арматура А500С 12 мм, тонна                                1       32 000,00          32 000,00", 11, False),
    ("", 6, False),
    ("Итого без НДС:                                                                                    132 800,00", 11, False),
    ("НДС 20%:                                                                                           26 560,00", 11, False),
    ("ВСЕГО К ОПЛАТЕ:                                                                                   159 360,00", 13, True),
    ("", 8, False),
    ("Сумма прописью: сто пятьдесят девять тысяч триста шестьдесят рублей 00 копеек, включая НДС 20%.", 10, False),
    ("Всего наименований: 3.  Валюта счёта: российский рубль (RUB).", 10, False),
    ("Счёт действителен к оплате до 25.02.2026. Оплата означает согласие с условиями поставки.", 10, False),
    ("Руководитель: ___________ / С.П. Иванов /     Главный бухгалтер: ___________ / Е.А. Петрова /", 10, False),
]

report = [
    ("ОТЧЕТ О РЕЗУЛЬТАТАХ ХОЗЯЙСТВЕННОЙ ДЕЯТЕЛЬНОСТИ", 15, True),
    ("за IV квартал 2026 года", 12, False),
    ("", 8, False),
    ("Отчётный период: с 01 октября 2026 г. по 31 декабря 2026 г.", 11, False),
    ("Организация: ООО «Северный Ветер». Единица измерения: тыс. руб.", 11, False),
    ("", 8, False),
    ("Основные показатели за отчётный период:", 12, True),
    ("1. Выручка от реализации продукции и услуг                                12 480", 11, False),
    ("2. Себестоимость продаж                                                        7 940", 11, False),
    ("3. Коммерческие и управленческие расходы                                1 920", 11, False),
    ("4. Прибыль от продаж                                                           2 620", 11, False),
    ("5. Чистая прибыль                                                              1 980", 11, False),
    ("6. Рентабельность продаж                                                       21,0%", 11, False),
    ("7. Среднесписочная численность сотрудников                              84 чел.", 11, False),
    ("8. Выработка на одного сотрудника                                             148,6", 11, False),
    ("", 8, False),
    ("Динамика и итоги периода:", 12, True),
    ("По сравнению с III кварталом 2026 года выручка увеличилась на 14,2% за счёт роста", 11, False),
    ("объёмов отгрузки строительных материалов. Затраты выросли на 9,8%, темп роста выручки", 11, False),
    ("опережает темп роста расходов. План по выручке выполнен на 106%.", 11, False),
    ("", 8, False),
    ("Выводы и рекомендации:", 12, True),
    ("По итогам квартала финансовое положение организации оценивается как устойчивое. Рекомендуется", 11, False),
    ("сократить складские запасы, усилить контроль дебиторской задолженности и продолжить работу", 11, False),
    ("над снижением коммерческих расходов. Поставленная цель по прибыли достигнута.", 11, False),
    ("", 12, False),
    ("Директор: ___________ / С.П. Иванов /                20 января 2027 г.", 10, False),
]


def make_scanned_invoice(path: Path) -> None:
    """Render an invoice to a raster image and save it as an image-only PDF."""
    width, height = 1240, 1754  # A4 at ~150 dpi
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    font_path = FONT_REGULAR
    bold_path = FONT_BOLD

    def font(size: int, bold: bool = False):
        return ImageFont.truetype(bold_path if bold else font_path, size)

    x = 90
    y = 100
    d.text((x, y), "СЧЕТ НА ОПЛАТУ № 311", font=font(40, True), fill="black"); y += 65
    d.text((x, y), "от 20 марта 2026 г.", font=font(28), fill="black"); y += 60
    lines = [
        ("Поставщик: ООО «Северный Ветер»", True, 28),
        ("ИНН 7701234567   КПП 770101001", False, 25),
        ("Р/с 40702810900000012345, BANK: ПАО «Банк Открытие», БИК 044525999", False, 24),
        ("", False, 10),
        ("Покупатель: ООО «Гранит-Строй», ИНН 7707654321", True, 27),
        ("", False, 10),
        ("Наименование услуги: доставка строительных материалов", False, 26),
        ("Количество рейсов: 4", False, 26),
        ("Стоимость доставки: 18 000,00 руб.", False, 26),
        ("", False, 10),
        ("Итого без НДС: 15 000,00 руб.", False, 26),
        ("НДС 20%: 3 000,00 руб.", False, 26),
        ("", False, 8),
        ("ВСЕГО К ОПЛАТЕ: 18 000,00 руб.", True, 34),
        ("", False, 10),
        ("Сумма прописью: восемнадцать тысяч рублей 00 копеек.", False, 25),
        ("Счёт выставлен на оплату транспортных услуг. Оплатить до 27.03.2026.", False, 25),
        ("", False, 12),
        ("Руководитель: ____________ / С.П. Иванов /", False, 25),
    ]
    for text, bold, size in lines:
        if text:
            d.text((x, y), text, font=font(size, bold), fill="black")
        y += int(size * 1.65)
    img.save(str(path), "PDF", resolution=150.0)


def main() -> int:
    make_text_pdf(OUT / "contract.pdf", "Договор поставки № 14/2026-П", contract)
    make_text_pdf(OUT / "invoice.pdf", "Счет на оплату № 208", invoice)
    make_text_pdf(OUT / "report.pdf", "Отчет о результатах хозяйственной деятельности", report)
    make_scanned_invoice(OUT / "scan_invoice.pdf")
    for name in ("contract.pdf", "invoice.pdf", "report.pdf", "scan_invoice.pdf"):
        p = OUT / name
        print(f"{name}: {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
