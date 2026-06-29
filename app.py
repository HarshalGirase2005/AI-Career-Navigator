import os
import sys
import time
from flask import Flask, request, jsonify, render_template

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
import agents

app = Flask(__name__)

# Ensure database is initialized
database.init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/run_pipeline", methods=["POST"])
def run_pipeline():
    data = request.json or {}
    user_name = data.get("name", "User")
    current_role = data.get("current_role", "")
    target_role = data.get("target_role", "")
    resume_text = data.get("resume_text", "")

    if not current_role or not target_role or not resume_text:
        return jsonify({"error": "Missing required fields (current_role, target_role, resume_text)"}), 400

    try:
        # Run agent pipeline
        # Note: run_agent_pipeline logs progress directly to SQLite
        report = agents.run_agent_pipeline(user_name, current_role, target_role, resume_text)
        return jsonify(report)
    except Exception as e:
        database.log_agent_action("System", "Error", f"Pipeline failed: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route("/api/logs", methods=["GET"])
def get_logs():
    try:
        logs = database.get_agent_logs()
        return jsonify({"logs": logs})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/clear_logs", methods=["POST"])
def clear_logs():
    try:
        database.clear_agent_logs()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/clear_db", methods=["POST"])
def clear_db():
    try:
        database.clear_database()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
