"""Traduce cuádruplos a instrucciones de pseudoensamblador para la máquina virtual."""

from codigo_intermedio import valor_texto

# cada operador intermedio tiene una instruccion de la maquina virtual
INSTRUCCIONES = {
    'copiar': 'MOV', 'declarar': 'DECL', '+': 'ADD', '-': 'SUB',
    '*': 'MUL', '/': 'DIV', '%': 'MOD', '&&': 'AND', '||': 'OR',
    'u!': 'NOT', 'u-': 'NEG', 'u+': 'POS', '<': 'LT', '>': 'GT',
    '<=': 'LE', '>=': 'GE', '==': 'EQ', '!=': 'NE',
    'si_falso': 'JZ', 'si_verdadero': 'JNZ', 'salto': 'JMP',
    'etiqueta': 'LABEL', 'abrir': 'ENTER', 'cerrar': 'LEAVE',
    'funcion': 'FUNC', 'llamar': 'CALL', 'retorno': 'RET',
    'imprimir': 'PRINT', 'fin': 'HALT'
}

def traducir(codigo):
    instrucciones = []
    for op, a, b, res in codigo:
        # el destino queda primero, como en muchos ensambladores
        instrucciones.append((INSTRUCCIONES[op], res, a, b))
    return instrucciones

def texto(instrucciones):
    filas = []
    for op, res, a, b in instrucciones:
        partes = [valor_texto(valor) for valor in (res, a, b) if valor is not None]
        filas.append((op + ' ' + ', '.join(partes)).rstrip())
    return '\n'.join(filas)
