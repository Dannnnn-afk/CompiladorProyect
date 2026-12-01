"""Coordina análisis, traducción, ejecución y persistencia desde el editor."""

from pathlib import Path
from diagnosticos import ErrorAnalisis
from analizador_lexico import leer_tokens
from analizador_sintactico import AnalizadorSintaxis
from analizador_semantico import AnalizadorSemantico
from codigo_intermedio import GeneradorIntermedio
from ensamblador import traducir
from maquina_virtual import MaquinaVirtual
from resultados import textos_resultados

BASE = Path(__file__).resolve().parent

def cargar_archivo(ruta):
    # las rutas relativas parten de la carpeta del proyecto
    ruta = Path(str(ruta).strip().strip('"').strip("'")).expanduser()

    if not ruta.is_absolute():
        ruta = BASE / ruta

    if ruta.suffix.lower() != '.cpp':
        raise ValueError('Selecciona un archivo .cpp.')

    codigo = ruta.read_text(encoding='utf-8-sig')
    return codigo, ruta.name

def compilar(codigo, archivo):
    # reunimos los resultados de cada fase sin imprimirlos
    resultado = {
        'archivo': archivo,
        'codigo': codigo,
        'errores': []
    }

    # primero revisamos los caracteres y obtenemos los tokens
    tokens, errores = leer_tokens(codigo)
    resultado['tokens'] = tokens

    # recuperamos instrucciones independientes antes de detener la traduccion
    sintaxis = AnalizadorSintaxis(tokens, errores)
    arbol = sintaxis.analizar()
    resultado['arbol'] = arbol
    errores = errores + sintaxis.errores
    if errores:
        resultado['arbol_parcial'] = True
        resultado['errores'] = sorted(errores, key=lambda e: (e.linea, e.columna))
        return resultado

    # revisamos las variables, tipos y funciones del arbol
    semantico = AnalizadorSemantico()
    errores = semantico.analizar(arbol)
    resultado['simbolos'] = semantico.tabla.historial

    # para ejecutar el programa necesitamos una funcion main
    if 'main' not in semantico.funciones:
        errores.append(ErrorAnalisis(
            'SEMANTICO', 'SEM27', 1, 1,
            'Falta la función main.', 'Agrega int main()'
        ))

    # fuera de las funciones solo se admiten declaraciones
    for nodo in arbol.hijos:
        if nodo.tipo not in ('declaracion', 'funcion'):
            errores.append(ErrorAnalisis(
                'SEMANTICO', 'SEM28', nodo.linea, nodo.columna,
                'Instrucción fuera de una función.',
                'Colocala dentro de una funcion'
            ))

    if errores:
        resultado['errores'] = errores
        return resultado

    # solo traducimos el arbol cuando los tres analisis son correctos
    generador = GeneradorIntermedio()
    intermedio = generador.generar(arbol)
    resultado['intermedio'] = intermedio

    # convertimos los cuadruplos en instrucciones de bajo nivel
    asm = traducir(intermedio)
    resultado['asm'] = asm

    # ejecutamos el ensamblador conservando sus posiciones originales
    maquina = MaquinaVirtual()
    error = maquina.ejecutar(asm, generador.posiciones)
    resultado['salida'] = maquina.salida
    resultado['retorno'] = maquina.retorno

    if error:
        resultado['errores'] = [error]

    return resultado

def guardar_resultados(resultado):
    carpeta = BASE / 'salidas' / Path(resultado['archivo']).stem

    # eliminamos las salidas anteriores del mismo programa
    for nombre in ('analisis.txt', 'arbol.svg', 'intermedio.txt', 'ensamblador.asm'):
        ruta = carpeta / nombre
        ruta.unlink(missing_ok=True)

    carpeta.mkdir(parents=True, exist_ok=True)

    for nombre, contenido in textos_resultados(resultado).items():
        (carpeta / nombre).write_text(contenido, encoding='utf-8')

def main():
    import interfaz
    codigo = ''
    archivo = 'entrada.cpp'
    pruebas = sorted((BASE / 'pruebas').glob('*.cpp'))

    resultado = None

    while True:
        # el editor devuelve la accion y el contenido de la entrada
        accion, entrada = interfaz.editor(codigo, resultado)
        if accion == 'salir':
            return
        if accion == 'pruebas':
            ruta = interfaz.seleccionar_prueba(pruebas)
            if ruta is None:
                codigo = ''
                archivo = 'entrada.cpp'
                resultado = None
                continue
            accion, entrada = 'cargar', ruta
        if accion == 'limpiar':
            resultado = None
            codigo = ''
            archivo = 'entrada.cpp'
            continue
        if accion == 'cargar':
            try:
                codigo, archivo = cargar_archivo(entrada)
                resultado = None
            except (OSError, UnicodeError, ValueError) as falla:
                interfaz.mostrar_aviso(str(falla))
            continue
        if accion == 'compilar':
            # si la entrada es una ruta, cargamos el archivo antes de analizar
            if interfaz.es_ruta(entrada):
                try:
                    codigo, archivo = cargar_archivo(entrada)
                except (OSError, UnicodeError, ValueError):
                    codigo = entrada
                    archivo = 'entrada.cpp'
                    resultado = {'archivo': archivo, 'codigo': codigo, 'errores': [
                        ErrorAnalisis('ARCHIVO', 'A01', 1, 1, 'No se pudo abrir el archivo .cpp.',
                                      'Comprueba la ruta y los permisos del archivo.')]}
                    continue
            else:
                codigo = entrada

            resultado = compilar(codigo, archivo)

            try:
                guardar_resultados(resultado)
            except OSError as falla:
                interfaz.mostrar_aviso(str(falla))

if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
