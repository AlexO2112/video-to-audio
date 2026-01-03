"""
Servicio de almacenamiento en Supabase
"""
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Optional

from supabase import create_client, Client

from ..config import get_settings


_client: Optional[Client] = None


def sanitize_filename(filename: str, max_length: int = 100) -> str:
    """
    Sanitiza un nombre de archivo para que sea compatible con Supabase Storage
    
    Args:
        filename: Nombre del archivo original
        max_length: Longitud máxima del nombre (sin incluir extensión)
    
    Returns:
        Nombre de archivo sanitizado con solo caracteres alfanuméricos, guiones y guiones bajos
    """
    # Separar nombre y extensión
    path = Path(filename)
    stem = path.stem
    suffix = path.suffix
    
    # Normalizar caracteres Unicode (NFD) y eliminar diacríticos (acentos)
    stem = unicodedata.normalize('NFD', stem)
    stem = ''.join(c for c in stem if unicodedata.category(c) != 'Mn')
    
    # Convertir a minúsculas
    stem = stem.lower()
    
    # Reemplazar espacios y caracteres no alfanuméricos por guiones bajos
    stem = re.sub(r'[^a-z0-9_-]', '_', stem)
    
    # Reemplazar múltiples guiones bajos consecutivos por uno solo
    stem = re.sub(r'_+', '_', stem)
    
    # Eliminar guiones bajos al inicio y final
    stem = stem.strip('_')
    
    # Limitar longitud
    if len(stem) > max_length:
        stem = stem[:max_length].rstrip('_')
    
    # Si quedó vacío, usar un nombre por defecto
    if not stem:
        stem = "audio_file"
    
    # Combinar con extensión
    return f"{stem}{suffix}"


def get_supabase_client() -> Client:
    """Obtiene cliente de Supabase (singleton)"""
    global _client
    
    if _client is None:
        settings = get_settings()
        
        if not settings.supabase_url or not settings.supabase_key:
            raise ValueError(
                "Supabase no configurado. "
                "Define SUPABASE_URL y SUPABASE_KEY en las variables de entorno."
            )
        
        _client = create_client(settings.supabase_url, settings.supabase_key)
    
    return _client


def upload_file(file_path: Path, folder: str = "audio") -> str:
    """
    Sube archivo a Supabase Storage
    
    Args:
        file_path: Path al archivo local
        folder: Carpeta destino en el bucket
    
    Returns:
        URL pública del archivo
    """
    settings = get_settings()
    client = get_supabase_client()
    
    # Generar nombre único y sanitizado
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = sanitize_filename(file_path.name, max_length=80)
    # Limitar el nombre completo para evitar problemas con longitudes
    storage_path = f"{folder}/{timestamp}_{safe_name}"
    
    # Asegurar que la ruta completa no sea demasiado larga (Supabase tiene límites)
    if len(storage_path) > 200:
        # Si es muy largo, usar solo timestamp y extensión
        extension = file_path.suffix
        safe_name = f"audio_{timestamp}{extension}"
        storage_path = f"{folder}/{safe_name}"
    
    # Determinar content-type
    extension = file_path.suffix.lower()[1:]  # sin el punto
    content_types = {
        "mp3": "audio/mpeg",
        "m4a": "audio/mp4",
        "wav": "audio/wav",
        "opus": "audio/opus",
    }
    content_type = content_types.get(extension, "audio/mpeg")
    
    # Leer archivo
    with open(file_path, "rb") as f:
        file_data = f.read()
    
    # Subir
    client.storage.from_(settings.supabase_bucket).upload(
        path=storage_path,
        file=file_data,
        file_options={"content-type": content_type}
    )
    
    # Obtener URL pública
    public_url = client.storage.from_(settings.supabase_bucket).get_public_url(storage_path)
    
    return public_url


def delete_file(storage_path: str) -> bool:
    """Elimina archivo del storage"""
    settings = get_settings()
    client = get_supabase_client()
    
    try:
        client.storage.from_(settings.supabase_bucket).remove([storage_path])
        return True
    except Exception:
        return False


def is_configured() -> bool:
    """Verifica si Supabase está configurado"""
    settings = get_settings()
    return bool(settings.supabase_url and settings.supabase_key)
