"""
亲子教育AI助手 - FastAPI后端服务
"""
import json
import os
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

import sys
sys.path.insert(0, str(Path(__file__).parent / "backend"))
from parenting_agent import generate_parenting_advice, extract_child_profile

app = FastAPI(title="智慧父母 - 亲子教育AI助手")

# 简单文件存储（不用数据库，方便部署）
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    child_profile: Optional[dict] = None


def _get_session_path(session_id: str) -> Path:
    return DATA_DIR / f"{session_id}.json"


def _load_session(session_id: str) -> dict:
    path = _get_session_path(session_id)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"history": [], "child_profile": None}


def _save_session(session_id: str, data: dict):
    path = _get_session_path(session_id)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    # 创建或获取session
    session_id = request.session_id or str(uuid.uuid4())[:8]
    session = _load_session(session_id)

    # 生成建议
    reply, updated_history = generate_parenting_advice(
        user_message=request.message,
        child_profile=session.get("child_profile"),
        conversation_history=session.get("history"),
    )

    # 更新session
    session["history"] = updated_history

    # 每3轮对话尝试提取一次孩子档案
    history_len = len(session["history"])
    if history_len > 0 and history_len % 6 == 0 and not session.get("child_profile"):
        profile = extract_child_profile(updated_history)
        if profile:
            session["child_profile"] = profile

    # 如果用户主动提供了孩子信息，也尝试提取
    if not session.get("child_profile"):
        profile = extract_child_profile(updated_history[-4:])  # 只看最近2轮
        if profile and any(v for v in profile.values()):
            session["child_profile"] = profile

    _save_session(session_id, session)

    return ChatResponse(
        reply=reply,
        session_id=session_id,
        child_profile=session.get("child_profile"),
    )


@app.post("/api/child_profile")
def update_child_profile(session_id: str, profile: dict):
    session = _load_session(session_id)
    session["child_profile"] = {**session.get("child_profile", {}), **profile}
    _save_session(session_id, session)
    return {"status": "ok", "child_profile": session["child_profile"]}


@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    session = _load_session(session_id)
    return {
        "session_id": session_id,
        "child_profile": session.get("child_profile"),
        "history_count": len(session.get("history", [])) // 2,
    }


# 前端页面
@app.get("/", response_class=HTMLResponse)
def index():
    return HTMLResponse(FRONTEND_HTML)


# 前端HTML直接嵌入（MVP阶段，方便部署）
FRONTEND_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>养娃指南</title>
<style>
  :root {
    --bg: #F5F5F0;
    --surface: #FFFFFF;
    --text: #1A1A1A;
    --text-secondary: #8C8C8C;
    --text-tertiary: #B0B0B0;
    --border: #E8E8E4;
    --accent: #D4A853;
    --accent-light: #F0E4C8;
    --user-msg: #E8E6E0;
    --radius: 12px;
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", "Helvetica Neue", sans-serif;
    background: var(--bg);
    color: var(--text);
    height: 100vh;
    display: flex;
    flex-direction: column;
    -webkit-font-smoothing: antialiased;
  }

  /* Nav */
  .nav {
    padding: 12px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
    flex-shrink: 0;
  }
  .nav-brand {
    font-size: 15px;
    font-weight: 500;
    letter-spacing: 0.5px;
    color: var(--text);
  }
  .nav-brand span {
    color: var(--accent);
  }
  .nav-actions {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .nav-btn {
    background: none;
    border: none;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
    padding: 4px 10px;
    border-radius: 6px;
    transition: all 0.15s;
  }
  .nav-btn:hover {
    background: var(--bg);
    color: var(--text);
  }

  /* Profile Badge */
  .profile-badge {
    display: none;
    padding: 8px 20px;
    font-size: 12px;
    color: var(--text-secondary);
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-shrink: 0;
  }
  .profile-badge.show { display: flex; align-items: center; gap: 6px; }
  .profile-badge .tag {
    color: var(--accent);
    font-weight: 500;
  }

  /* Chat Area */
  .chat {
    flex: 1;
    overflow-y: auto;
    padding: 24px 20px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }

  /* Welcome */
  .welcome {
    text-align: center;
    padding: 48px 16px 32px;
  }
  .welcome .mark {
    width: 40px;
    height: 40px;
    background: var(--accent-light);
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin: 0 auto 16px;
    font-size: 18px;
  }
  .welcome h1 {
    font-size: 17px;
    font-weight: 600;
    margin-bottom: 6px;
    color: var(--text);
  }
  .welcome p {
    font-size: 13px;
    color: var(--text-secondary);
    line-height: 1.6;
    max-width: 300px;
    margin: 0 auto;
  }
  .welcome .examples {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 24px;
  }
  .welcome .example-btn {
    background: var(--surface);
    border: 1px solid var(--border);
    padding: 10px 16px;
    border-radius: var(--radius);
    cursor: pointer;
    font-size: 13px;
    color: var(--text-secondary);
    text-align: left;
    transition: all 0.15s;
    line-height: 1.4;
  }
  .welcome .example-btn:hover {
    border-color: var(--accent);
    color: var(--text);
    background: var(--accent-light);
  }

  /* Messages */
  .msg {
    max-width: 86%;
    font-size: 14px;
    line-height: 1.7;
    white-space: pre-wrap;
    animation: fadeIn 0.3s ease;
  }
  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(6px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .msg.user {
    align-self: flex-end;
    background: var(--user-msg);
    padding: 10px 14px;
    border-radius: 16px 16px 4px 16px;
    color: var(--text);
  }
  .msg.ai {
    align-self: flex-start;
    color: var(--text);
  }
  .msg.ai .source {
    font-size: 11px;
    color: var(--text-tertiary);
    font-weight: 500;
    margin-bottom: 4px;
    letter-spacing: 0.3px;
  }

  /* Input */
  .input-area {
    padding: 12px 20px 20px;
    background: var(--surface);
    border-top: 1px solid var(--border);
    flex-shrink: 0;
  }
  .input-wrap {
    display: flex;
    gap: 8px;
    align-items: flex-end;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 4px;
    transition: border 0.15s;
  }
  .input-wrap:focus-within {
    border-color: var(--accent);
  }
  .input-wrap textarea {
    flex: 1;
    border: none;
    background: transparent;
    padding: 8px 10px;
    font-size: 14px;
    resize: none;
    height: 36px;
    font-family: inherit;
    outline: none;
    line-height: 1.5;
  }
  .input-wrap button {
    width: 36px;
    height: 36px;
    border-radius: 8px;
    border: none;
    background: var(--accent);
    color: white;
    font-size: 16px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    transition: opacity 0.15s;
    flex-shrink: 0;
  }
  .input-wrap button:hover { opacity: 0.85; }
  .input-wrap button:disabled { opacity: 0.3; cursor: not-allowed; }
  .input-wrap button.loading { opacity: 0.6; }

  /* Modal */
  .modal-overlay {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.3);
    z-index: 100;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(4px);
  }
  .modal-overlay.show { display: flex; }
  .modal {
    background: var(--surface);
    border-radius: 16px;
    padding: 28px;
    width: 88%;
    max-width: 400px;
    box-shadow: 0 20px 60px rgba(0,0,0,0.12);
    animation: fadeIn 0.25s ease;
  }
  .modal h2 {
    font-size: 16px;
    font-weight: 600;
    margin-bottom: 4px;
  }
  .modal .sub {
    font-size: 12px;
    color: var(--text-secondary);
    margin-bottom: 20px;
  }
  .modal label {
    display: block;
    font-size: 11px;
    color: var(--text-secondary);
    margin-bottom: 4px;
    letter-spacing: 0.3px;
  }
  .modal input, .modal select, .modal textarea {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    font-size: 14px;
    margin-bottom: 14px;
    font-family: inherit;
    background: var(--bg);
    outline: none;
    transition: border 0.15s;
  }
  .modal input:focus, .modal select:focus, .modal textarea:focus {
    border-color: var(--accent);
  }
  .modal textarea { min-height: 56px; resize: vertical; }
  .modal-actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
    margin-top: 4px;
  }
  .modal-actions button {
    padding: 8px 18px;
    border-radius: 8px;
    border: none;
    cursor: pointer;
    font-size: 13px;
    transition: all 0.15s;
  }
  .modal-actions .btn-primary {
    background: var(--accent);
    color: white;
  }
  .modal-actions .btn-primary:hover { opacity: 0.85; }
  .modal-actions .btn-ghost {
    background: transparent;
    color: var(--text-secondary);
  }
  .modal-actions .btn-ghost:hover { color: var(--text); background: var(--bg); }

  @media (max-width: 480px) {
    .chat { padding: 20px 16px; }
    .msg { max-width: 92%; font-size: 14px; }
    .input-area { padding: 10px 16px 16px; }
  }
</style>
</head>
<body>

<div class="nav">
  <div class="nav-brand">养娃<span>指南</span></div>
  <div class="nav-actions">
    <button class="nav-btn" onclick="openProfile()">档案</button>
  </div>
</div>

<div class="profile-badge" id="profileBadge"></div>

<div class="chat" id="chat">
  <div class="welcome" id="welcome">
    <div class="mark">?</div>
    <h1>遇到什么情况了？</h1>
    <p>描述一个具体的教育场景，我来帮你分析。</p>
    <div class="examples">
      <button class="example-btn" onclick="sendExample(this)">一年级男孩，写作业磨蹭到十点，催了没用</button>
      <button class="example-btn" onclick="sendExample(this)">3岁半，去超市要买玩具不买就打滚</button>
      <button class="example-btn" onclick="sendExample(this)">两个孩子相差2岁，天天抢玩具打架</button>
    </div>
  </div>
</div>

