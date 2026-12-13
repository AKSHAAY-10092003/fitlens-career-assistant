"""Builds PDF and DOCX copies of a text fixture, so file extraction is tested on real formats.

Run: python tests/make_fixture_files.py
"""
from pathlib import Path

from docx import Document
from fpdf import FPDF

FIXTURES = Path(__file__).parent / "fixtures" / "resumes"
SOURCE = FIXTURES / "priya_data_engineer.txt"


def main() -> None:
    lines = SOURCE.read_text(encoding="utf-8").splitlines()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)
    for line in lines:
        pdf.multi_cell(0, 5, line or " ", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(FIXTURES / "priya_data_engineer.pdf"))

    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    doc.save(str(FIXTURES / "priya_data_engineer.docx"))
    print("wrote PDF and DOCX")


if __name__ == "__main__":
    main()
