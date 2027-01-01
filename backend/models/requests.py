from typing import List, Optional

from pydantic import BaseModel


class SolveRequest(BaseModel):
    input: str = ""
    sample: bool = False
    words: Optional[List[str]] = None
