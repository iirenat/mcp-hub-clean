"""
MCP Hub v3 — Working auth, dashboard, widgets, Netflix-style background.
"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import hashlib
import secrets
import sqlite3
import os
import json

app = FastAPI(title="MCP Hub", version="3.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DB_PATH = "/tmp/mcp_hub.db"

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.executescript("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, plan TEXT DEFAULT 'free', created_at TEXT NOT NULL);")
    db.commit()
    db.close()

init_db()

PLANS = {"free":{"name":"Free","price":0},"pro":{"name":"Pro","price":6.99},"enterprise":{"name":"Enterprise","price":14.99},"ultra":{"name":"Ultra","price":34.99}}

WIDGETS = {"agents":{"title":"AI Agents","icon":"🤖","desc":"Manage all your AI agents from one dashboard. Monitor performance, set permissions, and track usage in real-time.","features":["Real-time monitoring","Performance metrics","Access control","Usage analytics"]},"security":{"title":"Security","icon":"🔐","desc":"Enterprise-grade security with OAuth 2.0, SSO, SAML, and LDAP integration.","features":["OAuth 2.0 + SSO","SAML/LDAP","Audit logging","SOC2 compliance"]},"servers":{"title":"MCP Servers","icon":"📂","desc":"Browse and connect to 100+ pre-configured MCP servers.","features":["100+ servers","One-click connect","Custom servers","Auto-discovery"]},"audit":{"title":"Audit Logs","icon":"📝","desc":"Complete audit trail of every action. Export logs for compliance.","features":["Full audit trail","Export to CSV","Real-time alerts","Compliance reports"]},"limits":{"title":"Rate Limiting","icon":"⏱️","desc":"Prevent abuse and control costs with per-user and per-agent rate limits.","features":["Per-user limits","Per-agent quotas","Auto alerts","Cost control"]},"api":{"title":"API Access","icon":"⚡","desc":"Full REST API for automation and integration.","features":["REST API","Webhooks","SDK support","Documentation"]}}

class RegisterReq(BaseModel):
    email: str
    password: str

class LoginReq(BaseModel):
    email: str
    password: str

def create_user(email, password):
    db = get_db()
    if db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        db.close()
        raise ValueError("Email already registered")
    uid = hashlib.md5(f"{email}{secrets.token_hex(8)}".encode()).hexdigest()[:12]
    pw = hashlib.sha256(password.encode()).hexdigest()
    db.execute("INSERT INTO users VALUES (?, ?, ?, 'free', ?)", (uid, email, pw, datetime.now().isoformat()))
    db.commit()
    db.close()
    return {"id": uid, "email": email, "plan": "free"}

def authenticate(email, password):
    db = get_db()
    pw = hashlib.sha256(password.encode()).hexdigest()
    u = db.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, pw)).fetchone()
    db.close()
    if not u:
        raise ValueError("Invalid credentials")
    return dict(u)

def get_user(uid):
    db = get_db()
    u = db.execute("SELECT id, email, plan, created_at FROM users WHERE id = ?", (uid,)).fetchone()
    db.close()
    return dict(u) if u else None

# === HTML ===
HTML_TOP = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MCP Hub</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#06060a;color:#fff;line-height:1.6;overflow-x:hidden}
.bg{position:fixed;top:0;left:0;width:100%;height:100%;z-index:0;background:linear-gradient(135deg,#0a0a1a 0%,#1a0a2e 50%,#0a1a2e 100%)}
.bg::before{content:'';position:absolute;top:0;left:0;width:100%;height:100%;background:radial-gradient(ellipse at 20% 50%,rgba(99,102,241,.15) 0%,transparent 50%),radial-gradient(ellipse at 80% 20%,rgba(168,85,247,.1) 0%,transparent 50%),radial-gradient(ellipse at 50% 80%,rgba(59,130,246,.1) 0%,transparent 50%)}
.content{position:relative;z-index:2}
header{padding:16px 40px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid rgba(255,255,255,.1);background:rgba(6,6,10,.8);backdrop-filter:blur(20px);position:sticky;top:0;z-index:10}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none;color:#fff}
.logo-icon{width:36px;height:36px;background:linear-gradient(135deg,#6366f1,#a855f7);border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:800}
.logo-text{font-size:20px;font-weight:700}
nav{display:flex;align-items:center;gap:24px}
nav a{color:#9ca3af;text-decoration:none;font-size:14px}
nav a:hover{color:#fff}
.btn{background:linear-gradient(135deg,#6366f1,#4f46e5);color:#fff;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;border:none;cursor:pointer;display:inline-block}
.btn:hover{opacity:.9;transform:translateY(-1px);transition:.2s}
.btn-large{padding:14px 28px;font-size:16px}
.btn-outline{background:transparent;border:1px solid rgba(255,255,255,.2)}
.btn-outline:hover{border-color:#6366f1}
.hero{padding:120px 40px 80px;text-align:center;max-width:900px;margin:0 auto}
.hero h1{font-size:52px;font-weight:800;line-height:1.1;margin-bottom:24px;letter-spacing:-2px}
.hero h1 span{background:linear-gradient(135deg,#6366f1,#a855f7);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.hero p{font-size:18px;color:#9ca3af;margin-bottom:40px}
.hero-buttons{display:flex;gap:16px;justify-content:center}
.features{padding:80px 40px}
.features h2{text-align:center;font-size:36px;margin-bottom:60px}
.widgets-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;max-width:1200px;margin:0 auto}
.widget{background:rgba(12,12,20,.8);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:32px;cursor:pointer;transition:.3s}
.widget:hover{border-color:#6366f1;transform:translateY(-4px);background:rgba(12,12,20,.95)}
.widget-icon{width:56px;height:56px;background:linear-gradient(135deg,rgba(99,102,241,.3),rgba(168,85,247,.3));border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:28px;margin-bottom:16px}
.widget h3{font-size:18px;margin-bottom:8px}
.widget p{color:#9ca3af;font-size:14px}
.pricing{padding:80px 40px;background:rgba(12,12,20,.5)}
.pricing h2{text-align:center;font-size:36px;margin-bottom:60px}
.pricing-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;max-width:1100px;margin:0 auto}
.price-card{background:rgba(6,6,10,.8);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:32px;text-align:center;transition:.3s}
.price-card:hover{transform:translateY(-4px)}
.price-card.popular{border-color:#6366f1;background:rgba(99,102,241,.1)}
.price-card h3{font-size:18px;margin-bottom:8px}
.price{font-size:36px;font-weight:800;margin:16px 0}
.price span{font-size:14px;color:#9ca3af}
.price-card .btn{width:100%;display:block;text-align:center;margin-top:16px}
.modal{display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,.9);z-index:100;align-items:center;justify-content:center}
.modal-box{background:#0c0c14;border:1px solid rgba(255,255,255,.1);border-radius:20px;padding:40px;max-width:500px;width:90%;max-height:90vh;overflow-y:auto}
.modal-box h2{font-size:24px;margin-bottom:20px}
.modal-box p{color:#9ca3af;margin-bottom:16px;line-height:1.6}
.modal-box ul{margin:16px 0}
.modal-box li{padding:4px 0;color:#9ca3af;font-size:14px}
.modal-box li::before{content:'•';color:#6366f1;margin-right:8px}
.modal-box input{width:100%;padding:12px;border-radius:8px;border:1px solid rgba(255,255,255,.1);background:#06060a;color:#fff;margin-bottom:12px;box-sizing:border-box}
.modal-box .btn{width:100%;margin-top:8px}
.modal-msg{margin-top:12px;font-size:14px;text-align:center}
footer{padding:40px;border-top:1px solid rgba(255,255,255,.1);display:flex;justify-content:space-between;align-items:center}
footer p{color:#6b7280;font-size:13px}
@media(max-width:768px){.widgets-grid,.pricing-grid{grid-template-columns:1fr}.hero h1{font-size:36px}.hero-buttons{flex-direction:column}}
</style></head>
<body>
<div class="bg"></div>
<div class="content">
<header>
<a href="/" class="logo"><div class="logo-icon">M</div><span class="logo-text">MCP Hub</span></a>
<nav><a href="#features">Features</a><a href="#pricing">Pricing</a><a href="https://github.com/iirenat/mcp-hub-clean">GitHub</a>{NAV}</nav>
</header>
"""

