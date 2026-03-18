import random
from typing import Dict, List, Tuple, Optional
from game.models.question import Question

def pick_question_for_grade(grade: str, bank: Dict[str, List[Question]]
) -> Tuple[str, List[Tuple[str,bool]], Optional[str]]:
    qlist = bank.get(grade, [])
    if not qlist:
        non_empty = [(k,v) for k,v in bank.items() if v]
        if not non_empty:
            return ("No questions available.", [("OK", True)], None)
        _, qlist = random.choice(non_empty)

    item = random.choice(qlist)
    opts = [(t, i == item.answer_index) for i, t in enumerate(item.choices)]
    random.shuffle(opts)
    return item.q, opts, item.image