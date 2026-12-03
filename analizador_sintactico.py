"""Construye el AST mediante descenso recursivo y recupera errores sintácticos."""

from dataclasses import dataclass, field
from diagnosticos import ErrorSintaxis, crear_error

# cada parte del ast se guarda en un nodo con sus hijos
@dataclass
class Nodo:
    tipo: str
    valor: object = None
    hijos: list = field(default_factory=list)
    linea: int = 0
    columna: int = 0

class AnalizadorExpresiones:
    """
    construye las expresiones con descenso recursivo.
    las operaciones se separan por prioridad para formar bien el ast.
    """
    def __init__(self, lista_tokens):
        self.lista_tokens = lista_tokens
        self.posicion = 0

    def ver(self, pasos=0):
        # si consultamos adelante, evitamos salir de la lista
        indice = min(self.posicion + pasos, len(self.lista_tokens) - 1)
        return self.lista_tokens[indice]

    def es(self, *tipos):
        # comparamos el token actual con los tipos que esperamos
        return self.ver().tipo in tipos

    def avanzar(self):
        token = self.ver()
        self.posicion += 1
        return token

    def aceptar(self, *tipos):
        # solo consumimos el token si cumple lo esperado
        return self.avanzar() if self.es(*tipos) else None

    def pedir(self, tipo, mensaje=None):
        # si falta un simbolo obligatorio se explica donde esta el problema
        if self.es(tipo):
            return self.avanzar()
        sugerencias = {
            ";": "agrega ';' al final de la instrucción",
            "(": "abre la expresión o lista de parámetros con '('",
            ")": "cierra la expresión o lista de parámetros con ')'",
            "{": "abre el bloque con '{'",
            "}": "cierra el bloque con '}'",
            "ID": "escribe un nombre válido",
            "<<": "usa '<<' antes del valor que se mostrará",
        }
        error = crear_error("SINTACTICO", "S01", self.ver(),
            mensaje or f"se esperaba '{tipo}'",
            sugerencias.get(tipo, f"escribe '{tipo}' en esta posición"))
        # si falta ; y ya cambio la linea, senalamos el final anterior
        if tipo == ";" and self.posicion > 0:
            anterior = self.lista_tokens[self.posicion - 1]
            if anterior.linea < self.ver().linea:
                error.linea = anterior.linea
                error.columna = anterior.columna + len(anterior.texto)
                error.mensaje = "Falta ';' al final de la instrucción."
        raise ErrorSintaxis(error)

    def expresion(self):
        # el nivel mas externo deja las operaciones de mayor prioridad adentro
        return self.operaciones(self.y_logico, ("||",))

    def y_logico(self):
        # antes de unir condiciones se revisan las comparaciones
        return self.operaciones(self.igualdad, ("&&",))

    def igualdad(self):
        # la igualdad se revisa despues de los operadores aritmeticos
        return self.operaciones(self.comparacion, ("==", "!="))

    def comparacion(self):
        # las comparaciones reciben expresiones ya organizadas
        return self.operaciones(self.suma, ("<", ">", "<=", ">="))

    def suma(self):
        # para sumar primero necesitamos resolver productos y divisiones
        return self.operaciones(self.producto, ("+", "-"))

    def producto(self):
        # estas operaciones quedan mas abajo dentro del arbol
        return self.operaciones(self.unario, ("*", "/", "%"))

    def operaciones(self, siguiente, operadores):
        nodo = siguiente()
        while self.es(*operadores):
            signo = self.avanzar()
            nodo = Nodo("operacion", signo.tipo, [nodo, siguiente()], signo.linea, signo.columna)
        return nodo

    def unario(self):
        # estos signos se aplican a un unico valor
        if self.es("!", "+", "-"):
            signo = self.avanzar()
            return Nodo("unario", signo.tipo, [self.unario()], signo.linea, signo.columna)
        return self.factor()

    def factor(self):
        """
        aqui llegamos a los valores mas simples del arbol.
        pueden ser numeros, textos, variables, llamadas o parentesis.
        """
        token = self.ver()
        tipos = {"INT": "int", "FLOAT": "float", "DOUBLE": "double",
                 "STRING": "string", "CHAR": "char", "BOOL": "bool"}
        # los valores literales ya traen su tipo desde el analizador lexico
        if token.tipo in tipos:
            self.avanzar()
            return Nodo("literal", (tipos[token.tipo], token.valor), [], token.linea, token.columna)
        # una expresion entre parentesis tiene prioridad propia
        if self.aceptar("("):
            nodo = self.expresion()
            self.pedir(")", "Falta ')'")
            return nodo
        # cuando hay parentesis despues del nombre se trata de una funcion
        if self.es("ID"):
            nombre = self.avanzar()
            if self.aceptar("("):
                argumentos = []
                if not self.es(")"):
                    while True:
                        # cada argumento puede ser otra expresion completa
                        argumentos.append(self.expresion())
                        if not self.aceptar(","):
                            break
                self.pedir(")")
                return Nodo("llamada", nombre.valor, argumentos, nombre.linea, nombre.columna)
            # si no hay llamada solo guardamos la referencia a la variable
            return Nodo("variable", nombre.valor, [], nombre.linea, nombre.columna)
        raise ErrorSintaxis(crear_error("SINTACTICO", "S02", token,
            "Falta una expresión", "escribe un numero, variable o usa parentesis"))

