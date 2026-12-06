from pathlib import Path

from fastapi import HTTPException, status

from app.services.llm.kernel.schemas import KernelStage

KERNEL_DIR = Path(__file__).resolve().parents[4] / "training" / "inkling_lora"


STAGE_FILES: dict[str, dict[str, str]] = {
    "stage01_collect_examples.py": {
        "id": "collect",
        "title": "Collect back-of-house examples",
        "detail": "recipes · inventory · prep · cost",
    },
    "stage02_validate_split.py": {
        "id": "validate",
        "title": "Validate and split JSONL",
        "detail": "dedupe · schema · train/valid",
    },
    "stage03_load_model.py": {
        "id": "load",
        "title": "Load Inkling 2 Mini 4-bit",
        "detail": "Unsloth · routed experts",
    },
    "stage04_attach_qlora.py": {
        "id": "qlora",
        "title": "Attach QLoRA adapters",
        "detail": "rank 16 · attention + experts",
    },
    "stage05_train_sft.py": {
        "id": "train",
        "title": "Train response-only SFT",
        "detail": "H100 · TRL · checkpoints",
    },
    "stage06_evaluate.py": {
        "id": "evaluate",
        "title": "Smoke test and evaluate",
        "detail": "JSON · math · safety",
    },
    "stage07_promote_adapter.py": {
        "id": "promote",
        "title": "Version and deploy adapter",
        "detail": "model rev · dataset hash",
    },
    "stage08_grpo.py": {
        "id": "grpo",
        "title": "Optional GRPO reward pass",
        "detail": "deterministic rewards",
    },
}


def _read_stage(filename: str, order: int) -> KernelStage:
    metadata = STAGE_FILES[filename]
    path = KERNEL_DIR / filename
    try:
        code = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            f"Unable to read {filename}",
        ) from exc

    return KernelStage(order=order, filename=filename, code=code, **metadata)


def get_llm_kernel_stages() -> list[KernelStage]:
    return [_read_stage(filename, order) for order, filename in enumerate(STAGE_FILES, start=1)]


def get_llm_kernel_stage(filename: str) -> KernelStage:
    if filename not in STAGE_FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown kernel stage")
    return _read_stage(filename, list(STAGE_FILES).index(filename) + 1)


def update_llm_kernel_stage(filename: str, code: str) -> KernelStage:
    if filename not in STAGE_FILES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown kernel stage")
    if not code.endswith("\n"):
        code += "\n"

    path = KERNEL_DIR / filename
    try:
        path.write_text(code, encoding="utf-8")
    except OSError as exc:
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            f"Unable to save {filename}",
        ) from exc

    return get_llm_kernel_stage(filename)
