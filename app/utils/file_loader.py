import os
import docx
import openpyxl
from PyPDF2 import PdfReader
from unstructured.partition.text import partition_text

class FileLoader:
    @staticmethod
    def load_file(file_path: str) -> str:
        ext = os.path.splitext(file_path)[1].lower()

        if ext == ".pdf":
            return FileLoader._load_pdf(file_path)
        elif ext == ".docx":
            return FileLoader._load_docx(file_path)
        elif ext == ".xlsx":
            return FileLoader._load_excel(file_path)
        elif ext in [".txt", ".md"]:
            return FileLoader._load_text(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    @staticmethod
    def _load_pdf(file_path):
        text = ""
        pdf = PdfReader(file_path)
        for page in pdf.pages:
            text += page.extract_text() + "\n"
        return text

    @staticmethod
    def _load_docx(file_path):
        doc = docx.Document(file_path)
        return "\n".join([para.text for para in doc.paragraphs if para.text.strip()])

    @staticmethod
    def _load_excel(file_path):
        wb = openpyxl.load_workbook(file_path, data_only=True)
        text = ""
        for sheet in wb.sheetnames:
            ws = wb[sheet]
            for row in ws.iter_rows(values_only=True):
                row_text = " | ".join([str(cell) if cell is not None else "" for cell in row])
                text += row_text + "\n"
        return text

    @staticmethod
    def _load_text(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
