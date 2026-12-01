#include <iostream>
using namespace std;

int minima = 60;

float calcular_promedio(int a, int b)
{
    int suma = a + b;
    return suma / 2.0f;
}

int main()
{
    int parcial1 = 80;
    int parcial2 = 91;
    float promedio = calcular_promedio(parcial1, parcial2);
    int extra = 0;
    for (int i = 0; i < 3; i++)
    {
        extra += 2;
    }
    while (extra > 5)
    {
        extra--;
    }
    bool aprobado = promedio >= minima;
    bool pendiente = false;
    cout << "Promedio: " << promedio << endl;
    if (aprobado && !pendiente || promedio == 100)
    {
        cout << "Estado: Aprobado" << endl;
    }
    else
    {
        cout << "Estado: Reprobado" << endl;
    }
    cout << "Puntos extra: " << extra << endl;
    return 0;
}
