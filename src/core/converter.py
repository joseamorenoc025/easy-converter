import gc
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF
import pythoncom
import win32com.client
from pdf2docx import Converter

from core.error_handler import PermissionDeniedError, WordMissingError

# Configuración de logging
logger = logging.getLogger(__name__)

class EasyConverter:
    @staticmethod
    def pdf_to_docx(pdf_path: str, output_path: Optional[str] = None, progress_tracker=None) -> tuple[bool, str]:
        """
        Convierte un archivo PDF a DOCX con seguimiento de progreso basado en páginas.
        """
        try:
            pdf_path_obj = Path(pdf_path)
            if not pdf_path_obj.exists():
                raise FileNotFoundError(f"No se encontró el archivo: {pdf_path}")
            
            docx_path = Path(output_path) if output_path else pdf_path_obj.with_suffix('.docx')
            
            if progress_tracker:
                progress_tracker.start("Analizando PDF...")

            # Obtener número de páginas para progreso real
            with fitz.open(str(pdf_path_obj)) as doc:
                total_pages = len(doc)
            
            # Verificar permisos
            if docx_path.exists():
                try:
                    with open(docx_path, 'a'):
                        pass  # Verificar acceso de escritura
                except PermissionError:
                    raise PermissionDeniedError(f"No se puede escribir en {docx_path}. ¿Está abierto?")

            cv = Converter(str(pdf_path_obj))
            
            # Conversión por bloques o páginas si la librería lo permite, 
            # de lo contrario simulamos pasos lógicos basados en el total
            if progress_tracker:
                progress_tracker.update(10, f"Iniciando conversión de {total_pages} páginas...")
            
            # Callback nativo de pdf2docx
            def on_page_update(page_num, total_pages_cb):
                if progress_tracker:
                    percent = int((page_num / total_pages_cb) * 100)
                    progress_tracker.update(percent, f"Convirtiendo página {page_num}/{total_pages_cb}")

            cv.convert(str(docx_path), start=0, end=None, callbacks=[on_page_update])
            
            cv.close()
            
            if progress_tracker:
                progress_tracker.update(100, "¡Conversión finalizada!")
                progress_tracker.complete(str(docx_path))
                
            return True, str(docx_path)
            
        except Exception as e:
            logger.error(f"Error en pdf_to_docx: {e!s}")
            if progress_tracker:
                progress_tracker.error(e)
            raise e

    @staticmethod
    def docx_to_pdf(docx_path: str, output_path: Optional[str] = None, progress_tracker=None) -> tuple[bool, str]:
        """
        Convierte un archivo DOCX a PDF manejando el contexto COM de Windows y fases de progreso.
        """
        com_initialized = False
        word = None
        doc = None
        try:
            # Microsoft Word COM es STA (Apartment Threaded), no MTA
            pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
            com_initialized = True
        except Exception:
            # Ya inicializado en este hilo (p. ej. pywintypes.com_error RPC_E_CHANGED_MODE)
            pass
        try:
            docx_path_obj = Path(docx_path).resolve()
            if not docx_path_obj.exists():
                raise FileNotFoundError(f"No se encontró el archivo: {docx_path}")

            if progress_tracker:
                progress_tracker.start("Fase 1/3: Validando entorno...")

            pdf_path = Path(output_path).resolve() if output_path else docx_path_obj.with_suffix('.pdf')

            if pdf_path.exists():
                try:
                    with open(pdf_path, 'a'):
                        pass
                except PermissionError:
                    raise PermissionDeniedError(f"No se puede escribir en {pdf_path}. ¿Está abierto?")

            if progress_tracker:
                progress_tracker.update(40, "Fase 2/3: Renderizando con Microsoft Word...")

            # Instancia aislada de Word via DispatchEx (evita abrir Word dos veces y no cierra docs del usuario)
            try:
                word = win32com.client.DispatchEx("Word.Application")
            except Exception as com_err:
                raise WordMissingError(
                    f"Microsoft Word no está instalado o no se puede acceder vía COM: {com_err}"
                ) from com_err

            word.Visible = False
            word.DisplayAlerts = 0  # wdAlertsNone
            try:
                word.ScreenUpdating = False
            except Exception:
                pass
            try:
                word.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
            except Exception:
                pass

            pdf_path.parent.mkdir(parents=True, exist_ok=True)

            # Copiar a una carpeta temporal local con shutil.copyfile (sin Zone.Identifier ni
            # bloqueos de Google Drive / OneDrive / Dropbox) y exportar allí antes de mover el PDF.
            with tempfile.TemporaryDirectory(prefix="easyconv_") as tmp_dir:
                tmp_dir_path = Path(tmp_dir)
                tmp_input = tmp_dir_path / f"input{docx_path_obj.suffix}"
                tmp_output = tmp_dir_path / "output.pdf"
                shutil.copyfile(docx_path_obj, tmp_input)

                open_kwargs = {
                    "ConfirmConversions": False,
                    "ReadOnly": True,
                    "AddToRecentFiles": False,
                    "Visible": False,
                }
                doc = word.Documents.Open(str(tmp_input), **open_kwargs)
                if doc is None:
                    raise RuntimeError("Microsoft Word no pudo abrir el documento.")

                try:
                    doc.ExportAsFixedFormat(
                        OutputFileName=str(tmp_output),
                        ExportFormat=17,  # wdExportFormatPDF
                        OpenAfterExport=False,
                        OptimizeFor=0,  # wdExportOptimizeForPrint
                        Range=0,  # wdExportAllDocument
                        Item=0,  # wdExportDocumentContent
                        IncludeDocProps=True,
                        KeepIRM=True,
                        CreateBookmarks=0,
                        DocStructureTags=True,
                        BitmapMissingFonts=True,
                        UseISO19005_1=False,
                    )
                except Exception:
                    try:
                        doc.SaveAs2(str(tmp_output), FileFormat=17)  # 17 = wdFormatPDF
                    except Exception:
                        doc.SaveAs(str(tmp_output), FileFormat=17)

                doc.Close(0)
                doc = None

                shutil.copyfile(tmp_output, pdf_path)

            if progress_tracker:
                progress_tracker.update(100, "Fase 3/3: ¡Conversión finalizada!")
                progress_tracker.complete(str(pdf_path))

            return True, str(pdf_path)

        except Exception as e:
            logger.error(f"Error en docx_to_pdf: {e!s}")
            if progress_tracker:
                progress_tracker.error(e)
            raise e
        finally:
            if doc is not None:
                try:
                    doc.Close(False)
                except Exception:
                    pass
                doc = None
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
                word = None
            gc.collect()
            if com_initialized:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass
