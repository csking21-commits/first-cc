"""API routes for the voice tutor."""

import logging
from datetime import datetime

from flask import Blueprint, jsonify, render_template, request

logger = logging.getLogger(__name__)


def create_blueprint(config: dict, ai_client, record_store):
    bp = Blueprint("tutor", __name__)

    @bp.route("/")
    def index():
        return render_template("index.html")

    @bp.route("/api/chat", methods=["POST"])
    def chat():
        """Core chat endpoint. Receives student message and returns AI reply."""
        data = request.get_json(silent=True)
        if not data or "message" not in data:
            return jsonify({"error": "缺少 message 参数"}), 400

        message = data["message"].strip()
        if not message:
            return jsonify({"reply": "我在听呢，你想问什么呀？"})

        subject = data.get("subject", "综合")
        mode = data.get("mode", "free_chat")
        history = data.get("history", [])
        weak_points = data.get("weak_points", "")
        lesson_plan = data.get("lesson_plan", "")

        reply = ai_client.chat(
            message=message,
            subject=subject,
            mode=mode,
            history=history,
            weak_points=weak_points,
            lesson_plan=lesson_plan,
        )

        # Auto-save conversation record
        try:
            record_store.save_session({
                "start_time": datetime.now().strftime("%H:%M"),
                "end_time": datetime.now().strftime("%H:%M"),
                "subject": subject,
                "mode": mode,
                "conversation": [
                    {"role": "student", "content": message},
                    {"role": "tutor", "content": reply},
                ],
                "test_score": None,
            })
        except Exception as e:
            logger.warning("Failed to save record: %s", e)

        return jsonify({"reply": reply})

    @bp.route("/api/test/start", methods=["POST"])
    def start_test():
        """Start a level assessment test for a given subject."""
        data = request.get_json(silent=True) or {}
        subject = data.get("subject", "数学")

        prompt = (
            f"请你出一道{subject}的四年级入门测试题，从最基础的开始。"
            f"只需出题，等待学生回答。"
        )
        history = data.get("history", [])
        reply = ai_client.chat(
            message=prompt,
            subject=subject,
            mode="level_test",
            history=history,
        )
        return jsonify({"reply": reply})

    @bp.route("/api/test/evaluate", methods=["POST"])
    def evaluate_test():
        """Evaluate test answers and generate a report."""
        data = request.get_json(silent=True) or {}
        subject = data.get("subject", "综合")
        history = data.get("history", [])

        prompt = (
            "水平测试结束了。请根据学生的回答，给出：\n"
            "1. 综合评分（百分制，只给数字）\n"
            "2. 强项（列举1-2个）\n"
            "3. 弱项（列举1-2个）\n"
            "4. 学习建议（50字以内）\n"
            "请直接给出以上评估结果，用温暖鼓励的语气。"
        )
        reply = ai_client.chat(
            message=prompt,
            subject=subject,
            mode="level_test",
            history=history,
        )
        return jsonify({"reply": reply})

    @bp.route("/api/plan/generate", methods=["POST"])
    def generate_plan():
        """Generate a personalized learning plan based on test results."""
        data = request.get_json(silent=True) or {}
        subject = data.get("subject", "综合")
        history = data.get("history", [])

        prompt = (
            "请根据之前的测试结果，为学生制定一个为期一周的学习计划。\n"
            "包含：每天的学习主题、学习时长（20-30分钟）、一个小目标。\n"
            "用表格形式简要列出，内容要具体可执行。"
        )
        reply = ai_client.chat(
            message=prompt,
            subject=subject,
            mode="free_chat",
            history=history,
        )
        return jsonify({"reply": reply})

    @bp.route("/api/records", methods=["GET"])
    def list_records():
        """Return learning record summaries."""
        summaries = record_store.get_records(limit=30)
        return jsonify({"records": summaries})

    @bp.route("/api/records/<date_key>", methods=["GET"])
    def get_record(date_key: str):
        """Return full learning record for a specific date."""
        record = record_store.get_record(date_key)
        if record is None:
            return jsonify({"error": "记录不存在"}), 404
        return jsonify(record)

    return bp
