from fastapi import FastAPI, File, UploadFile
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io

# Path to Tesseract (Windows only, adjust if installed elsewhere)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# Initialize FastAPI
app = FastAPI(title="Invoice OCR API")

@app.post("/extract_text/")
async def extract_text(file: UploadFile = File(...)):
    # Read PDF
    pdf_bytes = await file.read()
    pdf_doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    results = []

    for page_num in range(len(pdf_doc)):
        page = pdf_doc[page_num]
        pix = page.get_pixmap()
        img = Image.open(io.BytesIO(pix.tobytes("png")))

        # OCR extraction
        extracted_text = pytesseract.image_to_string(img)

        results.append({
            "page": page_num + 1,
            "ocr_text": extracted_text
        })

    return {"invoice_results": results}
