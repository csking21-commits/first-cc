"""DeepSeek API client wrapper (OpenAI-compatible) for the voice tutor."""

import logging

from openai import OpenAI

from tutor.prompt_builder import build_messages

logger = logging.getLogger(__name__)


class AIClient:
    """Wraps DeepSeek API calls (OpenAI-compatible) for the tutoring app."""

    def __init__(self, config: dict):
        self.client = OpenAI(
            api_key=config["DEEPSEEK_API_KEY"],
            base_url="https://api.deepseek.com",
        )
        self.model = config["MODEL"]

    def chat(self, message: str, subject: str = "综合", mode: str = "free_chat",
             history: list | None = None, weak_points: str = "",
             lesson_plan: str = "") -> str:
        """Send a chat message and get the AI tutor's reply."""
        messages = build_messages(
            message=message, subject=subject, mode=mode,
            history=history, weak_points=weak_points,
            lesson_plan=lesson_plan,
        )

        logger.info("Sending to DeepSeek: subject=%s, mode=%s, msg_count=%d",
                     subject, mode, len(messages))

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=400,
                temperature=0.7,
                messages=messages,
            )
            reply = response.choices[0].message.content
            logger.info("DeepSeek reply: %d chars", len(reply) if reply else 0)
            return reply or "嗯...老师刚才走神了，能再说一遍吗？"

        except Exception as e:
            logger.error("DeepSeek API error: %s", e)
            return (
                "哎呀，老师这里网络不太好，刚才走神了一下~ "
                "我们再来一次好吗？你可以把问题再说一遍哦！"
            )
