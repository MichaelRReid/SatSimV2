"""Space weather model: solar activity indices."""


class SpaceWeatherModel:
    def __init__(self):
        self._f107 = 150.0
        self._f107a = 150.0
        self._ap = 15.0

    @property
    def f107(self) -> float:
        return self._f107

    @f107.setter
    def f107(self, value: float) -> None:
        self._f107 = max(60.0, min(400.0, value))

    @property
    def f107a(self) -> float:
        return self._f107a

    @property
    def ap(self) -> float:
        return self._ap

    @ap.setter
    def ap(self, value: float) -> None:
        self._ap = max(0.0, min(400.0, value))

    def density_scale_factor(self) -> float:
        return 0.5 + (self._f107 / 300.0)
