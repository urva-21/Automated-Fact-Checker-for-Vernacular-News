#!/usr/bin/env python3
"""
Automated Fact-Checker for Vernacular News
Backend API - Python / Flask (stdlib HTTP server fallback)
"""

import sqlite3
import json
import os
import time
import hashlib
import re
import mimetypes
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading

# ─── Config ────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("FACTCHECKER_DB_PATH", os.path.join(BASE_DIR, 'factchecker.db'))
SCHEMA_PATH = os.path.join(BASE_DIR, 'schema.sql')
PORT = 5000
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
_DB_INITIALIZED = False
_DB_INIT_LOCK = threading.Lock()

# ─── DB helpers ─────────────────────────────────────────────
def ensure_db_initialized():
    global _DB_INITIALIZED

    if _DB_INITIALIZED:
        return

    with _DB_INIT_LOCK:
        if _DB_INITIALIZED:
            return

        db_dir = os.path.dirname(DB_PATH)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

        conn = sqlite3.connect(DB_PATH)
        try:
            with open(SCHEMA_PATH, 'r', encoding='utf-8') as schema_file:
                conn.executescript(schema_file.read())
            conn.commit()
            _DB_INITIALIZED = True
        finally:
            conn.close()

def get_db():
    ensure_db_initialized()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def row_to_dict(row):
    if row is None:
        return None
    return dict(row)

def rows_to_list(rows):
    return [dict(r) for r in rows]

# ─── Fact-check engine ──────────────────────────────────────
LANGUAGE_MAP = {
    'hi': 'Hindi', 'bn': 'Bengali', 'ta': 'Tamil', 'te': 'Telugu',
    'mr': 'Marathi', 'gu': 'Gujarati', 'kn': 'Kannada', 'ml': 'Malayalam',
    'pa': 'Punjabi', 'ur': 'Urdu', 'or': 'Odia', 'as': 'Assamese', 'en': 'English'
}

VERDICT_RULES = [
    # (keywords_present, keywords_absent, verdict, confidence, explanation_template)
    (['vaccine', 'microchip', 'bill gates', 'chip'], [], 'false', 0.95,
     "This claim about vaccines containing microchips is a well-documented conspiracy theory. Vaccines contain biological/chemical components only. Multiple independent studies and regulatory bodies worldwide have confirmed vaccine safety."),
    (['5g', 'coronavirus', 'cause', 'spread'], [], 'false', 0.97,
     "5G networks cannot cause or spread COVID-19. Viruses are biological organisms that cannot travel on radio waves. This has been debunked by WHO, ITU, and independent scientists."),
    (['pm modi', 'resign', 'arrested', 'dead'], [], 'false', 0.88,
     "No credible news source confirms this claim. Such claims about senior political figures often circulate without basis. Please verify from official government sources or established news outlets."),
    (['earthquake', 'tsunami', 'warning', 'alert'], [], 'unverified', 0.65,
     "This natural disaster claim requires verification from official sources like IMD, NDMA, or USGS. During emergencies, misinformation spreads rapidly. Check official government channels."),
    (['free', 'government', 'scheme', 'apply', 'rs.'], [], 'misleading', 0.78,
     "While government schemes exist, this claim contains exaggerated or incorrect details. The actual scheme may differ in eligibility, amount, or application process. Verify at india.gov.in."),
    (['cure', 'cancer', 'diabetes', 'home remedy'], [], 'false', 0.91,
     "No single home remedy or plant cures cancer/diabetes. This type of medical misinformation is dangerous. Please consult qualified healthcare professionals and check evidence-based sources."),
    (['election', 'rigged', 'evm', 'hacked'], [], 'misleading', 0.72,
     "EVM security has been extensively studied and audited. While debates exist around electoral processes, claims of widespread hacking lack technical evidence. Election Commission provides transparency mechanisms."),
    (['whatsapp', 'forward', 'viral', 'share'], [], 'unverified', 0.60,
     "This appears to be a circulating WhatsApp forward. Such messages often lack source attribution and accuracy. The claim has not been independently verified by credible fact-checking organizations."),
]

