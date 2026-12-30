# Diagnóstico 1.2.2

TEST.csv contiene 1.194 filas, de las cuales 792 corresponden a TRIBUNAL
del mismo documento. Las 792 tienen estado AMBIGUOUS y proceden de
`MULTI_EXAMPLE` v1. La base suministrada contiene los ejemplos BAYAMON y
CAGUAS. El motor compara sus formas alfabéticas y genera una expresión que
acepta cualquier palabra. Al ejecutar el motor anterior sobre el texto
persistido del documento se reprodujeron 792 candidatos y 362 valores distintos.

La corrección debe limitar la generalización de ejemplos, conservar las
posiciones originales y aplicar la lista autorizada al candidato completo.
La lista de ejemplos de la directiva es una configuración explícita para
la prueba, no una conversión automática de las reglas existentes.

## Resultado después de la corrección

El diagnóstico con el documento persistido produjo dos ocurrencias variables
de los ejemplos literales y una coincidencia autorizada con la lista de prueba.
La coincidencia conserva TRIBUNAL / DE / PRIMERA / INSTANCIA con sus saltos
de línea, la página 1 y el intervalo de caracteres [37, 66).
El estado de la extracción con lista fue EXTRACTED. La lista se aplicó solo
en el diagnóstico.

Para usar una lista en el formato real, revisa los valores autorizados,
guarda el borrador y valida con documentos independientes. El campo heredado
conserva sus ejemplos originales hasta que se revise su configuración.
