from dataclasses import dataclass
from typing import List, Optional

@dataclass
class Question:
    q: str
    choices: List[str]
    answer_index: int
    image: Optional[str] = None  # e.g., "assets/questions/clocks/clock_245.png"