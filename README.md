# LexAI — AI-Powered Virtual Law Firm

> An intelligent legal assistant platform that analyzes contracts, chats with an AI lawyer, generates legal documents, and compares agreements — built for Indian law.

---

## Features

- **Document Analysis** — Upload a PDF, DOCX, or TXT and get a full AI risk report with clause-by-clause breakdown
- **AI Lawyer Chat** — Ask any question about your document and get plain-English answers
- **Clause Rewriter** — AI rewrites risky clauses to be fair and balanced
- **Negotiation Letter Generator** — Auto-draft a professional negotiation letter based on your document's risks
- **Contract Generator** — Generate ready-to-use contracts (NDA, Employment, Service, Rental, etc.) under Indian law
- **Document Comparison** — Compare two contracts side by side and get a verdict on which is safer
- **PDF Report Download** — Export a branded risk report for any analyzed document
- **Multilingual Support** — Get analysis and chat responses in Hindi, Marathi, Tamil, Bengali, Telugu, or Gujarati
- **Secure Auth** — JWT-based login with bcrypt password hashing

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Backend | Python 3.10+, FastAPI, Uvicorn |
| AI | [Groq API](https://console.groq.com) — `llama-3.3-70b-versatile` |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Database | SQLite via SQLAlchemy ORM |
| PDF Parse | PyPDF2 |
| DOCX Parse | python-docx |
| OCR | Tesseract + pytesseract + Pillow |
| PDF Export | ReportLab |

---

## Getting Started

### Prerequisites

- Python 3.10+
- pip
- A free Groq API key → [console.groq.com](https://console.groq.com) (no credit card needed)

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/yuvrajpawar09/lexai.git
cd lexai

# 2. Install dependencies
cd backend
pip install -r requirements.txt

# 3. Set up environment variables
cp .env.example .env
# Open .env and paste your GROQ_API_KEY

# 4. Start the server
python main.py
```

Then open **http://localhost:8000** in your browser.

### Environment Variables

Create `backend/.env` (use `backend/.env.example` as a template):

```env
GROQ_API_KEY=your_groq_api_key_here
JWT_SECRET=change-this-to-a-random-secret-in-production
```

---

## Project Structure

```
lexai/
├── index.html              # Landing page
├── login.html              # Register / Login
├── dashboard.html          # Document list & upload
├── analyze.html            # Analysis report viewer
├── chat.html               # AI lawyer chat
├── generate.html           # Contract generator wizard
├── compare.html            # Document comparison
├── api.js                  # Shared API client, auth helpers, language selector
├── app.js                  # Landing page animations
├── app-style.css           # App shell styles
├── style.css               # Landing page styles
└── backend/
    ├── main.py             # FastAPI server & all API routes
    ├── analyzer.py         # Groq AI — analysis, chat, rewrite, generate, compare
    ├── auth.py             # JWT auth & bcrypt password hashing
    ├── database.py         # SQLAlchemy models (User, Document, Analysis, ChatMessage)
    ├── document_parser.py  # PDF / DOCX / TXT / image (OCR) text extraction
    ├── requirements.txt    # Python dependencies
    └── .env.example        # Environment variable template
```

---

## API Overview

| Endpoint | Method | Description |
|---|---|---|
| `/api/auth/register` | POST | Create account |
| `/api/auth/login` | POST | Login, returns JWT |
| `/api/documents/upload` | POST | Upload document (PDF/DOCX/TXT/image) |
| `/api/documents/{id}/analyze` | POST | Trigger AI analysis (background) |
| `/api/documents/{id}` | GET | Get document + full analysis |
| `/api/documents/{id}/chat` | POST | Send message to AI lawyer |
| `/api/documents/{id}/report` | GET | Download PDF risk report |
| `/api/documents/{id}/rewrite` | POST | Rewrite risky clauses |
| `/api/documents/{id}/negotiation-letter` | POST | Generate negotiation letter |
| `/api/generate-contract` | POST | Generate a new contract |
| `/api/compare` | POST | Compare two documents |
| `/api/health` | GET | Health check |

---

## Supported File Types

| Format | How it's parsed |
|---|---|
| `.pdf` | PyPDF2 text extraction |
| `.docx` / `.doc` | python-docx |
| `.txt` | UTF-8 decode |
| `.png` / `.jpg` / `.jpeg` | Tesseract OCR (requires `tesseract-ocr` system binary) |

Max upload size: **20 MB**

---

## Multilingual Support

LexAI can deliver analysis and chat responses in 7 languages. Switch language from the sidebar — new analyses and chats will be in the selected language.

| Language | Script |
|---|---|
| English | Latin |
| Hindi | Devanagari |
| Marathi | Devanagari |
| Tamil | Tamil |
| Bengali | Bengali |
| Telugu | Telugu |
| Gujarati | Gujarati |

---

## License

MIT License — free to use, modify, and distribute.
