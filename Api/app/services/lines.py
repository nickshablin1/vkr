from models.lines import LinesOrm
from schemas.lines import SLinesOut

class LinesService:

    @staticmethod
    def to_out(tasks: list[LinesOrm]) -> list[SLinesOut]:
        return [
            SLinesOut.model_validate(task, from_attributes=True)
            for task in tasks
        ]