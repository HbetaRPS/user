EXCEL LOOKUP
EMAIL LOOKUP
FILE LOOKUP


----

TRABAJAN MEDIANTE KEYWORDS< EN DIFERENTES FIELDS


EXCEL LOOKUP - Columna "Caso ID"
EMAIL LOOKUP - "Sender" is 
FILE LOOKUP - FIlename Contains "keyword"

----- 



Como lo armaria

Excel Lookup, poder escoger el header de la columna

Digamos

"TRIBUNAL"
"RPS"
"TABLILLA"
"CASO NUM" / "CASO CIVIL"
"RUA"


----

Crearia un PDF lookup y un Word Lookup

Estos son mas complicados, y ya se empiezan a relacionar mas con la familia de OCR, pero en esencia, so un bridge entre OCR, y Document Lookup

Encuentra los documentos que contienen un "keyword" o "keyword string", en doc es mas facil porque es texto, en algunos pdfs es facil porque contiene texto, dificil va a ser con los pdf que no contienen texto y hay que manejar con OCR. 

----------------------------------------------------

agregaria para email lookup, la capacidad de buscar por keyword, lee los emails y encuentra el keyword, el resto del proceso es el msimo

tambien, al lookup family empezaria a trabajarlo por cache, no por archivos persistentes. 

algunos si pueden ser archivos persistentes, pero debemos poder escoger (pseudo ya lo hacemos atraves de escoger el root folder)


----

empezar a pedir estructura de output editables, asi puedo escoger sin tener 15 children en el camino, y concentrarme en el tipo de busqueda que quiero realizar. 

----

Email lookup
file lookup
excel lookup
doc lookup
