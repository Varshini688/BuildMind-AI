import os, json, sqlite3, secrets
from datetime import datetime
from functools import wraps
from io import BytesIO

import requests
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER

load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY') or 'development-only-change-this-secret'
DB_PATH = os.getenv('DATABASE_PATH', 'buildmind.db')

PHASES = [
    ('Pre-construction & approvals', 8), ('Site preparation', 7), ('Foundation', 14),
    ('Structural frame', 22), ('Masonry & enclosure', 13), ('Electrical and plumbing rough-in', 10),
    ('Plastering & waterproofing', 9), ('Flooring, doors & windows', 8), ('Painting & finishes', 6),
    ('Testing, inspection & handover', 3)
]
OPTIONS = ['Construction Planning', 'Material Requirements', 'Budget Estimation', 'Labour Requirements', 'Construction Timeline', 'Risk Analysis', 'Resource Planning']


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as con:
        con.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, created_at TEXT NOT NULL)''')
        con.execute('''CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL,
            payload TEXT NOT NULL, plan TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id))''')

init_db()


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please sign in to continue.', 'info')
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    return wrapper


def csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_urlsafe(24)
    return session['_csrf']
app.jinja_env.globals['csrf_token'] = csrf_token

@app.before_request
def protect_posts():
    if request.method == 'POST' and request.endpoint not in ('register', 'login'):
        sent = request.form.get('_csrf') or request.headers.get('X-CSRF-Token')
        if not sent or not secrets.compare_digest(sent, session.get('_csrf', '')):
            abort(400, 'Security token expired. Refresh the page and try again.')


def current_user():
    if not session.get('user_id'):
        return None
    with db() as con:
        return con.execute('SELECT id,name,email FROM users WHERE id=?', (session['user_id'],)).fetchone()

@app.context_processor
def inject_globals():
    return {'current_user': current_user(), 'active_page': request.endpoint or ''}

@app.route('/')
def index():
    return redirect(url_for('dashboard') if session.get('user_id') else url_for('login'))

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        email = request.form.get('email','').strip().lower()
        password = request.form.get('password','')
        if not name or not email or len(password) < 8:
            flash('Enter your name, a valid email and a password with at least 8 characters.', 'error')
        else:
            try:
                with db() as con:
                    cur = con.execute('INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)',
                        (name,email,generate_password_hash(password),datetime.utcnow().isoformat()))
                    session.clear(); session['user_id'] = cur.lastrowid; session['_csrf'] = secrets.token_urlsafe(24)
                return redirect(url_for('dashboard'))
            except sqlite3.IntegrityError:
                flash('That email is already registered. Please sign in.', 'error')
    return render_template('auth.html', mode='register')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        with db() as con:
            user=con.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        if user and check_password_hash(user['password_hash'],password):
            session.clear(); session['user_id']=user['id']; session['_csrf']=secrets.token_urlsafe(24)
            return redirect(url_for('dashboard'))
        flash('Email or password was not recognised.', 'error')
    return render_template('auth.html', mode='login')

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear(); return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    with db() as con:
        projects=con.execute('SELECT id,name,created_at,updated_at FROM projects WHERE user_id=? ORDER BY updated_at DESC LIMIT 5',(session['user_id'],)).fetchall()
        count=con.execute('SELECT COUNT(*) FROM projects WHERE user_id=?',(session['user_id'],)).fetchone()[0]
    return render_template('dashboard.html', projects=projects, project_count=count)

@app.route('/planner')
@login_required
def planner():
    project_id=request.args.get('project_id',type=int)
    project=None
    if project_id:
        with db() as con: project=con.execute('SELECT * FROM projects WHERE id=? AND user_id=?',(project_id,session['user_id'])).fetchone()
        if project:
            project=dict(project); project['payload']=json.loads(project['payload']); project['plan']=json.loads(project['plan'])
    return render_template('planner.html', options=OPTIONS, project=project)

@app.route('/generate-plan', methods=['POST'])
@login_required
def generate_plan():
    data={k:(v.strip() if isinstance(v,str) else v) for k,v in request.form.items() if k not in ('_csrf','options')}
    required=['project_name','construction_type','location','plot_area','built_area','floors','budget','start_date','end_date']
    if any(not data.get(k) for k in required):
        return jsonify(ok=False,error='Please complete all required project fields.'),400
    try:
        plot=float(data['plot_area']); area=float(data['built_area']); floors=int(data['floors']); budget=float(data['budget'])
        if min(plot,area,budget)<=0 or floors<1 or area>plot*floors*2:
            raise ValueError()
    except (ValueError,TypeError):
        return jsonify(ok=False,error='Check the area, floor count and budget values.'),400
    selected=request.form.getlist('options') or OPTIONS
    payload={**data,'options':selected}
    plan=make_plan(payload)
    plan['mode']='AI-generated' if plan.get('provider') else 'Demo estimate'
    plan.pop('provider',None)
    return jsonify(ok=True,plan=plan,payload=payload,mode=plan['mode'])


def make_plan(p):
    area=float(p['built_area']); floors=int(p['floors']); budget=float(p['budget'])
    # Broad illustrative planning allowances only; not a bill of quantities.
    materials={
      'Cement': round(area*0.38,1), 'Reinforcement steel': round(area*3.6,1),
      'Sand': round(area*0.045,1), 'Bricks / blocks': round(area*8.0), 'Coarse aggregate': round(area*0.075,1)
    }
    budget_split={'Materials':round(budget*.55,2),'Labour':round(budget*.25,2),'Equipment & logistics':round(budget*.10,2),'Professional fees, approvals & contingency':round(budget*.10,2)}
    phases=[]
    for name,pct in PHASES:
        phases.append({'name':name,'share':pct,'duration_days':max(2,round(180*pct/100))})
    demo={
      'summary':f"A preliminary {p['construction_type'].lower()} planning outline for {p['project_name']} in {p['location']}, based on approximately {area:,.0f} sq ft of built-up area across {floors} floor(s).",
      'materials':materials,'budget':budget_split,'total_budget':round(budget,2),'timeline':phases,
      'labour':'Plan for a coordinated site team with a qualified site engineer, supervisor, skilled trades and general workers. Final crew size should be set by the contractor after reviewing drawings, local labour availability and work sequencing.',
      'risks':['Approval and documentation delays','Unverified soil or site conditions','Material price and supply fluctuations','Weather-related schedule changes','Trade coordination and rework','Changes to drawings or owner requirements'],
      'recommendations':['Obtain signed architectural and structural drawings before execution','Confirm soil investigation and site constraints with qualified professionals','Collect local supplier quotations before locking the budget','Build a detailed work programme with contractor and site engineer','Track actual quantities, invoices, safety checks and progress weekly'],
      'assumptions':['Illustrative planning allowances only; no drawings, soil report, specifications or local rates were supplied.','Material quantities are broad early-stage indicators, not a purchase list or structural design.','Timeline is an example planning sequence and must be revised for project size, approvals, weather and contractor capacity.','Budget split is an indicative allocation of the user-entered budget, not a market quotation.'],
      'dates':{'start':p['start_date'],'end':p['end_date']}
    }
    api_key=os.getenv('OPENAI_API_KEY'); base=os.getenv('OPENAI_BASE_URL','https://api.openai.com/v1/chat/completions'); model=os.getenv('OPENAI_MODEL','gpt-4o-mini')
    if api_key:
        prompt=('You are a cautious construction project planning assistant. Return ONLY valid JSON with keys summary, materials (object of illustrative quantities), budget (object of amounts), total_budget, timeline (array of objects name/share/duration_days), labour, risks (array), recommendations (array), assumptions (array). Use metric-independent units as supplied, INR amounts. Do not give structural design, reinforcement schedules, foundation dimensions, or safety-critical instructions. State estimates are preliminary and require review by licensed local professionals. Never claim code compliance. User project data: '+json.dumps(p))
        try:
            r=requests.post(base,headers={'Authorization':f'Bearer {api_key}','Content-Type':'application/json'},json={'model':model,'messages':[{'role':'system','content':'Return compact valid JSON only.'},{'role':'user','content':prompt}],'temperature':0.2},timeout=45)
            r.raise_for_status(); content=r.json()['choices'][0]['message']['content'].strip()
            if content.startswith('```'): content=content.split('\n',1)[1].rsplit('```',1)[0]
            ai=json.loads(content); ai['provider']='configured AI provider'; ai.setdefault('assumptions',[]).append('AI output must be independently checked by qualified local professionals.')
            return ai
        except Exception:
            demo['assumptions'].append('The configured AI service could not be reached, so this result uses the built-in demo estimator.')
    return demo

@app.route('/save-project', methods=['POST'])
@login_required
def save_project():
    try: payload=json.loads(request.form.get('payload','{}')); plan=json.loads(request.form.get('plan','{}'))
    except json.JSONDecodeError: return jsonify(ok=False,error='Invalid project data.'),400
    name=(payload.get('project_name') or '').strip()
    if not name or not plan: return jsonify(ok=False,error='Generate a plan before saving.'),400
    project_id=request.form.get('project_id',type=int); now=datetime.utcnow().isoformat()
    with db() as con:
        if project_id:
            cur=con.execute('UPDATE projects SET name=?,payload=?,plan=?,updated_at=? WHERE id=? AND user_id=?',(name,json.dumps(payload),json.dumps(plan),now,project_id,session['user_id']))
            if not cur.rowcount: return jsonify(ok=False,error='Project not found.'),404
            pid=project_id
        else:
            cur=con.execute('INSERT INTO projects(user_id,name,payload,plan,created_at,updated_at) VALUES(?,?,?,?,?,?)',(session['user_id'],name,json.dumps(payload),json.dumps(plan),now,now)); pid=cur.lastrowid
    return jsonify(ok=True,id=pid,message='Project saved successfully.')

@app.route('/projects')
@login_required
def projects():
    with db() as con: rows=con.execute('SELECT id,name,created_at,updated_at,payload FROM projects WHERE user_id=? ORDER BY updated_at DESC',(session['user_id'],)).fetchall()
    return render_template('projects.html', projects=rows)

@app.route('/project/<int:project_id>/delete', methods=['POST'])
@login_required
def delete_project(project_id):
    with db() as con: con.execute('DELETE FROM projects WHERE id=? AND user_id=?',(project_id,session['user_id']))
    flash('Project deleted.', 'success'); return redirect(url_for('projects'))

@app.route('/project/<int:project_id>/report')
@login_required
def report(project_id):
    with db() as con: row=con.execute('SELECT * FROM projects WHERE id=? AND user_id=?',(project_id,session['user_id'])).fetchone()
    if not row: abort(404)
    p=json.loads(row['payload']); plan=json.loads(row['plan']); buffer=BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=42,leftMargin=42,topMargin=42,bottomMargin=42)
    styles=getSampleStyleSheet(); styles.add(ParagraphStyle(name='BMTitle',parent=styles['Title'],textColor=colors.HexColor('#17366d'),alignment=TA_CENTER,fontSize=20,spaceAfter=14))
    story=[Paragraph('BUILDMIND AI',styles['BMTitle']),Paragraph('Preliminary Construction Planning Report',styles['Heading2']),Spacer(1,10)]
    for label,key in [('Project','project_name'),('Type','construction_type'),('Location','location'),('Built-up area (sq ft)','built_area'),('Floors','floors'),('Budget (INR)','budget')]:
        story.append(Paragraph(f'<b>{label}:</b> {p.get(key,"—")}',styles['BodyText']))
    story += [Spacer(1,12),Paragraph('Planning summary',styles['Heading2']),Paragraph(plan.get('summary',''),styles['BodyText']),Spacer(1,10),Paragraph('Illustrative material allowances',styles['Heading2'])]
    mats=[['Material','Approx. quantity']]+[[str(k),str(v)] for k,v in plan.get('materials',{}).items()]
    t=Table(mats,colWidths=[260,180]); t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eaf2ff')),('TEXTCOLOR',(0,0),(-1,0),colors.HexColor('#17366d')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#d7e1f1')),('PADDING',(0,0),(-1,-1),7)])); story.append(t)
    story += [Spacer(1,12),Paragraph('Budget allocation (INR)',styles['Heading2'])]
    bt=Table([['Category','Indicative amount']]+[[k,f"₹ {v:,.2f}"] for k,v in plan.get('budget',{}).items()],colWidths=[260,180]); bt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#eaf2ff')),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#d7e1f1')),('PADDING',(0,0),(-1,-1),7)])); story.append(bt)
    story += [Spacer(1,12),Paragraph('Timeline outline',styles['Heading2'])]
    for ph in plan.get('timeline',[]): story.append(Paragraph(f"• {ph.get('name','Phase')} — {ph.get('duration_days','—')} indicative days",styles['BodyText']))
    for heading,key in [('Risks','risks'),('Recommendations','recommendations'),('Assumptions & limitations','assumptions')]:
        story += [Spacer(1,10),Paragraph(heading,styles['Heading2'])]
        for item in plan.get(key,[]): story.append(Paragraph('• '+str(item),styles['BodyText']))
    story += [Spacer(1,18),Paragraph('<b>Important:</b> This report is an early-stage planning aid, not a construction drawing, bill of quantities, quotation, permit, or professional engineering advice. Have all quantities, costs, schedules, design and safety matters checked by qualified professionals familiar with the site and local regulations.',styles['Italic'])]
    doc.build(story); buffer.seek(0)
    return send_file(buffer,as_attachment=True,download_name=f"BuildMind_{row['id']}_Report.pdf",mimetype='application/pdf')

@app.route('/workspace/<section>')
@login_required
def workspace(section):
    allowed={'materials':'Material Estimator','costs':'Cost Estimator','timeline':'Timeline','security':'Security Centre','readiness':'Launch Readiness','assistant':'AI Assistant','reports':'Reports','settings':'Profile & Settings'}
    if section not in allowed: abort(404)
    with db() as con: rows=con.execute('SELECT id,name,updated_at FROM projects WHERE user_id=? ORDER BY updated_at DESC',(session['user_id'],)).fetchall()
    return render_template('workspace.html', section=section, section_title=allowed[section], projects=rows)

@app.errorhandler(400)
def bad_request(e): return render_template('error.html',code=400,message=getattr(e,'description','Bad request')),400

if __name__ == '__main__':
    app.run(host='127.0.0.1',port=int(os.getenv('PORT',5000)),debug=os.getenv('FLASK_DEBUG','false').lower()=='true')
