# 🔍 SatyaCheck — Automated Fact-Checker for Vernacular News

> AI-powered misinformation detection for Indian vernacular social media at scale.

## 📁 Project Structure

```
fact-checker/
├── frontend/
│   └── index.html          # Full single-page app (HTML + CSS + JS)
├── backend/
│   └── app.py              # Python HTTP server + fact-check engine
├── database/
│   ├── schema.sql           # Full SQLite schema
│   └── factchecker.db       # Auto-generated database (after first run)
└── README.md
```

## 🚀 Quick Start

### 1. Start the Backend
```bash
cd backend
python3 app.py
# Server starts on http://localhost:5000
```

### 2. Open the Frontend
```bash
# Simply open in browser:
open frontend/index.html
# OR serve locally:
cd frontend && python3 -m http.server 8080
```

## 🌐 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/stats` | Dashboard statistics |
| GET | `/api/languages` | Supported languages |
| GET | `/api/claims/recent` | Recent fact-checks |
| GET | `/api/claims/:id` | Get claim + verdict |
| POST | `/api/claims` | Submit new claim |
| POST | `/api/verdicts/:id/feedback` | Rate a verdict |

### POST /api/claims — Example
```json
{
  "text": "COVID-19 vaccine contains microchip",
  "language": "hi",
  "platform": "whatsapp",
  "source_url": "https://..."
}
```

### Response
```json
{
  "claim_id": 1,
  "status": "pending",
  "message": "Claim submitted for fact-checking"
}
```

## 🗄️ Database Schema

| Table | Purpose |
|-------|---------|
| `languages` | 12 Indian languages + scripts |
| `categories` | News categories (Politics, Health, etc.) |
| `claims` | Submitted claims with status tracking |
| `verdicts` | AI-generated verdicts + explanations |
| `evidence` | Supporting/contradicting source links |
| `claim_clusters` | Duplicate/similar claim grouping |
| `feedback` | User ratings on verdict accuracy |
| `daily_stats` | Aggregated daily analytics |

## 🤖 Supported Languages

| Code | Language | Script |
|------|----------|--------|
| hi | Hindi | Devanagari |
| bn | Bengali | Bengali |
| ta | Tamil | Tamil |
| te | Telugu | Telugu |
| mr | Marathi | Devanagari |
| gu | Gujarati | Gujarati |
| kn | Kannada | Kannada |
| ml | Malayalam | Malayalam |
| pa | Punjabi | Gurmukhi |
| ur | Urdu | Nastaliq |
| or | Odia | Odia |
| as | Assamese | Bengali |

## 🏗️ Architecture

```
[Browser Frontend]
    │ HTTP/JSON
    ▼
[Python Backend :5000]
    ├── Claim submission
    ├── Async processing (threading)
    ├── Rule-based + heuristic analysis
    └── Evidence source lookup
    │
    ▼
[SQLite Database]
    ├── claims
    ├── verdicts
    └── evidence
```

## 🔌 Adding Real AI (Claude API)

Replace `simple_fact_check()` in `app.py` with:

```python
import anthropic

def ai_fact_check(text, language_code):
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        messages=[{
            "role": "user",
            "content": f"""Fact-check this claim in {LANGUAGE_MAP[language_code]}:

"{text}"

Return JSON:
{{
  "verdict": "true|false|misleading|unverified",
  "confidence_score": 0.0-1.0,
  "explanation": "...",
  "key_evidence": ["..."]
}}"""
        }]
    )
    return json.loads(response.content[0].text)
```

Set `ANTHROPIC_API_KEY` environment variable before running.

## 📊 Verdict Types

| Verdict | Meaning |
|---------|---------|
| ✅ TRUE | Verified as accurate |
| ❌ FALSE | Factually incorrect / misinformation |
| ⚠️ MISLEADING | Contains partial truths but misleads |
| ❓ UNVERIFIED | Cannot be verified with available sources |
| 🎭 SATIRE | Satire or parody content |
| 📅 OUTDATED | Was true but no longer accurate |

## 🛣️ Roadmap

- [ ] Integrate Claude API for real AI fact-checking
- [ ] WhatsApp Business API integration for direct submissions
- [ ] Hindi/Devanagari OCR for image-based misinformation
- [ ] Similarity clustering to group duplicate claims
- [ ] Partner with PIB, AltNews, BOOM for verified evidence
- [ ] Mobile app (React Native)
- [ ] Telegram bot integration

## 📜 License
MIT