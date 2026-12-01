DECL minima, int, 60
CALL %t1, main, []
HALT
FUNC float, calcular_promedio, [int a, int b]
MOV %t3, a
MOV %t4, b
ADD %t2, %t3, %t4
DECL suma, int, %t2
MOV %t6, suma
DIV %t5, %t6, 2.0
RET %t5
FUNC int, main, []
DECL parcial1, int, 80
DECL parcial2, int, 91
MOV %t8, parcial1
MOV %t9, parcial2
CALL %t7, calcular_promedio, [%t8, %t9]
DECL promedio, float, %t7
DECL extra, int, 0
ENTER
DECL i, int, 0
LABEL L1
MOV %t11, i
LT %t10, %t11, 3
JZ L2, %t10
ENTER
MOV %t13, extra
ADD %t12, %t13, 2
MOV extra, %t12
LEAVE
MOV %t15, i
ADD %t14, %t15, 1
MOV i, %t14
JMP L1
LABEL L2
LEAVE
ENTER
LABEL L3
MOV %t17, extra
GT %t16, %t17, 5
JZ L4, %t16
ENTER
MOV %t19, extra
SUB %t18, %t19, 1
MOV extra, %t18
LEAVE
JMP L3
LABEL L4
LEAVE
MOV %t21, promedio
MOV %t22, minima
GE %t20, %t21, %t22
DECL aprobado, bool, %t20
DECL pendiente, bool, false
PRINT 'Promedio: '
MOV %t23, promedio
PRINT %t23
PRINT '\n'
MOV %t26, aprobado
MOV %t25, false
JZ L7, %t26
MOV %t28, pendiente
NOT %t27, %t28
AND %t25, %t26, %t27
LABEL L7
MOV %t24, true
JNZ L8, %t25
MOV %t30, promedio
EQ %t29, %t30, 100
OR %t24, %t25, %t29
LABEL L8
JZ L5, %t24
ENTER
PRINT 'Estado: Aprobado'
PRINT '\n'
LEAVE
JMP L6
LABEL L5
ENTER
PRINT 'Estado: Reprobado'
PRINT '\n'
LEAVE
LABEL L6
PRINT 'Puntos extra: '
MOV %t31, extra
PRINT %t31
PRINT '\n'
RET 0