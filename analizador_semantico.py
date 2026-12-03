"""Comprueba tipos, ámbitos, funciones y expresiones del AST antes de traducirlo."""

from diagnosticos import ErrorAnalisis
from contextlib import contextmanager
from dataclasses import dataclass

# guardamos la informacion de cada variable para consultarla despues
@dataclass
class Simbolo:
    nombre: str
    tipo_dato: str
    inicializada: bool
    ambito: str
    linea: int
    columna: int

class TablaSimbolos:
    """
    guarda una pila de ambitos con sus variables.
    siempre se busca primero en el ambito que esta mas cerca.
    """
    def __init__(self):
        # iniciamos con una sola tabla vacia para las variables globales
        self.ambitos = [("global", {})]
        self.historial = []

    def abrir_ambito(self, nombre="local"):
        # el numero del nivel nos ayuda a distinguir los bloques
        nivel = len(self.ambitos)
        # se agrega el nuevo bloque al final de la pila
        self.ambitos.append((f"{nombre} {nivel}", {}))

    def cerrar_ambito(self):
        # solo cerramos cuando existe un bloque aparte del global
        if len(self.ambitos) > 1:
            self.ambitos.pop()

    def guardar_variable(self, nombre, tipo_dato, linea, columna, inicializada=True):
        """
        guarda una variable solo si no existe en el ambito actual.
        el historial sirve para mostrar tambien variables que ya salieron de un bloque.
        """
        actual = self.ambitos[-1][1]
        if nombre in actual:
            return False
        simbolo = Simbolo(nombre, tipo_dato, inicializada,
                          self.ambitos[-1][0], linea, columna)
        actual[nombre] = simbolo
        self.historial.append(simbolo)
        return True

    def buscar_variable(self, nombre):
        """la funcion busca primero en el ambito actual y despues en los
        anteriores, hasta llegar al global."""
        # empezamos por el bloque mas reciente y seguimos hacia afuera
        for _, variables in reversed(self.ambitos):
            if nombre in variables:
                return variables[nombre]
        return None

    def estado(self):
        # guardamos si cada variable ya tenia un valor asignado
        return [(s, s.inicializada) for _, ambito in self.ambitos for s in ambito.values()]

    def recuperar(self, estado):
        # recuperamos ese estado si una rama o ciclo puede no ejecutarse
        for variable, inicializada in estado:
            variable.inicializada = inicializada

# estas reglas de tipos son para nuestro subconjunto de c++
NUMEROS = ("int", "float", "double")
DESCONOCIDO = object()

def compatible(destino, origen):
    return destino == origen or (destino in NUMEROS and origen in NUMEROS)

def tipo_resultado(a, b):
    # double tiene prioridad sobre float y float sobre int
    return "double" if "double" in (a, b) else ("float" if "float" in (a, b) else "int")

def convertir(tipo_dato, valor):
    if tipo_dato == "int":
        return int(valor)
    if tipo_dato in ("float", "double"):
        return float(valor)
    return valor

def calcular(op, a, b, tipo):
    if op == "+": return a + b
    if op == "-": return a - b
    if op == "*": return a * b
    # La división entera se trunca hacia cero sin convertir a flotante.
    if op in ("/", "%") and tipo == "int":
        cociente = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            cociente = -cociente
        return cociente if op == "/" else a - cociente * b
    if op == "/": return a / b
    if op == "<": return a < b
    if op == ">": return a > b
    if op == "<=": return a <= b
    if op == ">=": return a >= b
    if op == "==": return a == b
    if op == "!=": return a != b
    if op == "&&": return bool(a) and bool(b)
    if op == "||": return bool(a) or bool(b)
    raise ValueError(f"operador no admitido: {op}")

