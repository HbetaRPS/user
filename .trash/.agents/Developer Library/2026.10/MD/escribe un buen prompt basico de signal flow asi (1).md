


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


-----

