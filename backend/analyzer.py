import json
import os
import re
from groq import Groq

MODEL = "llama-3.3-70b-versatile"   # Groq free tier — fast & capable

LANG_NAMES = {
    "hindi":    "Hindi (हिंदी) using Devanagari script",
    "marathi":  "Marathi (मराठी) using Devanagari script",
    "tamil":    "Tamil (தமிழ்) using Tamil script",
    "bengali":  "Bengali (বাংলা) using Bengali script",
    "telugu":   "Telugu (తెలుగు) using Telugu script",
    "gujarati": "Gujarati (ગુજરાતી) using Gujarati script",
}

def _lang_json_note(language: str) -> str:
    """Instruction for JSON-returning functions: keep keys English, values in chosen language."""
    lang = language.lower().strip()
    if lang not in LANG_NAMES:
        return ""
    return (
        f"\n\nCRITICAL LANGUAGE INSTRUCTION: Write ALL text values — summary, explanation, "
        f"risk_reason, recommendation, key_risks items, recommendations items, and "
        f"party_analysis.favors — in {LANG_NAMES[lang]}. "
        f"Keep every JSON key in English exactly as specified above."
    )

def _lang_text_note(language: str) -> str:
    """Instruction for free-text responses: respond entirely in chosen language."""
    lang = language.lower().strip()
    if lang not in LANG_NAMES:
        return ""
    return f"\n\nIMPORTANT: Write your entire response in {LANG_NAMES[lang]}."


def _get_client():
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        raise ValueError(
            "GROQ_API_KEY not set. "
            "Get a FREE key at: https://console.groq.com (no credit card needed)"
        )
    return Groq(api_key=key)


ANALYSIS_PROMPT = """You are an expert legal document analyzer specializing in Indian contract law, employment law, and corporate agreements.

Analyze the following legal document thoroughly and return a detailed JSON analysis. Be comprehensive, identify ALL clauses present, and provide actionable advice.

Document Text:
---
{document_text}
---

Return ONLY valid JSON (no markdown, no explanation outside JSON) in EXACTLY this format:
{{
  "document_type": "e.g. Employment Agreement / NDA / Rental Agreement / Service Contract",
  "summary": "2-3 sentence executive summary of what this document is and the overall risk situation",
  "overall_risk_score": <integer 0-100, higher = more risky>,
  "risk_level": "<HIGH|MEDIUM|LOW>",
  "party_analysis": {{
    "parties": ["Party 1 name", "Party 2 name"],
    "favors": "Which party this agreement seems to favor and why (1-2 sentences)"
  }},
  "key_risks": [
    "Specific risk #1 (be concrete)",
    "Specific risk #2",
    "Specific risk #3"
  ],
  "recommendations": [
    "Specific action you should take #1",
    "Specific action you should take #2",
    "Specific action you should take #3"
  ],
  "clauses": [
    {{
      "id": 1,
      "title": "Short clause name",
      "type": "clause_type_slug",
      "original_text": "The actual text from the document (first 300 chars if long)",
      "explanation": "Plain-English explanation of what this clause means for you (2-3 sentences)",
      "risk_level": "<HIGH|MEDIUM|LOW>",
      "risk_score": <integer 0-100>,
      "risk_reason": "Why this is risky or not (1 sentence)",
      "recommendation": "What you should do or negotiate about this clause"
    }}
  ]
}}

Clause types: non_compete, confidentiality, termination, arbitration, indemnification,
limitation_of_liability, intellectual_property, payment_terms, governing_law, dispute_resolution,
force_majeure, warranty, representations, assignment, notice, amendment, severability,
entire_agreement, non_solicitation, data_privacy, penalty_clause, renewal, jurisdiction, other.

Risk scoring:
- HIGH (70-100): Severely limits rights, one-sided, potentially illegal, major financial exposure
- MEDIUM (40-69): Some restrictions, requires attention, negotiable
- LOW (0-39): Standard terms, fair, industry-normal

Identify at least 5 clauses. Return ONLY JSON."""


