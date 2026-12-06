from pydantic import BaseModel


class KernelStage(BaseModel):
    order: int
    id: str
    title: str
    detail: str
    filename: str
    code: str


class KernelStageUpdate(BaseModel):
    code: str
