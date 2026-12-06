from fastapi import APIRouter

from app.services.assistant.ai_tool import ai_tool
from app.services.llm.kernel import service
from app.services.llm.kernel.schemas import KernelStage, KernelStageUpdate

router = APIRouter(tags=["llm-kernel"])


@router.get("/stages", response_model=list[KernelStage])
@ai_tool(description="Read all QLoRA kernel stage files and metadata", name="get_llm_kernel_stages")
async def get_llm_kernel_stages() -> list[KernelStage]:
    return service.get_llm_kernel_stages()


@router.get("/files/{filename}", response_model=KernelStage)
@ai_tool(description="Read one QLoRA kernel stage file by filename", name="get_llm_kernel_stage")
async def get_llm_kernel_stage(filename: str) -> KernelStage:
    return service.get_llm_kernel_stage(filename)


@router.put("/files/{filename}", response_model=KernelStage)
@ai_tool(description="Update one QLoRA kernel stage file by filename", name="update_llm_kernel_stage")
async def update_llm_kernel_stage(filename: str, payload: KernelStageUpdate) -> KernelStage:
    return service.update_llm_kernel_stage(filename, payload.code)
