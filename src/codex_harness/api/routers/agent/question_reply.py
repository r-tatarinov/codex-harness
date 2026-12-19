from codex_harness.api.routers.agent.schemas import Answers
from codex_harness.api.routers.agent.turn_options import TurnOptions


class QuestionReply(TurnOptions):
    item: str
    turn: str
    answers: Answers
