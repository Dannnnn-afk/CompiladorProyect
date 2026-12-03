"""Ejecuta pseudoensamblador con ámbitos, temporales, llamadas y errores localizados."""

from analizador_semantico import calcular, convertir, tipo_resultado
from diagnosticos import ErrorAnalisis

OPERADORES = {'ADD': '+', 'SUB': '-', 'MUL': '*', 'DIV': '/', 'MOD': '%',
              'AND': '&&', 'OR': '||', 'LT': '<', 'GT': '>', 'LE': '<=',
              'GE': '>=', 'EQ': '==', 'NE': '!='}

class MaquinaVirtual:
    def __init__(self):
        self.globales = {}
        self.ambitos = [self.globales]
        self.temporales = {}
        self.pila = []
        self.salida = ''
        self.retorno = 0

    def leer(self, dato):
        # los literales son pares de tipo y valor
        if isinstance(dato, tuple):
            return dato
        if dato.startswith('%'):
            return self.temporales[dato]
        for ambito in reversed(self.ambitos):
            if dato in ambito:
                tipo, valor = ambito[dato]
                if valor is None:
                    raise ValueError(f"'{dato}' no tiene valor")
                return tipo, valor
        raise ValueError(f"variable desconocida: {dato}")

    def guardar(self, nombre, dato):
        if nombre.startswith('%'):
            self.temporales[nombre] = dato
            return
        for ambito in reversed(self.ambitos):
            if nombre in ambito:
                tipo = ambito[nombre][0]
                ambito[nombre] = (tipo, convertir(tipo, dato[1]))
                return
        raise ValueError(f"variable desconocida: {nombre}")

    def ejecutar(self, codigo, posiciones):
        etiquetas = {}
        funciones = {}
        # primero ubicamos los destinos de todos los saltos
        for i, (op, res, a, b) in enumerate(codigo):
            if op == 'LABEL':
                etiquetas[res] = i
            if op == 'FUNC':
                funciones[a] = (i, res, b)
        pc = 0
        pasos = 0
        while pc < len(codigo):
            op, res, a, b = codigo[pc]
            linea, columna = posiciones[pc]
            try:
                pasos += 1
                if pasos > 100000:
                    raise ValueError('Límite de instrucciones alcanzado.')
                if op == 'HALT':
                    return None
                if op == 'ENTER':
                    self.ambitos.append({})
                if op == 'LEAVE':
                    self.ambitos.pop()
                if op == 'DECL':
                    valor = convertir(a, self.leer(b)[1]) if b is not None else None
                    self.ambitos[-1][res] = (a, valor)
                if op == 'MOV':
                    self.guardar(res, self.leer(a))
                if op in OPERADORES:
                    ti, x = self.leer(a)
                    td, y = self.leer(b)
                    tipo = tipo_resultado(ti, td)
                    if op == 'ADD' and ti == td == 'string':
                        tipo = 'string'
                    if op in ('AND', 'OR', 'LT', 'GT', 'LE', 'GE', 'EQ', 'NE'):
                        tipo = 'bool'
                    if op in ('DIV', 'MOD') and y == 0:
                        raise ValueError('División entre cero.')
                    self.guardar(res, (tipo, calcular(OPERADORES[op], x, y, tipo)))
                if op in ('NOT', 'NEG', 'POS'):
                    tipo, valor = self.leer(a)
                    if op == 'NOT':
                        tipo, valor = 'bool', not bool(valor)
                    if op == 'NEG':
                        valor = -valor
                    self.guardar(res, (tipo, valor))
                if op == 'JMP' or (op == 'JZ' and not self.leer(a)[1]) or (op == 'JNZ' and self.leer(a)[1]):
                    pc = etiquetas[res]
                    continue
                if op == 'CALL':
                    # guardamos el lugar de regreso y las variables del que llama
                    destino, tipo, parametros = funciones[a]
                    valores = [self.leer(v) for v in b]
                    self.pila.append((pc + 1, res, tipo, self.ambitos, self.temporales))
                    self.ambitos = [self.globales, {}]
                    self.temporales = {}
                    for parametro, valor in zip(parametros, valores):
                        tp, nombre, _, _ = parametro
                        self.ambitos[-1][nombre] = (tp, convertir(tp, valor[1]))
                    pc = destino + 1
                    continue
                if op == 'RET':
                    valor = self.leer(a)[1]
                    pc, destino, tipo, self.ambitos, self.temporales = self.pila.pop()
                    self.guardar(destino, (tipo, convertir(tipo, valor)))
                    if not self.pila:
                        self.retorno = valor
                    continue
                if op == 'PRINT':
                    tipo, valor = self.leer(a)
                    if tipo == 'bool':
                        valor = int(valor)
                    if tipo in ('float', 'double'):
                        valor = format(valor, '.6g')
                    self.salida += str(valor)
                pc += 1
            except (ValueError, TypeError, ArithmeticError, KeyError) as falla:
                sugerencia = ('cambia el divisor por un valor diferente de cero'
                              if op in ('DIV', 'MOD') and str(falla) == 'División entre cero.'
                              else 'revisa esta operación y los valores utilizados')
                return ErrorAnalisis('EJECUCION', 'E01', linea, columna, str(falla), sugerencia)
        return None
