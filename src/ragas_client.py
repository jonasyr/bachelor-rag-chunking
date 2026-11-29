"""Async OpenAI client for the RAGAS run that records what the API reports (ADR 0033, 0047).

Every response passes through `ApiRecorder.on_response`: it collects the reported model names
and system fingerprints and sums the billed tokens. `check()` refuses a run in which the judge
changed (more than one model or fingerprint), so the scores are not written.
"""

import asyncio
import contextvars
import json
import math
import os
from typing import TYPE_CHECKING, Any

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

from config import (
    EMBEDDING_MODEL,
    RAGAS_CONCURRENCY,
    RAGAS_DO_NOT_TRACK,
    RAGAS_JUDGE_MODEL,
    RAGAS_MAX_RETRIES,
    RAGAS_MAX_TOKENS,
    RAGAS_METRICS,
    RAGAS_NAN_REASONS,
    RAGAS_REASONING_EFFORT,
    RAGAS_SEED,
    RAGAS_STRICTNESS,
    RAGAS_TEMPERATURE,
    RAGAS_TIMEOUT_S,
)

# ragas reads this once (lru_cache) at its first `track` call, so it is set before any ragas import.
os.environ["RAGAS_DO_NOT_TRACK"] = "true" if RAGAS_DO_NOT_TRACK else "false"

if TYPE_CHECKING:
    from ragas_eval import MetricValue, Sample, Scorer


# The scoring job (question/strategy/metric) a request belongs to; set per job in `scorer_for`
# and read in the response hook, which runs in the job's task (ADR 0050).
JOB: contextvars.ContextVar[str] = contextvars.ContextVar("ragas_job", default="")


class ApiRecorder:
    def __init__(self) -> None:
        self.models: set[str] = set()
        self.fingerprints: set[str] = set()
        self.chat_prompt_tokens = 0
        self.chat_completion_tokens = 0
        self.embedding_tokens = 0
        self.calls: list[dict] = []  # every response since the last drain, for the journal

    def drain(self) -> list[dict]:
        taken, self.calls = self.calls, []
        return taken

    def restore(self, calls: list[dict]) -> None:
        """Count the journaled calls of earlier sessions as if they were made now (ADR 0050)."""
        for call in calls:
            if call.get("status") == 200:
                self._count(call["path"], call.get("response") or {})

    async def on_response(self, response: httpx.Response) -> None:
        path = response.request.url.path
        await response.aread()
        try:
            body = response.json()
        except ValueError:
            body = {"text": response.text}
        try:
            request = json.loads(response.request.content or b"null")
        except ValueError:
            request = None
        if path.endswith("/embeddings") and isinstance(body.get("data"), list):
            # the vectors are not needed for the record and would make the journal huge
            body = {**body, "data": [{"index": d.get("index")} for d in body["data"]]}
        self.calls.append(
            {
                "job": JOB.get(),
                "path": path,
                "status": response.status_code,
                "request": request,
                "response": body,
            }
        )
        if response.status_code == 200:
            self._count(path, body)

    def _count(self, path: str, body: dict) -> None:
        chat = path.endswith("/chat/completions")
        if not (chat or path.endswith("/embeddings")):
            return
        usage = body.get("usage") or {}
        if chat:
            if body.get("model"):
                self.models.add(body["model"])
            if body.get("system_fingerprint"):
                self.fingerprints.add(body["system_fingerprint"])
            self.chat_prompt_tokens += usage.get("prompt_tokens", 0)
            self.chat_completion_tokens += usage.get("completion_tokens", 0)
        else:
            self.embedding_tokens += usage.get("prompt_tokens", 0)

    def check(self) -> None:
        if len(self.models) > 1:
            raise RuntimeError(
                f"the judge reported several models {sorted(self.models)}; "
                "nothing was written (ADR 0033)"
            )
        if len(self.fingerprints) > 1:
            raise RuntimeError(
                f"the judge reported several system fingerprints {sorted(self.fingerprints)}; "
                "nothing was written (ADR 0033)"
            )


def async_client(
    recorder: ApiRecorder, transport: httpx.AsyncBaseTransport | None = None
) -> AsyncOpenAI:
    """AsyncOpenAI client whose every response is reported to `recorder`.
    The key is read from the environment only when no test transport is given."""
    api_key = "test-key"
    if transport is None:
        load_dotenv()
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set; copy .env.example to .env and add your key"
            )
    http = httpx.AsyncClient(
        transport=transport,
        timeout=RAGAS_TIMEOUT_S,
        event_hooks={"response": [recorder.on_response]},
    )
    return AsyncOpenAI(
        api_key=api_key,
        http_client=http,
        max_retries=RAGAS_MAX_RETRIES,
    )


