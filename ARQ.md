# Arquitectura del compilador

## 1. Panorama

El proyecto está escrito en **Python** y procesa un **subconjunto de C++**. No genera código nativo: traduce el programa a un pseudoensamblador propio y lo ejecuta en una máquina virtual implementada en Python.

```mermaid
flowchart LR
    U[Usuario / archivo .cpp] --> I[Editor: interfaz.py]
    I --> M[main.compilar]
    M --> L[1. Léxico]
    L -->|tokens| S[2. Sintáctico]
    S -->|AST| A[3. Semántico]
    A -->|AST válido| C[Cuádruplos]
    C --> E[Pseudoensamblador]
    E --> V[Máquina virtual]
    L & S & A & V --> D[Diagnósticos]
    M --> R[Resultados: texto y SVG]
    R --> I
```

La traducción y la ejecución solo ocurren si los análisis léxico, sintáctico y semántico no tienen errores. Un error de ejecución se produce después de generar los cuádruplos y el pseudoensamblador, que siguen disponibles.

## 2. Componentes y llamadas

| Archivo | Responsabilidad principal | Relación |
|---|---|---|
| `main.py` | Cargar fuente, coordinar fases, ejecutar y guardar resultados. | `compilar` llama a cada etapa; `main` inicia la interfaz. |
| `analizador_lexico.py` | Convertir caracteres en objetos `Token` con posición. | `leer_tokens(codigo)` devuelve tokens y errores. |
| `analizador_sintactico.py` | Aplicar gramática y precedencia; construir `Nodo` y recuperar errores. | `AnalizadorSintaxis(...).analizar()` devuelve el AST. |
| `analizador_semantico.py` | Comprobar tipos, ámbitos, inicialización, funciones y retornos. | `AnalizadorSemantico().analizar(arbol)` mantiene la tabla y los diagnósticos. |
| `codigo_intermedio.py` | Generar cuádruplos, temporales, etiquetas y posiciones. | `GeneradorIntermedio().generar(arbol)`. |
| `ensamblador.py` | Traducir cada cuádruplo a una instrucción de la máquina virtual. | `traducir(intermedio)`. |
| `maquina_virtual.py` | Ejecutar instrucciones, saltos, funciones, valores y salida. | `MaquinaVirtual().ejecutar(asm, posiciones)`. |
| `diagnosticos.py` | Definir datos de error y excepción sintáctica compartidos. | Utilizado por las fases y la interfaz. |
| `resultados.py` | Formatear tokens, AST, símbolos, errores y archivos de salida. | Utilizado por la interfaz y `guardar_resultados`. |
| `interfaz.py` | Editor de terminal, navegación, resaltado y selección de archivos. | Llama al coordinador por acciones del usuario; usa `resultados.py`. |
| `pruebas/test_compilador.py` | Pruebas automatizadas del motor y la presentación. | Usa `unittest` y `main.compilar`. |

```text
editor ──F5──> compilar(código, nombre)
                  ├─ leer_tokens(código)
                  ├─ AnalizadorSintaxis(tokens, errores).analizar()
                  ├─ AnalizadorSemantico().analizar(AST)
                  ├─ GeneradorIntermedio().generar(AST)
                  ├─ traducir(cuádruplos)
                  └─ MaquinaVirtual().ejecutar(instrucciones, posiciones)
```

## 3. Máquina de estados léxica

El estado `inicio` omite espacios y guarda la posición inicial antes de reconocer cada elemento. Los estados de palabra y número terminan **sin consumir** el carácter que pertenece al siguiente token.

```mermaid
stateDiagram-v2
    [*] --> inicio
    inicio --> palabra: letra o _
    palabra --> palabra: letra, dígito o _
    palabra --> inicio: otro / emitir palabra o ID
    inicio --> entero: dígito
    entero --> entero: dígito
    entero --> decimal: punto seguido de dígito
    entero --> inicio: otro / emitir INT
    decimal --> decimal: dígito
    decimal --> inicio: otro / emitir FLOAT o DOUBLE
    inicio --> comentario_linea: //
    comentario_linea --> inicio: salto de línea o fin
    inicio --> comentario_bloque: /*
    comentario_bloque --> inicio: */ o fin con error L01
    inicio --> directiva: #
    directiva --> inicio: salto de línea o fin
    inicio --> cadena: comilla simple o doble
    cadena --> escape: barra invertida
    escape --> cadena: carácter de escape
    cadena --> inicio: cierre o error de comillas / char
    escape --> inicio: fin o salto de línea / error L03
    inicio --> simbolo: otro carácter
    simbolo --> inicio: operador válido o error L05
    inicio --> [*]: fin / emitir FIN
```

| Estado | Salida o diagnóstico relevante |
|---|---|
| `palabra` | Palabra reservada, `ID` o literal booleano. |
| `entero`, `decimal` | `INT`, `FLOAT` si el decimal termina en `f/F`, o `DOUBLE`. |
| `comentario_linea`, `comentario_bloque` | No producen token; bloque sin cerrar: `L01`. |
| `directiva` | Token `DIRECTIVA`; solo se admiten los dos `#include` listados abajo, si no: `L02`. |
| `cadena`, `escape` | `STRING` o `CHAR`; comillas sin cerrar `L03`, longitud de `char` incorrecta `L04`. |
| `simbolo` | Comprueba primero símbolos dobles; carácter inválido `L05` y token `INVALIDO`. |

## 4. Estructuras de datos y diccionarios

