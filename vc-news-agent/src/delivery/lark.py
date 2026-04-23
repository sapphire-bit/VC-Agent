import base64
import hashlib
import hmac
import json
import logging
from datetime import datetime
from typing import List, Optional

import requests

logger = logging.getLogger(__name__)


class LarkNotifier:
    """
    飞书自定义机器人推送
    支持 Webhook 和签名验证
    """

    def __init__(self, config: dict):
        self.enabled = config.get("enabled", False)
        self.webhook_url = config.get("webhook_url", "")
        self.secret = config.get("secret", "")
        self.at_user_ids = config.get("at_user_ids", [])

    def send(self, title: str, content: str, format_type: str = "markdown") -> bool:
        """发送消息到飞书"""
        if not self.enabled:
            logger.info("飞书推送已禁用")
            return False

        if not self.webhook_url:
            logger.warning("飞书 Webhook URL 未配置")
            return False

        try:
            payload = self._build_payload(title, content, format_type)
            headers = {"Content-Type": "application/json"}
            response = requests.post(
                self.webhook_url,
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()

            if result.get("code") == 0:
                logger.info("飞书推送成功")
                return True
            else:
                logger.error(f"飞书推送失败: {result.get('msg')}")
                return False

        except Exception as e:
            logger.error(f"飞书推送异常: {e}")
            return False

    def _build_payload(self, title: str, content: str, format_type: str) -> dict:
        """构建飞书消息体"""
        timestamp = str(int(datetime.now().timestamp()))

        # 生成签名
        sign = ""
        if self.secret:
            string_to_sign = f"{timestamp}\n{self.secret}"
            hmac_code = hmac.new(
                string_to_sign.encode("utf-8"),
                digestmod=hashlib.sha256
            ).digest()
            sign = base64.b64encode(hmac_code).decode("utf-8")

        # 构建 @ 内容
        at_content = ""
        if self.at_user_ids:
            at_mentions = " ".join([f"<at id='{uid}'>></at>" for uid in self.at_user_ids])
            at_content = f"{at_mentions} "

        if format_type == "markdown":
            msg_type = "interactive"
            payload = {
                "timestamp": timestamp,
                "sign": sign,
                "msg_type": msg_type,
                "card": {
                    "config": {"wide_screen_mode": True},
                    "header": {
                        "title": {
                            "tag": "plain_text",
                            "content": title
                        },
                        "template": "blue"
                    },
                    "elements": [
                        {
                            "tag": "div",
                            "text": {
                                "tag": "lark_md",
                                "content": at_content + content[:3000]  # 飞书卡片有长度限制
                            }
                        },
                        {
                            "tag": "note",
                            "elements": [
                                {
                                    "tag": "plain_text",
                                    "content": "💡 回复 \"有用 [序号]\" 或 \"不想看 [序号]\" 进行反馈"
                                }
                            ]
                        }
                    ]
                }
            }
        else:
            # 纯文本模式
            payload = {
                "timestamp": timestamp,
                "sign": sign,
                "msg_type": "text",
                "content": {
                    "text": f"{at_content}{title}\n\n{content[:2000]}"
                }
            }

        return payload

    def send_text(self, text: str) -> bool:
        """发送纯文本通知"""
        return self.send("通知", text, format_type="text")
