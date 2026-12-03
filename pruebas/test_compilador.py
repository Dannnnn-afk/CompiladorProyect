"""Pruebas de integración del compilador y sus diagnósticos."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import main
import resultados


ROOT = Path(__file__).resolve().parents[1]

class CompiladorTest(unittest.TestCase):
    def compilar(self, codigo):
        return main.compilar(codigo, "prueba.cpp")

    def test_programa_completo(self):
        codigo = (ROOT / "pruebas/prueba01_codigo_correcto.cpp").read_text(encoding="utf-8")
        resultado = self.compilar(codigo)
        self.assertEqual(resultado["errores"], [])
        self.assertEqual(resultado["salida"], "Promedio: 85.5\nEstado: Aprobado\nPuntos extra: 5\n")
        for clave in ("tokens", "arbol", "simbolos", "intermedio", "asm"):
            self.assertIn(clave, resultado)

    def test_recuperacion_lexica_sintactica(self):
        codigo = (ROOT / "pruebas/prueba02_errores_lexico_sintactico.cpp").read_text(encoding="utf-8")
        resultado = self.compilar(codigo)
        self.assertTrue(resultado["arbol_parcial"])
        self.assertEqual({e.etapa for e in resultado["errores"]}, {"LEXICO", "SINTACTICO"})
        self.assertTrue(all(e.linea > 0 and e.columna > 0 and e.sugerencia for e in resultado["errores"]))
        self.assertNotIn("simbolos", resultado)
        self.assertNotIn("asm", resultado)

    def test_errores_semanticos(self):
        codigo = (ROOT / "pruebas/prueba03_errores_semanticos.cpp").read_text(encoding="utf-8")
        resultado = self.compilar(codigo)
        self.assertTrue({"SEM14", "SEM06", "SEM07", "SEM15"} <=
                        {error.codigo for error in resultado["errores"]})
        self.assertTrue(all(e.sugerencia for e in resultado["errores"]))
        self.assertIn("simbolos", resultado)
        self.assertNotIn("asm", resultado)

    def test_division_y_residuo_cero(self):
        for operador in ("/", "%"):
            with self.subTest(operador=operador, fase="semántica"):
                resultado = self.compilar(f"int main() {{ int x = 4 {operador} 0; return 0; }}")
                self.assertEqual(resultado["errores"][0].codigo, "SEM25")
                self.assertNotIn("asm", resultado)
            with self.subTest(operador=operador, fase="ejecución"):
                codigo = f"int main() {{ int z = 0; int x = 4 {operador} z; return 0; }}"
                resultado = self.compilar(codigo)
                error = resultado["errores"][0]
                self.assertEqual((error.etapa, error.linea, error.columna),
                                 ("EJECUCION", 1, codigo.index(operador) + 1))
                self.assertIn("divisor", error.sugerencia)

    def test_cortocircuito(self):
        codigo = "int main() { bool a = false && (1 / 0); bool b = true || (1 % 0); return 0; }"
        self.assertEqual(self.compilar(codigo)["errores"], [])
        resultado = self.compilar("int main() { bool a = true && (1 / 0); return 0; }")
        self.assertEqual(resultado["errores"][0].codigo, "SEM25")

    def test_ramas_no_ejecutadas_y_tipos(self):
        codigo = """int main() {
            if (false) { int x = 1 / 0; }
            if (true) { int x = 1; } else { int y = 2 % 0; }
            while (false) { int z = 1 / 0; }
            for (; false; ) { int w = 1 / 0; }
            return 0;
            int no_alcanzable = 1 / 0;
        }"""
        self.assertEqual(self.compilar(codigo)["errores"], [])
        resultado = self.compilar('int main() { if (false) { int x = "texto"; } return 0; }')
        self.assertEqual(resultado["errores"][0].codigo, "SEM06")

    def test_ambitos_paso_por_valor_y_tipos(self):
        codigo = """
int cambiar(int x) { x = 9; return x; }
int main() {
    int x = 3;
    { int x = 4; cout << x; }
    cout << cambiar(x) << x;
    float f = 2;
    int y = 2.9;
    cout << f << y;
    return 0;
}
"""
        resultado = self.compilar(codigo)
        self.assertEqual(resultado["errores"], [])
        self.assertEqual(resultado["salida"], "49322")
        self.assertEqual(sum(s.nombre == "x" for s in resultado["simbolos"]), 3)

    def test_ambito_invisible_y_punto_coma(self):
        resultado = self.compilar("int main() { { int x = 1; } cout << x; return 0; }")
        self.assertIn("fuera de su ámbito", resultado["errores"][0].mensaje)
        resultado = self.compilar("int main() {\n int x = 1\n return 0;\n}")
        error = resultado["errores"][0]
        self.assertEqual((error.etapa, error.linea), ("SINTACTICO", 2))
        self.assertIn(";", error.mensaje)
        self.assertIn(";", error.sugerencia)

    def test_division_entera_grande_y_signos(self):
        codigo = """int main() {
            cout << 100000000000000000000000000000000000001 / 3 << endl;
            cout << -7 / 3 << " " << -7 % 3 << endl;
            return 0;
        }"""
        resultado = self.compilar(codigo)
        self.assertEqual(resultado["errores"], [])
        self.assertEqual(resultado["salida"], "33333333333333333333333333333333333333\n-2 -1\n")


class PresentacionTest(unittest.TestCase):
    def test_resultados_parciales_y_persistencia(self):
        resultado = main.compilar("int main() { int x = @; return 0; }", "parcial.cpp")
        datos = resultados.detalles(resultado)
        self.assertIn("AST parcial", datos["Arbol sintactico"])
        self.assertIn("No disponible", datos["Tabla de simbolos"])
        self.assertIn("Sugerencia:", resultados.mostrar_errores(resultado))
        with tempfile.TemporaryDirectory() as carpeta:
            with patch.object(main, "BASE", Path(carpeta)):
                ruta = Path(carpeta) / "salidas/parcial"
                ruta.mkdir(parents=True)
                (ruta / "ensamblador.asm").write_text("obsoleto", encoding="utf-8")
                main.guardar_resultados(resultado)
                self.assertFalse((ruta / "ensamblador.asm").exists())
                self.assertIn("Errores", (ruta / "analisis.txt").read_text(encoding="utf-8"))
                self.assertIn("(parcial)", (ruta / "arbol.svg").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
