# Portada

**Institución:** [Nombre de la institución]
**Asignatura:** [Nombre de la asignatura]
**Proyecto:** Compilador integrado de un subconjunto de C++
**Docente:** [Nombre del docente]
**Equipo / grupo:** [Nombre o número]
**Integrantes:** [Nombres de los integrantes]
**Fecha:** [Fecha de entrega]

## Introducción

El proyecto integra las etapas de un compilador académico: análisis léxico, sintáctico y semántico, generación de código intermedio y traducción a pseudoensamblador. La salida se ejecuta en una máquina virtual propia. El propósito es estudiar cómo se transforma una entrada, cómo se representan su estructura y sus símbolos, y cómo se identifican errores antes y durante la ejecución.

## 1. Requerimientos del compilador

**Responsable:** [Nombre del integrante]

- **Implementación:** Python 3; la interfaz de terminal requiere `prompt_toolkit` y `pygments`.
- **Entrada:** código escrito en el editor o archivo `.cpp` en UTF-8/UTF-8 con BOM, perteneciente al subconjunto implementado.
- **Procesamiento:** reconocer tokens, construir AST, revisar tipos y ámbitos, generar cuádruplos y pseudoensamblador, y ejecutarlo en la máquina virtual si el análisis es válido.
- **Resultados:** mostrar tokens, AST, tabla de símbolos, código intermedio, pseudoensamblador, salida y diagnósticos según la etapa alcanzada. Los errores incluyen ubicación, código y sugerencia.
- **Restricciones:** no es un compilador completo de C++ ni produce ensamblador nativo. `ARQ.md` describe sus límites, componentes y estructuras.

## 2. Lenguaje, tipos y reglas

**Responsable:** [Nombre del integrante]

El compilador lee un **subconjunto de C++**, no código Python. Soporta **seis tipos de variables**:

| Tipo | Uso | Ejemplo |
|---|---|---|
| `int` | Entero | `int n = 3;` |
| `float` | Número decimal | `float f = 2.5f;` |
| `double` | Número decimal | `double d = 2.5;` |
| `bool` | Booleano | `bool listo = true;` |
| `char` | Un carácter | `char letra = 'a';` |
| `string` | Texto; también `std::string` | `string nombre = "Ana";` |

`void` se admite como retorno de función, no como tipo de variable. Los tipos son **estáticos**: se declaran y comprueban antes de la ejecución; no se cambia el tipo de una variable al reasignarla. Se aceptan conversiones entre los tres tipos numéricos; la conversión a `int` trunca. La representación utiliza números de Python y no replica necesariamente los tamaños de C++.

Los argumentos se pasan **por valor**: el parámetro es una variable local independiente. Las referencias y los punteros no están implementados. Los ámbitos global, de función y de bloque se consultan desde el más interno; una declaración interna puede ocultar otra externa, pero no se permiten duplicados en el mismo ámbito. Se comprueba que las variables estén declaradas e inicializadas antes de su uso.

Las declaraciones y sentencias correspondientes necesitan `;`. Los bloques usan llaves. Se admiten funciones, `if/else`, `while`, `for`, `return`, `cout`, `endl` y operadores implementados; no se admiten arreglos, clases, `cin` ni el lenguaje C++ completo.

## 3. Desarrollo general

El flujo general es:

```text
Código fuente → Léxico → Sintáctico → Semántico
                                      ↓
Salida ← Máquina virtual ← Pseudoensamblador ← Cuádruplos
```

Cada apartado puede asignarse a una persona distinta. Los nombres entre corchetes son espacios para completar por el equipo.

### 3.1 Entrada y coordinación de la compilación

**Responsable:** [Nombre del integrante]

`main.py` acepta el código escrito en el editor o carga un archivo `.cpp`. La lectura admite UTF-8 y UTF-8 con BOM. La función `compilar` crea el resultado común y llama a las fases en orden; detiene la traducción si existen errores léxicos, sintácticos o semánticos. Cuando el análisis es válido, conecta el AST con el generador intermedio, el traductor y la máquina virtual.

```text
Editor o archivo .cpp
         ↓
  Análisis léxico y sintáctico ── con errores ──→ AST parcial y diagnósticos
         ↓ sin errores
      Análisis semántico ──────── con errores ──→ AST, símbolos y diagnósticos
         ↓ sin errores
  Generación y ejecución ──────────────────────→ Resultados y posible error de ejecución
```

### 3.2 Análisis léxico

**Responsable:** [Nombre del integrante]

