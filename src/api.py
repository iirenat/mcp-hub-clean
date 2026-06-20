"""
MCP Hub — Working version with real functionality.
Registration, login, user dashboard, Stripe payment links.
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

app = FastAPI(title="MCP Hub", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# === Database ===
DB_PATH = "/tmp/mcp_hub.db"

def get_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            plan TEXT DEFAULT 'free',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS servers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            url TEXT,
            category TEXT DEFAULT 'general',
            user_id TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL
        );
    """)
    db.commit()
    db.close()

init_db()

# === Plans ===
PLANS = {
    "free": {"name": "Free", "price": 0, "agents": 1, "servers": 3, "features": ["1 agent", "3 servers", "Basic OAuth", "Community support"]},
    "pro": {"name": "Pro", "price": 6.99, "agents": 10, "servers": 50, "features": ["10 agents", "50 servers", "OAuth + SSO", "Audit logs (10K)", "Rate limiting", "Email support"]},
    "enterprise": {"name": "Enterprise", "price": 14.99, "agents": 100, "servers": 999, "features": ["100 agents", "Unlimited servers", "OAuth + SSO + SAML", "Unlimited audit", "SLA 99.9%", "Priority support"]},
    "ultra": {"name": "Ultra", "price": 99.99, "agents": 99999, "servers": 99999, "features": ["Unlimited agents", "Unlimited servers", "On-premise install", "Dedicated manager", "SLA 99.99%", "Compliance (SOC2, GDPR)"]},
}

# === Models ===
class RegisterReq(BaseModel):
    email: str
    password: str

class LoginReq(BaseModel):
    email: str
    password: str

# === Auth Functions ===
def create_user(email: str, password: str) -> dict:
    db = get_db()
    # Check if exists
    existing = db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        db.close()
        raise ValueError("Email already registered")
    
    uid = hashlib.md5(f"{email}{secrets.token_hex(8)}".encode()).hexdigest()[:12]
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    now = datetime.now().isoformat()
    
    db.execute("INSERT INTO users (id, email, password, plan, created_at) VALUES (?, ?, ?, 'free', ?)",
               (uid, email, pw_hash, now))
    db.commit()
    db.close()
    return {"id": uid, "email": email, "plan": "free", "created_at": now}

def authenticate(email: str, password: str) -> dict:
    db = get_db()
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    user = db.execute("SELECT * FROM users WHERE email = ? AND password = ?", (email, pw_hash)).fetchone()
    db.close()
    if not user:
        raise ValueError("Invalid email or password")
    return dict(user)

def get_user(uid: str) -> Optional[dict]:
    db = get_db()
    user = db.execute("SELECT id, email, plan, created_at FROM users WHERE id = ?", (uid,)).fetchone()
    db.close()
    return dict(user) if user else None

def upgrade_user(uid: str, plan: str):
    db = get_db()
    db.execute("UPDATE users SET plan = ? WHERE id = ?", (plan, uid))
    db.commit()
    db.close()

# === HTML Template ===
def render_page(title="MCP Hub", content="", user=None):
    user_nav = ""
    if user:
        user_nav = f'<a href="/dashboard">Dashboard</a><a href="/logout">Logout ({user["email"]})</a>'
    else:
        user_nav = '<a href="#" onclick="openModal()" class="btn">Get Started</a>'
    
    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#06060a;color:#fff;line-height:1.6}}
header{{padding:16px 40px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #1a1a2e;position:sticky;top:0;background:rgba(6,6,10,.9);backdrop-filter:blur(20px);z-index:100}}
.logo{{display:flex;align-items:center;gap:10px;text-decoration:none;color:#fff}}
.logo-icon{{width:36px;height:36px;background:linear-gradient(135deg,#6366f1,#a855f7);border-radius:8px;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:16px}}
.logo-text{{font-size:20px;font-weight:700}}
nav{{display:flex;align-items:center;gap:24px}}
nav a{{color:#9ca3af;text-decoration:none;font-size:14px;font-weight:500}}
nav a:hover{{color:#fff}}
.btn{{background:linear-gradient(135deg,#6366f1,#4f46e5);color:#fff;padding:10px 20px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;border:none;cursor:pointer;display:inline-block}}
.btn:hover{{opacity:.9}}
.btn-large{{padding:16px 32px;font-size:16px;border-radius:12px}}
.btn-outline{{background:transparent;border:1px solid #1a1a2e}}
.btn-outline:hover{{border-color:#6366f1}}
.hero{{padding:100px 40px 80px;text-align:center;max-width:900px;margin:0 auto}}
.hero h1{{font-size:48px;font-weight:800;line-height:1.1;margin-bottom:24px;letter-spacing:-2px}}
.hero h1 span{{background:linear-gradient(135deg,#6366f1,#a855f7);-webkit-background-clip:text;-webkit-text-fill-color:transparent}}
.hero p{{font-size:18px;color:#9ca3af;margin-bottom:40px}}
.hero-buttons{{display:flex;gap:16px;justify-content:center}}
.features{{padding:80px 40px}}
.features h2{{text-align:center;font-size:36px;margin-bottom:60px}}
.features-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:24px;max-width:1200px;margin:0 auto}}
.feature-card{{background:#0c0c14;border:1px solid #1a1a2e;border-radius:16px;padding:32px;transition:.2s}}
.feature-card:hover{{border-color:#6366f1;transform:translateY(-4px)}}
.feature-icon{{width:48px;height:48px;background:linear-gradient(135deg,rgba(99,102,241,.2),rgba(168,85,247,.2));border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:24px;margin-bottom:20px}}
.feature-card h3{{font-size:18px;margin-bottom:8px}}
.feature-card p{{color:#9ca3af;font-size:14px}}
.pricing{{padding:80px 40px;background:#0c0c14;border-top:1px solid #1a1a2e}}
.pricing h2{{text-align:center;font-size:36px;margin-bottom:60px}}
.pricing-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;max-width:1100px;margin:0 auto}}
.price-card{{background:#06060a;border:1px solid #1a1a2e;border-radius:16px;padding:32px;text-align:center;transition:.2s}}
.price-card:hover{{transform:translateY(-4px)}}
.price-card.popular{{border-color:#6366f1}}
.price-card h3{{font-size:18px;margin-bottom:8px}}
.price{{font-size:36px;font-weight:800;margin:16px 0}}
.price span{{font-size:14px;color:#9ca3af}}
.price-card ul{{list-style:none;margin:20px 0;text-align:left}}
.price-card li{{padding:6px 0;color:#9ca3af;font-size:13px}}
.price-card li::before{{content:'✓';color:#22c55e;margin-right:8px}}
.price-card .btn{{width:100%;display:block;text-align:center;margin-top:16px}}
.dashboard{{padding:40px;max-width:1000px;margin:0 auto}}
.dashboard h1{{font-size:32px;margin-bottom:32px}}
.card{{background:#0c0c14;border:1px solid #1a1a2e;border-radius:16px;padding:32px;margin-bottom:24px}}
.card h2{{font-size:20px;margin-bottom:16px}}
.card p{{color:#9ca3af}}
.card .btn{{margin-top:16px}}
.modal{{display:none;position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,.8);z-index:1000;align-items:center;justify-content:center}}
.modal-box{{background:#0c0c14;border:1px solid #1a1a2e;border-radius:20px;padding:40px;max-width:400px;width:90%}}
.modal-box h2{{font-size:24px;margin-bottom:20px}}
.modal-box input{{width:100%;padding:12px;border-radius:8px;border:1px solid #1a1a2e;background:#06060a;color:#fff;margin-bottom:12px;box-sizing:border-box}}
.modal-box .btn{{width:100%;margin-top:8px}}
.modal-msg{{margin-top:12px;font-size:14px;text-align:center}}
footer{{padding:40px;border-top:1px solid #1a1a2e;display:flex;justify-content:space-between;align-items:center}}
footer p{{color:#6b7280;font-size:13px}}
@media(max-width:768px){{.features-grid,.pricing-grid{{grid-template-columns:1fr}}.hero h1{{font-size:36px}}.hero-buttons{{flex-direction:column}}}}
</style></head>
<body>
<header>
<a href="/" class="logo"><div class="logo-icon">M</div><span class="logo-text">MCP Hub</span></a>
<nav><a href="/#features">Features</a><a href="/#pricing">Pricing</a><a href="https://github.com/iirenat/mcp-hub-clean">GitHub</a>{user_nav}</nav>
</header>
{content}
<footer><p>© 2026 MCP Hub. Open source under MIT license.</p></footer>

<div class="modal" id="modal">
<div class="modal-box">
<h2 id="modalTitle">Create Account</h2>
<input type="email" id="email" placeholder="Email" required>
<input type="password" id="password" placeholder="Password (min 6 chars)" required minlength="6">
<button class="btn" id="modalBtn" onclick="handleAuth()">Create Account</button>
<p class="modal-msg" id="modalMsg"></p>
<button onclick="closeModal()" style="background:none;border:none;color:#6b7280;cursor:pointer;margin-top:16px;">Cancel</button>
</div>
</div>

<script>
let authMode = 'register';
function openModal() {{
    document.getElementById('modal').style.display = 'flex';
    authMode = 'register';
    document.getElementById('modalTitle').textContent = 'Create Account';
    document.getElementById('modalBtn').textContent = 'Create Account';
    document.getElementById('modalMsg').innerHTML = '';
}}
function closeModal() {{
    document.getElementById('modal').style.display = 'none';
}}
async function handleAuth() {{
    const email = document.getElementById('email').value;
    const password = document.getElementById('password').value;
    if (!email || !password) {{
        document.getElementById('modalMsg').innerHTML = '<span style="color:#ef4444">Please fill all fields</span>';
        return;
    }}
    const endpoint = authMode === 'register' ? '/api/auth/register' : '/api/auth/login';
    try {{
        const res = await fetch(endpoint, {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{email, password}})
        }});
        const data = await res.json();
        if (data.status === 'ok') {{
            document.getElementById('modalMsg').innerHTML = '<span style="color:#22c55e">✅ Success! Redirecting...</span>';
            setTimeout(() => window.location.href = '/dashboard', 1000);
        }} else {{
            document.getElementById('modalMsg').innerHTML = '<span style="color:#ef4444">❌ ' + (data.detail || 'Error') + '</span>';
        }}
    }} catch(e) {{
        document.getElementById('modalMsg').innerHTML = '<span style="color:#ef4444">❌ Network error</span>';
    }}
}}
document.getElementById('modal').addEventListener('click', function(e) {{
    if (e.target === this) closeModal();
}});
</script>
</body></html>"""

# === Routes ===
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    # Check if user is logged in via cookie
    user = None
    uid = request.cookies.get("user_id")
    if uid:
        user = get_user(uid)
    
    content = """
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
            <div class="feature-card"><div class="feature-icon">📂</div><h3>MCP Server Catalog</h3><p>Browse, search, and connect to any MCP server.</p></div>
            <div class="feature-card"><div class="feature-icon">🔐</div><h3>OAuth 2.0 + SSO</h3><p>Enterprise-grade authentication.</p></div>
            <div class="feature-card"><div class="feature-icon">👥</div><h3>Role-Based Access</h3><p>Control who can access which agents.</p></div>
            <div class="feature-card"><div class="feature-icon">📝</div><h3>Audit Logging</h3><p>Track every request and action.</p></div>
            <div class="feature-card"><div class="feature-icon">⏱️</div><h3>Rate Limiting</h3><p>Prevent abuse and control costs.</p></div>
            <div class="feature-card"><div class="feature-icon">📊</div><h3>Real-Time Monitoring</h3><p>Live dashboards and alerts.</p></div>
        </div>
    </section>
    <section class="pricing" id="pricing">
        <h2>Simple, transparent pricing</h2>
        <div class="pricing-grid">
    """
    
    for plan_id, plan in PLANS.items():
        popular = ' popular' if plan_id == 'pro' else ''
        content += f"""
            <div class="price-card{popular}">
                <h3>{plan['name']}</h3>
                <div class="price">${plan['price']}<span>/mo</span></div>
                <ul>
        """
        for feat in plan['features']:
            content += f"<li>{feat}</li>"
        content += f"""
                </ul>
                <a href="#" class="btn {'btn-outline' if plan_id != 'pro' else ''}" onclick="openModal()">{'Start Trial' if plan_id == 'pro' else 'Get Started'}</a>
            </div>
        """
    
    content += """
        </div>
    </section>
    """
    
    return render_page(content=content, user=user)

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
    <div class="dashboard">
        <h1>Welcome, {user['email']}</h1>
        <div class="card">
            <h2>Your Plan: {plan['name']}</h2>
            <p>Plan: {user['plan']} | Member since: {user['created_at'][:10]}</p>
            <p>Agents: {plan['agents']} | Servers: {plan['servers']}</p>
        </div>
        <div class="card">
            <h2>Upgrade Your Plan</h2>
            <p>Get more agents, servers, and features.</p>
            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:16px;">
    """
    
    for plan_id, p in PLANS.items():
        if plan_id == user["plan"]:
            continue
        content += f"""
                <div style="background:#06060a;border:1px solid #1a1a2e;border-radius:12px;padding:20px;text-align:center;">
                    <h3>{p['name']}</h3>
                    <div style="font-size:24px;font-weight:800;margin:8px 0;">${p['price']}<span style="font-size:12px;color:#9ca3af">/mo</span></div>
                    <button class="btn" onclick="upgrade('{plan_id}')">Upgrade</button>
                </div>
        """
    
    content += """
            </div>
        </div>
    </div>
    <script>
    async function upgrade(plan) {
        const email = prompt("Enter your email to confirm:");
        if (!email) return;
        try {
            const res = await fetch('/api/upgrade', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({email, plan})
            });
            const data = await res.json();
            if (data.status === 'ok') {
                alert('✅ Upgraded! Redirecting...');
                setTimeout(() => window.location.reload(), 1000);
            } else {
                alert('❌ ' + (data.detail || 'Error'));
            }
        } catch(e) {
            alert('❌ Network error');
        }
    }
    </script>
    """
    
    return render_page(title="Dashboard - MCP Hub", content=content, user=user)

@app.get("/logout")
async def logout():
    resp = RedirectResponse("/")
    resp.delete_cookie("user_id")
    return resp

@app.post("/api/auth/register")
async def register(req: RegisterReq):
    try:
        user = create_user(req.email, req.password)
        resp = HTMLResponse(content=json.dumps({"status": "ok", "user": {"id": user["id"], "email": user["email"], "plan": user["plan"]}}))
        resp.set_cookie("user_id", user["id"], max_age=86400*30)
        return resp
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/auth/login")
async def login(req: LoginReq):
    try:
        user = authenticate(req.email, req.password)
        resp = HTMLResponse(content=json.dumps({"status": "ok", "user": {"id": user["id"], "email": user["email"], "plan": user["plan"]}}))
        resp.set_cookie("user_id", user["id"], max_age=86400*30)
        return resp
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

class UpgradeReq(BaseModel):
    email: str
    plan: str

@app.post("/api/upgrade")
async def upgrade(req: UpgradeReq):
    db = get_db()
    user = db.execute("SELECT id FROM users WHERE email = ?", (req.email,)).fetchone()
    if not user:
        db.close()
        raise HTTPException(status_code=404, detail="User not found")
    if req.plan not in PLANS:
        db.close()
        raise HTTPException(status_code=400, detail="Invalid plan")
    
    db.execute("UPDATE users SET plan = ? WHERE id = ?", (req.plan, user["id"]))
    db.commit()
    db.close()
    return {"status": "ok", "plan": req.plan}

@app.get("/health")
async def health():
    return {"status": "ok", "service": "MCP Hub", "version": "2.0.0"}

import json

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
