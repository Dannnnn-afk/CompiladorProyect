from dataclasses import dataclass
from html import escape
from prompt_toolkit import Application, print_formatted_text
from prompt_toolkit.formatted_text import FormattedText
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, HSplit, VSplit, DynamicContainer, Window, WindowAlign
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.margins import NumberedMargin
from prompt_toolkit.layout.processors import Processor, Transformation
from prompt_toolkit.filters import has_focus, Condition
from prompt_toolkit.layout import ConditionalContainer
from prompt_toolkit.document import Document
from prompt_toolkit.application import get_app
from prompt_toolkit.lexers import PygmentsLexer
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import Label, TextArea
from prompt_toolkit.layout.dimension import Dimension
from prompt_toolkit.mouse_events import MouseEventType
from pygments.lexers import CppLexer

ESTILO = Style.from_dict({
    '': 'bg:#181818 #c9c3cc',
    'titulo': '#d2c6e0',
    'separador': '#403744',
    'lila': '#b49bcb',
    'gris': '#89838f',
    'correcto': '#9cb9a4',
    'error': '#e77d87',
    'linea-error': 'bg:#3e2429',
    'numero-error': 'bg:#3e2429 #e77d87 bold',
    'line-number': '#78637f',
    'line-number.current': '#b49bcb',
    'pygments.keyword': '#b49bcb',
    'pygments.keyword.type': '#829dba',
    'pygments.name': '#a6c4d5',
    'pygments.name.function': '#d2bc91',
    'pygments.literal.number': '#d2bc91',
    'pygments.literal.string': '#b7c99c',
    'pygments.comment': '#747d76',
    'pygments.operator': '#c9c3cc'
})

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
    # conservamos la posicion original del token
    return ErrorAnalisis(etapa, codigo, token.linea, token.columna,
                         mensaje, sugerencia)

def inicio():
    return Label(FormattedText([
        ('class:lila', ' /\\_/\\ ' + '\n'),
        ('class:lila', '( o.o )' + '\n'),
        ('class:lila', ' > ^ < ' + '\n'),
        ('class:gris', 'Práctica 04' + '\n'),
        ('class:titulo', 'Generador de código pseudo-ensamblador')
    ]), align=WindowAlign.CENTER)

def mostrar_aviso(mensaje):
    print_formatted_text(FormattedText([('class:error', mensaje)]), style=ESTILO)
    input('Enter para volver')

def seleccionar_prueba(pruebas):
    if not pruebas:
        mostrar_aviso('No hay archivos de prueba.')
        return None

    opciones = list(pruebas) + [None]
    indice = 0
    teclas = KeyBindings()

    def lista():
        partes = []
        for i, ruta in enumerate(opciones):
            nombre = ruta.name if ruta else 'Código C++ o ruta del archivo'
            estilo = 'class:lila reverse' if i == indice else ''
            def abrir(evento, i=i):
                if evento.event_type == MouseEventType.MOUSE_UP:
                    get_app().exit(result=opciones[i])
            partes.append((estilo, '  ' + nombre + '  ', abrir))
            partes.append(('', '\n'))
        return partes

    @teclas.add('up')
    def arriba(evento):
        nonlocal indice
        indice = (indice - 1) % len(opciones)

    @teclas.add('down')
    def abajo(evento):
        nonlocal indice
        indice = (indice + 1) % len(opciones)

    @teclas.add('enter')
    def abrir(evento):
        evento.app.exit(result=opciones[indice])

    @teclas.add('escape', eager=True)
    @teclas.add('0')
    def regresar(evento):
        evento.app.exit(result=None)

    control = FormattedTextControl(lista, focusable=True, show_cursor=False)
    ventana = HSplit([
        inicio(), Window(height=1),
        Label('Archivos de prueba', style='class:lila'), Window(height=1),
        Window(control, height=len(opciones), wrap_lines=True), Window(height=1),
        Window()
    ])
    return Application(layout=Layout(ventana, focused_element=control),
                       key_bindings=teclas, style=ESTILO, full_screen=True,
                       mouse_support=True).run()

