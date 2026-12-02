"""One-shot completion marker for BatchPrompt offline prompt queues.

Scoped use: explicit ``SaveVideo.done → BatchPrompt.advance`` wiring so a
rescore (or similar) graph can queue multiple prompt passes. PING is not a
general live bang / control bus — edges are ignored in DAG topo/cycle checks;
the studio (or ``run_prompt_batch``) advances index between offline executes.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PingEvent:
    """Fired bang for batch advance / completion notification."""

    fired: bool = True
    message: str = ""

    def __bool__(self) -> bool:
        return bool(self.fired)
