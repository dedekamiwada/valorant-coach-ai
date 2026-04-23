from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from config import get_settings, Settings
from services.vod_ingestion import VodIngestion
from services.frame_extractor import FrameExtractor

router = APIRouter(prefix="/upload", tags=["upload"])


def get_ingestion(settings: Settings = Depends(get_settings)) -> VodIngestion:
    return VodIngestion(upload_dir=settings.upload_dir)


def get_extractor(settings: Settings = Depends(get_settings)) -> FrameExtractor:
    return FrameExtractor(
        interval_seconds=settings.frame_interval_seconds,
        max_frames_per_round=settings.max_frames_per_round,
    )


@router.post("/vod")
async def upload_vod(
    file: UploadFile = File(...),
    ingestion: VodIngestion = Depends(get_ingestion),
    extractor: FrameExtractor = Depends(get_extractor),
    settings: Settings = Depends(get_settings),
):
    try:
        result = await ingestion.save_upload(file)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    valid = extractor.validate_video(result["path"], settings.min_video_resolution)
    if not valid:
        ingestion.cleanup(result["vod_id"])
        raise HTTPException(
            status_code=422,
            detail=f"Vídeo inválido ou resolução abaixo de {settings.min_video_resolution}p.",
        )

    duration = extractor.get_video_duration(result["path"])
    result["duration_seconds"] = round(duration, 1)

    return {
        "success": True,
        "vod_id": result["vod_id"],
        "filename": result["filename"],
        "size_mb": result["size_mb"],
        "duration_seconds": result["duration_seconds"],
        "message": "VOD enviado com sucesso. Inicie a análise via /analysis/start.",
    }
