#!/usr/bin/env python3
"""Nightfall Console — web administration for an installed DaggerConnect node."""
import os, re, json, secrets, subprocess, time
from pathlib import Path
from functools import wraps
from flask import Flask, request, session, jsonify, send_from_directory, redirect

BASE = Path(__file__).resolve().parent
CONFIG_DIR = Path(os.getenv('DAGGER_CONFIG_DIR', '/etc/DaggerConnect'))
SERVICE_DIRS = [Path('/etc/systemd/system'), Path('/lib/systemd/system'), Path('/usr/lib/systemd/system')]
APP_PASSWORD = os.getenv('NIGHTFALL_PASSWORD', '')
SECRET_KEY = os.getenv('NIGHTFALL_SECRET', '')
HOST = os.getenv('NIGHTFALL_HOST', '127.0.0.1')
PORT = int(os.getenv('NIGHTFALL_PORT', '8787'))
app = Flask(__name__, static_folder='static')
app.secret_key = SECRET_KEY or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=os.getenv('NIGHTFALL_COOKIE_SECURE','0')=='1', MAX_CONTENT_LENGTH=1024*1024)
NAME_RE = re.compile(r'^[A-Za-z0-9_-]{1,80}$')


def run(args, timeout=8):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False, env={**os.environ, 'SYSTEMD_PAGER':'', 'PAGER':'cat'})
        return {'code': p.returncode, 'out': p.stdout[-30000:], 'err': p.stderr[-5000:]}
    except Exception as e:
        return {'code': 1, 'out': '', 'err': str(e)}

def require_login(fn):
    @wraps(fn)
    def inner(*a, **kw):
        if not session.get('ok'):
            return jsonify(error='Authentication required'), 401
        return fn(*a, **kw)
    return inner

def valid_name(s):
    if not isinstance(s, str) or not NAME_RE.fullmatch(s):
        return False
    return True

def service_names():
    names=set()
    if CONFIG_DIR.exists():
        for p in CONFIG_DIR.iterdir():
            if p.suffix in ('.json','.yaml','.yml') and valid_name(p.stem): names.add(p.stem)
    for d in SERVICE_DIRS:
        if d.exists():
            for p in d.glob('*.service'):
                try:
                    txt=p.read_text(errors='ignore')
                    if 'DaggerConnect' in txt or 'DaggerLauncher' in txt:
                        n=p.stem
                        if valid_name(n): names.add(n)
                except OSError: pass
    return sorted(names)

def config_path(name):
    if not valid_name(name): return None
    for suffix in ('.json','.yaml','.yml'):
        p=CONFIG_DIR/(name+suffix)
        if p.exists() and p.is_file(): return p
    return None

def service_state(name):
    r=run(['systemctl','is-active',name+'.service'])
    return 'running' if r['out'].strip()=='active' else ('failed' if run(['systemctl','is-failed',name+'.service'])['out'].strip()=='failed' else 'stopped')

@app.get('/')
def index(): return send_from_directory(str(BASE / 'static'),'index.html')
@app.get('/api/session')
def session_status(): return jsonify(authenticated=bool(session.get('ok')), configured=bool(APP_PASSWORD))
@app.post('/api/login')
def login():
    if not APP_PASSWORD: return jsonify(error='Set NIGHTFALL_PASSWORD before starting the panel.'), 503
    data=request.get_json(silent=True) or {}
    supplied=str(data.get('password',''))
    import hmac
    if hmac.compare_digest(supplied, APP_PASSWORD):
        session.clear(); session['ok']=True
        return jsonify(ok=True)
    time.sleep(.5)
    return jsonify(error='Invalid password'), 401
@app.post('/api/logout')
def logout(): session.clear(); return jsonify(ok=True)

