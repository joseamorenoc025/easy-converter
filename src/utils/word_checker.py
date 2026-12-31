import gc
import sys

import pythoncom
import win32com.client


class WordChecker:
    @staticmethod
    def is_word_installed() -> bool:
        """
        Verifica si Microsoft Word está instalado y es accesible vía COM.
        Implementa limpieza agresiva para evitar procesos zombis.
        """
        if sys.platform != "win32":
            return False

        com_initialized = False
        word = None
        try:
            try:
                pythoncom.CoInitialize()
                com_initialized = True
            except Exception:
                pass
            word = win32com.client.DispatchEx("Word.Application")
            word.Visible = False
            word.Quit()
            return True
        except Exception:
            return False
        finally:
            if word is not None:
                word = None
            gc.collect()
            if com_initialized:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass

    @staticmethod
    def check_word_or_fail():
        """Lanza WordMissingError si Word no está disponible"""
        from core.error_handler import WordMissingError
        if not WordChecker.is_word_installed():
            raise WordMissingError("Microsoft Word no está instalado o no se puede acceder vía COM.")