<div class="input-area">
  <div class="input-wrap">
    <textarea id="input" rows="1" placeholder="描述一个具体的教育场景..." onkeydown="handleKey(event)"></textarea>
    <button id="sendBtn" onclick="sendMessage()">→</button>
  </div>
</div>

<!-- Profile Modal -->
<div class="modal-overlay" id="profileModal">
  <div class="modal">
    <h2>孩子档案</h2>
    <div class="sub">填写后回答会更有针对性</div>
    <label>年龄</label>
    <input id="pAge" placeholder="3岁半、一年级、8岁...">
    <label>性别</label>
    <select id="pGender">
      <option value="">选择</option>
      <option value="男孩">男孩</option>
      <option value="女孩">女孩</option>
    </select>
    <label>性格特点</label>
    <input id="pPersonality" placeholder="活泼好动、内向敏感、固执...">
    <label>兴趣</label>
    <input id="pInterests" placeholder="喜欢什么？">
    <label>当前困惑</label>
    <textarea id="pConcerns" placeholder="最想解决的问题"></textarea>
    <div class="modal-actions">
      <button class="btn-ghost" onclick="closeProfile()">取消</button>
      <button class="btn-primary" onclick="saveProfile()">保存</button>
    </div>
  </div>
</div>

<script>
let sessionId = localStorage.getItem('yw_session') || '';
let childProfile = null;

async function sendMessage() {
  const input = document.getElementById('input');
  const text = input.value.trim();
  if (!text || document.getElementById('sendBtn').disabled) return;

  document.getElementById('welcome').style.display = 'none';
  addMessage(text, 'user');
  input.value = '';
  input.style.height = '36px';

  const btn = document.getElementById('sendBtn');
  btn.disabled = true;
  btn.textContent = '·';

  try {
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ message: text, session_id: sessionId || null }),
    });
    const data = await res.json();
    sessionId = data.session_id;
    localStorage.setItem('yw_session', sessionId);
    addMessage(data.reply, 'ai');
    if (data.child_profile) {
      childProfile = data.child_profile;
      updateBadge();
    }
  } catch (e) {
    addMessage('出错了，稍后再试', 'ai');
  }

  btn.disabled = false;
  btn.textContent = '→';
}

function addMessage(content, role) {
  const area = document.getElementById('chat');
  const div = document.createElement('div');
  div.className = 'msg ' + role;
  if (role === 'ai') {
    div.innerHTML = '<div class="source">养娃指南</div>' + content;
  } else {
    div.textContent = content;
  }
  area.appendChild(div);
  area.scrollTop = area.scrollHeight;
}

function sendExample(btn) {
  document.getElementById('input').value = btn.textContent;
  sendMessage();
}

function handleKey(e) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
  const el = e.target;
  el.style.height = '36px';
  el.style.height = Math.min(el.scrollHeight, 100) + 'px';
}

function openProfile() {
  if (childProfile) {
    document.getElementById('pAge').value = childProfile.age || '';
    document.getElementById('pGender').value = childProfile.gender || '';
    document.getElementById('pPersonality').value = childProfile.personality || '';
    document.getElementById('pInterests').value = (childProfile.interests || []).join('、');
    document.getElementById('pConcerns').value = childProfile.concerns || '';
  }
  document.getElementById('profileModal').classList.add('show');
}

function closeProfile() {
  document.getElementById('profileModal').classList.remove('show');
}

async function saveProfile() {
  const profile = {
    age: document.getElementById('pAge').value.trim(),
    gender: document.getElementById('pGender').value,
    personality: document.getElementById('pPersonality').value.trim(),
    interests: document.getElementById('pInterests').value.split(/[,，、]/).map(s => s.trim()).filter(Boolean),
    concerns: document.getElementById('pConcerns').value.trim(),
  };
  if (!profile.age && !profile.personality && !profile.concerns) return;

  if (sessionId) {
    try {
      await fetch('/api/child_profile', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ session_id: sessionId, profile }),
      });
    } catch (e) {}
  }
  childProfile = profile;
  updateBadge();
  closeProfile();
}

function updateBadge() {
  const badge = document.getElementById('profileBadge');
  if (!childProfile || (!childProfile.age && !childProfile.personality)) {
    badge.classList.remove('show');
    return;
  }
  const parts = [];
  if (childProfile.age) parts.push(childProfile.age);
  if (childProfile.personality) parts.push(childProfile.personality);
  badge.innerHTML = '孩子 · <span class="tag">' + parts.join(' · ') + '</span>';
  badge.classList.add('show');
}

(async function() {
  if (sessionId) {
    try {
      const res = await fetch('/api/session/' + sessionId);
      if (res.ok) {
        const data = await res.json();
        if (data.child_profile) {
          childProfile = data.child_profile;
          updateBadge();
        }
      }
    } catch (e) {}
  }
})();

document.getElementById('input').addEventListener('input', function() {
  this.style.height = '36px';
  this.style.height = Math.min(this.scrollHeight, 100) + 'px';
});
</script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
