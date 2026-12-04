%AppData%\obsidian\Cache

=LET(
a,A1:INDEX(A:A,COUNTA(A:A)),
b,B1:INDEX(B:B,COUNTA(B:B)),
c,C1:INDEX(C:C,COUNTA(b:b)),
norm,UPPER(TRIM(SUBSTITUTE(a,".",""))),
XLOOKUP(norm,b,c,"")
)