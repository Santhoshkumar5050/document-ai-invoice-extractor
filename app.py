# app.py
import streamlit as st
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
import pandas as pd
import re
from datetime import datetime

# ---------------------------------------
# CONFIGURATION
# ---------------------------------------
st.set_page_config(
    page_title="📄 Multi-Invoice AI Extractor",
    page_icon="🤖",
    layout="wide",
)

# Path to Tesseract (adjust if installed elsewhere)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ---------------------------------------
# HELPER FUNCTIONS
# ---------------------------------------
def avg_conf_for_value(value, data):
    """Compute average OCR confidence for matched text."""
    if not value:
        return 0.0
    words = data.get("text", [])
    confs = data.get("conf", [])
    matched_conf = []
    for i, w in enumerate(words):
        try:
            c_val = int(confs[i])
        except (ValueError, TypeError):
            continue
        if c_val >= 0 and value.lower() in w.lower():
            matched_conf.append(c_val)
    return round(sum(matched_conf) / len(matched_conf), 2) if matched_conf else 0.0


def ocr_with_data(img):
    """Run OCR on an image and return full data."""
    return pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)


def extract_text_from_pdf(file):
    """Extract text and OCR data from a PDF."""
    pdf_doc = fitz.open(stream=file.read(), filetype="pdf")
    full_text, all_data = "", []

    for page_num, page in enumerate(pdf_doc):
        pix = page.get_pixmap()
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        data = ocr_with_data(img)
        all_data.append(data)
        full_text += " ".join([w for w in data["text"] if w.strip() != ""]) + "\n"

    merged = {"text": [], "conf": []}
    for d in all_data:
        merged["text"].extend(d["text"])
        merged["conf"].extend(d["conf"])
    return full_text, merged


def extract_text_from_image(file):
    """Extract text and OCR data from an image."""
    img = Image.open(file)
    data = ocr_with_data(img)
    text = " ".join([w for w in data["text"] if w.strip()])
    return text, data


def parse_invoice(text, data):
    """Extract key invoice details with regex + confidence scoring."""
    invoice_number = re.search(r"(INV[-\d]+)", text, re.IGNORECASE)
    date = re.search(r"(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4})", text)
    total = re.search(
        r"(Grand\s*Tot[aoi1l]{1}|Total\s*Amount|Total)\s*[:=\-]?\s*[₹Rs]*\s*([\d,\.]+)",
        text, re.IGNORECASE,
    )
    vendor = re.search(
        r"Bill To:\s*(.+?)(?:Description|Invoice\s*No|Date|Grand\s*Total|Total)",
        text, re.IGNORECASE | re.DOTALL,
    )

    inv = invoice_number.group(1) if invoice_number else ""
    dt = date.group(1) if date else ""
    tot = total.group(2) if total else ""
    ven = vendor.group(1).strip().replace("\n", ", ") if vendor else ""

    return {
        "Invoice Number": inv,
        "Confidence (Invoice)": avg_conf_for_value(inv, data),
        "Date": dt,
        "Confidence (Date)": avg_conf_for_value(dt, data),
        "Vendor": ven,
        "Confidence (Vendor)": avg_conf_for_value(ven, data),
        "Total Amount": tot,
        "Confidence (Total)": avg_conf_for_value(tot, data),
    }

# ---------------------------------------
# STREAMLIT UI
# ---------------------------------------
st.markdown("<h1 style='text-align:center;'>📄 Multi-Invoice AI Extractor</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align:center;color:gray;'>Extract key fields from invoices (PDF or image) with confidence scores</p>", unsafe_allow_html=True)

uploaded_files = st.file_uploader(
    "📂 Upload Multiple Invoices", type=["pdf", "png", "jpg", "jpeg"], accept_multiple_files=True
)

if uploaded_files:
    progress_bar = st.progress(0)
    results = []

    for idx, uploaded_file in enumerate(uploaded_files):
        st.write(f"🔹 Processing: **{uploaded_file.name}**")
        try:
            if "pdf" in uploaded_file.type:
                text, ocr_data = extract_text_from_pdf(uploaded_file)
            else:
                text, ocr_data = extract_text_from_image(uploaded_file)

            parsed = parse_invoice(text, ocr_data)
            parsed["File Name"] = uploaded_file.name

            # ✅ Ensure all expected keys exist
            for k in [
                "Invoice Number", "Confidence (Invoice)",
                "Date", "Confidence (Date)",
                "Vendor", "Confidence (Vendor)",
                "Total Amount", "Confidence (Total)",
            ]:
                parsed.setdefault(k, "")

            results.append(parsed)
        except Exception as e:
            st.error(f"❌ Error processing {uploaded_file.name}: {e}")

        progress_bar.progress((idx + 1) / len(uploaded_files))

    st.success("✅ Extraction Complete!")

    # Build DataFrame safely
    df = pd.DataFrame(results)
    expected_cols = [
        "File Name", "Invoice Number", "Confidence (Invoice)",
        "Date", "Confidence (Date)", "Vendor", "Confidence (Vendor)",
        "Total Amount", "Confidence (Total)"
    ]
    df = df.reindex(columns=expected_cols)

    st.subheader("📊 Extracted Invoice Data")
    st.dataframe(df, use_container_width=True)

    # Download option
    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download Results as CSV",
        data=csv,
        file_name=f"invoice_extraction_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
        mime="text/csv",
    )

else:
    st.info("👆 Upload one or more invoice files (PDF or images) to begin extraction.")
