from __future__ import annotations

import types
from typing import Literal, Union, get_args, get_origin

from conftest import PLAN, PLAN_PATH, bash, builder_prompt, dispatch
from deepeval.models import DeepEvalBaseLLM
from pydantic import BaseModel

from builder_factory_evals.suite import score
from builder_factory_evals.trace import Run, Span


def _value(annotation):
    origin, args = get_origin(annotation), get_args(annotation)
    if origin is Literal:
        return args[0]
    if origin in (Union, types.UnionType):
        return _value(next(a for a in args if a is not type(None)))
    if origin in (list, tuple, set):
        return []
    if origin is dict:
        return {}
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return _instance(annotation)
    return {str: "ok", float: 1.0, int: 1, bool: True}.get(annotation)


def _instance(schema: type[BaseModel]) -> BaseModel:
    return schema.model_construct(**{name: _value(f.annotation) for name, f in schema.model_fields.items()})


class RecordingJudge(DeepEvalBaseLLM):
    """Schema-shaped answers with no network call; records every prompt the metrics send."""

    def __init__(self) -> None:
        self.prompts: list[str] = []
        super().__init__(model="recording-judge")

    def load_model(self):
        return None

    def generate(self, prompt: str, schema=None, **_kwargs):
        self.prompts.append(prompt)
        return _instance(schema) if schema else "{}"

    async def a_generate(self, prompt: str, schema=None, **kwargs):
        return self.generate(prompt, schema=schema, **kwargs)

    def get_model_name(self) -> str:
        return "recording-judge"


def test_judged_layer_runs_deepeval_metrics_beside_deterministic_rows(granted):
    call, builder = dispatch("builder", builder_prompt("T1"), "DONE T1", [bash("node --test tests/a.test.mjs")])
    root = Span("root", "architect", "main", input=f"Execute {PLAN_PATH}", output="done", tools=[call], children=[builder])
    judge = RecordingJudge()
    rows = score(Run("t", PLAN_PATH, root, plan_text=PLAN), granted, judge)

    judged = {(r["role"], r["metric"]) for r in rows if r["layer"] == "judged"}
    assert {("architect", "Plan Quality"), ("architect", "Plan Adherence"), ("builder", "Task Completion"),
            ("builder", "Step Efficiency"), ("builder", "Argument Correctness")} <= judged
    assert ("builder", "Plan Quality") not in judged, "plan metrics run only where a plan exists"
    assert not [r for r in rows if r["layer"] == "judged" and r["reason"].startswith("judge error")]
    assert any("Ship a sample." in prompt for prompt in judge.prompts), "the approved plan reaches the judge through the trace"
    assert len([r for r in rows if r["layer"] == "deterministic"]) == 12
