#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Un trabajo, dos equipos, y que nunca lo hagan los dos a la vez. Solo librería estándar.

Tengo robots que corren en un computador de la casa. Si ese equipo se apaga, los toma el portátil. El problema aparece
cuando se corta la red entre los dos: cada uno cree que el otro murió y ambos publican. Un latido no alcanza. Aquí el
derecho a trabajar es un permiso con vencimiento que vive en un tercer lugar (un servidor, una carpeta compartida):
quien no lo renueva, lo pierde.

    turno.py pedir   --archivo turno.db --equipo casa --vence 720
    turno.py correr  --archivo turno.db --equipo casa --vence 720 -- python3 mi_robot.py
    turno.py quien   --archivo turno.db

Cada cambio de dueño sube un número. El que recibe el trabajo puede guardar el último número que vio y rechazar uno menor:
así un equipo que despierta tarde no alcanza a escribir encima.
"""
import argparse
import contextlib
import json
import os
import signal
import sqlite3
import subprocess
import sys
import time


class Turno:
    def __init__(self, archivo, nombre="turno"):
        self.archivo, self.nombre = str(archivo), nombre
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS turnos (nombre TEXT PRIMARY KEY, equipo TEXT, vence REAL NOT NULL, numero INTEGER NOT NULL)")

    @contextlib.contextmanager
    def _db(self):
        db = sqlite3.connect(self.archivo, timeout=20, isolation_level=None)
        try:
            yield db
        finally:
            db.close()

    def pedir(self, equipo, segundos, ahora=None):
        """Pide o renueva. Devuelve el número del turno, o None si lo tiene otro y sigue vigente."""
        ahora = time.time() if ahora is None else ahora
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            f = db.execute("SELECT equipo, vence, numero FROM turnos WHERE nombre=?", (self.nombre,)).fetchone()
            if f and f[0] not in (None, equipo) and f[1] > ahora:
                db.execute("ROLLBACK")
                return None
            sigue = bool(f) and f[0] == equipo and f[1] > ahora
            numero = f[2] if sigue else (f[2] if f else 0) + 1
            db.execute("INSERT INTO turnos VALUES (?,?,?,?) ON CONFLICT(nombre) DO UPDATE SET equipo=excluded.equipo, "
                       "vence=excluded.vence, numero=excluded.numero", (self.nombre, equipo, ahora + segundos, numero))
            db.execute("COMMIT")
            return numero

    def soltar(self, equipo):
        with self._db() as db:
            return db.execute("UPDATE turnos SET equipo=NULL, vence=0 WHERE nombre=? AND equipo=?", (self.nombre, equipo)).rowcount == 1

    def quien(self, ahora=None):
        ahora = time.time() if ahora is None else ahora
        with self._db() as db:
            f = db.execute("SELECT equipo, vence, numero FROM turnos WHERE nombre=?", (self.nombre,)).fetchone()
        if not f or not f[0] or f[1] <= ahora:
            return None
        return {"equipo": f[0], "le_quedan": round(f[1] - ahora), "numero": f[2]}


def correr(turno, equipo, segundos, orden, cada=None):
    """Corre la orden mientras el turno sea de este equipo. Si lo pierde, la detiene. Sale 75 si nunca lo tuvo."""
    numero = turno.pedir(equipo, segundos)
    if numero is None:
        return 75
    cada = cada or max(0.2, segundos / 3)
    p = subprocess.Popen(orden, env={**os.environ, "TURNO_NUMERO": str(numero)}, start_new_session=True)
    vence = time.monotonic() + segundos
    try:
        while True:
            try:
                return p.wait(timeout=cada)
            except subprocess.TimeoutExpired:
                pass
            try:
                propio = turno.pedir(equipo, segundos) == numero
                if propio:
                    vence = time.monotonic() + segundos
            except (sqlite3.Error, OSError):    # no se pudo preguntar: se sigue solo mientras el permiso esté vigente
                propio = time.monotonic() + cada < vence
            if not propio:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                return 76
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGTERM)
        turno.soltar(equipo)


def main(argv=None):
    a = argparse.ArgumentParser(description="Turno con vencimiento entre equipos")
    a.add_argument("que", choices=["pedir", "soltar", "quien", "correr"])
    a.add_argument("--archivo", required=True)
    a.add_argument("--nombre", default="turno")
    a.add_argument("--equipo", default=os.uname().nodename)
    a.add_argument("--vence", type=float, default=720, help="segundos que dura el permiso sin renovarse")
    argv = list(sys.argv[1:] if argv is None else argv)
    corte = argv.index("--") if "--" in argv else len(argv)
    o, orden = a.parse_args(argv[:corte]), argv[corte + 1:]
    t = Turno(o.archivo, o.nombre)
    if o.que == "pedir":
        n = t.pedir(o.equipo, o.vence)
        print(json.dumps({"mio": n is not None, "numero": n}))
        return 0 if n is not None else 75
    if o.que == "soltar":
        return 0 if t.soltar(o.equipo) else 1
    if o.que == "quien":
        print(json.dumps(t.quien(), ensure_ascii=False))
        return 0
    if not orden:
        a.error("falta la orden después de --")
    return correr(t, o.equipo, o.vence, orden)


if __name__ == "__main__":
    sys.exit(main())
