import json
import time
import random
import logging
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from typing import Optional, Dict, Any, Union, List

from src.config import OPENROUTER_MODEL, PipelineConfig

logger = logging.getLogger(__name__)

class AIAPIDispatcher:
    """
    Handles payload construction, rate limiting, exponential backoff with jitter,
    and HTTP POST requests to OpenAI-compatible AI API endpoints.
    """
    def __init__(
        self,
        api_key: str,
        base_url: str = "https://openrouter.ai/api/v1",
        model_name: str = OPENROUTER_MODEL,
        max_retries: int = 3,
        backoff_factor: float = 1.5,
        max_backoff_delay: float = 30.0,
        mock_mode: bool = False,
        provider: str = "",
    ):
        self.api_key = api_key
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self.max_backoff_delay = max_backoff_delay
        self.mock_mode = mock_mode
        self.provider = provider

    @classmethod
    def from_config(cls, config: PipelineConfig, mock_mode: bool = False) -> "AIAPIDispatcher":
        return cls(
            api_key=config.api_key,
            base_url=config.base_url,
            model_name=config.model_name,
            max_retries=config.max_retries,
            backoff_factor=config.backoff_factor,
            max_backoff_delay=config.max_backoff_delay,
            mock_mode=mock_mode or config.provider == "mock",
            provider=config.provider,
        )

    def dispatch_prompt(
        self,
        prompt_text: Optional[str] = None,
        system_prompt: str = "You are an automated document processing assistant.",
        user_content: Optional[Any] = None
    ) -> Optional[str]:
        """
        Dispatches prompt_text or user_content (image/text payload) to the AI provider endpoint with automatic retries.
        """
        if self.mock_mode:
            logger.info("[MOCK MODE] Returning mock response for test/mock key.")
            return '{"filename": "Mock_Document_01_01_2024.pdf", "summary": "Mock AI Summary (Local Mode)"}'

        if not self.base_url or not self.model_name:
            logger.warning("AI endpoint URL or model ID is missing. Using local document rules.")
            return None

        hostname = urlsplit(self.base_url).hostname
        key = self.api_key.strip()
        if key.lower() in ("your-api-key-here", "your_api_key_here", "your_openrouter_api_key_here"):
            key = ""
        key_optional = self.provider in ("ollama", "lmstudio", "custom") or hostname in (
            "localhost", "127.0.0.1", "0.0.0.0", "::1"
        )
        if not key_optional and not key:
            logger.warning("No cloud API key configured. Using local document rules.")
            return None

        endpoint = f"{self.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/Lumi-nary/Scanned-Documents-Renamer",
            "X-Title": "Scanned Documents Renamer"
        }
        if key:
            headers["Authorization"] = f"Bearer {key}"
        
        content_payload = user_content if user_content is not None else prompt_text

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content_payload}
            ],
        }
        if hostname == "api.openai.com" and self.model_name.startswith(("gpt-5", "gpt-6", "o3", "o4")):
            if self.model_name == "gpt-6-luna":
                payload["reasoning_effort"] = "none"
        else:
            payload["temperature"] = 0.1

        data = json.dumps(payload).encode("utf-8")
        
        attempt = 0
        while attempt <= self.max_retries:
            attempt += 1
            req = urllib.request.Request(endpoint, data=data, headers=headers, method="POST")

            try:
                with urllib.request.urlopen(req, timeout=60) as response:
                    status_code = response.status
                    response_body = response.read().decode("utf-8")

                    if status_code == 200:
                        resp_data = json.loads(response_body)
                        choices = resp_data.get("choices", [])
                        if choices and len(choices) > 0:
                            msg = choices[0].get("message", {})
                            content = msg.get("content")
                            return (content or "").strip()
                        return ""
                    else:
                        logger.warning(f"Unexpected status code {status_code}: {response_body}")

            except urllib.error.HTTPError as e:
                status_code = e.code
                error_body = e.read().decode("utf-8", errors="ignore")

                if status_code in (402, 404):
                    logger.warning("AI provider returned HTTP %s. Check the account balance, API URL, or model ID.", status_code)
                    return None

                logger.warning(f"HTTPError {status_code} on attempt {attempt}/{self.max_retries + 1}: {error_body}")

                if status_code in (429, 500, 502, 503, 504):
                    if attempt > self.max_retries:
                        logger.error(f"Max retries ({self.max_retries}) exceeded for HTTP {status_code}.")
                        return None
                    
                    retry_after = e.headers.get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        sleep_seconds = float(retry_after)
                    else:
                        base_delay = self.backoff_factor ** attempt
                        sleep_seconds = random.uniform(0, min(self.max_backoff_delay, base_delay))
                    
                    time.sleep(sleep_seconds)
                    continue
                else:
                    logger.error(f"Non-retryable HTTP error {status_code}: {error_body}")
                    return None

            except Exception as e:
                logger.error(f"Network error executing request (attempt {attempt}/{self.max_retries + 1}): {e}")
                if attempt > self.max_retries:
                    return None
                
                base_delay = self.backoff_factor ** attempt
                sleep_seconds = random.uniform(0, min(self.max_backoff_delay, base_delay))
                time.sleep(sleep_seconds)

        return None

    def dispatch_vision(
        self,
        image_b64_url: Union[str, List[str]],
        system_prompt: str = "You are an automated document processing assistant.",
        text_prompt: str = "Visually OCR and classify this document image to determine its target filename."
    ) -> Optional[str]:
        """
        Dispatches a base64 image URL (or list of base64 image URLs) payload for vision AI OCR classification.
        """
        user_content: List[Dict[str, Any]] = []
        if isinstance(image_b64_url, list):
            for img_url in image_b64_url:
                user_content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": img_url
                    }
                })
        else:
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": image_b64_url
                }
            })

        user_content.append({
            "type": "text",
            "text": text_prompt
        })
        return self.dispatch_prompt(system_prompt=system_prompt, user_content=user_content)
