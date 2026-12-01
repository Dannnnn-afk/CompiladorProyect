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

**Responsable:** [Nombre del integrante]

```text
Código fuente → Léxico → Sintáctico → Semántico
                                      ↓
Salida ← Máquina virtual ← Pseudoensamblador ← Cuádruplos
```

1. **Léxico:** una máquina de estados identifica palabras, números, cadenas, comentarios y símbolos; cada token conserva línea y columna.
2. **Sintáctico:** descenso recursivo verifica la gramática y construye el árbol de sintaxis abstracta (AST). Recupera instrucciones cuando puede para mostrar más errores.
3. **Semántico:** revisa tipos, declaraciones, ámbitos, inicialización, argumentos y retornos, y construye la tabla de símbolos.
4. **Código intermedio y generación:** el AST válido se traduce a cuádruplos y luego a pseudoensamblador.
5. **Ejecución:** una máquina virtual interpreta instrucciones propias, con temporales, ámbitos, saltos y pila de llamadas. Esta es una arquitectura **simulada**, no un procesador físico.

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
