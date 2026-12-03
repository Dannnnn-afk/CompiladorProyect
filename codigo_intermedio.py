"""Genera cuádruplos y posiciones de origen a partir del AST validado."""

class GeneradorIntermedio:
    def __init__(self):
        self.codigo = []
        self.posiciones = []
        self.temporales = 0
        self.etiquetas = 0

    def temporal(self):
        self.temporales += 1
        return f'%t{self.temporales}'

    def etiqueta(self):
        self.etiquetas += 1
        return f'L{self.etiquetas}'

    def emitir(self, nodo, op, a=None, b=None, res=None):
        # cada cuadruplo conserva aparte su posicion en el codigo fuente
        self.codigo.append((op, a, b, res))
        self.posiciones.append((nodo.linea, nodo.columna))

    def generar(self, arbol):
        # primero se inicializan las variables globales
        for nodo in arbol.hijos:
            if nodo.tipo != 'funcion':
                self.instruccion(nodo)
        self.emitir(arbol, 'llamar', 'main', [], self.temporal())
        self.emitir(arbol, 'fin')
        # las funciones quedan despues del fin para entrar solo con call
        for nodo in arbol.hijos:
            if nodo.tipo == 'funcion':
                tipo, nombre, parametros = nodo.valor
                self.emitir(nodo, 'funcion', nombre, parametros, tipo)
                cuerpo = nodo.hijos[0].hijos
                for hijo in cuerpo:
                    self.instruccion(hijo)
                if not cuerpo or cuerpo[-1].tipo != 'return':
                    valor = ('int', 0) if nombre == 'main' else ('void', None)
                    self.emitir(nodo, 'retorno', valor)
        return self.codigo

    def expresion(self, nodo):
        # los literales ya contienen su tipo y valor
        if nodo.tipo == 'literal':
            return nodo.valor
        res = self.temporal()
        if nodo.tipo == 'variable':
            # copiamos el valor antes de evaluar otras expresiones
            self.emitir(nodo, 'copiar', nodo.valor, None, res)
        if nodo.tipo == 'llamada':
            argumentos = [self.expresion(hijo) for hijo in nodo.hijos]
            self.emitir(nodo, 'llamar', nodo.valor, argumentos, res)
        if nodo.tipo == 'unario':
            a = self.expresion(nodo.hijos[0])
            self.emitir(nodo, 'u' + nodo.valor, a, None, res)
        if nodo.tipo == 'operacion':
            a = self.expresion(nodo.hijos[0])
            # con and y or podemos saltar la expresion derecha
            if nodo.valor in ('&&', '||'):
                fin = self.etiqueta()
                inicial = nodo.valor == '||'
                self.emitir(nodo, 'copiar', ('bool', inicial), None, res)
                salto = 'si_verdadero' if inicial else 'si_falso'
                self.emitir(nodo, salto, a, None, fin)
                b = self.expresion(nodo.hijos[1])
                self.emitir(nodo, nodo.valor, a, b, res)
                self.emitir(nodo, 'etiqueta', None, None, fin)
            else:
                b = self.expresion(nodo.hijos[1])
                self.emitir(nodo, nodo.valor, a, b, res)
        return res

    def rama(self, nodo):
        # las variables declaradas dentro de una rama son locales
        if nodo.tipo == 'bloque':
            self.instruccion(nodo)
        else:
            self.emitir(nodo, 'abrir')
            self.instruccion(nodo)
            self.emitir(nodo, 'cerrar')

    def instruccion(self, nodo):
        clase = nodo.tipo
        hijos = nodo.hijos
        if clase == 'bloque':
            self.emitir(nodo, 'abrir')
            for hijo in hijos:
                self.instruccion(hijo)
            self.emitir(nodo, 'cerrar')
        if clase == 'declaracion':
            tipo, nombre = nodo.valor
            valor = self.expresion(hijos[0]) if hijos else None
            self.emitir(nodo, 'declarar', tipo, valor, nombre)
        if clase == 'asignacion':
            valor = self.expresion(hijos[0])
            self.emitir(nodo, 'copiar', valor, None, nodo.valor)
        if clase == 'if':
            falso = self.etiqueta()
            fin = self.etiqueta()
            valor = self.expresion(hijos[0])
            self.emitir(nodo, 'si_falso', valor, None, falso)
            self.rama(hijos[1])
            self.emitir(nodo, 'salto', None, None, fin)
            self.emitir(nodo, 'etiqueta', None, None, falso)
            if len(hijos) == 3:
                self.rama(hijos[2])
            self.emitir(nodo, 'etiqueta', None, None, fin)
        if clase in ('while', 'for'):
            # for tiene una inicializacion y un cambio extra
            self.emitir(nodo, 'abrir')
            if clase == 'for':
                inicio, condicion, cambio, cuerpo = hijos
                if inicio:
                    self.instruccion(inicio)
            else:
                condicion, cuerpo = hijos
                cambio = None
            inicio = self.etiqueta()
            fin = self.etiqueta()
            self.emitir(nodo, 'etiqueta', None, None, inicio)
            if condicion:
                valor = self.expresion(condicion)
                self.emitir(nodo, 'si_falso', valor, None, fin)
            self.rama(cuerpo)
            if cambio:
                self.instruccion(cambio)
            self.emitir(nodo, 'salto', None, None, inicio)
            self.emitir(nodo, 'etiqueta', None, None, fin)
            self.emitir(nodo, 'cerrar')
        if clase == 'return':
            valor = self.expresion(hijos[0]) if hijos else ('void', None)
            self.emitir(nodo, 'retorno', valor)
        if clase == 'cout':
            for hijo in hijos:
                valor = ('string', '\n') if hijo.tipo == 'endl' else self.expresion(hijo)
                self.emitir(hijo, 'imprimir', valor)
        if clase == 'llamada_suelta':
            self.expresion(hijos[0])

def valor_texto(dato):
    if isinstance(dato, list):
        return '[' + ', '.join(valor_texto(v) for v in dato) + ']'
    if isinstance(dato, tuple):
        if len(dato) == 4:
            return f'{dato[0]} {dato[1]}'
        tipo, valor = dato
        if tipo == 'bool':
            return 'true' if valor else 'false'
        if tipo == 'void':
            return 'void'
        return repr(valor)
    return str(dato)

def mostrar_intermedio(codigo):
    # presentamos los cuadruplos como instrucciones de tres direcciones
    filas = []
    for op, a, b, res in codigo:
        fila = ' '.join(valor_texto(v) for v in (op, a, b, res) if v is not None)
        if op == 'copiar':
            fila = f'{res} = {valor_texto(a)}'
        if op in ('+', '-', '*', '/', '%', '<', '>', '<=', '>=', '==', '!=', '&&', '||'):
            fila = f'{res} = {valor_texto(a)} {op} {valor_texto(b)}'
        if op in ('u!', 'u-', 'u+'):
            fila = f'{res} = {op[1:]}{valor_texto(a)}'
        if op == 'declarar':
            fila = f'{a} {res}'
            if b is not None:
                fila += f' = {valor_texto(b)}'
        if op in ('si_falso', 'si_verdadero'):
            fila = f'{op} {valor_texto(a)} goto {res}'
        if op == 'etiqueta':
            fila = f'{res}:'
        if op == 'salto':
            fila = f'goto {res}'
        if op == 'llamar':
            fila = f'{res} = call {a}(' + ', '.join(valor_texto(v) for v in b) + ')'
        filas.append(fila)
    return '\n'.join(filas)
