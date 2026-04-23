import json
import logging
import os
from typing import List, Optional

import requests

from ..collectors.base import Article

logger = logging.getLogger(__name__)


class LLMSummarizer:
    """
    LLM 摘要生成器
    支持多种 LLM 提供商，无 API Key 时自动降级为规则摘要
    """

    def __init__(self, config: dict):
        self.config = config
        self.provider = config.get("provider", "gemini")
        self.api_key = config.get("api_key", "")
        self.model = config.get("model", "gemini-1.5-flash")
        self.base_url = config.get("base_url", "")
        self.max_tokens = config.get("max_tokens", 2048)
        self.temperature = config.get("temperature", 0.3)

        self.available = bool(self.api_key)
        if not self.available:
            logger.warning("未配置 LLM API Key，将使用规则摘要模式")

    def summarize(self, article: Article) -> str:
        """为单篇文章生成结构化摘要"""
        if self.available:
            try:
                return self._llm_summarize(article)
            except Exception as e:
                logger.warning(f"LLM 摘要失败，降级为规则摘要: {e}")
                return self._rule_summarize(article)
        else:
            return self._rule_summarize(article)

    def _llm_summarize(self, article: Article) -> str:
        """调用 LLM API 生成摘要"""
        prompt = self._build_prompt(article)

        if self.provider == "gemini":
            return self._call_gemini(prompt)
        elif self.provider == "openai":
            return self._call_openai(prompt)
        elif self.provider == "anthropic":
            return self._call_anthropic(prompt)
        elif self.provider == "deepseek":
            return self._call_deepseek(prompt)
        else:
            raise ValueError(f"不支持的 LLM 提供商: {self.provider}")

    def _build_prompt(self, article: Article) -> str:
        """构建 LLM 提示词"""
        content = article.content[:3000]  # 限制输入长度
        categories = ", ".join(article.categories)

        return f"""你是一位资深科技投资分析师，擅长为 VC 合伙人提炼信息精华。

请阅读以下文章，并生成一份适合在手机上快速阅读的结构化摘要（不超过120字）。

要求：
1. 一句话核心观点（20字以内）
2. 2-3个关键信息点（每点15字以内）
3. 对投资人的价值（1句话，20字以内）

文章领域：{categories}
文章标题：{article.title}
文章内容：{content}

请用中文输出，格式如下：
核心观点：xxx | 要点：1.xxx 2.xxx | 投资价值：xxx"""

    def _call_gemini(self, prompt: str) -> str:
        """调用 Google Gemini API"""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_tokens,
            }
        }
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openai(self, prompt: str) -> str:
        """调用 OpenAI API"""
        url = self.base_url or "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def _call_anthropic(self, prompt: str) -> str:
        """调用 Anthropic Claude API"""
        url = self.base_url or "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01"
        }
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": [{"role": "user", "content": prompt}]
        }
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data["content"][0]["text"]

    def _call_deepseek(self, prompt: str) -> str:
        """调用 DeepSeek API"""
        url = self.base_url or "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def _rule_summarize(self, article: Article) -> str:
        """
        规则摘要模式 - 无 LLM 时的降级方案
        提取文章前几句作为摘要，并标注来源
        """
        content = article.content.strip()

        # 尝试提取第一段或前200字
        sentences = content.split("。")
        summary_parts = []
        char_count = 0

        for sentence in sentences[:3]:
            if char_count + len(sentence) > 100:
                break
            summary_parts.append(sentence.strip())
            char_count += len(sentence)

        summary = "。".join(summary_parts)
        if not summary:
            summary = content[:100] + "..."

        # 添加投资角度提示
        value_hint = ""
        if "融资" in content or "投资" in content or "估值" in content:
            value_hint = " | 含融资动态，值得跟进"
        elif "芯片" in content:
            value_hint = " | 半导体产业动态"
        elif "机器人" in content:
            value_hint = " | 机器人赛道进展"

        return f"核心观点：{summary}{value_hint}"

    def score_article(self, article: Article) -> float:
        """
        使用 LLM 对文章质量进行 1-10 分评分（可选）
        """
        if not self.available:
            return article.quality_score

        prompt = f"""请对以下科技新闻进行质量评分（1-10分）。
评分标准：
- 10分：独家深度分析，有重大投资参考价值
- 7-9分：优质行业分析或重要公司动态
- 4-6分：一般资讯，价值有限
- 1-3分：水文、广告或重复信息

只输出一个数字，不要解释。

标题：{article.title}
内容：{article.content[:500]}"""

        try:
            text = self._llm_summarize_raw(prompt)
            score = float(text.strip().split()[0])
            return max(1.0, min(10.0, score))
        except Exception as e:
            logger.warning(f"LLM 评分失败: {e}")
            return article.quality_score

    def _llm_summarize_raw(self, prompt: str) -> str:
        """直接调用 LLM 获取原始文本"""
        if self.provider == "gemini":
            return self._call_gemini(prompt)
        elif self.provider == "openai":
            return self._call_openai(prompt)
        elif self.provider == "anthropic":
            return self._call_anthropic(prompt)
        elif self.provider == "deepseek":
            return self._call_deepseek(prompt)
        else:
            raise ValueError(f"不支持的 LLM 提供商: {self.provider}")