`analizador_lexico.py` recorre el texto de izquierda a derecha usando estados para palabras, números, comentarios, directivas, cadenas y símbolos. Reconoce las palabras reservadas del subconjunto, identificadores, literales `int`, `float`, `double`, `bool`, `char` y `string`, y operadores de uno o dos caracteres. Cada `Token` conserva tipo, texto original, valor interpretado, línea y columna, información que permite ubicar errores en el código fuente. Los comentarios se omiten; los caracteres no admitidos y las construcciones incompletas producen diagnósticos léxicos.

Por ejemplo, para `int x = 1;`:

```text
Fuente:      int       x        =        1       ;
              ↓        ↓        ↓        ↓       ↓
Tokens:     int      ID(x)      =      INT(1)    ;
```

Los diagramas completos de estados se encuentran en `ARQ.md`.

### 3.3 Análisis sintáctico y construcción del AST

**Responsable:** [Nombre del integrante]

`analizador_sintactico.py` aplica descenso recursivo para reconocer declaraciones, funciones, bloques, asignaciones, ciclos, condiciones, retornos y expresiones. La gramática distribuye las expresiones por precedencia —unarios, multiplicación, suma, comparaciones, igualdad y lógica— para que el AST represente el orden correcto de evaluación. Los nodos guardan su clase, valor, hijos y ubicación de origen. Si encuentra una instrucción incorrecta, intenta sincronizarse con el final de una sentencia o con otra construcción para continuar el análisis; el árbol resultante se considera parcial cuando hubo errores.

Para `int x = 1 + 2 * 3;`, la multiplicación queda como hija de la suma:

```text
declaración int x
└── suma +
    ├── int 1
    └── multiplicación *
        ├── int 2
        └── int 3
```

### 3.4 Análisis semántico y tabla de símbolos

**Responsable:** [Nombre del integrante]

`analizador_semantico.py` recorre el AST y comprueba que las declaraciones y los usos tengan sentido: tipos compatibles, nombres visibles, inicialización, condiciones, parámetros, llamadas y valores de retorno. La tabla usa una pila de diccionarios, uno por ámbito; la búsqueda empieza en el ámbito más interno, lo que permite ocultar una variable externa sin confundir declaraciones duplicadas dentro del mismo bloque. El historial conserva símbolos para mostrarlos incluso después de cerrar un ámbito. También detecta división o residuo por cero cuando el valor es conocido, respetando el cortocircuito y las rutas que el análisis identifica como no ejecutables.

```text
Buscar «x»:
  ámbito de bloque  ── ¿está x? ── sí ──→ usar x del bloque
          │ no
          ↓
  ámbito de función ── ¿está x? ── sí ──→ usar x de la función
          │ no
          ↓
  ámbito global     ── ¿está x? ── sí ──→ usar x global
          │ no
          ↓
  error: variable no visible o no declarada
```

### 3.5 Generación de código intermedio

**Responsable:** [Nombre del integrante]

`codigo_intermedio.py` convierte el AST semánticamente válido en cuádruplos de la forma `(operación, argumento1, argumento2, resultado)`. Los temporales `%tN` guardan resultados intermedios y las etiquetas `L<N>` marcan destinos de saltos para condiciones y ciclos. El generador registra junto a cada cuádruplo la línea y columna del nodo de origen, para que un error que ocurra durante la ejecución pueda señalar la expresión correspondiente. Las operaciones lógicas incluyen saltos para conservar la evaluación de cortocircuito.

Fragmento generado para `int x = 1 + 2 * 3;` dentro de `main`:

```text
Operación │ Argumento 1 │ Argumento 2 │ Resultado
    *     │      2      │      3      │ %t3
    +     │      1      │    %t3      │ %t2
 declarar │     int     │    %t2      │ x
```

### 3.6 Traducción a pseudoensamblador

**Responsable:** [Nombre del integrante]

`ensamblador.py` traduce cada operación intermedia a un mnemónico de la máquina virtual: por ejemplo, suma a `ADD`, declaración a `DECL`, salto condicional a `JZ` y llamada a `CALL`. El formato coloca primero el destino y luego los operandos, y se puede consultar como texto o guardar como `ensamblador.asm`. Es pseudoensamblador propio; no es código nativo para x86, ARM ni para ensambladores del sistema operativo.

```text
Cuádruplo                     Pseudoensamblador
(*, 2, 3, %t3)          ──→  MUL %t3, 2, 3
(+, 1, %t3, %t2)        ──→  ADD %t2, 1, %t3
(declarar, int, %t2, x) ──→  DECL x, int, %t2
```

### 3.7 Ejecución en la máquina virtual

**Responsable:** [Nombre del integrante]