class AnalizadorSemantico:
    """
    recorre el ast para revisar variables, tipos, ambitos y funciones.
    esto se hace antes de ejecutar cualquier instruccion del usuario.
    """
    def __init__(self):
        self.tabla = TablaSimbolos()
        self.funciones = {}
        self.errores = []
        self.comprobar_cero = True

    @contextmanager
    def ruta_ejecutable(self, ejecutable):
        anterior = self.comprobar_cero
        self.comprobar_cero = anterior and ejecutable
        try:
            yield
        finally:
            self.comprobar_cero = anterior

    def error(self, nodo, codigo, mensaje, sugerencia=""):
        # los errores conservan la posicion del nodo que los provoco
        self.errores.append(ErrorAnalisis(
            "SEMANTICO", codigo, nodo.linea, nodo.columna, mensaje, sugerencia
        ))

    def analizar(self, arbol):
        """revisa el codigo completo, incluso las ramas que nunca se ejecutan."""
        # primero guardamos los nombres de las funciones disponibles
        for nodo in arbol.hijos:
            if nodo.tipo == "funcion":
                nombre = nodo.valor[1]
                if nombre in self.funciones:
                    self.error(nodo, "SEM01", f"La función '{nombre}' ya existe.", "cambia el nombre")
                else:
                    self.funciones[nombre] = nodo
        # las instrucciones globales se revisan antes de entrar a las funciones
        for nodo in arbol.hijos:
            if nodo.tipo != "funcion":
                self.revisar(nodo)
        for nodo in arbol.hijos:
            if nodo.tipo == "funcion" and self.funciones.get(nodo.valor[1]) is nodo:
                self.revisar_funcion(nodo)
        return self.errores

    def revisar_funcion(self, nodo):
        """
        revisa parametros, variables locales y return de una funcion.
        su ambito no puede ver variables locales de otras funciones.
        """
        tipo, nombre, parametros = nodo.valor
        if nombre == "main" and tipo != "int":
            self.error(nodo, "SEM02", "main debe devolver int", "escribe int main()")
        if nombre == "main" and parametros:
            self.error(nodo, "SEM26", "main no admite parámetros en esta versión", "usa int main()")
        anteriores = self.tabla.ambitos
        estado_global = self.tabla.estado()
        # dentro de la funcion solo mantenemos el global y el suyo
        self.tabla.ambitos = [anteriores[0]]
        self.tabla.abrir_ambito(f"funcion {nombre}")
        try:
            # los parametros se registran como variables propias de la funcion
            for tipo_p, nombre_p, linea_p, columna_p in parametros:
                if not self.tabla.guardar_variable(nombre_p, tipo_p,
                                                    linea_p, columna_p, True):
                    self.error(nodo, "SEM03", f"el parametro '{nombre_p}' esta repetido.",
                               "usa un nombre distinto para cada parámetro")
            self.revisar(nodo.hijos[0], retorno=tipo, nuevo_bloque=False)
            # si necesita devolver un valor comprobamos que todos los caminos lo hagan
            if tipo != "void" and nombre != "main" and not self.retorna(nodo.hijos[0]):
                self.error(nodo, "SEM04", f"la funcion '{nombre}' puede terminar sin return.",
                           "agrega return en todos los caminos")
        finally:
            self.tabla.ambitos = anteriores
            self.tabla.recuperar(estado_global)

    def retorna(self, nodo):
        # encontrar return permite terminar una ruta de la funcion
        if nodo.tipo == "return":
            return True
        if nodo.tipo == "bloque":
            return any(self.retorna(hijo) for hijo in nodo.hijos)
        # para asegurar un retorno, if y else deben devolver un valor
        if nodo.tipo == "if" and len(nodo.hijos) == 3:
            return self.retorna(nodo.hijos[1]) and self.retorna(nodo.hijos[2])
        return False

    def revisar_rama(self, nodo, retorno, ejecutable=True):
        # cada rama utiliza sus propias variables locales
        self.tabla.abrir_ambito("rama")
        try:
            with self.ruta_ejecutable(ejecutable):
                self.revisar(nodo, retorno)
        finally:
            self.tabla.cerrar_ambito()

    def revisar_condicion(self, nodo, nombre):
        # antes de aceptar una condicion revisamos el tipo que produce
        tipo, valor = self.revisar_expresion(nodo)
        if tipo is not None and tipo not in NUMEROS + ("bool",):
            self.error(nodo, "SEM05", f"la condicion de {nombre} no es valida.",
                       "usa una comparacion o un valor booleano/numerico")
        return valor

    def revisar(self, nodo, retorno=None, nuevo_bloque=True):
        """
        visita cada instruccion del programa y revisa que tenga sentido.
        la validacion se hace incluso cuando una rama no se ejecutaria.
        """
        clase = nodo.tipo
        # el bloque crea un nuevo ambito cuando corresponde
        if clase == "bloque":
            if nuevo_bloque:
                self.tabla.abrir_ambito("bloque")
            ejecutable = True
            for hijo in nodo.hijos:
                with self.ruta_ejecutable(ejecutable):
                    self.revisar(hijo, retorno)
                if self.retorna(hijo):
                    ejecutable = False
            if nuevo_bloque:
                self.tabla.cerrar_ambito()
        if clase == "declaracion":
            # revisamos el valor antes de registrar la variable
            tipo, nombre = nodo.valor
            if nodo.hijos:
                tipo_valor, _ = self.revisar_expresion(nodo.hijos[0])
                if tipo_valor is not None and not compatible(tipo, tipo_valor):
                    self.error(nodo, "SEM06", "Tipos de datos incompatibles.",
                               f"'{nombre}' es {tipo} pero recibe {tipo_valor}")
            if not self.tabla.guardar_variable(nombre, tipo,
                                               nodo.linea, nodo.columna, bool(nodo.hijos)):
                self.error(nodo, "SEM07", f"La variable '{nombre}' ya existe en este ámbito ({self.tabla.ambitos[-1][0]}).",
                           "cambia el nombre o actualiza el valor")
        if clase == "asignacion":
            # la asignacion tiene que encontrar una variable ya declarada
            simbolo = self.tabla.buscar_variable(nodo.valor)
            if simbolo is None:
                self.variable_no_visible(nodo, "SEM08")
            tipo_valor, _ = self.revisar_expresion(nodo.hijos[0])
            if simbolo is not None and tipo_valor is not None:
                if not compatible(simbolo.tipo_dato, tipo_valor):
                    self.error(nodo, "SEM09", "Tipos de datos incompatibles.",
                               f"'{nodo.valor}' es de tipo {simbolo.tipo_dato}")
                else:
                    simbolo.inicializada = True
        if clase == "if":
            # se revisan ambas ramas y se recuperan las variables visibles
            condicion = self.revisar_condicion(nodo.hijos[0], "if")
            # se guarda el estado para no asumir que la rama se ejecutara
            antes = self.tabla.estado()
            # tambien revisamos el cuerpo aunque la condicion pudiera ser falsa
            self.revisar_rama(nodo.hijos[1], retorno,
                              condicion is DESCONOCIDO or bool(condicion))
            # recordamos que variables quedaron inicializadas en la primera rama
            estado_si = {id(v): v.inicializada for v, _ in antes}
            # la condicion puede ser falsa; recuperamos el estado inicial
            self.tabla.recuperar(antes)
            if len(nodo.hijos) == 3:
                self.revisar_rama(nodo.hijos[2], retorno,
                                  condicion is DESCONOCIDO or not bool(condicion))
                # solo es segura la inicializacion hecha en ambas ramas
                for variable, inicial in antes:
                    variable.inicializada = inicial or (
                        estado_si[id(variable)] and variable.inicializada)
            else:
                self.tabla.recuperar(antes)
        if clase == "while":
            # no suponemos que el while se ejecuta siquiera una vez
            condicion = self.revisar_condicion(nodo.hijos[0], "while")
            antes = self.tabla.estado()
            self.revisar_rama(nodo.hijos[1], retorno,
                              condicion is DESCONOCIDO or bool(condicion))
            self.tabla.recuperar(antes)
        if clase == "for":
            primero, condicion, cambio, cuerpo = nodo.hijos
            # las variables declaradas en el encabezado existen dentro del for
            self.tabla.abrir_ambito("for")
            if primero:
                self.revisar(primero, retorno)
            valor_condicion = self.revisar_condicion(condicion, "for") if condicion else True
            antes = self.tabla.estado()
            ejecutable = valor_condicion is DESCONOCIDO or bool(valor_condicion)
            self.revisar_rama(cuerpo, retorno, ejecutable)
            # revisamos el cambio sin repetir todo el ciclo
            if cambio:
                with self.ruta_ejecutable(ejecutable):
                    self.revisar(cambio, retorno)
            self.tabla.recuperar(antes)
            self.tabla.cerrar_ambito()
        if clase == "return":
            if retorno is None:
                self.error(nodo, "SEM10", "return fuera de una función.", "coloca return dentro de una función")
            if retorno == "void" and nodo.hijos:
                self.error(nodo, "SEM11", "Una función void no debe devolver un valor.", "usa return sin valor")
            if retorno not in (None, "void") and not nodo.hijos:
                self.error(nodo, "SEM12", f"falta devolver un valor {retorno}.", "agrega un valor compatible al return")
            if nodo.hijos:
                tipo_valor, _ = self.revisar_expresion(nodo.hijos[0])
                if retorno not in (None, "void") and tipo_valor is not None and not compatible(retorno, tipo_valor):
                    self.error(nodo, "SEM13", "Tipo de retorno incompatible.",
                               f"se esperaba {retorno}, pero llego {tipo_valor}")
        if clase == "cout":
            for hijo in nodo.hijos:
                if hijo.tipo != "endl":
                    tipo_valor, _ = self.revisar_expresion(hijo)
                    if tipo_valor == "void":
                        self.error(hijo, "SEM29", "cout no puede mostrar una funcion void.",
                                   "usa una funcion que devuelva un valor")
        if clase == "llamada_suelta":
            self.revisar_expresion(nodo.hijos[0])

    def variable_no_visible(self, nodo, codigo):
        # el historial distingue un nombre desconocido de una variable fuera de alcance
        for simbolo in self.tabla.historial:
            if simbolo.nombre == nodo.valor:
                self.error(nodo, codigo, f"La variable '{nodo.valor}' está fuera de su ámbito ({simbolo.ambito}).",
                           "declara la variable en un ámbito visible")
                return
        self.error(nodo, codigo, f"La variable '{nodo.valor}' no está declarada.",
                   "declara la variable antes de usarla")

    def revisar_expresion(self, nodo, comprobar_cero=None):
        """comprueba el tipo de cada parte del ast sin ejecutar el programa."""
        if comprobar_cero is None:
            comprobar_cero = self.comprobar_cero
        if nodo.tipo == "literal":
            return nodo.valor
        if nodo.tipo == "variable":
            simbolo = self.tabla.buscar_variable(nodo.valor)
            if simbolo is None:
                self.variable_no_visible(nodo, "SEM14")
                return None, DESCONOCIDO
            if not simbolo.inicializada:
                self.error(nodo, "SEM15", f"La variable '{nodo.valor}' no tiene un valor inicial.",
                           "asignale un valor antes de usarla")
            return simbolo.tipo_dato, DESCONOCIDO
        # las llamadas deben existir y recibir argumentos compatibles
        if nodo.tipo == "llamada":
            funcion = self.funciones.get(nodo.valor)
            # revisamos el tipo de cada argumento antes de compararlos
            argumentos = [self.revisar_expresion(h, comprobar_cero)[0] for h in nodo.hijos]
            if funcion is None:
                self.error(nodo, "SEM16", f"La función '{nodo.valor}' no está declarada.",
                           "revisa su nombre o declaracion")
                return None, DESCONOCIDO
            tipo, _, parametros = funcion.valor
            # el numero de valores enviados debe coincidir con los parametros
            if len(argumentos) != len(parametros):
                self.error(nodo, "SEM17", f"'{nodo.valor}' esperaba {len(parametros)} argumentos.",
                           "revisa cuantos valores envias")
            # cada valor se compara con el parametro de la misma posicion
            for i, tipo_arg in enumerate(argumentos):
                if i < len(parametros) and tipo_arg is not None and not compatible(parametros[i][0], tipo_arg):
                    self.error(nodo.hijos[i], "SEM18", "El argumento tiene un tipo incorrecto.",
                               f"se esperaba {parametros[i][0]}")
            return tipo, DESCONOCIDO
        # un signo puede necesitar un numero o un valor booleano
        if nodo.tipo == "unario":
            tipo, valor = self.revisar_expresion(nodo.hijos[0], comprobar_cero)
            if tipo is None:
                return None, DESCONOCIDO
            # la negacion transforma una condicion en su valor contrario
            if nodo.valor == "!":
                if tipo not in NUMEROS + ("bool",):
                    self.error(nodo, "SEM19", "! requiere un booleano o número",
                               "usa un valor booleano o numérico")
                    return None, DESCONOCIDO
                return "bool", (not bool(valor)) if valor is not DESCONOCIDO else DESCONOCIDO
            if tipo not in NUMEROS:
                self.error(nodo, "SEM20", "Se requiere un número.", "usa un operando numérico")
                return None, DESCONOCIDO
            return tipo, ((-valor if nodo.valor == "-" else +valor)
                          if valor is not DESCONOCIDO else DESCONOCIDO)
        # visitamos primero los dos lados y despues revisamos el operador
        if nodo.tipo == "operacion":
            izquierdo, a = self.revisar_expresion(nodo.hijos[0], comprobar_cero)
            cortocircuito = (a is not DESCONOCIDO and
                             ((nodo.valor == "&&" and not bool(a)) or
                              (nodo.valor == "||" and bool(a))))
            derecho, b = self.revisar_expresion(nodo.hijos[1], comprobar_cero and not cortocircuito)
            if izquierdo is None or derecho is None:
                return None, DESCONOCIDO
            op = nodo.valor
            # las operaciones logicas necesitan valores convertibles a bool
            if op in ("&&", "||"):
                if izquierdo not in NUMEROS + ("bool",) or derecho not in NUMEROS + ("bool",):
                    self.error(nodo, "SEM21", "Se requieren booleanos o números.",
                               "usa operandos booleanos o numéricos")
                    return None, DESCONOCIDO
                # sin un valor conocido solo podemos comprobar el tipo
                if cortocircuito:
                    return "bool", bool(a)
                if a is DESCONOCIDO or b is DESCONOCIDO:
                    return "bool", DESCONOCIDO
                return "bool", calcular(op, a, b, "bool")
            # las comparaciones de igualdad aceptan tipos iguales o numeros
            if op in ("==", "!="):
                if not compatible(izquierdo, derecho):
                    self.error(nodo, "SEM22", "Tipos no comparables.", "compara valores de tipos compatibles")
                    return None, DESCONOCIDO
                if a is DESCONOCIDO or b is DESCONOCIDO:
                    return "bool", DESCONOCIDO
                return "bool", calcular(op, a, b, "bool")
            # unimos los textos solamente cuando los dos son string
            if op == "+" and izquierdo == derecho == "string":
                if a is DESCONOCIDO or b is DESCONOCIDO:
                    return "string", DESCONOCIDO
                return "string", a + b
            # para operaciones aritmeticas se esperan dos numeros
            if izquierdo not in NUMEROS or derecho not in NUMEROS:
                self.error(nodo, "SEM23", "Se requieren valores numéricos.",
                           "revisa que no mezcles texto con numeros")
                return None, DESCONOCIDO
            # en este lenguaje el residuo solo se aplica a enteros
            if op == "%" and (izquierdo != "int" or derecho != "int"):
                self.error(nodo, "SEM24", "El operador % requiere enteros.", "usa dos operandos enteros")
                return None, DESCONOCIDO
            tipo = "bool" if op in ("<", ">", "<=", ">=") else tipo_resultado(izquierdo, derecho)
            # si conocemos el divisor podemos detectar el cero antes de ejecutar
            if op in ("/", "%") and b is not DESCONOCIDO and b == 0:
                if comprobar_cero:
                    self.error(nodo, "SEM25", "División o residuo entre cero.",
                               "cambia el divisor por un valor diferente de cero")
                return tipo, DESCONOCIDO
            if a is DESCONOCIDO or b is DESCONOCIDO:
                return tipo, DESCONOCIDO
            try:
                return tipo, calcular(op, a, b, tipo)
            except (ArithmeticError, ValueError, TypeError, OverflowError):
                return tipo, DESCONOCIDO
        return None, DESCONOCIDO
