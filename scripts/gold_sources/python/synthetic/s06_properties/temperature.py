"""A temperature value with unit conversion through properties."""


class Temperature:
    """A temperature, stored in kelvin.

    Args:
        kelvin: The starting value. Must not be negative.
    """

    ABSOLUTE_ZERO_C = -273.15

    def __init__(self, kelvin: float = 273.15) -> None:
        self.kelvin = kelvin

    @property
    def kelvin(self) -> float:
        """The value in kelvin."""
        return self._kelvin

    @kelvin.setter
    def kelvin(self, value: float) -> None:
        if value < 0:
            raise ValueError("temperature below absolute zero")
        self._kelvin = value

    @property
    def celsius(self) -> float:
        """The value in degrees Celsius. Setting it updates the kelvin value."""
        return self._kelvin + self.ABSOLUTE_ZERO_C

    @celsius.setter
    def celsius(self, value: float) -> None:
        self.kelvin = value - self.ABSOLUTE_ZERO_C

    @property
    def fahrenheit(self) -> float:
        """The value in degrees Fahrenheit (read-only)."""
        return self.celsius * 9 / 5 + 32

    @classmethod
    def from_celsius(cls, degrees: float) -> "Temperature":
        """Build a temperature from degrees Celsius."""
        return cls(degrees - cls.ABSOLUTE_ZERO_C)

    @classmethod
    def from_fahrenheit(cls, degrees: float) -> "Temperature":
        """Build a temperature from degrees Fahrenheit."""
        return cls.from_celsius((degrees - 32) * 5 / 9)

    @staticmethod
    def is_freezing(celsius: float) -> bool:
        """Whether water freezes at this many degrees Celsius (at sea level)."""
        return celsius <= 0

    def __repr__(self) -> str:
        return f"Temperature(kelvin={self._kelvin!r})"

    def __lt__(self, other: "Temperature") -> bool:
        return self._kelvin < other._kelvin
