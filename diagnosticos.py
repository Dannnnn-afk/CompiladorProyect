"""Define los diagnósticos compartidos por el compilador y la interfaz."""

from dataclasses import dataclass


@dataclass
class ErrorAnalisis:
    etapa: str
    codigo: str
    linea: int
    columna: int
    mensaje: str
    sugerencia: str = ''


class ErrorSintaxis(Exception):
    def __init__(self, error):
        self.error = error
        super().__init__(error.mensaje)


def crear_error(etapa, codigo, token, mensaje, sugerencia=''):
    return ErrorAnalisis(etapa, codigo, token.linea, token.columna,
                         mensaje, sugerencia)
