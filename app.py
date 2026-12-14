import os, json, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, abort
from dotenv import load_dotenv
from services.ai_service import analyze_brief
from services.pricing_engine import load_rate_card, calculate_quote
from services.proposal_generator import create_pdf
from services.sample_data import SAMPLE_BRIEFS

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024
app.secret_key = os.getenv('FLASK_SECRET_KEY') or os.urandom(32)

RATE_CARD_PATH = BASE_DIR / 'data' / 'rate_card.csv'

# Vercel serverless functions need writable temporary storage.
# Keep the original data directory for local development.
if os.getenv('VERCEL'):
    RUNTIME_DIR = Path('/tmp/briefcraft')
else:
    RUNTIME_DIR = BASE_DIR

DB_PATH = RUNTIME_DIR / 'data' / 'proposals.sqlite3'
GENERATED_DIR = RUNTIME_DIR / 'generated_proposals'

DB_PATH.parent.mkdir(parents=True, exist_ok=True)
GENERATED_DIR.mkdir(parents=True, exist_ok=True)


def db():
    con=sqlite3.connect(DB_PATH); con.row_factory=sqlite3.Row; return con

def init_db():
    with db() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS proposals (id TEXT PRIMARY KEY, title TEXT NOT NULL, brief TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL)''')

def clean_payload(data):
    if not isinstance(data,dict): raise ValueError('Proposal data must be an object.')
    for key in ['project_title','client_summary','whatsapp_summary','timeline','deadline_text']:
        data[key]=str(data.get(key,'') or '')[:4000]
    for key in ['deliverables','features','out_of_scope','assumptions','clarification_questions']:
        val=data.get(key,[]); data[key]=[str(x)[:1000] for x in val[:30]] if isinstance(val,list) else []
    data['milestones']=data.get('milestones',[])[:12]
    budget=data.get('budget_amount')
    if budget is not None:
        try:
            budget=float(budget)
            if budget < 0 or budget > 100000000000: raise ValueError()
            data['budget_amount']=budget
        except (TypeError,ValueError): data['budget_amount']=None
    return data

@app.get('/')
def index(): return render_template('index.html',samples=SAMPLE_BRIEFS)

@app.get('/api/health')
def health():
    load_dotenv(BASE_DIR/'.env',override=False)
    return jsonify({'status':'ok','ai_configured':bool(os.getenv('GEMINI_API_KEY')),'model':os.getenv('GEMINI_MODEL','gemini-2.5-flash'),'proposal_history':'enabled'})

@app.post('/api/analyze')
def analyze():
    payload=request.get_json(silent=True) or {}; brief=str(payload.get('brief') or '').strip()
    if len(brief)<15: return jsonify({'error':'Please enter a little more detail (at least 15 characters).'}),400
    try:
        rates=load_rate_card(RATE_CARD_PATH)
        result=analyze_brief(brief,rates=rates)
        result['quote']=calculate_quote(result.get('line_items',[]),rates)
        result['source_mode']='Gemini AI' if result.get('_ai_used') else 'Local fallback'
        result['ai_status']=result.pop('_ai_status','')
        result.pop('_ai_used',None)
        return jsonify(result)
    except Exception as exc:
        app.logger.exception('Analysis failed'); return jsonify({'error':f'Could not analyze this brief: {exc}'}),500

@app.post('/api/reprice')
def reprice():
    payload=request.get_json(silent=True) or {}
    try: return jsonify(calculate_quote(payload.get('line_items',[]),load_rate_card(RATE_CARD_PATH)))
    except Exception as exc: return jsonify({'error':str(exc)}),400

@app.post('/api/proposal')
def proposal():
    data=request.get_json(silent=True) or {}
    try:
        data=clean_payload(data); data['quote']=calculate_quote(data.get('line_items',[]),load_rate_card(RATE_CARD_PATH))
        GENERATED_DIR.mkdir(exist_ok=True)
        filename=f"proposal_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.pdf"
        path=GENERATED_DIR/filename; create_pdf(data,str(path))
        return send_file(path,as_attachment=True,download_name=filename,mimetype='application/pdf')
    except Exception as exc:
        app.logger.exception('PDF generation failed'); return jsonify({'error':str(exc)}),400

@app.post('/api/proposals/save')
def save_proposal():
    data=request.get_json(silent=True) or {}
    try:
        data=clean_payload(data); data['quote']=calculate_quote(data.get('line_items',[]),load_rate_card(RATE_CARD_PATH))
        pid=uuid.uuid4().hex[:12]; created=datetime.now(timezone.utc).isoformat()
        with db() as con: con.execute('INSERT INTO proposals VALUES (?,?,?,?,?)',(pid,data.get('project_title') or 'Untitled proposal',str(data.get('client_summary',''))[:4000],json.dumps(data,ensure_ascii=False),created))
        return jsonify({'id':pid,'created_at':created,'message':'Proposal saved to local history.'}),201
    except Exception as exc: return jsonify({'error':str(exc)}),400

@app.get('/api/proposals')
def list_proposals():
    with db() as con: rows=con.execute('SELECT id,title,brief,created_at FROM proposals ORDER BY created_at DESC LIMIT 50').fetchall()
    return jsonify([dict(r) for r in rows])

@app.get('/api/proposals/<pid>')
def get_proposal(pid):
    with db() as con: row=con.execute('SELECT payload FROM proposals WHERE id=?',(pid,)).fetchone()
    if not row: return jsonify({'error':'Saved proposal not found.'}),404
    data=json.loads(row['payload']); data['quote']=calculate_quote(data.get('line_items',[]),load_rate_card(RATE_CARD_PATH)); return jsonify(data)

@app.get('/api/rate-card')
def rate_card():
    rates=load_rate_card(RATE_CARD_PATH)
    return jsonify([{'service_id':k,'service':v['service'],'unit':v['unit'],'rate':float(v['rate']),'currency':v['currency']} for k,v in rates.items()])

@app.errorhandler(413)
def too_large(_): return jsonify({'error':'Request is too large. Please keep the brief under 200 KB.'}),413

init_db()
if __name__=='__main__': app.run(host='127.0.0.1',port=int(os.getenv('PORT','5000')),debug=os.getenv('FLASK_DEBUG','false').lower()=='true')
