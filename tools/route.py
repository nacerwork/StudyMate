"""Turn the lead's task assessment into a small, testable delegation plan."""
from argparse import ArgumentParser
from dataclasses import dataclass

CHECK = "verify"
ASK = "request authorization"
KINDS = ("typo", "investigate", "change", "authentication")
RISKS = ("irreversible", "production", "conflict", "expanded-scope")


@dataclass(frozen=True)
class Plan:
    # Each tuple is one stage. Only read-only work may share a stage.
    stages: tuple[tuple[str, ...], ...]

    @property
    def calls(self):
        return sum(step in {"researcher", "builder", "reviewer"}
                   for stage in self.stages for step in stage)

    def __str__(self):
        return " -> ".join(" + ".join(stage) for stage in self.stages)


def plan(kind, *, risk=None, unfamiliar=False, analyses=1, independent=False):
    """The lead classifies intent and independence. No commands or agents are run here."""
    if risk is not None:
        if risk not in RISKS:
            raise ValueError("Unknown risk. Ask the lead to reassess.")
        return Plan(((ASK,),))
    if kind not in KINDS or type(analyses) is not int or analyses < 1:
        raise ValueError("Choose a known task and a positive analysis count.")
    research = kind in ("investigate", "authentication") or unfamiliar
    if not research and (analyses != 1 or independent):
        raise ValueError("Only research can be split across specialists.")
    stages = []
    if research:
        if independent:
            stages.append(("researcher",) * analyses)
        else:
            stages.extend([("researcher",)] * analyses)
    if kind == "investigate":
        stages.append(("lead synthesizes evidence",))
    elif kind == "typo" and not unfamiliar:
        stages.extend([("lead edits",), (CHECK,)])
    else:
        stages.extend([("builder",), (CHECK,), ("reviewer",)])
    return Plan(tuple(stages))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("--risk", choices=RISKS)
    parser.add_argument("--unfamiliar", action="store_true")
    parser.add_argument("--analyses", type=int, default=1)
    parser.add_argument("--independent", action="store_true")
    args = parser.parse_args()
    try:
        result = plan(**vars(args))
    except ValueError as exc:
        parser.error(str(exc))
    print(result)
    print(f"Planned specialist calls: {result.calls}")


if __name__ == "__main__":
    main()
