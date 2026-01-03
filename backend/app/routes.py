"""
Rutas de la API
"""
from fastapi import APIRouter, BackgroundTasks, HTTPException

from .config import get_settings
from .models import (
    ExtractRequest,
    HealthResponse,
    JobResponse,
    StatsResponse,
    VideoInfo,
)
from .services import jobs, storage, video
from . import __version__


router = APIRouter()


# ============== Health ==============

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Estado del servicio"""
    settings = get_settings()
    return HealthResponse(
        status="healthy",
        version=__version__,
        supabase_configured=storage.is_configured(),
        max_duration_minutes=settings.max_duration_minutes,
    )


# ============== Video Info ==============

@router.get("/info", response_model=VideoInfo)
async def get_video_info(url: str):
    """
    Obtiene información de un video sin descargarlo
    
    - **url**: URL de YouTube o Vimeo
    """
    try:
        info = video.get_video_info(url)
        return info
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============== Extraction ==============

@router.post("/extract", response_model=JobResponse)
async def start_extraction(request: ExtractRequest, background_tasks: BackgroundTasks):
    """
    Inicia la extracción de audio de un video
    
    Retorna un job_id para consultar el estado con GET /jobs/{job_id}
    """
    if not storage.is_configured():
        raise HTTPException(
            status_code=503,
            detail="Supabase no está configurado. Define SUPABASE_URL y SUPABASE_KEY"
        )
    
    # Crear job
    job = jobs.create_job()
    
    # Procesar en background
    background_tasks.add_task(jobs.process_job, job.job_id, request)
    
    return job


# ============== Jobs ==============

@router.get("/jobs", response_model=list[JobResponse])
async def list_jobs():
    """Lista todos los jobs"""
    return jobs.get_all_jobs()


@router.get("/jobs/stats", response_model=StatsResponse)
async def get_job_stats():
    """Obtiene estadísticas de jobs"""
    stats = jobs.get_stats()
    return StatsResponse(**stats)


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    """
    Obtiene el estado de un job de extracción
    
    - **job_id**: ID del job retornado por POST /extract
    """
    job = jobs.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job no encontrado")
    return job


@router.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """Elimina un job"""
    if jobs.delete_job(job_id):
        return {"message": "Job eliminado"}
    raise HTTPException(status_code=404, detail="Job no encontrado")


# ============== Maintenance ==============

@router.post("/cleanup")
async def cleanup():
    """Limpia archivos y jobs antiguos"""
    files_cleaned = video.cleanup_old_files()
    jobs_cleaned = jobs.cleanup_old_jobs()
    
    return {
        "files_cleaned": files_cleaned,
        "jobs_cleaned": jobs_cleaned,
    }