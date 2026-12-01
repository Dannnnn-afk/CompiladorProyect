"""Presenta el editor, los diagnósticos y las representaciones del compilador."""

from diagnosticos import ErrorAnalisis, ErrorSintaxis, crear_error
from resultados import arbol_svg, detalles, mostrar_arbol, mostrar_errores, nombre_nodo, textos_resultados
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
        if paginas and vigente:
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
        if vigente is None or not paginas:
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