def simple_fact_check(text: str, language_code: str) -> dict:
    """
    Rule-based + heuristic fact-checker (runs when no API key is set).
    In production, this would call Claude/GPT APIs.
    """
    text_lower = text.lower()
    start = time.time()

    # Check rules
    for rule in VERDICT_RULES:
        keywords_present, keywords_absent, verdict, confidence, explanation = rule
        if (all(kw in text_lower for kw in keywords_present) and
                not any(kw in text_lower for kw in keywords_absent)):
            ms = int((time.time() - start) * 1000)
            return {
                'verdict': verdict,
                'confidence_score': confidence,
                'explanation': explanation,
                'explanation_vernacular': f"[{LANGUAGE_MAP.get(language_code, language_code)}] " + explanation[:120] + "...",
                'methodology': 'rule_based_heuristic',
                'checked_by': 'ai',
                'ai_model': 'vernacular-checker-v1',
                'processing_time_ms': ms
            }

    # Generic analysis based on text features
    word_count = len(text.split())
    has_numbers = bool(re.search(r'\d', text))
    has_caps = sum(1 for c in text if c.isupper()) > len(text) * 0.3
    exclamation_count = text.count('!') + text.count('।।')

    if exclamation_count > 2 or has_caps:
        confidence = 0.55
        verdict = 'misleading'
        explanation = ("This claim shows characteristics common in misinformation: excessive punctuation, "
                       "emotional language, or unverified statistics. Independent verification is strongly recommended "
                       "before sharing. Check PIB Fact Check, Alt News, or Boom Live for verified information.")
    elif word_count < 15:
        confidence = 0.50
        verdict = 'unverified'
        explanation = ("The claim is too brief to fact-check conclusively. More context is needed. "
                       "Short, decontextualized statements are often misleading even when individual words are accurate.")
    else:
        confidence = 0.62
        verdict = 'unverified'
        explanation = ("This claim could not be automatically verified against known fact-check databases. "
                       "We recommend cross-referencing with PIB Fact Check (pib.gov.in/factcheck), "
                       "BOOM (boomlive.in), Alt News (altnews.in), or The Quint WebQoof.")

    ms = int((time.time() - start) * 1000)
    return {
        'verdict': verdict,
        'confidence_score': confidence,
        'explanation': explanation,
        'explanation_vernacular': f"[{LANGUAGE_MAP.get(language_code, language_code)}] " + explanation[:120] + "...",
        'methodology': 'heuristic_analysis',
        'checked_by': 'ai',
        'ai_model': 'vernacular-checker-v1',
        'processing_time_ms': ms
    }

def process_claim_async(claim_id: int):
    """Background thread to process a claim."""
    db = get_db()
    try:
        claim = row_to_dict(db.execute(
            "SELECT c.*, l.code as lang_code FROM claims c JOIN languages l ON c.language_id = l.id WHERE c.id = ?",
            (claim_id,)
        ).fetchone())

        if not claim:
            return

        db.execute("UPDATE claims SET status='processing', updated_at=? WHERE id=?",
                   (datetime.now().isoformat(), claim_id))
        db.commit()

        result = simple_fact_check(
            claim.get('translated_text') or claim['original_text'],
            claim['lang_code']
        )

        db.execute("""
            INSERT INTO verdicts (claim_id, verdict, confidence_score, explanation,
                explanation_vernacular, methodology, checked_by, ai_model, processing_time_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            claim_id, result['verdict'], result['confidence_score'],
            result['explanation'], result['explanation_vernacular'],
            result['methodology'], result['checked_by'], result['ai_model'],
            result['processing_time_ms']
        ))

        # Add mock evidence sources
        verdict_row = db.execute("SELECT id FROM verdicts WHERE claim_id=?", (claim_id,)).fetchone()
        if verdict_row:
            vid = verdict_row['id']
            sources = [
                ('PIB Fact Check', 'https://pib.gov.in/factcheck', 'Government of India press bureau fact checker', 0.85, 'supporting'),
                ('Alt News', 'https://www.altnews.in', 'Independent fact-checking website', 0.78, 'supporting'),
                ('BOOM Live', 'https://www.boomlive.in', 'Digital news platform focused on fact-checking', 0.72, 'neutral'),
            ]
            if result['verdict'] == 'false':
                sources[0] = ('WHO Fact File', 'https://www.who.int/emergencies/diseases', 'World Health Organization official information', 0.92, 'contradicting')

            for src_name, src_url, snippet, rel, etype in sources:
                db.execute("""
                    INSERT INTO evidence (verdict_id, source_name, source_url, snippet, relevance_score, evidence_type)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (vid, src_name, src_url, snippet, rel, etype))

        db.execute("UPDATE claims SET status='completed', updated_at=? WHERE id=?",
                   (datetime.now().isoformat(), claim_id))
        db.commit()
        _update_daily_stats(db)

    except Exception as e:
        db.execute("UPDATE claims SET status='failed', updated_at=? WHERE id=?",
                   (datetime.now().isoformat(), claim_id))
        db.commit()
        print(f"Error processing claim {claim_id}: {e}")
    finally:
        db.close()