@app.get('/api/overview')
@require_login
def overview():
    names=service_names(); services=[]
    for n in names:
        cp=config_path(n)
        services.append({'name':n,'state':service_state(n),'config':str(cp) if cp else None,'kind': cp.suffix[1:] if cp else 'service'})
    up=run(['uptime','-p'])
    mem=run(['free','-b'])
    disk=run(['df','-B1','/'])
    return jsonify(services=services, count=len(services), running=sum(x['state']=='running' for x in services), uptime=up['out'].strip() or 'Unavailable', memory=mem['out'], disk=disk['out'], config_dir=str(CONFIG_DIR))

@app.get('/api/services')
@require_login
def services(): return jsonify(services=[{'name':n,'state':service_state(n),'has_config':bool(config_path(n))} for n in service_names()])

@app.post('/api/services/<name>/<action>')
@require_login
def service_action(name,action):
    if not valid_name(name): return jsonify(error='Invalid service name'),400
    if action not in ('start','stop','restart','enable','disable'): return jsonify(error='Unsupported action'),400
    if name not in service_names(): return jsonify(error='Service not found in DaggerConnect service list'),404
    r=run(['systemctl',action,name+'.service'],timeout=20)
    return (jsonify(ok=r['code']==0, result=r, state=service_state(name)),200 if r['code']==0 else 400)

@app.get('/api/config/<name>')
@require_login
def get_config(name):
    p=config_path(name)
    if not p: return jsonify(error='Config not found'),404
    try: return jsonify(name=name, filename=p.name, format=p.suffix[1:], content=p.read_text(), modified=int(p.stat().st_mtime))
    except OSError as e: return jsonify(error=str(e)),500

@app.put('/api/config/<name>')
@require_login
def put_config(name):
    p=config_path(name)
    if not p: return jsonify(error='Config not found'),404
    data=request.get_json(silent=True) or {}; content=data.get('content')
    if not isinstance(content,str) or len(content)>900000: return jsonify(error='Invalid or oversized config content'),400
    if p.suffix=='.json':
        try: json.loads(content)
        except json.JSONDecodeError as e: return jsonify(error=f'Invalid JSON at line {e.lineno}, column {e.colno}: {e.msg}'),400
    try:
        backup=p.with_name(p.name+'.bak-'+time.strftime('%Y%m%d-%H%M%S'))
        backup.write_text(p.read_text())
        os.chmod(backup,0o600)
        tmp=p.with_name(p.name+'.tmp')
        tmp.write_text(content.rstrip()+'\n'); os.chmod(tmp,0o600); tmp.replace(p)
        return jsonify(ok=True, backup=str(backup), message='Saved. Restart the service to apply changes.')
    except OSError as e: return jsonify(error=f'Could not save config: {e}. Run the panel with sufficient permissions.'),500

@app.get('/api/logs/<name>')
@require_login
def logs(name):
    if not valid_name(name) or name not in service_names(): return jsonify(error='Service not found'),404
    try: lines=max(10,min(500,int(request.args.get('lines','100'))))
    except ValueError: lines=100
    r=run(['journalctl','-u',name+'.service','--no-pager','-n',str(lines)],timeout=10)
    return jsonify(logs=r['out'] or r['err'], code=r['code'])

@app.get('/api/system')
@require_login
def system_info():
    return jsonify(hostname=run(['hostname']).get('out','').strip(), platform=run(['uname','-srmo']).get('out','').strip(), version='Nightfall Console 1.0.0', root=os.geteuid()==0)

if __name__=='__main__':
    if not APP_PASSWORD:
        raise SystemExit('Refusing to start without NIGHTFALL_PASSWORD. Set a strong password in the environment.')
    if HOST not in ('127.0.0.1','localhost','::1') and os.getenv('NIGHTFALL_ALLOW_REMOTE','')!='yes':
        raise SystemExit('Remote binding blocked. Use localhost + SSH tunnel, or explicitly set NIGHTFALL_ALLOW_REMOTE=yes behind HTTPS/firewall.')
    app.run(host=HOST, port=PORT, debug=False)
