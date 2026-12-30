


Las notas usan {mergefield} - se llaman plantillas


Se pueden marcar indiscriminadamente, para todos los campos,

o solo para ciertas columnas, se identifican con {mergefield}, y solo si esa columna tiene un valor para ese row, se utiliza esa "plantilla"


Tambien estan los "grupos"
Los grupos comparten 1 regla
Esta regla puede usa una columna {mergefield} para identificar si contiene una regla de valor

Una generacion puede usar multiples grupos, que contienen multiples plantillas


Asi el output se podria llegar a dividir asi



Grupo Negativo,2 notas, regla de grupo, columna {status} contiene el valor "NEGATIVO"
Grupo Positivo, varias notas, columna {status} "positivo"
Grupo low balance, varias notas, columna {status} "Low balance"


Una nota puede permanecer a varios grupos, en ejemplo, plantilla, 
"CUENTA DE BANCO" pertenece a 
1. POSITIVO 
2. Low Balance
3. No Balance
Asi

hay notas que pueden existir dentro de varios grupos


Importante, esta regla, es una regla de grupo, columna valor exacto, por lo que, si aparece valor "NEGATIVO" ese row no puede generar notas de "POSITIVO" o de "LOW BALANCE"
   
   