CHAT_PROMPT = """You are LexAI's Virtual Lawyer — an expert AI legal assistant specializing in Indian contract law.

You are helping a user understand this legal document:

Document Type: {doc_type}
Summary: {summary}

Full Document:
---
{document_text}
---

Previous conversation:
{history}

User's question: {question}

Instructions:
- Answer specifically about THIS document, referencing actual text when relevant
- Use plain, simple language — not legal jargon
- Be practical and actionable
- Keep responses concise (3-5 paragraphs max), use bullet points for lists
- End with a brief reminder that you are an AI and the user should consult a qualified lawyer"""


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError("Failed to parse AI response as JSON")


def analyze_document(text: str, language: str = "english") -> dict:
    client = _get_client()
    truncated = text[:24000] if len(text) > 24000 else text
    prompt = ANALYSIS_PROMPT.format(document_text=truncated) + _lang_json_note(language)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=4096,
    )
    return _parse_json(response.choices[0].message.content)


def chat_with_document(doc_text: str, doc_type: str, summary: str, question: str, history: list, language: str = "english") -> str:
    client = _get_client()

    history_str = "\n".join(
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
        for m in history[-8:]
    )
    truncated = doc_text[:16000] if len(doc_text) > 16000 else doc_text

    prompt = CHAT_PROMPT.format(
        doc_type=doc_type,
        summary=summary,
        document_text=truncated,
        history=history_str or "No previous conversation.",
        question=question
    ) + _lang_text_note(language)

    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
        max_tokens=1024,
    )
    return response.choices[0].message.content.strip()


def rewrite_risky_clauses(clauses: list, doc_type: str, language: str = "english") -> list:
    client = _get_client()
    results = []
    for clause in clauses:
        prompt = f"""You are an expert legal drafter specializing in Indian contract law.

A "{doc_type}" contract has this risky clause:

Title: {clause.get('title')}
Risk Level: {clause.get('risk_level')} ({clause.get('risk_score')}/100)
Original Text: {clause.get('original_text', '')}
Why Risky: {clause.get('risk_reason', '')}

Rewrite this clause to be FAIR and BALANCED, protecting both parties equally.
Also write a SHORT negotiation talking point (1-2 sentences) the reader can use when discussing this with the other party.

Return ONLY valid JSON:
{{
  "rewritten_clause": "The complete rewritten clause text that is fair and balanced...",
  "negotiation_point": "What to say to the other party when proposing this change..."
}}"""
        prompt += _lang_json_note(language)
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=512,
            )
            data = _parse_json(resp.choices[0].message.content)
            results.append({
                "id": clause.get("id"),
                "title": clause.get("title"),
                "risk_level": clause.get("risk_level"),
                "original_text": clause.get("original_text", ""),
                "rewritten_clause": data.get("rewritten_clause", ""),
                "negotiation_point": data.get("negotiation_point", ""),
            })
        except Exception as e:
            results.append({
                "id": clause.get("id"),
                "title": clause.get("title"),
                "risk_level": clause.get("risk_level"),
                "original_text": clause.get("original_text", ""),
                "rewritten_clause": "Could not rewrite this clause.",
                "negotiation_point": str(e),
            })
    return results


def generate_negotiation_letter(doc_type: str, summary: str, party_analysis: dict, clauses: list, user_name: str, language: str = "english") -> str:
    client = _get_client()
    risky = [c for c in clauses if c.get("risk_level") in ("HIGH", "MEDIUM")]
    clause_list = "\n".join(
        f"- {c['title']} (Risk: {c['risk_level']}): {c.get('recommendation','')}"
        for c in risky
    )
    parties = party_analysis.get("parties", ["Party A", "Party B"])
    other_party = parties[0] if len(parties) > 1 else "the other party"

    prompt = f"""You are a professional legal advisor drafting a formal negotiation letter on behalf of your client.

Document Type: {doc_type}
Summary: {summary}
Client Name: {user_name}
Other Party: {other_party}

Risky clauses that need to be negotiated:
{clause_list}

Write a professional, firm but polite negotiation letter that:
1. Opens with a formal greeting and reference to the contract
2. States that the client has reviewed the contract with their legal advisor
3. Raises each risky clause as a concern with a specific counter-proposal
4. Closes professionally requesting a revised draft
5. Uses formal legal letter format

Make it sound like it was written by a real lawyer. Use today's date. Sign as {user_name} with [Your Designation] placeholder.{_lang_text_note(language)}"""

    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
        max_tokens=2048,
    )
    return resp.choices[0].message.content.strip()