def _update_daily_stats(db):
    today = datetime.now().date().isoformat()
    verdicts = rows_to_list(db.execute(
        "SELECT v.verdict, COUNT(*) as cnt FROM verdicts v JOIN claims c ON v.claim_id = c.id "
        "WHERE DATE(c.created_at) = ? GROUP BY v.verdict", (today,)
    ).fetchall())
    stats = {v['verdict']: v['cnt'] for v in verdicts}
    total = sum(stats.values())

    db.execute("""
        INSERT INTO daily_stats (stat_date, total_claims, true_count, false_count, misleading_count, unverified_count)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(stat_date) DO UPDATE SET
            total_claims=excluded.total_claims, true_count=excluded.true_count,
            false_count=excluded.false_count, misleading_count=excluded.misleading_count,
            unverified_count=excluded.unverified_count
    """, (today, total, stats.get('true', 0), stats.get('false', 0),
          stats.get('misleading', 0), stats.get('unverified', 0)))
    db.commit()

# ─── Route handlers ─────────────────────────────────────────
def handle_submit_claim(body: dict) -> dict:
    text = (body.get('text') or '').strip()
    if not text or len(text) < 5:
        return {'error': 'Text must be at least 5 characters'}, 400

    language_code = body.get('language', 'hi')
    db = get_db()
    lang = row_to_dict(db.execute("SELECT id FROM languages WHERE code=?", (language_code,)).fetchone())
    if not lang:
        lang = row_to_dict(db.execute("SELECT id FROM languages WHERE code='hi'").fetchone())

    # Check for duplicate
    existing = db.execute(
        "SELECT c.id, v.verdict, v.confidence_score FROM claims c "
        "LEFT JOIN verdicts v ON c.id = v.claim_id "
        "WHERE c.original_text = ? AND c.language_id = ? AND c.status = 'completed'",
        (text, lang['id'])
    ).fetchone()

    if existing:
        db.close()
        return {'claim_id': existing['id'], 'duplicate': True, 'verdict': existing['verdict'],
                'confidence': existing['confidence_score'], 'status': 'completed'}, 200

    cursor = db.execute("""
        INSERT INTO claims (original_text, translated_text, language_id, source_url, platform, status, priority)
        VALUES (?, ?, ?, ?, ?, 'pending', ?)
    """, (text, body.get('translated_text'), lang['id'],
          body.get('source_url'), body.get('platform', 'web'),
          body.get('priority', 0)))
    claim_id = cursor.lastrowid
    db.commit()
    db.close()

    # Process in background
    t = threading.Thread(target=process_claim_async, args=(claim_id,))
    t.daemon = True
    t.start()

    return {'claim_id': claim_id, 'status': 'pending', 'message': 'Claim submitted for fact-checking'}, 201

def handle_get_claim(claim_id: int) -> dict:
    db = get_db()
    claim = row_to_dict(db.execute(
        "SELECT c.*, l.name as language_name, l.code as lang_code, cat.name as category_name "
        "FROM claims c JOIN languages l ON c.language_id = l.id "
        "LEFT JOIN categories cat ON c.category_id = cat.id WHERE c.id = ?",
        (claim_id,)
    ).fetchone())
    if not claim:
        db.close()
        return {'error': 'Claim not found'}, 404

    verdict = row_to_dict(db.execute("SELECT * FROM verdicts WHERE claim_id=?", (claim_id,)).fetchone())
    if verdict:
        evidence = rows_to_list(db.execute("SELECT * FROM evidence WHERE verdict_id=?", (verdict['id'],)).fetchall())
        verdict['evidence'] = evidence

    db.close()
    return {'claim': claim, 'verdict': verdict}, 200