```text
Token = (tipo, texto, valor, línea, columna)
Nodo  = (tipo, valor, hijos[], línea, columna)
Error = (etapa, código, línea, columna, mensaje, sugerencia)
Cuádruplo = (operación, argumento1, argumento2, resultado)
Instrucción VM = (instrucción, destino, argumento1, argumento2)
```

Un AST es un árbol de nodos, no el árbol de derivación completo. Ejemplo de `int x = 1 + 2;`:

```text
declaración int x
└── operación +
    ├── literal int 1
    └── literal int 2
```

La tabla de símbolos semántica usa una **pila de ámbitos**, cada uno con un diccionario `nombre → Simbolo`, y una lista `historial` para conservar declaraciones incluso tras cerrar su ámbito. `Simbolo` registra nombre, tipo, inicialización, ámbito, línea y columna. La búsqueda comienza en el ámbito más interno.

```text
                búsqueda: arriba → abajo
  cima ┌────────────────────────────────┐
       │ bloque 2: {"x": Simbolo(...)}  │ ← oculta x externo
       ├────────────────────────────────┤
       │ función 1: {"x": ..., "y": ...}│
       ├────────────────────────────────┤
       │ global: {"minima": ...}        │
       └────────────────────────────────┘
  historial: [minima, x de función, y, x de bloque, ...]
```

Otros diccionarios importantes son `ESCAPES` (secuencias de caracteres), `funciones` semánticas (nombre → nodo), `INSTRUCCIONES` (operación intermedia → mnemónico), `OPERADORES` (mnemónico → operador), y los diccionarios de ámbitos, temporales, etiquetas y funciones de la máquina virtual. `PALABRAS`, `DOBLES` y `SIMPLES` clasifican palabras y símbolos.

## 5. Pseudoarquitectura de la máquina virtual

```mermaid
flowchart LR
    PC[Contador de programa] --> INST[Instrucción actual]
    INST --> ALU[Operaciones y comparaciones]
    INST --> FLUJO[Saltos / etiquetas]
    INST --> CALL[CALL / RET]
    ALU <--> TMP[Temporales %tN]
    ALU <--> MEM[Diccionarios de ámbitos]
    CALL <--> STACK[Pila de llamadas]
    INST --> OUT[Salida PRINT]
```

La máquina precalcula ubicaciones de etiquetas y funciones; conserva ámbitos globales y locales, temporales, pila de llamadas y contador de programa. `DECL`, `MOV`, `ADD`, `DIV`, `JZ`, `CALL`, `RET`, `PRINT` y `HALT` son ejemplos de su conjunto de instrucciones. Un límite de 100 000 instrucciones evita ejecuciones indefinidas. No corresponde a x86, ARM ni a un ensamblador ejecutable por el sistema operativo.

Los parámetros se pasan **por valor**: `CALL` evalúa los argumentos y crea variables locales para los parámetros. No hay sintaxis de referencias o punteros. Una función sí puede acceder a variables globales visibles.

## 6. Lenguaje, tipos y límites

Se admiten seis tipos de variables: `int`, `float`, `double`, `bool`, `char` y `string` (`std::string` también). `void` solo se admite como tipo de retorno. Las variables tienen tipo declarado y comprobado antes de ejecutar: no son de tipado dinámico, aunque sus valores pueden cambiar. Se permiten conversiones entre `int`, `float` y `double`; al asignar a `int` se trunca. Los enteros y flotantes son valores de Python, por lo que no se prometen tamaños ni precisión idénticos a C++.

El subconjunto incluye variables, funciones, `if/else`, `while`, `for`, `return`, llamadas, operadores admitidos, `cout` y `endl`. Solo se reconocen `#include <iostream>` y `#include <string>`; no se ejecuta un preprocesador. No se implementan, entre otros, arreglos, clases, punteros, referencias, entrada `cin` ni todo C++.

Las declaraciones y sentencias apropiadas requieren `;`; las llaves delimitan bloques. Se revisan ambos lados de las ramas semánticamente. No se informa divisor constante cero en un operando omitido por cortocircuito, una rama o ciclo cuya condición constante impide su ejecución, ni después de un retorno garantizado; los tipos sí se comprueban. La comprobación estática no es un análisis completo de alcanzabilidad; divisores dependientes de variables se verifican al ejecutar.

## 7. Uso y resultados

Se requiere Python 3, una terminal interactiva y los paquetes `prompt_toolkit` y `pygments` para la interfaz. Una instalación en un entorno virtual puede hacerse con:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install prompt_toolkit pygments
```

En Windows se debe activar el entorno con `.venv\Scripts\activate`. Con los paquetes disponibles:

```bash
python main.py
```

`F2` selecciona un ejemplo, `F5` compila y ejecuta, `F4` cambia de resultado, `F8` limpia y `Esc` sale. También puede pegarse código o escribir una ruta `.cpp`. Los resultados se guardan bajo `salidas/<nombre>/`: `analisis.txt`, `arbol.svg` y, si se generaron, `intermedio.txt` y `ensamblador.asm`. Se sustituyen los resultados anteriores del mismo nombre.

Con errores léxicos o sintácticos se muestra el AST recuperado como **parcial** y la tabla de símbolos se indica como no disponible; no se ejecuta análisis semántico sobre ese árbol. Con errores semánticos se presenta la tabla construida hasta esa etapa. Los mensajes indican etapa, código, ubicación y sugerencia. Para comprobar el motor y la presentación sin el editor interactivo:

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s pruebas -p 'test_*.py' -v
```
