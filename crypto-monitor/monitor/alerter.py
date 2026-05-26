"""Alert dispatchers: Log (dev), Twilio, Aliyun Voice, WeChat Work, DingTalk."""

import json
import logging
from abc import ABC, abstractmethod

import requests

logger = logging.getLogger(__name__)


class BaseAlerter(ABC):
    """Abstract interface for alert delivery."""

    @abstractmethod
    def call(self, phone_number: str, symbol: str, price: float, direction: str) -> bool:
        """Send an alert. Returns True on success."""
        ...


class LogAlerter(BaseAlerter):
    """Logs alerts to the console. For development."""

    def call(self, phone_number: str, symbol: str, price: float, direction: str) -> bool:
        direction_cn = "高于" if direction == "above" else "低于"
        msg = (
            f"[告警] {symbol} 价格已触发{direction_cn}提醒，"
            f"当前价格 ${price:,.2f}，通知电话: {phone_number}"
        )
        logger.warning(msg)
        print(f"\n{'='*60}")
        print(f"  ALERT: {symbol} ${price:,.2f} ({direction})")
        print(f"  CALL TO: {phone_number}")
        print(f"{'='*60}\n")
        return True


class CompositeAlerter(BaseAlerter):
    """Runs multiple alerters in sequence. All run regardless of individual failures."""

    def __init__(self, alerters: list):
        self._alerters = alerters

    def call(self, phone_number: str, symbol: str, price: float, direction: str) -> bool:
        ok = True
        for a in self._alerters:
            try:
                if not a.call(phone_number, symbol, price, direction):
                    ok = False
            except Exception as e:
                logger.error("Alerter %s 异常: %s", type(a).__name__, e)
                ok = False
        return ok


# ── Twilio ────────────────────────────────────────────────────────

def _create_twilio_alerter(config):
    try:
        from twilio.rest import Client
    except ImportError:
        logger.error("twilio 包未安装。请运行: pip install twilio")
        return None

    client = Client(config.TWILIO_ACCOUNT_SID, config.TWILIO_AUTH_TOKEN)

    class TwilioAlerter(BaseAlerter):
        def call(self, phone_number, symbol, price, direction):
            direction_cn = "高于" if direction == "above" else "低于"
            twiml = (
                '<Response>'
                f'<Say language="zh-CN">'
                f'{symbol} 价格已触发{direction_cn}提醒，当前价格 {price:.2f} 美元。'
                '</Say>'
                '</Response>'
            )
            try:
                call = client.calls.create(
                    twiml=twiml,
                    to=phone_number,
                    from_=config.TWILIO_FROM_NUMBER,
                )
                logger.info("Twilio 呼叫已发起: %s -> %s, sid=%s",
                            config.TWILIO_FROM_NUMBER, phone_number, call.sid)
                return True
            except Exception as e:
                logger.error("Twilio 呼叫失败: %s", e)
                return False

    return TwilioAlerter()


# ── Aliyun Voice ──────────────────────────────────────────────────

def _create_aliyun_alerter(config):
    try:
        from aliyunsdkcore.client import AcsClient
        from aliyunsdkdyvmsapi.request.v20170525 import SingleCallByTtsRequest
    except ImportError:
        logger.error("阿里云 SDK 未安装。请运行: pip install aliyun-python-sdk-core aliyun-python-sdk-dyvmsapi")
        return None

    client = AcsClient(
        config.ALIYUN_ACCESS_KEY_ID,
        config.ALIYUN_ACCESS_KEY_SECRET,
        "cn-hangzhou",
    )

    class AliyunVoiceAlerter(BaseAlerter):
        def call(self, phone_number, symbol, price, direction):
            direction_cn = "高于" if direction == "above" else "低于"
            request = SingleCallByTtsRequest.SingleCallByTtsRequest()
            request.set_CalledShowNumber(config.ALIYUN_CALLED_SHOW_NUMBER)
            request.set_CalledNumber(phone_number)
            request.set_TtsCode(config.ALIYUN_TTS_CODE)
            request.set_TtsParam(
                json.dumps({
                    "symbol": symbol,
                    "price": f"{price:.2f}",
                    "direction": direction_cn,
                })
            )
            try:
                resp = client.do_action_with_exception(request)
                logger.info("阿里云语音呼叫已发起: %s -> %s, resp=%s",
                            config.ALIYUN_CALLED_SHOW_NUMBER, phone_number, resp)
                return True
            except Exception as e:
                logger.error("阿里云语音呼叫失败: %s", e)
                return False

    return AliyunVoiceAlerter()