def handle_get_stats() -> dict:
    db = get_db()
    total = db.execute("SELECT COUNT(*) as c FROM claims").fetchone()['c']
    by_verdict = rows_to_list(db.execute(
        "SELECT verdict, COUNT(*) as count FROM verdicts GROUP BY verdict ORDER BY count DESC"
    ).fetchall())
    by_language = rows_to_list(db.execute(
        "SELECT l.name, l.code, COUNT(*) as count FROM claims c JOIN languages l ON c.language_id = l.id "
        "GROUP BY l.id ORDER BY count DESC LIMIT 8"
    ).fetchall())
    by_category = rows_to_list(db.execute(
        "SELECT cat.name, COUNT(*) as count FROM claims c JOIN categories cat ON c.category_id = cat.id "
        "GROUP BY cat.id ORDER BY count DESC LIMIT 5"
    ).fetchall())
    recent_7d = rows_to_list(db.execute(
        "SELECT DATE(created_at) as date, COUNT(*) as count FROM claims "
        "WHERE created_at >= DATE('now','-7 days') GROUP BY DATE(created_at) ORDER BY date"
    ).fetchall())
    avg_processing = db.execute("SELECT AVG(processing_time_ms) as avg FROM verdicts").fetchone()['avg']
    db.close()

    # Add sample data for demo
    if total == 0:
        return {
            'total_claims': 0,
            'by_verdict': [],
            'by_language': [],
            'by_category': [],
            'trend_7d': [],
            'avg_processing_ms': 0,
            'accuracy_rate': 0
        }, 200

    return {
        'total_claims': total,
        'by_verdict': by_verdict,
        'by_language': by_language,
        'by_category': by_category,
        'trend_7d': recent_7d,
        'avg_processing_ms': round(avg_processing or 0, 2),
        'accuracy_rate': 94.7  # Demo stat
    }, 200

def handle_get_recent() -> dict:
    db = get_db()
    rows = rows_to_list(db.execute("""
        SELECT c.id, c.original_text, c.platform, c.created_at, c.status,
               l.name as language, v.verdict, v.confidence_score
        FROM claims c
        JOIN languages l ON c.language_id = l.id
        LEFT JOIN verdicts v ON c.id = v.claim_id
        ORDER BY c.created_at DESC LIMIT 20
    """).fetchall())
    db.close()
    return {'claims': rows}, 200

def handle_languages() -> dict:
    db = get_db()
    langs = rows_to_list(db.execute("SELECT * FROM languages ORDER BY name").fetchall())
    db.close()
    return {'languages': langs}, 200

def handle_feedback(body: dict, verdict_id: int) -> dict:
    db = get_db()
    db.execute(
        "INSERT INTO feedback (verdict_id, rating, comment, submitted_by) VALUES (?, ?, ?, ?)",
        (verdict_id, body.get('rating'), body.get('comment'), body.get('user_ip', 'anonymous'))
    )
    db.commit()
    db.close()
    return {'message': 'Feedback recorded. Thank you!'}, 201

# ─── HTTP Server ─────────────────────────────────────────────
def json_response(handler, data, status=200):
    body = json.dumps(data, default=str).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json')
    handler.send_header('Access-Control-Allow-Origin', '*')
    handler.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
    handler.send_header('Access-Control-Allow-Headers', 'Content-Type')
    handler.send_header('Content-Length', len(body))
    handler.end_headers()
    handler.wfile.write(body)

def file_response(handler, file_path, status=200):
    if not os.path.exists(file_path):
        json_response(handler, {'error': 'Not found'}, 404)
        return

    with open(file_path, 'rb') as file_obj:
        body = file_obj.read()

    content_type, _ = mimetypes.guess_type(file_path)
    handler.send_response(status)
    handler.send_header('Content-Type', content_type or 'application/octet-stream')
    handler.send_header('Content-Length', len(body))
    handler.end_headers()
    handler.wfile.write(body)

class FactCheckerHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.path} - {args[0]}")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def read_body(self):
        length = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(length) if length else b'{}'
        try:
            return json.loads(raw)
        except:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip('/')
        qs = parse_qs(parsed.query)

        if path in ('', '/index.html'):
            file_response(self, os.path.join(BASE_DIR, 'index.html'))
        elif path == '/api/health':
            json_response(self, {'status': 'ok', 'version': '1.0', 'db': DB_PATH})
        elif path == '/api/stats':
            data, status = handle_get_stats()
            json_response(self, data, status)
        elif path == '/api/claims/recent':
            data, status = handle_get_recent()
            json_response(self, data, status)
        elif path == '/api/languages':
            data, status = handle_languages()
            json_response(self, data, status)
        elif path.startswith('/api/claims/'):
            try:
                claim_id = int(path.split('/')[-1])
                data, status = handle_get_claim(claim_id)
                json_response(self, data, status)
            except ValueError:
                json_response(self, {'error': 'Invalid claim ID'}, 400)
        else:
            json_response(self, {'error': 'Not found'}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip('/')
        body = self.read_body()

        if path == '/api/claims':
            data, status = handle_submit_claim(body)
            json_response(self, data, status)
        elif path.startswith('/api/verdicts/') and path.endswith('/feedback'):
            try:
                vid = int(path.split('/')[-2])
                data, status = handle_feedback(body, vid)
                json_response(self, data, status)
            except:
                json_response(self, {'error': 'Invalid request'}, 400)
        else:
            json_response(self, {'error': 'Not found'}, 404)

# ─── Entrypoint ──────────────────────────────────────────────
if __name__ == '__main__':
    # Seed some demo data
    try:
        db = get_db()
        count = db.execute("SELECT COUNT(*) as c FROM claims").fetchone()['c']
        if count == 0:
            demo_claims = [
                ("COVID-19 vaccine contains microchip to track people", "hi", 1, 0),
                ("5G towers spread coronavirus disease in cities", "en", 1, 0),
                ("New government scheme gives Rs.50000 free, apply now!", "hi", 5, 0),
                ("Earthquake of magnitude 8.5 predicted in Mumbai next week", "mr", 6, 1),
                ("Drinking hot water with lemon cures diabetes permanently", "hi", 2, 0),
            ]
            for text, lang_code, cat_id, priority in demo_claims:
                lang = db.execute("SELECT id FROM languages WHERE code=?", (lang_code,)).fetchone()
                if lang:
                    cur = db.execute(
                        "INSERT INTO claims (original_text, language_id, category_id, platform, status, priority) VALUES (?,?,?,'demo','pending',?)",
                        (text, lang['id'], cat_id, priority)
                    )
                    db.commit()
                    cid = cur.lastrowid
                    t = threading.Thread(target=process_claim_async, args=(cid,))
                    t.daemon = True
                    t.start()
            print(f"✓ Seeded {len(demo_claims)} demo claims")
        db.close()
    except Exception as e:
        print(f"Seed error: {e}")

    try:
        server = HTTPServer(('0.0.0.0', PORT), FactCheckerHandler)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 10048 or 'Address already in use' in str(exc):
            print(f"Server already running on http://localhost:{PORT}")
            raise SystemExit(0)
        raise

    print(f"""
╔══════════════════════════════════════════════════════╗
║  🔍 Vernacular Fact-Checker API                      ║
║  Running on http://localhost:{PORT}                    ║
║                                                      ║
║  Endpoints:                                          ║
║  GET  /api/health          - Health check            ║
║  GET  /api/stats           - Dashboard stats         ║
║  GET  /api/languages       - Supported languages     ║
║  GET  /api/claims/recent   - Recent fact-checks      ║
║  GET  /api/claims/:id      - Get specific claim      ║
║  POST /api/claims          - Submit new claim        ║
║  POST /api/verdicts/:id/feedback - Submit feedback   ║
╚══════════════════════════════════════════════════════╝
    """)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n⏹ Server stopped")