TIPOS = ("int", "float", "double", "string", "bool", "char")

class AnalizadorSintaxis(AnalizadorExpresiones):
    """
    toma los tokens que ya reconocimos y revisa las reglas de c++.
    con las instrucciones correctas va construyendo el ast completo.
    """
    def __init__(self, lista_tokens, errores_lexicos=()):
        super().__init__(lista_tokens)
        self.errores = []
        self.errores_lexicos = errores_lexicos

    def recuperar(self, falla, inicio, bloque=False):
        # omitimos diagnosticos derivados de un caracter invalido
        error = falla.error
        primero = self.lista_tokens[inicio]
        desde = (primero.linea, primero.columna)
        hasta = (error.linea, error.columna)
        if not any(desde <= (e.linea, e.columna) <= hasta for e in self.errores_lexicos):
            self.errores.append(error)
        # buscamos el final de la instruccion o el comienzo de otra
        if self.posicion == inicio and not self.es('FIN', '}'):
            self.avanzar()
        while not self.es('FIN', '}'):
            if self.aceptar(';'):
                return
            if self.posicion > inicio and (self.ver().linea > error.linea or self.tipo_al_inicio()):
                return
            self.avanzar()
        if not bloque and self.es('}'):
            self.avanzar()

    def leer_tipo(self, permitir_void=False):
        # se reconoce el tipo escrito con el espacio de nombres std
        if self.es("std") and self.ver(1).tipo == "::" and self.ver(2).tipo == "string":
            self.avanzar()
            self.avanzar()
            self.avanzar()
            return "string"
        # void solo se admite cuando estamos revisando una funcion
        if self.es(*TIPOS) or (permitir_void and self.es("void")):
            return self.avanzar().tipo
        raise ErrorSintaxis(crear_error("SINTACTICO", "S03", self.ver(),
            "Se esperaba un tipo de dato", "usa int, float, double, bool, char o string"))

    def tipo_al_inicio(self):
        return self.es(*TIPOS) or (self.es("std") and self.ver(1).tipo == "::" and self.ver(2).tipo == "string")

    def analizar(self):
        partes = []
        while not self.es("FIN"):
            posicion = self.posicion
            try:
                # include se reconoce como directiva, no como una instruccion normal
                if self.aceptar("DIRECTIVA"):
                    continue
                # se comprueba la forma using namespace std;
                if self.aceptar("using"):
                    self.pedir("namespace")
                    self.pedir("std")
                    self.pedir(";")
                    continue
                # una declaracion global puede ser variable o funcion
                if self.tipo_al_inicio() or self.es("void"):
                    inicio = self.ver()
                    tipo = self.leer_tipo(True)
                    nombre = self.pedir("ID", "Falta el nombre de la variable o función")
                    # si encontramos parentesis se trata de una funcion
                    if self.aceptar("("):
                        # guardamos los parametros con su nombre, tipo y posicion
                        parametros = []
                        if not self.es(")"):
                            while True:
                                inicio_p = self.ver()
                                tipo_p = self.leer_tipo()
                                nombre_p = self.pedir("ID", "Falta el nombre del parámetro")
                                parametros.append((tipo_p, nombre_p.valor, inicio_p.linea, inicio_p.columna))
                                if not self.aceptar(","):
                                    break
                        self.pedir(")")
                        cuerpo = self.bloque()
                        partes.append(Nodo("funcion", (tipo, nombre.valor, parametros),
                            [cuerpo], inicio.linea, inicio.columna))
                    else:
                        # no tiene sentido declarar una variable cuyo tipo sea void
                        if tipo == "void":
                            raise ErrorSintaxis(crear_error("SINTACTICO", "S04", inicio,
                                "void no es un tipo de variable", "utilizalo para una funcion"))
                        partes.append(self.declaracion(inicio, tipo, nombre))
                else:
                    partes.append(self.instruccion())
            except ErrorSintaxis as falla:
                self.recuperar(falla, posicion)
        return Nodo("programa", None, partes, 1, 1)

    def declaracion(self, inicio=None, tipo=None, nombre=None, punto_coma=True):
        if inicio is None:
            inicio = self.ver()
            tipo = self.leer_tipo()
            nombre = self.pedir("ID", "falta el nombre de la variable")
        # la declaracion puede tener un valor inicial o quedar sin asignar
        valor = self.expresion() if self.aceptar("=") else None
        # fuera del encabezado de for pedimos el punto y coma
        if punto_coma:
            self.pedir(";", "Falta ';' después de la declaración")
        return Nodo("declaracion", (tipo, nombre.valor),
            [valor] if valor is not None else [], inicio.linea, inicio.columna)

    def bloque(self):
        abrir = self.pedir("{", "Falta '{'")
        partes = []
        # leemos cada instruccion hasta encontrar el cierre
        while not self.es("}", "FIN"):
            posicion = self.posicion
            try:
                partes.append(self.instruccion())
            except ErrorSintaxis as falla:
                self.recuperar(falla, posicion, True)
        self.pedir("}", "Falta '}'")
        return Nodo("bloque", None, partes, abrir.linea, abrir.columna)

    def instruccion(self):
        """
        revisa que tipo de instruccion llego y usa su regla.
        asi evitamos mezclar la sintaxis de un if con la de un for.
        """
        inicio = self.ver()
        if self.es("{"):
            return self.bloque()
        if self.tipo_al_inicio():
            return self.declaracion()
        # if puede incluir una rama else que se guarda como tercer hijo
        if self.aceptar("if"):
            self.pedir("(")
            condicion = self.expresion()
            self.pedir(")")
            hijos = [condicion, self.instruccion()]
            if self.aceptar("else"):
                hijos.append(self.instruccion())
            return Nodo("if", None, hijos, inicio.linea, inicio.columna)
        # while guarda su condicion y el cuerpo que puede repetir
        if self.aceptar("while"):
            self.pedir("(")
            condicion = self.expresion()
            self.pedir(")")
            return Nodo("while", None, [condicion, self.instruccion()], inicio.linea, inicio.columna)
        # for conserva inicio, condicion, cambio y cuerpo por separado
        if self.aceptar("for"):
            self.pedir("(")
            primero = None if self.es(";") else self.parte_for()
            self.pedir(";")
            condicion = None if self.es(";") else self.expresion()
            self.pedir(";")
            cambio = None if self.es(")") else self.parte_for()
            self.pedir(")")
            cuerpo = self.instruccion()
            return Nodo("for", None, [primero, condicion, cambio, cuerpo], inicio.linea, inicio.columna)
        # return puede llevar una expresion o solo punto y coma
        if self.aceptar("return"):
            valor = None if self.es(";") else self.expresion()
            self.pedir(";", "Falta ';' después de return")
            return Nodo("return", None, [valor] if valor else [], inicio.linea, inicio.columna)
        # cout acepta varios valores unidos con << y tambien endl
        if self.es("cout") or (self.es("std") and self.ver(1).tipo == "::" and self.ver(2).tipo == "cout"):
            if self.es("std"):
                self.avanzar()
                self.pedir("::")
            self.pedir("cout")
            valores = []
            # cout debe tener al menos un operador para enviar valores
            if not self.es("<<"):
                self.pedir("<<", "despues de cout debe ir <<")
            while self.aceptar("<<"):
                if self.es("endl") or (self.es("std") and self.ver(1).tipo == "::" and self.ver(2).tipo == "endl"):
                    if self.es("std"):
                        self.avanzar()
                        self.pedir("::")
                    salto = self.pedir("endl")
                    # endl se guarda aparte para hacer el salto de linea
                    valores.append(Nodo("endl", None, [], salto.linea, salto.columna))
                else:
                    valores.append(self.expresion())
            self.pedir(";", "Falta ';' después de cout")
            return Nodo("cout", None, valores, inicio.linea, inicio.columna)
        # reconocemos si se quiere modificar una variable existente
        if self.es("ID") and self.ver(1).tipo in ("=", "+=", "-=", "++", "--"):
            nodo = self.asignacion()
            self.pedir(";", "Falta ';' después de la asignación")
            return nodo
        if self.aceptar(";"):
            return Nodo("vacio", None, [], inicio.linea, inicio.columna)
        expr = self.expresion()
        self.pedir(";", "Falta ';'")
        # una expresion sola no cuenta como instruccion en este lenguaje
        if expr.tipo != "llamada":
            raise ErrorSintaxis(crear_error("SINTACTICO", "S05", inicio,
                "Expresión no válida como instrucción",
                "usa cout << expresion; para mostrar un valor"))
        return Nodo("llamada_suelta", None, [expr], inicio.linea, inicio.columna)

    def asignacion(self):
        # una asignacion puede cambiar el valor o sumar y restar uno
        nombre = self.pedir("ID")
        signo = self.avanzar()
        # en incrementos y decrementos se trabaja con una unidad
        if signo.tipo in ("++", "--"):
            expr = Nodo("operacion", "+" if signo.tipo == "++" else "-", [
                Nodo("variable", nombre.valor, [], nombre.linea, nombre.columna),
                Nodo("literal", ("int", 1), [], signo.linea, signo.columna)
            ], signo.linea, signo.columna)
        else:
            expr = self.expresion()
            # estos operadores combinan una suma o resta con la asignacion
            if signo.tipo in ("+=", "-="):
                expr = Nodo("operacion", "+" if signo.tipo == "+=" else "-", [
                    Nodo("variable", nombre.valor, [], nombre.linea, nombre.columna), expr
                ], signo.linea, signo.columna)
        return Nodo("asignacion", nombre.valor, [expr], nombre.linea, nombre.columna)

    def parte_for(self):
        # dentro de for no pedimos punto y coma a la parte por separado
        return self.declaracion(punto_coma=False) if self.tipo_al_inicio() else self.asignacion()