def _judge_class():
    from ragas.llms.base import InstructorLLM

    class JudgeLLM(InstructorLLM):
        """InstructorLLM that keeps the configured temperature for the pinned judge.

        ragas 0.4.3 (llms/base.py, `_map_openai_params`, lines ~826-885) treats every gpt-5..gpt-19
        model as a reasoning model and forces `temperature = 1.0` and drops `top_p`. With
        `reasoning_effort == "none"` the API accepts the temperature (ADR 0033, D33), so only that
        case is restored here; everything else is the parent's mapping. Tied to ragas 0.4.3, see
        `test_subclass_tied_to_pinned_ragas`.
        """

        def _map_openai_params(self) -> dict[str, Any]:
            mapped = super()._map_openai_params()
            if (
                self.model_args.get("reasoning_effort") == "none"
                and "temperature" in self.model_args
            ):
                mapped["temperature"] = self.model_args["temperature"]
            return mapped

    return JudgeLLM


def _judge(client: AsyncOpenAI):
    from ragas.llms.base import InstructorModelArgs, _get_instructor_client

    return _judge_class()(
        client=_get_instructor_client(client, "openai"),
        model=RAGAS_JUDGE_MODEL,
        provider="openai",
        model_args=InstructorModelArgs(max_tokens=RAGAS_MAX_TOKENS),
        temperature=RAGAS_TEMPERATURE,
        seed=RAGAS_SEED,
        reasoning_effort=RAGAS_REASONING_EFFORT,
    )


def build_metrics(client: AsyncOpenAI, metrics: tuple[str, ...] = RAGAS_METRICS) -> dict[str, Any]:
    """The RAGAS metrics (collections API), all on the pinned judge, keyed by config name:
    by default the four of RAGAS_METRICS; `metrics` (an exploratory set, ADR 0052) keeps only
    those, built exactly as in the default."""
    unknown = sorted(set(metrics) - set(RAGAS_METRICS))
    if not metrics or unknown:
        raise ValueError(
            f"metrics {list(metrics)}: expected a non-empty choice of {list(RAGAS_METRICS)}"
        )
    from ragas.embeddings.base import embedding_factory
    from ragas.metrics.collections import (
        AnswerRelevancy,
        ContextPrecisionWithReference,
        ContextRecall,
        Faithfulness,
    )

    llm = _judge(client)
    embeddings = embedding_factory(provider="openai", model=EMBEDDING_MODEL, client=client)
    built = {
        "faithfulness": Faithfulness(llm=llm),
        "response_relevancy": AnswerRelevancy(
            llm=llm, embeddings=embeddings, strictness=RAGAS_STRICTNESS
        ),
        "context_precision": ContextPrecisionWithReference(llm=llm),
        "context_recall": ContextRecall(llm=llm),
    }
    return {name: built[name] for name in metrics}


def _arguments(name: str, sample: "Sample") -> dict[str, Any]:
    contexts = list(sample.retrieved_contexts)
    if name == "response_relevancy":
        return {"user_input": sample.user_input, "response": sample.response}
    if name == "faithfulness":
        return {
            "user_input": sample.user_input,
            "response": sample.response,
            "retrieved_contexts": contexts,
        }
    return {
        "user_input": sample.user_input,
        "reference": sample.reference,
        "retrieved_contexts": contexts,
    }


def _value(name: str, result: Any) -> "MetricValue":
    """(value, reason). A NaN carries RAGAS' own reason, else the fixed text of RAGAS_NAN_REASONS;
    a metric without such a text gets an empty reason, which `validated` refuses."""
    value = float(result.value)
    if math.isnan(value):
        return None, result.reason or RAGAS_NAN_REASONS.get(name, "")
    return value, ""


def scorer_for(metrics: dict[str, Any]) -> "Scorer":
    """Scorer over the given metrics: all (sample, metric) jobs run concurrently, at most
    RAGAS_CONCURRENCY at a time; results come back in sample order. Any exception propagates."""

    async def score_all(samples: "list[Sample]") -> "list[dict[str, MetricValue]]":
        gate = asyncio.Semaphore(RAGAS_CONCURRENCY)

        async def one(name: str, sample: "Sample") -> "MetricValue":
            JOB.set(f"{sample.question_id}/{sample.strategy}/{name}")
            async with gate:
                result = await metrics[name].ascore(**_arguments(name, sample))
            return _value(name, result)

        names = list(metrics)
        jobs = [one(name, sample) for sample in samples for name in names]
        flat = await asyncio.gather(*jobs)
        width = len(names)
        return [
            dict(zip(names, flat[i * width : (i + 1) * width], strict=True))
            for i in range(len(samples))
        ]

    return lambda samples: asyncio.run(score_all(samples))


def make_scorer(client: AsyncOpenAI, metrics: tuple[str, ...] = RAGAS_METRICS) -> "Scorer":
    """The scorer over `metrics` (default: all four of RAGAS_METRICS)."""
    return scorer_for(build_metrics(client, metrics))
