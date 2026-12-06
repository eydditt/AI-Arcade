import time
import json
from dataclasses import dataclass

from shared.arcade import setting, llm_settings
from shared.recorder import record
from shared.fake_model import fake_reply
from shared.tracing import fake_trace

@dataclass
class ModelResponse:
    text: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency: float
    cost_usd: float | None

class ModelError(Exception):
    pass

class ModelAdapter:

    PROVIDERS = {
        "google": "gemini",
        "gemini": "gemini",
        "openai": "openai",
        "anthropic": "anthropic",
        "groq": "groq",
        "openrouter": "openrouter",
        "ollama": "ollama"
    }

    def __init__(self):
        config = llm_settings()

        self.provider = config["LLM_PROVIDER"].lower()
        self.model = config["LLM_MODEL"]
        self.api_key = config["LLM_API_KEY"]
        self.base_url = config["LLM_BASE_URL"]

        if self.provider != "fake":
            if self.provider not in self.PROVIDERS:
                raise ModelError("Unsupported provider.")

            if not self.api_key and self.provider != "ollama":
                raise ModelError("API key is missing.")

            if not self.model or self.model == "fake":
                raise ModelError("Configure a valid model.")

    def qualified_model(self):
        if self.provider == "fake":
            return "fake"

        prefix = self.PROVIDERS[self.provider]

        if self.model.startswith(prefix + "/"):
            return self.model

        return prefix + "/" + self.model

    @fake_trace
    def generate(self, game, step, system,
                 prompt, fake_output=None):

        started = time.time()

        if self.provider == "fake":
            text = (
                fake_output
                if fake_output is not None
                else fake_reply(game)
            )

            record(game, step, started, 0, 0, "fake")

            return ModelResponse(
                text, "fake", 0, 0,
                time.time() - started, 0.0
            )

        from shared.meter import call, MeterError

        model = self.qualified_model()

        params = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 1024,
            "timeout": 45,
            "num_retries": 0
        }

        if self.api_key:
            params["api_key"] = self.api_key

        if self.base_url:
            params["api_base"] = self.base_url

        try:
            response = call(game, step, **params)
            text = response.choices[0].message.content

            if not isinstance(text, str) or not text.strip():
                raise ModelError("Empty response.")

            usage = getattr(response, "usage", None)
            input_tokens = getattr(usage, "prompt_tokens", None)
            output_tokens = getattr(usage, "completion_tokens", None)

            cost = None

            if input_tokens is not None and output_tokens is not None:
                cost = (
                    input_tokens * float(
                        setting("PRICE_INPUT_PER_M", "0")
                    )
                    + output_tokens * float(
                        setting("PRICE_OUTPUT_PER_M", "0")
                    )
                ) / 1000000

            # Provider call is metered at the shared boundary.

            return ModelResponse(
                text, model,
                input_tokens, output_tokens,
                time.time() - started, cost
            )

        except MeterError as exc:
            raise ModelError(str(exc)) from None
        except Exception:
            # The provider call boundary records failed attempts.

            raise ModelError(
                "Model unavailable. Please try again."
            ) from None

    def generate_json(
        self, game, step, system,
        prompt, schema, fake_output=None
    ):
        response = self.generate(
            game, step,
            system + "\nReturn valid JSON only.",
            prompt,
            fake_output
        )

        text = response.text.strip()

        if text.startswith("```"):
            text = "\n".join(text.splitlines()[1:-1])

        try:
            return schema.model_validate(json.loads(text))
        except Exception:
            raise ModelError("Invalid model output.") from None

    def test_connection(self):
        result = self.generate(
            "system",
            "connection_test",
            "Return a short confirmation.",
            "Reply with OK.",
            fake_output="OK"
        )

        return {
            "connected": True,
            "provider": self.provider,
            "model": result.model,
            "latency": result.latency
        }

def get_model():
    return ModelAdapter()
