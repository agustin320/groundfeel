"""Pruebas de la 1.7.1: efectos continuos en vuelo (modo auto) y reconexión cuando una escritura USB no llega.

Las corre pruebas.py al final, con sus helpers (caso, correr, BASE, CFG) por parámetro.
"""
from __future__ import annotations

import copy
from collections.abc import Callable

CRUCERO = {"SIM ON GROUND": 0, "AIRSPEED INDICATED": 250, "GROUND VELOCITY": 450, "TURB ENG N1:1": 85,
           "TURB ENG N1:2": 85, "GENERAL ENG COMBUSTION:1": 1, "GENERAL ENG COMBUSTION:2": 1, "GEAR CENTER POSITION": 0}


def correr_todo(caso: Callable, correr: Callable, BASE: dict, CFG: dict) -> None:
    _crucero_se_calla(caso, correr, CFG)
    _cambio_de_empuje_despierta(caso, correr, CFG)
    _tierra_no_cambia(caso, correr, CFG)
    _modos(caso, correr, CFG)
    _eventos_siguen(caso, correr, CFG)
    _escritura_usb_fallida(caso)


def _cfg(CFG: dict, modo: str | None = None) -> dict:
    c = copy.deepcopy(CFG)
    if modo:
        c["auto_continuos"]["modo"] = modo
    return c


def _crucero_se_calla(caso: Callable, correr: Callable, CFG: dict) -> None:
    """En crucero estable el zumbido del motor se desvanece solo: al principio se siente y después no vibra nada."""
    from efectos import Efectos
    ef = Efectos(_cfg(CFG))
    _, al_principio, _ = correr(CRUCERO, 2.0, ef)
    correr(CRUCERO, 45.0, ef)
    mx, despues, _ = correr(CRUCERO, 2.0, ef)
    caso("crucero estable se calla", al_principio["throttle_1"] > 0 and despues["throttle_1"] == 0
         and despues["throttle_2"] == 0 and mx["motores"] == 0,
         f"throttle al principio {al_principio['throttle_1']:.0f} / después de 47 s {despues['throttle_1']:.0f}")


def _cambio_de_empuje_despierta(caso: Callable, correr: Callable, CFG: dict) -> None:
    """Un cambio de empuje (la reducción del descenso, un go-around) lo vuelve a despertar en el acto."""
    from efectos import Efectos
    ef = Efectos(_cfg(CFG))
    correr(CRUCERO, 47.0, ef)
    _, s, _ = correr(dict(CRUCERO, **{"TURB ENG N1:1": 97, "TURB ENG N1:2": 97}), 1.0, ef)
    caso("cambio de empuje lo despierta", s["throttle_1"] > 0, f"throttle con N1 97 {s['throttle_1']:.0f}")


def _tierra_no_cambia(caso: Callable, correr: Callable, CFG: dict) -> None:
    """En tierra no se aplica: el motor en ralentí se sigue sintiendo aunque pase un minuto quieto."""
    from efectos import Efectos
    ef = Efectos(_cfg(CFG))
    correr({}, 60.0, ef)
    _, s, _ = correr({}, 2.0, ef)
    caso("en tierra sigue igual", s["throttle_1"] > 0, f"throttle en ralentí tras 1 min {s['throttle_1']:.0f}")


def _modos(caso: Callable, correr: Callable, CFG: dict) -> None:
    """'siempre' = como hasta la 1.7.0; 'nunca' = sin zumbido de motor en vuelo desde el primer segundo."""
    from efectos import Efectos
    ef = Efectos(_cfg(CFG, "siempre"))
    correr(CRUCERO, 47.0, ef)
    _, siempre, _ = correr(CRUCERO, 2.0, ef)
    _, nunca, _ = correr(CRUCERO, 2.0, Efectos(_cfg(CFG, "nunca")))
    caso("modos siempre / nunca", siempre["throttle_1"] > 0 and nunca["throttle_1"] == 0,
         f"siempre {siempre['throttle_1']:.0f} / nunca {nunca['throttle_1']:.0f}")


def _eventos_siguen(caso: Callable, correr: Callable, CFG: dict) -> None:
    """Con el zumbido ya callado, un aviso (sobrevelocidad) se sigue sintiendo."""
    from efectos import Efectos
    ef = Efectos(_cfg(CFG))
    correr(CRUCERO, 47.0, ef)
    mx, s, _ = correr(dict(CRUCERO, **{"AIRSPEED BARBER POLE": 240}), 2.0, ef)
    caso("los avisos no se callan", mx["sobrevelocidad"] > 0 and s["throttle_1"] > 0,
         f"sobrevelocidad {mx['sobrevelocidad']:.2f} / throttle {s['throttle_1']:.0f}")


class _DispositivoMuerto:
    """Como el handle viejo después de un flasheo de firmware: write devuelve -1 sin lanzar nada."""

    def __init__(self) -> None:
        self.escrituras = 0

    def write(self, _buf: list[int]) -> int:
        self.escrituras += 1
        return -1

    def close(self) -> None:
        pass


def _escritura_usb_fallida(caso: Callable) -> None:
    """Una escritura que no llega (write = -1) saca al dispositivo para que el lazo lo reabra a los 10 s."""
    from motor_vibracion import Vibracion
    from motores import DISPOSITIVOS, Motor
    m = Motor.__new__(Motor)
    cfg = DISPOSITIVOS["throttle"]
    m.nombre, m.pieza, m.indices, m.largo, m.ultimo = "throttle", cfg["pieza"], cfg["motores"], 64, {}
    import threading
    m.lock, m.dev = threading.Lock(), _DispositivoMuerto()
    v = Vibracion(silencio=True)
    v._motores = {"throttle": m}
    ultimo = {"joystick": -1, "throttle_1": -1, "throttle_2": -1}
    v._escribir({"joystick": 0, "throttle_1": 50, "throttle_2": 0}, ultimo)
    caso("escritura USB fallida -> se reabre", "throttle" not in v._motores and ultimo["throttle_1"] == -1
         and not m.ultimo, f"motores abiertos {sorted(v._motores)}, último {ultimo['throttle_1']}")
