"""
AsyncOpenAI wrapper for llama-server (llama.cpp).
llama-server exposes an OpenAI-compatible API — no API key needed.
"""

from openai import AsyncOpenAI


def get_client(base_url: str = "http://localhost:8000/v1") -> AsyncOpenAI:
    return AsyncOpenAI(base_url=base_url, api_key="none", timeout=600.0)
