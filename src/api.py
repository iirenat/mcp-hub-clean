"""
MCP Hub — Simple, clean, working version.
No external payment libraries needed.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import hashlib
import secrets
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

app = FastAPI(title="MCP Hub", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# === Data Store (file-based) ===
DATA_DIR = "/tmp/mcp_hub_data"
os.makedirs(DATA_DIR, exist_ok=True)

def load_json(name):
    path = os.path.join(DATA_DIR, name)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}

def save_json(name, data):
    path = os.path.join(DATA_DIR, name)
    with open(path, "w") as f:
        json.dump(data, f)

# === Plans ===
PLANS = {
    "free": {"name": "Free", "price": 0, "agents": 1, "servers": 3},
    "pro": {"name": "Pro", "price": 6.99, "agents": 10, "servers": 50},
    "enterprise": {"name": "Enterprise", "price": 14.99, "agents": 100, "servers": 999},
    "ultra": {"name": "Ultra", "price": 99.99, "agents": 99999, "servers": 99999},
}

# === Models ===
class RegisterReq(BaseModel):
    email: str
    password: str

class LoginReq(BaseModel):
    email: str
    password: str

# === Auth ===
def register_user(email, password):
    users = load_json("users.json")
    for u in users.values():
        if u["email"] == email:
            raise ValueError("Email already registered")
    uid = hashlib.md5(email.encode()).hexdigest()[:12]
    users[uid] = {
        "id": uid, "email": email,
        "password": hashlib.sha256(password.encode()).hexdigest(),
        "plan": "free", "created_at": datetime.now().isoformat()
    }
    save_json("users.json", users)
    return users[uid]

def login_user(email, password):
    users = load_json("users.json")
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    for u in users.values():
        if u["email"] == email and u["password"] == pw_hash:
            return u
    raise ValueError("Invalid email or password")

# === HTML Page ===
HTML = """<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MCP Hub — Enterprise Security for AI Agents</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#06060a;color:#fff;line-height:1.6}
header{padding:16px 40px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1a1a2e;position:sticky;top:0;background:rgba(6,6,10,.9);backdrop-filter:blur(20px);z-index:100}
.logo{display:flex;align-items:center;gap:10px}
.logo-icon{width:36px;height:36px;background:linear-gradient(135deg,#6366f1,#a855f7);border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:16px}
.logo-text{font-size:20px;font-weight:700}
nav{display:flex;align-items:center;gap:32px}
nav a{color:#9ca3af;text-decoration:none;font-size:14px;font-weight:500}
nav a:hover{color:#fff}
.btn{background:linear-gradient(135deg,#6366f1,#4f46e5);color:#fff;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;border:none;cursor:pointer}
.btn:hover{opacity:.9}
.btn-large{padding:16px 32px;font-size:16px;border-radius:12px}
.btn-outline{background:transparent;border:1px solid #1a1a2e}
.hero{padding:100px 40px 80px;text-align:center;max-width:900px;margin:0 auto}
.hero h1{font-size:56px;font-weight:800;line-height:1.1;margin-bottom:24px;letter-spacing:-2px}
.hero h1 span{background:linear-gradient(135deg,#6366f1,#a855f7);-webkit-background-clip:text;-webkit-text-fill-color:transparent}
.hero p{font-size:20px;color:#9ca3af;margin-bottom:40px}
.hero-buttons{display:flex;gap:16px;justify-content:center;margin-bottom:60px}
.features{padding:80px 40px}
.features h2{text-align:center;font-size:36px;margin-bottom:60px}
.features-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;max-width:1200px;margin:0 auto}
.feature-card{background:#0c0c14;border:1px solid #1a1a2e;border-radius:16px;padding:32px}
.feature-card:hover{border-color:#6366f1;transform:translateY(-4px);transition:.2s}
.feature-icon{width:48px;height:48px;background:linear-gradient(135deg,rgba(99,102,241,.2),rgba(168,85,247,.2));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:24px;margin-bottom:20px}
.feature-card h3{font-size:18px;margin-bottom:8px}
.feature-card p{color:#9ca3af;font-size:14px}
.pricing{padding:80px 40px;background:#0c0c14;border-top:1px solid #1a1a2e}
.pricing h2{text-align:center;font-size:36px;margin-bottom:60px}
.pricing-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;max-width:1100px;margin:0 auto}
.price-card{background:#06060a;border:1px solid #1a1a2e;border-radius:16px;padding:32px;text-align:center}
.price-card.popular{border-color:#6366f1}
.price-card h3{font-size:18px;margin-bottom:8px}
.price-card .price{font-size:36px;font-weight:800;margin:16px 0}
.price-card .price span{font-size:14px;color:#9ca3af}
.price-card ul{list-style:none;margin:20px 0;text-align:left}
.price-card li{padding:6px 0;color:#9ca3af;font-size:13px}
.price-card li::before{content:'✓';color:#22c55e;margin-right:8px}
.price-card .btn{width:100%;display:block;text-align:center;margin-top:16px}
.cta{padding:80px 40px;text-align:center}
.cta h2{font-size:36px;margin-bottom:16px}
.cta p{color:#9ca3af;margin-bottom:32px}
footer{padding:40px;border-top:1px solid #1a1a2e;display:flex;justify-content:space-between;align-items:center}
footer p{color:#6b7280;font-size:13px}
.modal{display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,.8);z-index:1000;align-items:center;justify-content:center}
.modal-box{background:#0c0c14;border:1px solid #1a1a2e;border-radius:20px;padding:40px;max-width:400px;width:90%}
.modal-box h2{font-size:24px;margin-bottom:20px}
.modal-box input{width:100%;padding:12px;border-radius:8px;border:1px solid #1a1a2e;background:#06060a;color:#fff;margin-bottom:12px;box-sizing:border-box}
.modal-box .btn{width:100%;margin-top:8px}
.modal-msg{margin-top:12px;font-size:14px;text-align:center}
@media(max-width:768px){.features-grid,.pricing-grid{grid-template-columns:1fr}.hero h1{font-size:36px}}
</style></head>
<body>
<header>
<div class="logo"><div class="logo-icon">M</div><span class="logo-text">MCP Hub</span></div>
<nav><a href="#features">Features</a><a href="#pricing">Pricing</a><a href="https://github.com/iirenat/mcp-hub-clean">GitHub</a><a href="#" class="btn" onclick="openModal()">Get Started</a></nav>
</header>
<section class="hero">
<h1>Secure your <span>AI agents</span> like enterprise</h1>
<p>One panel to manage, secure, and monitor all your AI agents. OAuth 2.0, RBAC, audit logging, rate limiting.</p>
<div class="hero-buttons">
<a href="#" class="btn btn-large" onclick="openModal()">Start Free</a>
<a href="https://github.com/iirenat/mcp-hub-clean" class="btn btn-large btn-outline">⭐ GitHub</a>
</div>
</section>
<section class="features" id="features">
<h2>Everything you need</h2>
<div class="features-grid">
<div class="feature-card"><div class="feature-icon">📂</div><h3>MCP Server Catalog</h3><p>Browse, search, and connect to any MCP server. GitHub, Slack, Notion, PostgreSQL, and more.</p></div>
<div class="feature-card"><div class="feature-icon">🔐</div><h3>OAuth 2.0 + SSO</h3><p>Enterprise-grade authentication. Connect with Google, GitHub, or your SSO provider.</p></div>
<div class="feature-card"><div class="feature-icon">👥</div><h3>Role-Based Access</h3><p>Control who can access which agents. Admin, developer, and viewer roles.</p></div>
<div class="feature-card"><div class="feature-icon">📝</div><h3>Audit Logging</h3><p>Track every request and action. Full history of who did what and when.</p></div>
<div class="feature-card"><div class="feature-icon">⏱️</div><h3>Rate Limiting</h3><p>Prevent abuse and control costs. Set per-user and per-agent limits.</p></div>
<div class="feature-card"><div class="feature-icon">📊</div><h3>Real-Time Monitoring</h3><p>Live dashboards, health checks, and alerts. Know when something goes wrong.</p></div>
</div>
</section>
<section class="pricing" id="pricing">
<h2>Simple, transparent pricing</h2>
<div class="pricing-grid">
<div class="price-card"><h3>Free</h3><div class="price">$0<span>/mo</span></div><ul><li>1 agent</li><li>3 servers</li><li>Basic OAuth</li></ul><a href="#" class="btn btn-outline" onclick="openModal()">Get Started</a></div>
<div class="price-card popular"><h3>Pro</h3><div class="price">$6.99<span>/mo</span></div><ul><li>10 agents</li><li>50 servers</li><li>OAuth + SSO</li><li>Audit logs</li></ul><a href="#" class="btn" onclick="openModal()">Start Trial</a></div>
<div class="price-card"><h3>Enterprise</h3><div class="price">$14.99<span>/mo</span></div><ul><li>100 agents</li><li>Unlimited servers</li><li>SAML + SLA 99.9%</li></ul><a href="#" class="btn btn-outline" onclick="openModal()">Contact Sales</a></div>
<div class="price-card"><h3>Ultra</h3><div class="price">$99.99<span>/mo</span></div><ul><li>Unlimited everything</li><li>On-premise</li><li>Dedicated manager</li></ul><a href="#" class="btn btn-outline" onclick="openModal()">Contact Sales</a></div>
</div>
</section>
<section class="cta">
<h2>Ready to secure your AI agents?</h2>
<p>Start for free. No credit card required.</p>
<a href="#" class="btn btn-large" onclick="openModal()">Get Started Free</a>
</section>
<footer><p>© 2026 MCP Hub. Open source under MIT license.</p><nav><a href="https://github.com/iirenat/mcp-hub-clean">GitHub</a></nav></footer>

<div class="modal" id="modal">
<div class="modal-box">
<h2 id="modalTitle">Get Started</h2>
<input type="email" id="email" placeholder="Email" required>
<input type="password" id="password" placeholder="Password" required>
<button class="btn" id="modalBtn" onclick="handleAuth()">Continue</button>
<p class="modal-msg" id="modalMsg"></p>
<button onclick="closeModal()" style="background:none;border:none;color:#6b7280;cursor:pointer;margin-top:16px;">Cancel</button>
</div>
</div>

<script>
let authMode = 'register';
function openModal(){document.getElementById('modal').style.display='flex';authMode='register';document.getElementById('modalTitle').textContent='Create Account';document.getElementById('modalBtn').textContent='Create Account'}
function closeModal(){document.getElementById('modal').style.display='none';document.getElementById('modalMsg').innerHTML=''}
async function handleAuth(){
const email=document.getElementById('email').value;
const password=document.getElementById('password').value;
if(!email||!password){document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">Fill all fields</span>';return}
try{
const endpoint=authMode==='register'?'/api/auth/register':'/api/auth/login';
const res=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email,password})});
const data=await res.json();
if(data.status==='ok'){
document.getElementById('modalMsg').innerHTML='<span style="color:#22c55e">✅ Success! Plan: '+data.user.plan+'</span>';
setTimeout(closeModal,1500);
}else{
document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">❌ '+(data.detail||'Error')+'</span>';
}
}catch(e){document.getElementById('modalMsg').innerHTML='<span style="color:#ef4444">❌ Network error</span>'}
}
document.getElementById('modal').addEventListener('click',function(e){if(e.target===this)closeModal()});
</script>
</body></html>"""

# === Routes ===
@app.get("/", response_class=HTMLResponse)
async def home():
    return HTML

@app.get("/health")
async def health():
    return {"status": "ok", "service": "MCP Hub", "version": "1.0.0"}

@app.post("/api/auth/register")
async def register(req: RegisterReq):
    try:
        user = register_user(req.email, req.password)
        return {"status": "ok", "user": {"id": user["id"], "email": user["email"], "plan": user["plan"]}}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/auth/login")
async def login(req: LoginReq):
    try:
        user = login_user(req.email, req.password)
        return {"status": "ok", "user": {"id": user["id"], "email": user["email"], "plan": user["plan"]}}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

@app.get("/api/plans")
async def plans():
    return {"plans": PLANS}

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
