"""
Interfaces abstractas para definir contratos entre módulos.
Esto permite desacoplar la implementación concreta de la lógica de negocio y la UI.
"""
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ConversionStatus(Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    QUEUED = "queued"
    WAITING = "waiting"  # En cola secundaria


@dataclass
class ConversionJob:
    """Representa un trabajo de conversión."""
    id: str
    source_path: Path
    target_path: Path | None
    conversion_type: str  # 'pdf2word' o 'word2pdf'
    status: ConversionStatus
    progress: float = 0.0
    error_message: str | None = None
    created_at: float = 0.0
    completed_at: float | None = None


class IConverter(ABC):
    """Interfaz para los motores de conversión."""
    
    @abstractmethod
    def convert_pdf_to_word(self, pdf_path: Path, output_path: Path) -> tuple[bool, str]:
        """Convierte un PDF a Word."""

    @abstractmethod
    def convert_word_to_pdf(self, word_path: Path, output_path: Path) -> tuple[bool, str]:
        """Convierte un Word a PDF."""

    @abstractmethod
    def cancel_current_conversion(self) -> bool:
        """Cancela la conversión en curso si la hay."""


class IQueueManager(ABC):
    """Interfaz para el gestor de colas."""
    
    @abstractmethod
    def add_job(self, job: ConversionJob) -> bool:
        """Añade un trabajo a la cola. Retorna False si se usa la cola secundaria."""

    @abstractmethod
    def get_next_job(self) -> ConversionJob | None:
        """Obtiene el siguiente trabajo disponible."""

    @abstractmethod
    def mark_job_completed(self, job_id: str, success: bool, error_msg: str | None = None):
        """Marca un trabajo como completado."""

    @abstractmethod
    def get_stats(self) -> dict:
        """Retorna estadísticas de las colas."""

    @abstractmethod
    def register_progress_callback(self, callback: Callable[[str, float], None]):
        """Registra un callback para actualizaciones de progreso."""


class IConfigManager(ABC):
    """Interfaz para la gestión de configuración."""
    
    @abstractmethod
    def get(self, key: str, default=None):
        """Obtiene un valor de configuración."""

    @abstractmethod
    def set(self, key: str, value):
        """Establece un valor de configuración."""

    @abstractmethod
    def save(self) -> bool:
        """Guarda la configuración en disco."""

    @abstractmethod
    def get_all(self) -> dict:
        """Retorna toda la configuración."""


class IWorkflowEngine(ABC):
    """Interfaz para el motor de flujos de trabajo."""
    
    @abstractmethod
    def apply_rules(self, file_path: Path, profile_name: str) -> tuple[bool, str]:
        """Aplica las reglas de un perfil a un archivo."""

    @abstractmethod
    def get_profiles(self) -> list[str]:
        """Retorna la lista de perfiles disponibles."""

    @abstractmethod
    def validate_profile(self, profile_name: str) -> tuple[bool, str]:
        """Valida si un perfil existe y es válido."""


class IPlatformService(ABC):
    """Interfaz para servicios específicos de plataforma (Windows, Linux, Mac)."""
    
    @abstractmethod
    def register_context_menu(self, enabled: bool) -> tuple[bool, str]:
        """Registra o elimina el menú contextual."""

    @abstractmethod
    def is_word_installed(self) -> bool:
        """Verifica si Microsoft Word está instalado."""

    @abstractmethod
    def send_notification(self, title: str, message: str) -> bool:
        """Envía una notificación nativa del sistema."""

    @abstractmethod
    def get_tesseract_path(self) -> Path | None:
        """Obtiene la ruta de instalación de Tesseract OCR."""


class IViewCallback(ABC):
    """Interfaz para que el Controller se comunique con la View."""
    
    @abstractmethod
    def on_job_status_changed(self, job: ConversionJob):
        """Notifica cambio de estado de un trabajo."""

    @abstractmethod
    def on_queue_stats_updated(self, stats: dict):
        """Notifica actualización de estadísticas de cola."""

    @abstractmethod
    def on_error(self, message: str, critical: bool = False):
        """Notifica un error al usuario."""

    @abstractmethod
    def on_success(self, message: str):
        """Notifica un éxito al usuario."""

    @abstractmethod
    def update_progress(self, job_id: str, progress: float):
        """Actualiza la barra de progreso de un trabajo."""
