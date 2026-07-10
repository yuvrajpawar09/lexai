import json
import os
import uuid
from datetime import datetime
from typing import Optional
from pathlib import Path

# Load .env file if present
_env_file = Path(__file__).parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ[_k.strip()] = _v.strip()

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, BackgroundTasks, status, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from auth import hash_password, verify_password, create_token, get_current_user
from database import get_db, init_db, User, Document, Analysis, ChatMessage
from document_parser import parse_document
from analyzer import analyze_document, chat_with_document, generate_pdf_report

# ── App setup ──────────────────────────────────────────────────────────────────
app = FastAPI(title="LexAI API", version="1.0.0", docs_url=None, redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

STATIC_DIR = os.path.join(os.path.dirname(__file__), "..")
UPLOADS_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)


# ── Pydantic schemas ───────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

class ChatRequest(BaseModel):
    message: str


# ── Auth routes ────────────────────────────────────────────────────────────────
@app.post("/api/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")
    user = User(
        name=req.name.strip(),
        email=req.email.lower().strip(),
        password_hash=hash_password(req.password)
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_token(user.id, user.email)
    return {"token": token, "user": {"id": user.id, "name": user.name, "email": user.email}}


@app.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_token(user.id, user.email)
    return {"token": token, "user": {"id": user.id, "name": user.name, "email": user.email}}


@app.get("/api/auth/me")
def me(current_user: User = Depends(get_current_user)):
    return {"id": current_user.id, "name": current_user.name, "email": current_user.email}


# ── Document routes ────────────────────────────────────────────────────────────
@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if file.size and file.size > 20 * 1024 * 1024:  # 20 MB
        raise HTTPException(status_code=400, detail="File too large (max 20 MB)")

    file_bytes = await file.read()

    try:
        text, pages, file_type = parse_document(file.filename, file_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from document. It may be a scanned image without OCR support.")

    doc = Document(
        user_id=current_user.id,
        original_filename=file.filename,
        file_type=file_type,
        text_content=text,
        status="pending",
        page_count=pages
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.original_filename,
        "file_type": doc.file_type,
        "pages": doc.page_count,
        "status": doc.status,
        "created_at": doc.created_at.isoformat(),
        "char_count": len(text)
    }


@app.post("/api/documents/{doc_id}/analyze")
def start_analysis(
    doc_id: int,
    background_tasks: BackgroundTasks,
    x_language: str = Header(default="english"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status == "analyzing":
        raise HTTPException(status_code=400, detail="Analysis already in progress")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured on server")

    doc.status = "analyzing"
    db.commit()

    background_tasks.add_task(_run_analysis, doc_id, db, x_language)
    return {"status": "analyzing", "message": "Analysis started. Poll /api/documents/{id} for status."}


def _run_analysis(doc_id: int, db: Session, language: str = "english"):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        return
    try:
        result = analyze_document(doc.text_content, language=language)

        # Remove old analysis if exists
        old = db.query(Analysis).filter(Analysis.document_id == doc_id).first()
        if old:
            db.delete(old)
            db.commit()

        analysis = Analysis(
            document_id=doc_id,
            document_type=result.get("document_type", "Unknown"),
            summary=result.get("summary", ""),
            overall_risk_score=float(result.get("overall_risk_score", 50)),
            risk_level=result.get("risk_level", "MEDIUM"),
            key_risks=json.dumps(result.get("key_risks", [])),
            recommendations=json.dumps(result.get("recommendations", [])),
            clauses=json.dumps(result.get("clauses", []))
        )
        # Store party_analysis in summary as JSON prefix
        if result.get("party_analysis"):
            analysis.summary = json.dumps({
                "text": result.get("summary", ""),
                "party_analysis": result.get("party_analysis", {})
            })

        db.add(analysis)
        doc.status = "done"
        db.commit()
    except Exception as e:
        doc.status = "error"
        db.commit()
        print(f"Analysis error for doc {doc_id}: {e}")


@app.get("/api/documents")
def list_documents(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    docs = db.query(Document).filter(Document.user_id == current_user.id).order_by(Document.created_at.desc()).all()
    result = []
    for d in docs:
        item = {
            "id": d.id,
            "filename": d.original_filename,
            "file_type": d.file_type,
            "pages": d.page_count,
            "status": d.status,
            "created_at": d.created_at.isoformat(),
        }
        if d.analysis:
            item["risk_level"] = d.analysis.risk_level
            item["overall_risk_score"] = d.analysis.overall_risk_score
            item["document_type"] = d.analysis.document_type
        result.append(item)
    return result


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    result = {
        "id": doc.id,
        "filename": doc.original_filename,
        "file_type": doc.file_type,
        "pages": doc.page_count,
        "status": doc.status,
        "created_at": doc.created_at.isoformat(),
        "text_preview": doc.text_content[:500] if doc.text_content else "",
    }

    if doc.analysis:
        a = doc.analysis

        # Parse summary
        raw_summary = a.summary or ""
        try:
            parsed = json.loads(raw_summary)
            summary_text = parsed.get("text", raw_summary)
            party_analysis = parsed.get("party_analysis", {})
        except Exception:
            summary_text = raw_summary
            party_analysis = {}

        result["analysis"] = {
            "document_type": a.document_type,
            "summary": summary_text,
            "party_analysis": party_analysis,
            "overall_risk_score": a.overall_risk_score,
            "risk_level": a.risk_level,
            "key_risks": json.loads(a.key_risks or "[]"),
            "recommendations": json.loads(a.recommendations or "[]"),
            "clauses": json.loads(a.clauses or "[]"),
            "created_at": a.created_at.isoformat()
        }

    return result


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    # Cascade delete
    db.query(ChatMessage).filter(ChatMessage.document_id == doc_id).delete()
    db.query(Analysis).filter(Analysis.document_id == doc_id).delete()
    db.delete(doc)
    db.commit()
    return {"success": True}


# ── Chat routes ────────────────────────────────────────────────────────────────
@app.post("/api/documents/{doc_id}/chat")
def send_chat(
    doc_id: int,
    req: ChatRequest,
    x_language: str = Header(default="english"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured")

    history = db.query(ChatMessage).filter(
        ChatMessage.document_id == doc_id
    ).order_by(ChatMessage.created_at.asc()).all()

    history_list = [{"role": m.role, "content": m.content} for m in history]

    doc_type = ""
    summary = ""
    if doc.analysis:
        doc_type = doc.analysis.document_type or ""
        raw = doc.analysis.summary or ""
        try:
            parsed = json.loads(raw)
            summary = parsed.get("text", raw)
        except Exception:
            summary = raw

    try:
        answer = chat_with_document(
            doc_text=doc.text_content,
            doc_type=doc_type,
            summary=summary,
            question=req.message,
            history=history_list,
            language=x_language
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    # Store messages
    user_msg = ChatMessage(document_id=doc_id, user_id=current_user.id, role="user", content=req.message)
    ai_msg = ChatMessage(document_id=doc_id, user_id=current_user.id, role="assistant", content=answer)
    db.add(user_msg)
    db.add(ai_msg)
    db.commit()

    return {"reply": answer}


@app.get("/api/documents/{doc_id}/chat")
def get_chat_history(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    messages = db.query(ChatMessage).filter(
        ChatMessage.document_id == doc_id
    ).order_by(ChatMessage.created_at.asc()).all()
    return [{"role": m.role, "content": m.content, "created_at": m.created_at.isoformat()} for m in messages]


@app.delete("/api/documents/{doc_id}/chat")
def clear_chat(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    db.query(ChatMessage).filter(ChatMessage.document_id == doc_id).delete()
    db.commit()
    return {"success": True}


# ── Report generation ──────────────────────────────────────────────────────────
@app.get("/api/documents/{doc_id}/report")
def download_report(doc_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc or not doc.analysis:
        raise HTTPException(status_code=404, detail="Document or analysis not found")

    a = doc.analysis
    raw_summary = a.summary or ""
    try:
        parsed = json.loads(raw_summary)
        summary_text = parsed.get("text", raw_summary)
        party_analysis = parsed.get("party_analysis", {})
    except Exception:
        summary_text = raw_summary
        party_analysis = {}

    analysis_dict = {
        "document_type": a.document_type,
        "summary": summary_text,
        "party_analysis": party_analysis,
        "overall_risk_score": a.overall_risk_score,
        "risk_level": a.risk_level,
        "key_risks": json.loads(a.key_risks or "[]"),
        "recommendations": json.loads(a.recommendations or "[]"),
        "clauses": json.loads(a.clauses or "[]"),
    }

    try:
        pdf_bytes = generate_pdf_report(analysis_dict, doc.original_filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {e}")

    safe_name = doc.original_filename.rsplit(".", 1)[0] + "_lexai_report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'}
    )


# ── Clause Rewriter ────────────────────────────────────────────────────────────
@app.post("/api/documents/{doc_id}/rewrite")
def rewrite_clauses(doc_id: int, x_language: str = Header(default="english"), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from analyzer import rewrite_risky_clauses
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc or not doc.analysis:
        raise HTTPException(status_code=404, detail="Document or analysis not found")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured")
    clauses = json.loads(doc.analysis.clauses or "[]")
    risky = [c for c in clauses if c.get("risk_level") in ("HIGH", "MEDIUM")]
    if not risky:
        raise HTTPException(status_code=400, detail="No risky clauses found to rewrite")
    try:
        rewrites = rewrite_risky_clauses(risky, doc.analysis.document_type or "", language=x_language)
        return {"rewrites": rewrites}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Negotiation Letter ─────────────────────────────────────────────────────────
@app.post("/api/documents/{doc_id}/negotiation-letter")
def negotiation_letter(doc_id: int, x_language: str = Header(default="english"), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from analyzer import generate_negotiation_letter
    doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
    if not doc or not doc.analysis:
        raise HTTPException(status_code=404, detail="Document or analysis not found")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured")
    a = doc.analysis
    raw = a.summary or ""
    try:
        parsed = json.loads(raw)
        summary = parsed.get("text", raw)
        party = parsed.get("party_analysis", {})
    except Exception:
        summary = raw
        party = {}
    clauses = json.loads(a.clauses or "[]")
    try:
        letter = generate_negotiation_letter(
            doc_type=a.document_type or "",
            summary=summary,
            party_analysis=party,
            clauses=clauses,
            user_name=current_user.name,
            language=x_language
        )
        return {"letter": letter}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Contract Generator ─────────────────────────────────────────────────────────
class ContractRequest(BaseModel):
    contract_type: str
    party_a: str
    party_b: str
    details: dict

@app.post("/api/generate-contract")
def generate_contract_endpoint(req: ContractRequest, x_language: str = Header(default="english"), current_user: User = Depends(get_current_user)):
    from analyzer import generate_contract
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured")
    try:
        contract_text = generate_contract(req.contract_type, req.party_a, req.party_b, req.details, language=x_language)
        return {"contract": contract_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Document Comparison ────────────────────────────────────────────────────────
class CompareRequest(BaseModel):
    doc_id_a: int
    doc_id_b: int

@app.post("/api/compare")
def compare_documents(req: CompareRequest, x_language: str = Header(default="english"), db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from analyzer import compare_documents_ai
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(status_code=503, detail="GROQ_API_KEY not configured")
    doc_a = db.query(Document).filter(Document.id == req.doc_id_a, Document.user_id == current_user.id).first()
    doc_b = db.query(Document).filter(Document.id == req.doc_id_b, Document.user_id == current_user.id).first()
    if not doc_a or not doc_b:
        raise HTTPException(status_code=404, detail="One or both documents not found")
    try:
        result = compare_documents_ai(doc_a.original_filename, doc_a.text_content, doc_b.original_filename, doc_b.text_content, language=x_language)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Health check ───────────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    api_key_set = bool(os.getenv("GROQ_API_KEY"))
    return {
        "status": "ok",
        "api_key_configured": api_key_set,
        "version": "1.0.0"
    }


# ── Serve static frontend files ────────────────────────────────────────────────
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*60)
    print("  LexAI — AI-Powered Virtual Law Firm")
    print("="*60)
    if not os.getenv("GROQ_API_KEY"):
        print("\n  ⚠  WARNING: GROQ_API_KEY not set!")
        print("  Export it before starting:")
        print("  export GROQ_API_KEY=your_key_here\n")
    else:
        print("\n  ✓  GROQ_API_KEY detected")
    print("  Starting server at: http://localhost:8000")
    print("  API docs at:        http://localhost:8000/api/docs")
    print("="*60 + "\n")
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
