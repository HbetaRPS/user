PONCHADOR — GASPAR / C-ROOT MASTER

Comandos:
  py ponchador.py in
  py ponchador.py out
  py ponchador.py check
  py ponchador.py overtime HH:MM
  py ponchador.py autoclose --hora 13:00
  py ponchador.py autoclose --hora 17:00
  py ponchador.py status

REGLAS:
- master in y master out son MANUALES.
- Windows Events son AUTOMATICOS y se almacenan aparte.
- master check usa Events como referencia para recuperar un IN olvidado.
- Un OUT olvidado puede recuperarse mediante Windows Events.
- master overtime es un OVERRIDE ABSOLUTO.
- autoclose es solamente safety net.
- Horario: 07:30–12:00 y 12:30–16:30.
- Ventanas de check: AM 07:30–09:00; PM 12:30–13:30.

COMPATIBILIDAD GASPAR:
- CLI no interactiva.
- Códigos de salida estándar.
- Mensajes con etiquetas [OK], [CHECK], [EVENTS], [OVERTIME], [AUTOCLOSE].
- No cambia el working directory del launcher.