# ── WeChat Work Bot ───────────────────────────────────────────────

def _create_wechat_alerter(config):
    url = config.WECHAT_WEBHOOK_URL
    if not url:
        return None

    class WeChatWorkAlerter(BaseAlerter):
        def call(self, phone_number, symbol, price, direction):
            direction_cn = "高于" if direction == "above" else "低于"
            content = (
                "## 行情提醒\n"
                f"> {symbol} 价格已触发**{direction_cn}**提醒\n"
                f"> 当前价格: **${price:,.2f}**\n"
                f"> 时间: {_now()}"
            )
            try:
                resp = requests.post(url, json={
                    "msgtype": "markdown",
                    "markdown": {"content": content},
                }, timeout=10)
                resp.raise_for_status()
                result = resp.json()
                if result.get("errcode") == 0:
                    logger.info("企业微信消息已发送: %s $%.2f", symbol, price)
                    return True
                else:
                    logger.error("企业微信发送失败: %s", result)
                    return False
            except Exception as e:
                logger.error("企业微信发送异常: %s", e)
                return False

    return WeChatWorkAlerter()


# ── DingTalk Bot ──────────────────────────────────────────────────

def _create_dingtalk_alerter(config):
    url = config.DINGTALK_WEBHOOK_URL
    if not url:
        return None

    class DingTalkAlerter(BaseAlerter):
        def call(self, phone_number, symbol, price, direction):
            direction_cn = "高于" if direction == "above" else "低于"
            text = (
                "## 行情提醒\n\n"
                f"> {symbol} 价格已触发**{direction_cn}**提醒\n\n"
                f"> 当前价格: **${price:,.2f}**\n\n"
                f"> 时间: {_now()}"
            )
            try:
                resp = requests.post(url, json={
                    "msgtype": "markdown",
                    "markdown": {
                        "title": f"行情提醒 - {symbol}",
                        "text": text,
                    },
                }, timeout=10)
                resp.raise_for_status()
                result = resp.json()
                if result.get("errcode") == 0:
                    logger.info("钉钉消息已发送: %s $%.2f", symbol, price)
                    return True
                else:
                    logger.error("钉钉发送失败: %s", result)
                    return False
            except Exception as e:
                logger.error("钉钉发送异常: %s", e)
                return False

    return DingTalkAlerter()


# ── Factory ───────────────────────────────────────────────────────

def create_alerter(config):
    """Factory: create alerters based on config.ALERT_PROVIDER.
    Supports comma-separated multi-provider: "wechat,dingtalk" or "twilio,wechat".
    """
    provider_str = config.ALERT_PROVIDER.lower()
    providers = [p.strip() for p in provider_str.split(",") if p.strip()]
    alerters = []

    for provider in providers:
        if provider == "twilio":
            a = _create_twilio_alerter(config)
            if a:
                alerters.append(a)
            else:
                logger.warning("Twilio 初始化失败，跳过")
        elif provider == "aliyun":
            a = _create_aliyun_alerter(config)
            if a:
                alerters.append(a)
            else:
                logger.warning("阿里云初始化失败，跳过")
        elif provider == "wechat":
            a = _create_wechat_alerter(config)
            if a:
                alerters.append(a)
            else:
                logger.warning("企业微信 Webhook URL 未配置，跳过")
        elif provider == "dingtalk":
            a = _create_dingtalk_alerter(config)
            if a:
                alerters.append(a)
            else:
                logger.warning("钉钉 Webhook URL 未配置，跳过")
        elif provider == "log":
            alerters.append(LogAlerter())

    if not alerters:
        logger.warning("无可用告警方式，回退到 LogAlerter")
        return LogAlerter()
    if len(alerters) == 1:
        return alerters[0]
    return CompositeAlerter(alerters)


def _now():
    from datetime import datetime
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
