# turno-entre-equipos

Un trabajo, dos equipos, y que nunca lo hagan los dos a la vez.

Tengo robots en un computador de la casa y un portátil que los cubre si ese equipo se apaga. La primera versión miraba un latido: si el otro callaba doce minutos, el portátil arrancaba. El problema sale cuando se corta la red y los dos siguen vivos, porque cada uno cree que el otro murió y ambos publican.

Aquí el derecho a trabajar es un permiso con vencimiento que vive en un tercer lugar. El que no lo renueva, lo pierde, y el que lo pierde se detiene.

```bash
# en cualquiera de los dos equipos; solo uno arranca
turno.py correr --archivo turno.db --equipo casa --vence 720 -- python3 mi_robot.py

# con el archivo en un servidor
ssh servidor turno.py pedir --archivo /var/lib/turno.db --equipo casa --vence 720 && python3 mi_robot.py

turno.py quien --archivo turno.db
{"equipo": "casa", "le_quedan": 655, "numero": 4}
```

`correr` renueva solo, detiene la orden si el turno pasa a otro equipo y lo suelta al terminar. Sale 75 si el turno era de otro y 76 si lo perdió en la mitad.

## El número

Cada cambio de dueño sube un número, y la orden lo recibe en `TURNO_NUMERO`. Quien guarda el resultado puede rechazar un número menor al último que vio. Eso cubre el caso del equipo que se suspende, despierta media hora después y sigue escribiendo como si nada.

## Límites

El archivo tiene que vivir en un disco local de quien lo atiende (un servidor por SSH, por ejemplo). SQLite sobre una carpeta de red no garantiza el bloqueo. El vencimiento se mide con el reloj de donde corre `turno.py`: por SSH es uno solo para todos.

## Pruebas

```bash
python3 -m unittest discover -s tests
```

Python 3.11 o más nuevo, sin instalar nada.

Lo escribo con Claude Code: yo defino qué tiene que pasar, lo pruebo y respondo por lo que publico. Licencia MIT.

*English: a time-bound lease with fencing tokens so two machines never run the same job at once. SQLite, stdlib only.*