`maquina_virtual.py` interpreta las instrucciones usando un contador de programa, diccionarios de ámbitos y temporales, etiquetas y una pila de llamadas. `CALL` guarda el contexto del llamador y crea variables locales para los parámetros; como los argumentos se copian a esas variables, el paso es **por valor**. `RET` restaura el contexto anterior y devuelve el resultado. `PRINT` acumula la salida del programa y los saltos implementan condiciones y ciclos. La máquina limita la cantidad de instrucciones y devuelve diagnósticos localizados —por ejemplo, división por cero cuando el divisor depende de una variable— en vez de continuar una ejecución inválida.

```text
Instrucción actual ← contador de programa
        │
        ├── operaciones ↔ temporales y ámbitos
        ├── saltos ─────→ etiquetas y nueva posición
        ├── CALL / RET ↔ pila de llamadas
        └── PRINT ──────→ salida
```

### 3.8 Presentación y persistencia de resultados

**Responsable:** [Nombre del integrante]

`interfaz.py` ofrece el editor de terminal y la navegación entre resultados; `resultados.py` formatea tokens, árbol, tabla de símbolos, errores, cuádruplos y pseudoensamblador. `main.py` guarda las representaciones disponibles en `salidas/<nombre>/`, incluido un SVG del AST. Si falla el análisis sintáctico, identifica el árbol como parcial y no presenta la tabla semántica como si estuviera completa; los diagnósticos conservan etapa, código, posición y sugerencia.

```text
Resultados disponibles
    ├── análisis y diagnósticos ──→ analisis.txt
    ├── AST ──────────────────────→ arbol.svg
    ├── cuádruplos ───────────────→ intermedio.txt   [si se generaron]
    └── pseudoensamblador ────────→ ensamblador.asm [si se generó]
```

## 4. Errores y resultados

**Responsable:** [Nombre del integrante]

Se contemplan errores de archivo, léxicos, sintácticos, semánticos y de ejecución. Se comprueban punto y coma, tipos incompatibles, nombres duplicados o invisibles, uso de variables sin inicializar y divisiones o residuos entre cero. Un divisor cero conocido se detecta semánticamente; si depende de una variable, se comprueba al ejecutar. Se evita el diagnóstico de cero en cortocircuitos y rutas reconocidas como no ejecutables, pero se siguen comprobando sus tipos. El análisis no calcula la alcanzabilidad completa del programa.

El AST recuperado tras errores léxicos o sintácticos se marca como parcial; la tabla de símbolos se indica como no disponible hasta que el árbol sea apto para el análisis semántico. Un error semántico permite consultar la tabla construida, pero impide traducir. Los archivos disponibles se guardan en `salidas/<nombre>/`; se eliminan las salidas obsoletas de ese mismo nombre.

## 5. Ejemplos de ejecución

**Responsable:** [Nombre del integrante]

Con las dependencias de interfaz disponibles, ejecutar `python main.py`, seleccionar el archivo de prueba con `F2` y compilar con `F5`. `F4` permite consultar las representaciones.

### Programa correcto

La entrada `pruebas/prueba01_codigo_correcto.cpp` calcula un promedio y ejecuta ciclos y condiciones. Su salida es:

```text
Promedio: 85.5
Estado: Aprobado
Puntos extra: 5
```

### Error semántico: divisor conocido

```cpp
int main() {
    int resultado = 5 / 0;
    return 0;
}
```

Se informa `SEM25` en la posición del operador y se sugiere cambiar el divisor por uno distinto de cero; no se genera pseudoensamblador.

### Error de ejecución: divisor variable

```cpp
int main() {
    int divisor = 0;
    int resultado = 5 / divisor;
    return 0;
}
```

El tipo es válido y se genera el código, pero la máquina virtual informa `E01` en la posición de la división al encontrar cero.

### Comprobación automatizada

```bash
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s pruebas -p 'test_*.py' -v
```

Las pruebas abarcan un programa completo, errores léxicos y sintácticos, tipos y ámbitos, paso por valor, divisiones y residuos entre cero, cortocircuito, ramas no ejecutadas y persistencia de resultados parciales. La ejecución del editor interactivo requiere las dependencias indicadas arriba.

## Conclusiones

**Responsable:** [Nombre del integrante]

El proyecto conecta las etapas principales de un compilador educativo y permite inspeccionar las representaciones intermedias y los errores con su ubicación. El uso de una máquina virtual simplifica la ejecución del pseudoensamblador, aunque su lenguaje y su arquitectura son deliberadamente más limitados que C++ y una plataforma nativa.