HTML_BOTTOM = """
<footer><p>© 2026 MCP Hub. Open source.</p></footer>
</div>
<div class="modal" id="modal">
<div class="modal-box">
<h2>Create Account</h2>
<input type="email" id="email" placeholder="Email">
<input type="password" id="password" placeholder="Password (6+ chars)">
<button class="btn" onclick="handleAuth()">Create Account</button>
<p class="modal-msg" id="modalMsg"></p>
<button onclick="closeModal()" style="background:none;border:none;color:#6b7280;cursor:pointer;margin-top:16px;">Cancel</button>
</div>
</div>
<div class="modal" id="widgetModal">
<div class="modal-box">
<h2 id="widgetTitle"></h2>
<p id="widgetDesc"></p>
<ul id="widgetFeatures"></ul>
<button class="btn" onclick="closeWidgetModal()">Close</button>
</div>
</div>
<script>
function openModal(){document.getElementById('modal').style.display='flex';document.getElementById('modalMsg').innerHTML=''}
function closeModal(){document.getElementById('modal').style.display='none'}
function openWidgetModal(id){
const w=WIDGETS[id];
document.getElementById('widgetTitle').textContent=w.icon+' '+w.title;
document.getElementById('widgetDesc').textContent=w.desc;
document.getElementById('widgetFeatures').innerHTML=w.features.map(f=>'<li>'+f+'</li>').join('');
document.getElementById('widgetModal').style.display='flex';
}
function closeWidgetModal(){document.getElementById('widgetModal').style.display='none'}
async function handleAuth(){
const e=document.getElementById('email').value,p=document.getElementById('password').value;
if(!e||!p){document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">Fill all fields</span>';return}
try{
const r=await fetch('/api/auth/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:e,password:p})});
const d=await r.json();
if(d.status==='ok'){document.getElementById('modalMsg').innerHTML='<span style="color:#22c55e">✅ Success! Redirecting...</span>';setTimeout(()=>window.location.href='/dashboard',1000)}
else{document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">❌ '+(d.detail||'Error')+'</span>'}
}catch(err){document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">❌ Error</span>'}
}
document.getElementById('modal').addEventListener('click',function(e){if(e.target===this)closeModal()});
document.getElementById('widgetModal').addEventListener('click',function(e){if(e.target===this)closeWidgetModal()});
</script>
</body></html>"""

