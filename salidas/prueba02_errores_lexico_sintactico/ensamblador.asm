CALL %t1, main, []
HALT
FUNC int, main, []
ADD %t2, 80, 2
DECL parcial1, int, %t2
DECL parcial2, int, 90
ADD %t3, 5, 1.5
DECL extra, int, %t3
MOV %t7, parcial1
MOV %t8, parcial2
ADD %t6, %t7, %t8
MOV %t9, extra
ADD %t5, %t6, %t9
DIV %t4, %t5, 2
DECL promedio, int, %t4
PRINT 'Promedio: '
MOV %t10, promedio
PRINT %t10
PRINT '\n'
RET 0