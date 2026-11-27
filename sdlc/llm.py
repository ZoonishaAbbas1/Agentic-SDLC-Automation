"""Thin wrapper over Hugging Face chat completion, with a hard call budget."""
import os
import time


class BudgetExceeded(RuntimeError):
    pass


class LLM:
    def __init__(self, config):
        from huggingface_hub import InferenceClient

        base_url = config.get("base_url")
        token = os.environ.get("HF_TOKEN")
        if not base_url and not token:
            raise SystemExit("Set HF_TOKEN (a token allowed to call Inference Providers).")
        # Never send the Hugging Face token to a custom server.
        self.client = (InferenceClient(base_url=base_url, api_key="not-needed", timeout=300)
                       if base_url else InferenceClient(api_key=token, timeout=300))
        self.models = config["models"]
        self.max_calls = config["limits"]["max_llm_calls"]
        self.max_tokens = config["limits"]["max_tokens"]
        self.calls = 0

    def chat(self, tier, system, user, retries=3):
        model = self.models[tier]
        for attempt in range(1, retries + 1):
            if self.calls >= self.max_calls:
                raise BudgetExceeded(f"Reached max_llm_calls={self.max_calls}")
            self.calls += 1  # retries count too
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                    max_tokens=self.max_tokens,
                    temperature=0.2,
                )
            except Exception as error:
                status = getattr(getattr(error, "response", None), "status_code", None)
                permanent = status is not None and 400 <= status < 500 and status != 429
                if permanent or attempt == retries:
                    raise
                time.sleep(2 ** attempt)
                continue
            choice = response.choices[0]
            if choice.finish_reason == "length":
                raise RuntimeError(f"{model} hit max_tokens; raise limits.max_tokens in config.yaml")
            if not choice.message.content:
                raise RuntimeError(f"{model} returned an empty reply")
            return choice.message.content