def generate_contract(contract_type: str, party_a: str, party_b: str, details: dict, language: str = "english") -> str:
    client = _get_client()
    details_str = "\n".join(f"- {k}: {v}" for k, v in details.items() if v)

    prompt = f"""You are an expert Indian contract lawyer. Draft a complete, professional, legally sound {contract_type} under Indian law.

Parties:
- Party A: {party_a}
- Party B: {party_b}

Key Terms:
{details_str}

Requirements:
1. Write a complete, ready-to-use contract
2. Include all standard clauses for this type of contract under Indian law
3. Make it FAIR and BALANCED — protecting both parties equally
4. Include: definitions, obligations of each party, payment terms (if applicable), duration, termination, confidentiality, dispute resolution (Indian arbitration), governing law (Indian law), signatures block
5. Use proper legal language and formatting with numbered sections
6. Reference relevant Indian laws (Indian Contract Act 1872, etc.) where appropriate

Write the COMPLETE contract text. Do not add any explanation before or after — just the contract.""" + _lang_text_note(language)

    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=4096,
    )
    return resp.choices[0].message.content.strip()


def compare_documents_ai(name_a: str, text_a: str, name_b: str, text_b: str, language: str = "english") -> dict:
    client = _get_client()
    trunc_a = text_a[:12000]
    trunc_b = text_b[:12000]

    prompt = f"""You are an expert legal document analyst. Compare these two legal documents and provide a detailed comparison.

Document A: "{name_a}"
---
{trunc_a}
---

Document B: "{name_b}"
---
{trunc_b}
---

Return ONLY valid JSON:
{{
  "verdict": "Which document is safer/better for the reader and why (2-3 sentences)",
  "safer_document": "A or B",
  "similarity_score": <integer 0-100, how similar the documents are>,
  "document_a_risk": "<HIGH|MEDIUM|LOW>",
  "document_b_risk": "<HIGH|MEDIUM|LOW>",
  "document_a_score": <integer 0-100>,
  "document_b_score": <integer 0-100>,
  "key_differences": [
    {{
      "topic": "Topic name",
      "document_a": "What document A says about this",
      "document_b": "What document B says about this",
      "winner": "A or B or Tie",
      "reason": "Why this version is better"
    }}
  ],
  "added_in_b": ["Clauses/terms present in B but not in A"],
  "removed_in_b": ["Clauses/terms present in A but not in B"],
  "recommendation": "Specific advice on which to sign and what to negotiate"
}}""" + _lang_json_note(language)

    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=3000,
    )
    return _parse_json(resp.choices[0].message.content)