def es_ruta(texto):
    ruta = texto.strip().strip('"').strip("'")
    return bool(ruta) and '\n' not in ruta and ruta.lower().endswith('.cpp')

class ResaltarErrores(Processor):
    def __init__(self, lineas):
        self.lineas = lineas

    def apply_transformation(self, entrada):
        fragmentos = entrada.fragments
        # conservamos los colores de los tokens y cambiamos su fondo
        if entrada.lineno + 1 in self.lineas:
            fragmentos = [(estilo + ' class:linea-error', texto)
                          for estilo, texto in fragmentos]
        return Transformation(fragmentos)

class Numeros(NumberedMargin):
    def __init__(self, lineas):
        super().__init__()
        self.lineas = lineas

    def create_margin(self, info, width, height):
        filas = super().create_margin(info, width, height)
        # los numeros visibles corresponden a las lineas del documento
        for i, (estilo, texto) in enumerate(filas):
            if texto.strip().isdigit() and int(texto.strip()) in self.lineas:
                filas[i] = ('class:numero-error', texto)
        return filas

def editor(codigo, resultado=None):
    errores = resultado['errores'] if resultado else []
    lineas = {error.linea for error in errores if error.etapa != 'ARCHIVO'}
    campo = TextArea(text=codigo, multiline=True, lexer=PygmentsLexer(CppLexer),
                     wrap_lines=False, scrollbar=False,
                     input_processors=[ResaltarErrores(lineas)])
    campo.buffer.cursor_position = 0
    campo.window.left_margins = [Numeros(lineas)]
    teclas = KeyBindings()
    vigente = resultado
    datos = detalles(resultado) if resultado else {}
    paginas = list(datos)
    indice = 0
    if 'Codigo intermedio' in paginas and not errores:
        indice = paginas.index('Codigo intermedio')
    detalle = TextArea(read_only=True, wrap_lines=True, scrollbar=True)

    def actualizar_detalle():
        contenido = datos[paginas[indice]] if paginas else ''
        detalle.buffer.set_document(Document(contenido, 0), bypass_readonly=True)

    actualizar_detalle()

    # descartamos los resultados cuando cambia el codigo fuente
    def cambio(buffer):
        nonlocal vigente, indice
        vigente = None
        lineas.clear()
        paginas.clear()
        indice = 0
        actualizar_detalle()

    campo.buffer.on_text_changed += cambio

    if errores and errores[0].etapa != 'ARCHIVO':
        # situamos el cursor en el primer error sin cambiar el codigo
        documento = campo.buffer.document
        fila = min(max(0, errores[0].linea - 1), documento.line_count - 1)
        columna = min(max(0, errores[0].columna - 1), len(documento.lines[fila]))
        campo.buffer.cursor_position = documento.translate_row_col_to_index(fila, columna)

    @teclas.add('f2')
    def prueba(evento):
        evento.app.exit(result=('pruebas', campo.text))

    @teclas.add('f4')
    def consultar(evento):
        nonlocal indice
        if paginas and vigente and not vigente['errores']:
            indice = (indice + 1) % len(paginas)
            actualizar_detalle()
            evento.app.layout.focus(detalle)

    @teclas.add('f5')
    def compilar(evento):
        evento.app.exit(result=('compilar', campo.text))

    @teclas.add('f8')
    def limpiar(evento):
        evento.app.exit(result=('limpiar', ''))

    @teclas.add('escape', eager=True)
    @teclas.add('c-c')
    def salir(evento):
        evento.app.exit(result=('salir', ''))

    @teclas.add('enter', filter=has_focus(campo))
    def nueva_linea(evento):
        if es_ruta(campo.text):
            evento.app.exit(result=('compilar', campo.text))
            return

        # los comandos solo se aceptan en una linea independiente al final
        doc = campo.buffer.document
        filas = campo.text.split('\n')
        comando = filas[-1].strip().upper()
        if doc.is_cursor_at_the_end:
            acciones = {'FIN': 'compilar', 'PRUEBAS': 'pruebas',
                        'BORRAR': 'limpiar', 'SALIR': 'salir'}
            if comando in acciones:
                evento.app.exit(result=(acciones[comando], '\n'.join(filas[:-1])))
                return

        campo.buffer.newline(copy_margin=True)

    @teclas.add('tab', filter=has_focus(detalle))
    def volver_codigo(evento):
        evento.app.layout.focus(campo)

    @teclas.add('tab', filter=has_focus(campo))
    def sangria(evento):
        campo.buffer.insert_text('    ')

    def estado():
        doc = campo.buffer.document
        return f'Ln {doc.cursor_position_row + 1}, Col {doc.cursor_position_col + 1}'

    def pestanas():
        nombres = {'Arbol sintactico': 'AST', 'Tabla de simbolos': 'Símbolos',
                   'Codigo intermedio': 'Intermedio', 'Pseudo-ensamblador': 'Ensamblador'}
        partes = []
        for i, nombre in enumerate(paginas):
            def seleccionar(evento, i=i):
                nonlocal indice
                if evento.event_type == MouseEventType.MOUSE_UP:
                    indice = i
                    actualizar_detalle()
                    get_app().layout.focus(detalle)
            estilo = 'class:lila underline' if i == indice else 'class:gris'
            partes.append((estilo, nombres.get(nombre, nombre) + '  ', seleccionar))
        return partes

    def titulo_pie():
        if not vigente:
            return ''
        if vigente['errores']:
            cantidad = len(vigente['errores'])
            return f'{cantidad} ' + ('error' if cantidad == 1 else 'errores')
        return 'Salida'

    texto_pie = ''
    if vigente:
        if vigente['errores']:
            texto_pie = mostrar_errores(vigente)
        else:
            texto_pie = vigente.get('salida', '').rstrip('\n') or 'Sin salida'
    pie = TextArea(text=texto_pie, read_only=True, wrap_lines=True, scrollbar=True,
                   style='class:error' if errores else 'class:correcto',
                   height=Dimension(min=1, preferred=min(8, max(1, len(texto_pie.splitlines()))), max=8))
    pie.buffer.cursor_position = 0
    panel_pie = HSplit([Label(titulo_pie, style='class:error' if errores else 'class:lila'), pie])

    @teclas.add('tab', filter=has_focus(pie))
    def volver_desde_salida(evento):
        evento.app.layout.focus(campo)

    resultados = HSplit([
        Window(FormattedTextControl(pestanas), height=2, wrap_lines=True),
        Window(height=1, char='─', style='class:separador'),
        detalle
    ])
    fuente = HSplit([Label('Código C++ o ruta del archivo', style='class:lila'),
                     Window(height=1), campo])
    horizontal = VSplit([fuente, Window(width=1, char='│', style='class:separador'), resultados], padding=1)
    vertical = HSplit([fuente, Window(height=1, char='─', style='class:separador'), resultados])

    def contenido():
        if vigente is None or vigente['errores']:
            return fuente
        if get_app().output.get_size().columns >= 100:
            return horizontal
        return vertical

    ventana = HSplit([
        inicio(),
        Window(height=1),
        Window(height=1, char='─', style='class:separador'),
        Label('Pruebas (F2)    Ejecutar (F5)    Resultados (F4)    Limpiar (F8)    Salir (Esc)',
              style='class:gris', align=WindowAlign.CENTER),
        Window(height=1, char='─', style='class:separador'),
        Window(height=1),
        DynamicContainer(contenido),
        Window(height=1, char='─', style='class:separador'),
        ConditionalContainer(panel_pie,
                             filter=Condition(lambda: vigente is not None)),
        Label(estado, style='class:gris')
    ])
    app = Application(layout=Layout(ventana, focused_element=campo),
                      key_bindings=teclas, style=ESTILO, full_screen=True, mouse_support=True)
    return app.run()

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
    # recorremos cada hijo conservando su nivel dentro del arbol
    for i, hijo in enumerate(hijos):
        filas += mostrar_arbol(hijo, prefijo + ('    ' if ultimo else '│   '),
                               i == len(hijos) - 1)
    return filas

