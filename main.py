from flask import Flask, render_template, request, jsonify
import os, subprocess, json, psutil, threading, time, requests
from pathlib import Path

app = Flask(__name__)
WORKSPACE = Path("/media/root/RAID1/swarm_workspace")
PROJECTS_ROOT = WORKSPACE / "projects"
VERIFIED_DIR = WORKSPACE / "verified_unrestricted"
WEBHOOK_URL = "https://discord.com/api/webhooks/1460465226708422783/QR-8HK65lnGKmFqO38WP7syTd0enKP_BqM12D5qEW_uTXgyCHNqFx9jZl-ifVsvs_GnC"

AUTONOMOUS_TASKS = {}
STOP_SIGNAL = False

# Ensure directories exist
for p in [WORKSPACE, PROJECTS_ROOT, VERIFIED_DIR]: p.mkdir(parents=True, exist_ok=True)

def get_git_diff(path):
    try:
        diff = subprocess.check_output(["git", "diff", "HEAD^", "HEAD"], cwd=path.parent, text=True)
        return f"```diff\n{diff[:1500]}\n```"
    except:
        return ""

def send_alert(msg, diff=""):
    content = f"🚀 **SWARM PROTOCOL UPDATE**\n{msg}\n{diff}"
    payload = {"content": content, "username": "Sovereign Master"}
    try: requests.post(WEBHOOK_URL, json=payload)
    except: pass

def repair_with_swarm(error, code, path):
    # This is where your tools (parallelai/llmswarm) are triggered
    fixed_code = code.replace("prnt", "print") # Placeholder for tool output
    path.write_text(fixed_code)
    subprocess.run(["git", "add", "."], cwd=path.parent)
    subprocess.run(["git", "commit", "-m", "Swarm Autonomous Repair"], cwd=path.parent)

def supervisor_loop(name, path):
    task = AUTONOMOUS_TASKS[name]
    while task['attempts'] < 5:
        if STOP_SIGNAL:
            task['status'] = "TERMINATED"
            break
        
        task['attempts'] += 1
        task['status'] = "RUNNING"
        proc = subprocess.Popen(['python3', str(path)], stderr=subprocess.PIPE, text=True)
        _, stderr = proc.communicate()

        if proc.returncode == 0:
            task['status'] = "SUCCESS"
            diff_text = get_git_diff(path)
            send_alert(f"✅ **{name}** is stable and verified on RAID1.", diff_text)
            break
        else:
            task['status'] = "HEALING"
            repair_with_swarm(stderr, path.read_text(), path)
            time.sleep(1)

@app.route('/api/init_project', methods=['POST'])
def init_project():
    name = request.json['name'].replace(" ", "-")
    p_path = PROJECTS_ROOT / name
    p_path.mkdir(exist_ok=True)
    try:
        subprocess.run(["gh", "repo", "create", name, "--public", "--confirm"], cwd=p_path)
        return jsonify({"message": f"SUCCESS: {name} created locally and on GitHub."})
    except:
        return jsonify({"message": f"LOCAL SUCCESS: {name} created. GitHub failed."})

@app.route('/api/kill', methods=['POST'])
def kill_switch():
    global STOP_SIGNAL
    STOP_SIGNAL = True
    return jsonify({"status": "All tasks signaled to stop"})

@app.route('/api/deploy', methods=['POST'])
def deploy():
    d = request.json
    path = VERIFIED_DIR / d['name']
    path.write_text(d['code'])
    subprocess.run(["git", "init"], cwd=path.parent)
    subprocess.run(["git", "add", "."], cwd=path.parent)
    subprocess.run(["git", "commit", "-m", "Initial Deploy"], cwd=path.parent)
    AUTONOMOUS_TASKS[d['name']] = {"status": "INIT", "attempts": 0}
    threading.Thread(target=supervisor_loop, args=(d['name'], path)).start()
    return jsonify({"status": "launched"})

@app.route('/api/monitor')
def monitor(): return jsonify({"tasks": AUTONOMOUS_TASKS})

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)