def generate_pdf_report(analysis: dict, doc_name: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    import io

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            rightMargin=2*cm, leftMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)

    DARK   = colors.HexColor("#080c1a")
    BLUE   = colors.HexColor("#1a56ff")
    HIGH_C = colors.HexColor("#ff4d4d")
    MED_C  = colors.HexColor("#ffaa00")
    LOW_C  = colors.HexColor("#22c55e")
    GRAY   = colors.HexColor("#8892b0")
    WHITE  = colors.white
    RISK_COLOR = {"HIGH": HIGH_C, "MEDIUM": MED_C, "LOW": LOW_C}
    def rc(r): return RISK_COLOR.get(r, GRAY)

    title_s = ParagraphStyle("t",  fontSize=22, fontName="Helvetica-Bold", textColor=DARK, spaceAfter=6)
    h2_s    = ParagraphStyle("h2", fontSize=13, fontName="Helvetica-Bold", textColor=BLUE, spaceBefore=14, spaceAfter=8)
    body_s  = ParagraphStyle("b",  fontSize=10, fontName="Helvetica",      textColor=DARK, spaceAfter=6, leading=14)
    small_s = ParagraphStyle("s",  fontSize=9,  fontName="Helvetica",      textColor=GRAY, spaceAfter=4, leading=13)

    elems = []
    elems.append(Paragraph("LexAI — Legal Risk Report", title_s))
    elems.append(Paragraph(f"Document: {doc_name}", body_s))
    elems.append(Paragraph(f"Type: {analysis.get('document_type', 'Unknown')}", body_s))
    elems.append(HRFlowable(width="100%", thickness=2, color=BLUE))
    elems.append(Spacer(1, 12))

    score = analysis.get("overall_risk_score", 0)
    level = analysis.get("risk_level", "MEDIUM")
    st = Table([["Overall Risk Score", "Risk Level"], [f"{score}/100", level]], colWidths=[8*cm, 8*cm])
    st.setStyle(TableStyle([
        ("BACKGROUND", (0,0),(-1,0), BLUE),    ("TEXTCOLOR", (0,0),(-1,0), WHITE),
        ("BACKGROUND", (1,1),(1,1), rc(level)), ("TEXTCOLOR", (1,1),(1,1), WHITE),
        ("BACKGROUND", (0,1),(0,1), colors.HexColor("#f0f4ff")),
        ("FONTNAME",   (0,0),(-1,-1), "Helvetica-Bold"),
        ("FONTSIZE",   (0,1),(-1,1), 20), ("ALIGN", (0,0),(-1,-1), "CENTER"),
        ("VALIGN",     (0,0),(-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,1),(-1,1), 12), ("BOTTOMPADDING", (0,1),(-1,1), 12),
        ("GRID",       (0,0),(-1,-1), 1, colors.HexColor("#ddd")),
    ]))
    elems += [st, Spacer(1, 16)]

    elems.append(Paragraph("Executive Summary", h2_s))
    elems.append(Paragraph(analysis.get("summary", ""), body_s))

    elems.append(Paragraph("Key Risks", h2_s))
    for r in analysis.get("key_risks", []):
        elems.append(Paragraph(f"• {r}", body_s))

    elems.append(Paragraph("Recommendations", h2_s))
    for r in analysis.get("recommendations", []):
        elems.append(Paragraph(f"✓ {r}", body_s))

    elems += [Spacer(1, 10), HRFlowable(width="100%", thickness=1, color=GRAY)]
    elems.append(Paragraph("Detailed Clause Analysis", h2_s))

    for clause in analysis.get("clauses", []):
        rl = clause.get("risk_level", "LOW")
        ht = Table([[clause.get("title", "Clause"), f"{rl}  {clause.get('risk_score', 0)}/100"]], colWidths=[12*cm, 4*cm])
        ht.setStyle(TableStyle([
            ("BACKGROUND", (0,0),(0,0), colors.HexColor("#f0f4ff")),
            ("BACKGROUND", (1,0),(1,0), rc(rl)), ("TEXTCOLOR", (1,0),(1,0), WHITE),
            ("FONTNAME",   (0,0),(-1,-1), "Helvetica-Bold"), ("FONTSIZE", (0,0),(-1,-1), 10),
            ("ALIGN",      (1,0),(1,0), "CENTER"), ("LEFTPADDING", (0,0),(0,0), 8),
            ("TOPPADDING", (0,0),(-1,-1), 7), ("BOTTOMPADDING", (0,0),(-1,-1), 7),
        ]))
        elems.append(ht)
        elems.append(Paragraph(f"<b>Plain English:</b> {clause.get('explanation', '')}", body_s))
        if clause.get("recommendation"):
            elems.append(Paragraph(f"<b>Action:</b> {clause['recommendation']}", small_s))
        elems.append(Spacer(1, 10))

    elems += [HRFlowable(width="100%", thickness=1, color=GRAY), Spacer(1, 8)]
    elems.append(Paragraph(
        "This report is generated by LexAI for informational purposes only and does not constitute "
        "legal advice. Please consult a qualified legal professional before making any legal decisions.",
        small_s
    ))
    doc.build(elems)
    return buf.getvalue()
