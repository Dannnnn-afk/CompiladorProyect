"""Formatea los resultados del compilador sin depender del editor interactivo."""

from html import escape

from codigo_intermedio import mostrar_intermedio, valor_texto
from ensamblador import texto


def nombre_nodo(nodo):
    if nodo.tipo == 'literal':
        return f'{nodo.valor[0]}: {nodo.valor[1]}'
    if nodo.tipo == 'funcion':
        return f'funcion {nodo.valor[1]}: {nodo.valor[0]}'
    if nodo.tipo == 'declaracion':
        return f'{nodo.valor[0]} {nodo.valor[1]}'
    if nodo.valor is None:
        return nodo.tipo
    return f'{nodo.tipo}: {nodo.valor}'


def mostrar_arbol(nodo, prefijo='', ultimo=True):
    filas = [prefijo + ('└── ' if ultimo else '├── ') + nombre_nodo(nodo)]
    hijos = [h for h in nodo.hijos if h is not None]
    for i, hijo in enumerate(hijos):
        filas += mostrar_arbol(hijo, prefijo + ('    ' if ultimo else '│   '),
                               i == len(hijos) - 1)
    return filas


def arbol_svg(raiz, parcial=False):
    filas = mostrar_arbol(raiz)
    ancho = max(420, max(len(fila) for fila in filas) * 9 + 40)
    alto = len(filas) * 23 + 55
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}">',
              '<rect width="100%" height="100%" fill="#181818"/>',
              '<g font-family="Consolas, monospace" font-size="14" fill="#c9c3cc" xml:space="preserve">',
              f'<text x="20" y="25" fill="#b49bcb">Arbol de sintaxis abstracta{" (parcial)" if parcial else ""}</text>']
    for i, fila in enumerate(filas):
        partes.append(f'<text x="20" y="{50 + i * 23}">{escape(fila)}</text>')
    partes.extend(['</g>', '</svg>'])
    return '\n'.join(partes)


def detalles(resultado):
    datos = {}
    if 'tokens' in resultado:
        filas = [f'{"Ln":>3} {"Col":>3}  {"Tipo":<12} Texto']
        filas += [f'{t.linea:>3} {t.columna:>3}  {t.tipo:<12} {t.texto!r}' for t in resultado['tokens']]
        datos['Tokens'] = '\n'.join(filas)
    if 'arbol' in resultado:
        prefijo = 'AST parcial: se omitieron construcciones con errores.\n' if resultado.get('arbol_parcial') else ''
        datos['Arbol sintactico'] = prefijo + '\n'.join(mostrar_arbol(resultado['arbol']))
    if 'simbolos' in resultado:
        filas = [f'{"Nombre":<20} {"Tipo":<10} {"Ambito":<22} Linea']
        for s in resultado['simbolos']:
            filas.append(f'{s.nombre:<20} {s.tipo_dato:<10} {s.ambito:<22} {s.linea}')
        datos['Tabla de simbolos'] = '\n'.join(filas)
    elif resultado.get('arbol_parcial'):
        datos['Tabla de simbolos'] = 'No disponible: el análisis semántico requiere un AST sin errores.'
    if 'intermedio' in resultado:
        filas = ['Op | Arg. 1 | Arg. 2 | Destino']
        for q in resultado['intermedio']:
            filas.append(' | '.join(valor_texto(v) if v is not None else '-' for v in q))
        datos['Codigo intermedio'] = (mostrar_intermedio(resultado['intermedio']) +
                                      '\n\nCuadruplos\n' + '\n'.join(filas))
    if 'asm' in resultado:
        datos['Pseudo-ensamblador'] = texto(resultado['asm'])
    return datos


def textos_resultados(resultado):
    datos = detalles(resultado)
    secciones = [nombre + '\n' + datos[nombre]
                 for nombre in ('Tokens', 'Arbol sintactico', 'Tabla de simbolos') if nombre in datos]
    if resultado['errores']:
        secciones.append('Errores\n' + mostrar_errores(resultado))
    archivos = {'analisis.txt': '\n\n'.join(secciones)}
    if 'arbol' in resultado:
        archivos['arbol.svg'] = arbol_svg(resultado['arbol'], resultado.get('arbol_parcial', False))
    if 'intermedio' in resultado:
        archivos['intermedio.txt'] = datos['Codigo intermedio']
    if 'asm' in resultado:
        archivos['ensamblador.asm'] = datos['Pseudo-ensamblador']
    return archivos


def mostrar_errores(resultado):
    partes = []
    nombres = {'LEXICO': 'léxico', 'SINTACTICO': 'sintáctico',
               'SEMANTICO': 'semántico', 'EJECUCION': 'de ejecución'}
    for error in resultado['errores']:
        etapa = nombres.get(error.etapa, error.etapa.lower())
        mensaje = error.mensaje.strip().rstrip('!.')
        mensaje = mensaje[:1].upper() + mensaje[1:] + '.'
        ubicacion = '' if error.etapa == 'ARCHIVO' else f'L{error.linea}:C{error.columna} | '
        detalle = f'{ubicacion}{etapa.capitalize()} [{error.codigo}] | {mensaje}'
        if error.sugerencia:
            detalle += f'\n  Sugerencia: {error.sugerencia}'
        partes.append(detalle)
    return '\n'.join(partes)
