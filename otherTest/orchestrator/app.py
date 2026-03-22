from flask import Flask, request, jsonify
import redis
import json
import threading
import time

app = Flask(__name__)
r = redis.Redis(host='localhost', port=6379, decode_responses=True)

# 全局状态
agents = {}

@app.route('/report', methods=['POST'])
def report_status():
    data = request.get_json()
    agent_id = data.get('agent_id')
    if agent_id:
        agents[agent_id] = {
            **data,
            'last_heartbeat': time.time()
        }
        r.publish('agent:status', json.dumps(data))
    return jsonify({"status": "ok"})

@app.route('/status')
def get_status():
    return jsonify({
        "agents": agents,
        "active_count": len([a for a in agents.values() if time.time() - a.get('last_heartbeat', 0) < 30])
    })

def rule_engine(data):
    # 此处可集成 jsonlogic，此处简化为示例
    if data.get('hp', 100) < 30:
        return {"command": "evacuate", "reason": "HP<30%"}
    return None

def listener():
    pubsub = r.pubsub()
    pubsub.subscribe('agent:status')
    for message in pubsub.listen():
        if message['type'] == 'message':
            try:
                payload = json.loads(message['data'])
                cmd = rule_engine(payload)
                if cmd:
                    agent_id = payload.get('agent_id')
                    if agent_id:
                        r.publish(f'agent:{agent_id}:command', json.dumps(cmd))
            except:
                pass

if __name__ == '__main__':
    threading.Thread(target=listener, daemon=True).start()
    app.run(host='0.0.0.0', port=5000)