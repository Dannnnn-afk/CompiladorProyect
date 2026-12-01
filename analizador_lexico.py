"""Reconoce tokens del subconjunto de C++ mediante una máquina de estados."""

from dataclasses import dataclass
from diagnosticos import ErrorAnalisis

@dataclass
class Token:
    tipo: str
    texto: str
    valor: object
    linea: int
    columna: int

PALABRAS = {
    'int', 'float', 'double', 'bool', 'char', 'string', 'void',
    'if', 'else', 'while', 'for', 'return', 'true', 'false',
    'using', 'namespace', 'std', 'cout', 'endl'
}

DOBLES = ('==', '!=', '<=', '>=', '&&', '||', '++', '--',
          '+=', '-=', '<<', '::')
SIMPLES = set('+-*/%=<>!;,(){}')
ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\',
           "'": "'", '"': '"'}

def leer_tokens(codigo):
    """
    recorre el codigo mediante estados. cada estado indica que elemento
    estamos leyendo y cuando se completa se regresa al estado inicial.
    """
    lista_tokens = []
    errores = []
    posicion, linea, columna = 0, 1, 1
    estado = 'inicio'

    def avanzar():
        # actualizamos la ubicacion de cada caracter consumido
        nonlocal posicion, linea, columna
        if codigo[posicion] == '\n':
            linea += 1
            columna = 1
        else:
            columna += 1
        posicion += 1

    def guardar(tipo, valor):
        texto = codigo[inicio:posicion]
        lista_tokens.append(Token(tipo, texto, valor, fila, col))

    def error(clave, mensaje):
        sugerencias = {
            'L01': 'Cierra el comentario con */.',
            'L02': 'Usa #include <iostream> o #include <string>.',
            'L03': 'Cierra las comillas en la misma línea.',
            'L04': 'Escribe exactamente un carácter entre comillas simples.',
            'L05': 'Elimina el carácter o usa un símbolo admitido.',
        }
        errores.append(ErrorAnalisis('LEXICO', clave, fila, col, mensaje, sugerencias[clave]))

    # los estados pendientes tambien se revisan al terminar el texto
    while posicion < len(codigo) or estado != 'inicio':
        letra = codigo[posicion:posicion + 1]
        siguiente = codigo[posicion + 1:posicion + 2]
        if estado == 'inicio':
            if letra.isspace():
                avanzar()
                continue

            # conservamos el comienzo antes de cambiar de estado
            inicio, fila, col = posicion, linea, columna
            if letra.isalpha() or letra == '_':
                estado = 'palabra'
                avanzar()
                continue
            if letra and letra in '0123456789':
                estado = 'entero'
                avanzar()
                continue
            if letra == '/' and siguiente in ('/', '*'):
                estado = 'comentario_linea' if siguiente == '/' else 'comentario_bloque'
                avanzar()
                avanzar()
                continue
            if letra == '#':
                estado = 'directiva'
                avanzar()
                continue
            if letra in ('"', "'"):
                estado = 'cadena'
                comilla = letra
                contenido = ''
                avanzar()
                continue

            estado = 'simbolo'
            continue
        if estado == 'palabra':
            if letra.isalnum() or letra == '_':
                avanzar()
                continue

            texto = codigo[inicio:posicion]
            if texto in ('true', 'false'):
                guardar('BOOL', texto == 'true')
            else:
                tipo = texto if texto in PALABRAS else 'ID'
                guardar(tipo, texto)

            # el caracter actual pertenece al siguiente token
            estado = 'inicio'
            continue
        if estado in ('entero', 'decimal'):
            if letra and letra in '0123456789':
                avanzar()
                continue

            # el punto debe estar seguido de un digito
            if estado == 'entero' and letra == '.' and siguiente and siguiente in '0123456789':
                estado = 'decimal'
                avanzar()
                continue
            if estado == 'entero':
                guardar('INT', int(codigo[inicio:posicion]))
            else:
                if letra in ('f', 'F'):
                    avanzar()
                    guardar('FLOAT', float(codigo[inicio:posicion - 1]))
                else:
                    guardar('DOUBLE', float(codigo[inicio:posicion]))

            estado = 'inicio'
            continue
        if estado == 'comentario_linea':
            if letra and letra != '\n':
                avanzar()
            else:
                estado = 'inicio'
            continue
        if estado == 'comentario_bloque':
            if not letra:
                error('L01', 'Falta cerrar el comentario.')
                estado = 'inicio'
                continue
            if letra == '*' and siguiente == '/':
                avanzar()
                avanzar()
                estado = 'inicio'
            else:
                avanzar()
            continue
        if estado == 'directiva':
            if letra and letra != '\n':
                avanzar()
                continue

            texto = codigo[inicio:posicion].strip()
            if texto not in ('#include <iostream>', '#include <string>'):
                error('L02', f'Directiva no compatible: {texto}.')

            lista_tokens.append(Token('DIRECTIVA', texto, texto, fila, col))
            estado = 'inicio'
            continue
        if estado == 'cadena':
            if not letra or letra == '\n':
                error('L03', 'Falta cerrar las comillas.')
                estado = 'inicio'
                continue
            if letra == comilla:
                avanzar()
                if comilla == "'" and len(contenido) != 1:
                    error('L04', 'char admite un solo carácter.')
                else:
                    tipo = 'STRING' if comilla == '"' else 'CHAR'
                    guardar(tipo, contenido)

                estado = 'inicio'
                continue
            if letra == '\\':
                estado = 'escape'
            else:
                contenido += letra
            avanzar()
            continue
        if estado == 'escape':
            # recuperamos el valor del caracter escrito despues de la barra
            if not letra or letra == '\n':
                error('L03', 'Falta cerrar las comillas.')
                estado = 'inicio'
                continue

            contenido += ESCAPES.get(letra, '\\' + letra)
            avanzar()
            estado = 'cadena'
            continue
        if estado == 'simbolo':
            doble = letra + siguiente
            # revisamos los operadores de dos caracteres antes de los simples
            if doble in DOBLES:
                avanzar()
                avanzar()
                guardar(doble, doble)
            else:
                avanzar()
                if letra in SIMPLES:
                    guardar(letra, letra)
                else:
                    error('L05', f"Carácter '{letra}' no válido.")
                    guardar('INVALIDO', letra)

            estado = 'inicio'

    lista_tokens.append(Token('FIN', '', None, linea, columna))
    return lista_tokens, errores
