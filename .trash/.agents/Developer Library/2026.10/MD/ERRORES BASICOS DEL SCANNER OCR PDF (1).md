

---
Agregar OCR - Detector Operating

OCR - Detector Operating
If read "OPERATING" anywhere, true, mark "OP" 
If read "OPERATING" anywhere, false,mark "MCM" 
column "|OPERATING VS MIDLAND|"



------- 
Agregar OCR - Detector SUMAC

if
CASO NUM contains "CV"
column "|TIPO DE TRIBUNAL|"
Sumac

if CASO NUM does not contain "CV" and
CASO NUM contains "M"
column "|TIPO DE TRIBUNAL|"
Municipal

if CASO NUM does not contain "CV" and does not contain "M"
column "|TIPO DE TRIBUNAL|"
Superior



-------- 


Al final del export, edicion del EXCEL final -CASO NUM final ouput Text Normalization - post processing - 1 and 2

Text Normalization

if  "xxx1nnnn"; 
"xxx1Lnnnn" OR "xxx1|nnnn" OR "xxx1Innnn" OR
"xxxL1nnnn" OR "xxx|1nnnn" OR "xxxI1nnnn"
true
normalize "xxxInnnn"
ex.
GAC1nnnn = GACInnnn
GAC1 = wrong
Convert to 
GACI = correct


-----

Al final del export, edicion del EXCEL final  -CASO NUM final ouput Text Normalization- post processing - C

Text Normalization



IF
not
CZ, or MZ 
 Normalize
 "Z" to "2"
 
 If
C22, or M22 
Normalize
"C22" TO "CZ2"

if
"xxxIz2nnn" or "xxxI2znnn"
Normalize TO
"xxxI2nnn"

-----


Al final del export, edicion del EXCEL final  -CASO NUM final ouput Text Normalization - post processing - O




IF not
"CO", "DO", "HO", "LO", "MO", "PO", "OR" "nOn" {O surrounded by numbers both sides}
Can Normalize O to best match, D, Q, or C
ex.
|HOCI201500044|
to
 |HCCI201500044| 
 
ex.
AO2018CV00068   
to
AD2018CV00068   


After completion


if 
"nOn" {O surrounded by numbers on both sides}
normalize to 
"0"

If 
"O" {O not surrounded by numbers on both sides}
Ignore, not alteration









_________









------------




INTERPRETA HDCI COMO HDC1

ESO EN TODOS LOS 

GACI = GAC1

UN ERROR QUE SE VE CONSISTENTE

VERIFICAR SI EN EFECTO NO EXISTEN CASOS

"XXX12025" SI ESTA RESPUESTA ES NEGATIVA

SE PUEDE CORREGIR LA CONVERSION POST OCR, PARA QUE EL EXCEL NORMALIZE LOS 

XXX1 A XXXI
VERIFICAR POR IGUAL SI NO EXISTEN

XXXL xxxl = y se puede normalizar al 100% 

DETECTA XXX12 o XXXl2 , o XXX|2 y lo normaliza como = XXXi2


|   |
|---|
|HCC1I201500019|
|HCC1201500019|
correcto
HCCI201500019

IIC1201400665

CORRECTO IICI201400665

B4C1201500542

CORRECTO 

B4CI201500542



---- 

Segundo error ocr
 luego de XXXX - sigue 2xxx 
 
 el 2 los esta convirtiendo a Z, verificar que no existan 
 XXXZ2, y se pueden normalizar las Z a 2
 
 -----
 Tercer error ocr
 

|HOCI201500044|
 |HCCI201500044| - correcto
 
 verificar que no convierte
 
C a O, O a C
O a 0,  0 a O
C a 0,  0 a C
   
   ---
 ESTA NORMALIZACION DEBE OCURRIR LUEGO DE QUE EL OCR COMPLETE SU ESCRITUA INICIAL DEL EXCEL, OSEA, UNA VEZ EL EXCEL ESTE 100% LISTO, DE ESTA FORMA NO ALTERAMOS EL OCR, NI LA GENERACION DE EL EXCEL, ESTO ES UNA FUNCION AL FINAL DE LA SECUENCIA. DE ESA FORMA LA NORMALIZACION DE ESTE PUEDE SER AFINADA INDEPENDIENTE DEL OCR Y DE EL EXCEL, TAMBIEN SE PUEDE APAGAR LA NORMALIZACION DE TEXTO Y NO AFECTARA EL OCR NI LA GENERACION DEL EXCEL. ESTO ES COMO UN PLUGIN DE NORMALIZACION ATTACHED, NO ES UNA EDICION DE LA ESTRUCTURA PREVIA
 
 
 
 
 ----- 
 
 
 Los arreglos para minilookup 
 
 Ademas de normalizacion de espacios y capitalizacion, hay que ponerle, eliminizacion de hyphens (-) y eliminacion de (0) 
 
 Asi
 
 Cuando sucede
 
 XXXX20200000016
 
 pueda normalizar tanto a 
 XXXX202016
  XXXX2016 - ( por estos casos, esta regla de los 0 debe ser bien definida, para que no provoque situaciones como esta, donde la fecha correcta era 2026 caso 16, y no 2016 caso en blanco ) 
 
 Tambien, hay que ponerle eliminacion de 0 
 
 
 
 -----
ERRORES INTERNOS DEL SISTEMA - MINILOOKUP VERIFY


| MERGE                                  |                 | CORRECTO-TRIBUNAL                               |
| -------------------------------------- | --------------- | ----------------------------------------------- |
| JICI2014-00683                         | MAL DOCUMENTADO | IICI201400683                                   |
| IICI20130069                           | FALTAB UN 0     | IICI201300069                                   |
| \|   \|<br>\|---\|<br>\|HDCI20170006\| | FALTAB UN 0     | HDCI201700006                                   |
| \|   \|<br>\|---\|<br>\|GACI20130680\| | FALTAB UN 0     | \|   \|<br>\|---\|<br>\|GACI201300680\|<br><br> |