def render(content="", user=None):
    nav = '<a href="#" class="btn" onclick="openModal()">Get Started</a>' if not user else '<a href="/dashboard">Dashboard</a><a href="/logout">Logout</a>'
    return HTML_TOP.replace("{NAV}", nav) + content + HTML_BOTTOM + f"<script>const WIDGETS={json.dumps(WIDGETS)};</script>"

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    uid = request.cookies.get("user_id")
    user = get_user(uid) if uid else None
    widgets_html = ""
    for wid, w in WIDGETS.items():
        widgets_html += f'<div class="widget" onclick="openWidgetModal(\'{wid}\')"><div class="widget-icon">{w["icon"]}</div><h3>{w["title"]}</h3><p>{w["desc"][:80]}...</p></div>'
    content = f"""
    <section class="hero">
        <h1>Secure your <span>AI agents</span> like enterprise</h1>
        <p>One panel to manage, secure, and monitor all your AI agents.</p>
        <div class="hero-buttons">
            <a href="#" class="btn btn-large" onclick="openModal()">Start Free</a>
            <a href="https://github.com/iirenat/mcp-hub-clean" class="btn btn-large btn-outline">⭐ GitHub</a>
        </div>
    </section>
    <section class="features" id="features">
        <h2>Everything you need</h2>
        <div class="widgets-grid">{widgets_html}</div>
    </section>
    <section class="pricing" id="pricing">
        <h2>Simple, transparent pricing</h2>
        <div class="pricing-grid">
    """
    for pid, p in PLANS.items():
        pop = ' popular' if pid == 'pro' else ''
        content += f'<div class="price-card{pop}"><h3>{p["name"]}</h3><div class="price">${p["price"]}<span>/mo</span></div><a href="#" class="btn{" btn-outline" if pid != "pro" else ""}" onclick="openModal()">{"Start Trial" if pid == "pro" else "Get Started"}</a></div>'
    content += "</div></section>"
    return render(content=content, user=user)

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request):
    uid = request.cookies.get("user_id")
    if not uid:
        return RedirectResponse("/")
    user = get_user(uid)
    if not user:
        return RedirectResponse("/")
    plan = PLANS.get(user["plan"], PLANS["free"])
    content = f"""
    <div style="padding:40px;max-width:800px;margin:0 auto">
        <h1 style="font-size:32px;margin-bottom:24px">Welcome, {user['email']}</h1>
        <div style="background:rgba(12,12,20,.8);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:32px;margin-bottom:24px">
            <h2 style="font-size:20px;margin-bottom:12px">Your Plan: {plan['name']}</h2>
            <p style="color:#9ca3af">Member since: {user['created_at'][:10]}</p>
        </div>
    """
    return render(content=content, user=user)

@app.get("/logout")
async def logout():
    r = RedirectResponse("/")
    r.delete_cookie("user_id")
    return r

@app.post("/api/auth/register")
async def register(req: RegisterReq):
    try:
        u = create_user(req.email, req.password)
        r = HTMLResponse(content=json.dumps({"status":"ok","user":{"id":u["id"],"email":u["email"],"plan":u["plan"]}}))
        r.set_cookie("user_id", u["id"], max_age=86400*30)
        return r
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/auth/login")
async def login(req: LoginReq):
    try:
        u = authenticate(req.email, req.password)
        r = HTMLResponse(content=json.dumps({"status":"ok","user":{"id":u["id"],"email":u["email"],"plan":u["plan"]}}))
        r.set_cookie("user_id", u["id"], max_age=86400*30)
        return r
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

@app.get("/health")
async def health():
    return {"status":"ok","version":"3.0.0"}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
