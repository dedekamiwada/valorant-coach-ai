import os
import shutil
import uuid
import aiofiles
from pathlib import Path
from fastapi import UploadFile


ALLOWED_EXTENSIONS = {".mp4", ".mkv", ".mov", ".avi", ".webm"}
MAX_FILE_SIZE_GB = 10


class VodIngestion:
    def __init__(self, upload_dir: str = "./uploads"):
        self.upload_dir = upload_dir
        os.makedirs(upload_dir, exist_ok=True)

    async def save_upload(self, file: UploadFile) -> dict:
        ext = Path(file.filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Formato não suportado: {ext}. Use: {', '.join(ALLOWED_EXTENSIONS)}")

        vod_id = str(uuid.uuid4())
        dest_path = os.path.join(self.upload_dir, f"{vod_id}{ext}")

        async with aiofiles.open(dest_path, "wb") as f:
            size = 0
            chunk_size = 1024 * 1024  # 1MB chunks
            while chunk := await file.read(chunk_size):
                size += len(chunk)
                if size > MAX_FILE_SIZE_GB * 1024 ** 3:
                    os.remove(dest_path)
                    raise ValueError(f"Arquivo muito grande. Máximo: {MAX_FILE_SIZE_GB}GB")
                await f.write(chunk)

        return {
            "vod_id": vod_id,
            "filename": file.filename,
            "path": dest_path,
            "size_mb": round(size / 1024 ** 2, 2),
            "extension": ext,
        }

    def cleanup(self, vod_id: str):
        for f in Path(self.upload_dir).glob(f"{vod_id}*"):
            f.unlink(missing_ok=True)

    def get_frames_dir(self, vod_id: str, round_num: int) -> str:
        frames_dir = os.path.join(self.upload_dir, vod_id, f"round_{round_num:02d}")
        os.makedirs(frames_dir, exist_ok=True)
        return frames_dir
