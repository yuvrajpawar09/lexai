# LexAI — AI-Powered Virtual Law Firm

An intelligent legal assistant platform that helps users analyze documents, generate legal content, and get AI-powered legal guidance.

## Features

- **Document Analysis** — Upload and analyze legal documents instantly
- **AI Legal Chat** — Ask legal questions and get intelligent responses
- **Document Comparison** — Compare two legal documents side by side
- **Legal Document Generator** — Generate contracts, agreements, and more
- **Secure Authentication** — Login system to protect your data

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python (FastAPI)
- **AI:** Integrated AI legal analysis engine
- **Database:** SQLite

## Getting Started

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
# Clone the repository
git clone https://github.com/axeadi/lexai.git
cd lexai

# Install backend dependencies
cd backend
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your API keys

# Run the backend server
python main.py
```

Then open `index.html` in your browser.

## Project Structure

```
lexai/
├── index.html          # Home page
├── login.html          # Authentication
├── dashboard.html      # Main dashboard
├── analyze.html        # Document analysis
├── compare.html        # Document comparison
├── generate.html       # Document generator
├── chat.html           # AI legal chat
├── app.js              # Main frontend logic
├── api.js              # API integration
├── style.css           # Styles
└── backend/
    ├── main.py         # FastAPI server
    ├── auth.py         # Authentication
    ├── analyzer.py     # Document analysis
    ├── document_parser.py
    ├── database.py
    └── requirements.txt
```

## License

MIT License — feel free to use and modify.