def arbol_svg(raiz):
    filas = mostrar_arbol(raiz)
    ancho = max(420, max(len(fila) for fila in filas) * 9 + 40)
    alto = len(filas) * 23 + 55
    partes = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}">',
              '<rect width="100%" height="100%" fill="#181818"/>',
              '<g font-family="Consolas, monospace" font-size="14" fill="#c9c3cc" xml:space="preserve">',
              '<text x="20" y="25" fill="#b49bcb">Arbol de sintaxis abstracta</text>']
    for i, fila in enumerate(filas):
        partes.append(f'<text x="20" y="{50 + i * 23}">{escape(fila)}</text>')
    partes.extend(['</g>', '</svg>'])
    return '\n'.join(partes)

def detalles(resultado):
    from codigo_intermedio import mostrar_intermedio, valor_texto
    from ensamblador import texto

    datos = {}
    if 'tokens' in resultado:
        filas = [f'{"Ln":>3} {"Col":>3}  {"Tipo":<12} Texto']
        filas += [f'{t.linea:>3} {t.columna:>3}  {t.tipo:<12} {t.texto!r}' for t in resultado['tokens']]
        datos['Tokens'] = '\n'.join(filas)

    if 'arbol' in resultado:
        datos['Arbol sintactico'] = '\n'.join(mostrar_arbol(resultado['arbol']))

    if 'simbolos' in resultado:
        filas = [f'{"Nombre":<20} {"Tipo":<10} {"Ambito":<22} Linea']
        for s in resultado['simbolos']:
            filas.append(f'{s.nombre:<20} {s.tipo_dato:<10} {s.ambito:<22} {s.linea}')
        datos['Tabla de simbolos'] = '\n'.join(filas)

    if 'intermedio' in resultado:
        filas = ['Op | Arg. 1 | Arg. 2 | Destino']
        for q in resultado['intermedio']:
            filas.append(' | '.join(valor_texto(v) if v is not None else '-' for v in q))
        cuadruplos = '\n'.join(filas)
        datos['Codigo intermedio'] = (mostrar_intermedio(resultado['intermedio']) +
                                      '\n\nCuadruplos\n' + cuadruplos)

    if 'asm' in resultado:
        datos['Pseudo-ensamblador'] = texto(resultado['asm'])
    return datos

def textos_resultados(resultado):
    datos = detalles(resultado)
    return {
        'analisis.txt': '\n\n'.join(nombre + '\n' + datos[nombre]
                                    for nombre in ('Tokens', 'Arbol sintactico', 'Tabla de simbolos')),
        'arbol.svg': arbol_svg(resultado['arbol']),
        'intermedio.txt': datos['Codigo intermedio'],
        'ensamblador.asm': datos['Pseudo-ensamblador']
    }

def mostrar_errores(resultado):
    partes = []
    nombres = {'LEXICO': 'léxico', 'SINTACTICO': 'sintáctico',
               'SEMANTICO': 'semántico', 'EJECUCION': 'de ejecución'}
    for error in resultado['errores']:
        etapa = nombres.get(error.etapa, error.etapa.lower())
        mensaje = error.mensaje.strip().rstrip('!.')
        mensaje = mensaje[:1].upper() + mensaje[1:] + '.'
        if error.etapa == 'ARCHIVO':
            partes.append(mensaje)
        else:
            partes.append(f'L{error.linea}:C{error.columna} | {etapa.capitalize()} | {mensaje}')
    return '\n'.join(partes)
