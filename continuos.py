"""Efectos continuos en vuelo (modo "auto"): el zumbido del motor se calla solo cuando el empuje lleva un rato quieto.

Reason: una vibración constante deja de sentirse (el tacto se acostumbra) y tapa los avisos que sí importan; en un
avión real las palancas tampoco vibran en crucero. Por eso, en el aire, el zumbido de cada palanca se desvanece cuando
su N1 no cambia y vuelve en el acto con un cambio de empuje (la reducción del descenso, un go-around). En tierra no se
aplica, y los efectos de evento (toque, tren, spoilers, turbulencia, sobrevelocidad...) nunca pasan por acá.

Modos (config "auto_continuos.modo"): "auto" (de fábrica), "siempre" (como hasta la 1.7.0) o "nunca" (sin zumbido de
motor en vuelo).
"""
from __future__ import annotations

MODOS = ("auto", "siempre", "nunca")


class Continuos:
    def __init__(self) -> None:
        self.ref: dict[int, float] = {}
        self.t_cambio: dict[int, float] = {}

    def factor(self, palanca: int, n1: float, en_tierra: bool, t: float, cfg: dict) -> float:
        """0..1 por el que se multiplica el zumbido de la palanca (1 = sin tocar)."""
        modo = cfg.get("modo", "auto")
        if en_tierra or modo == "siempre" or modo not in MODOS:
            self.ref.pop(palanca, None)
            return 1.0
        if modo == "nunca":
            return 0.0
        if palanca not in self.ref or abs(n1 - self.ref[palanca]) > cfg.get("umbral_n1", 3.0):
            self.ref[palanca], self.t_cambio[palanca] = n1, t
            return 1.0
        quieto = t - self.t_cambio[palanca] - cfg.get("estable_s", 15.0)
        if quieto <= 0:
            return 1.0
        return max(0.0, 1.0 - quieto / max(cfg.get("desvanecer_s", 20.0), 0.1))
