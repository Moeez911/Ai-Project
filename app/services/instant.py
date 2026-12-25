"""Instant tools: sums and unit conversions (Member B).

What people type is never run as code. We read it one piece at a time and only
understand numbers, + - * / ^ % and brackets.
"""
import re
from fractions import Fraction

MAX_BITS = 2000  # stops sums such as 9^9^9^9, whose answer would fill the memory

_PIECE = re.compile(r"\s*(\d[\d,]*\.?\d*|\.\d+|\*\*|sqrt|of|[+\-*/^%()])")
_UNITS = re.compile(r"(?:convert\s+)?(-?[\d,]*\.?\d+)\s*([a-z°/ ]+?)\s+(?:in|to|into|=)\s+([a-z°/ ]+)")

# Each group measures one thing. The number says how many metres, grams... one of it is.
UNITS = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344},
    "weight": {"mg": 0.001, "g": 1, "kg": 1000, "t": 1_000_000, "oz": 28.349523125, "lb": 453.59237, "tola": 11.6638038},
    "volume": {"ml": 0.001, "l": 1, "tsp": 0.00492892159375, "tbsp": 0.01478676478125, "cup": 0.2365882365,
               "gal": 3.785411784},
    "time": {"s": 1, "min": 60, "h": 3600, "day": 86400, "week": 604800, "year": 31557600},
    "speed": {"m/s": 1, "km/h": 1 / 3.6, "mph": 0.44704, "knot": 1852 / 3600},
    "area": {"m2": 1, "km2": 1_000_000, "acre": 4046.8564224, "hectare": 10_000, "sqft": 0.09290304, "marla": 25.29285264,
             "kanal": 505.8570528},
    "data": {"byte": 1, "kb": 1000, "mb": 1_000_000, "gb": 1_000_000_000, "tb": 1_000_000_000_000},
}
NAMES = {
    "millimeter": "mm", "centimeter": "cm", "meter": "m", "kilometer": "km", "inch": "in", "inches": "in",
    "foot": "ft", "feet": "ft", "yard": "yd", "mile": "mi", "milligram": "mg", "gram": "g", "kilogram": "kg", "kilo": "kg",
    "tonne": "t", "ton": "t", "ounce": "oz", "pound": "lb", "milliliter": "ml", "liter": "l", "teaspoon": "tsp",
    "tablespoon": "tbsp", "gallon": "gal", "second": "s", "sec": "s", "minute": "min", "hour": "h", "hr": "h",
    "kmh": "km/h", "kph": "km/h", "square meter": "m2", "square kilometer": "km2", "square foot": "sqft",
    "square feet": "sqft", "sq ft": "sqft", "kilobyte": "kb", "megabyte": "mb", "gigabyte": "gb", "terabyte": "tb",
    "celsius": "c", "°c": "c", "fahrenheit": "f", "°f": "f", "kelvin": "k",
}


def find_instant(query):
    """Return {"kind", "input", "result"} if the query is a sum or a conversion, else None."""
    text = " ".join((query or "").lower().split())
    return _convert(text) or _calculate(text)


# ---------- Sums ----------

def _calculate(text):
    text = text.rstrip("= ").replace("×", "*").replace("÷", "/").removeprefix("what is ")
    if re.fullmatch(r"[\d,.]*|9/11|24/7|(19|20)\d\d-\d+|\d+([-/])\d+\2\d+", text):
        return None  # only a number, or something like 9/11, 24/7, 2024-25 or 25/12/2026
    try:
        pieces = _split(text)
        if len(pieces) < 2 or not any(piece[0].isdigit() or piece[0] == "." for piece in pieces):
            return None
        reader = _Reader(pieces)
        value = reader.add()
        if reader.pieces:
            return None
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return {"kind": "sum", "input": " ".join(text.split()), "result": _show(value)}


def _split(text):
    pieces, spot = [], 0
    while spot < len(text):
        match = _PIECE.match(text, spot)
        if match is None:
            raise ValueError("not a sum")
        pieces.append(match[1].replace("**", "^"))
        spot = match.end()
    return pieces


class _Reader:
    """Work out a sum in the right order: brackets, powers, times and divide, then plus and minus."""

    def __init__(self, pieces):
        self.pieces = pieces

    def next_is(self, *wanted):
        return bool(self.pieces) and self.pieces[0] in wanted

    def take(self):
        if not self.pieces:
            raise ValueError("the sum stops too early")
        return self.pieces.pop(0)

    def add(self):
        value = self.multiply()
        while self.next_is("+", "-"):
            value = value + self.multiply() if self.take() == "+" else value - self.multiply()
        return _check(value)

    def multiply(self):
        value = self.minus()
        while self.next_is("*", "/", "of"):
            value = value / self.minus() if self.take() == "/" else value * self.minus()
        return _check(value)

    def minus(self):
        if self.next_is("-"):
            self.take()
            return -self.minus()
        return self.power()

    def power(self):
        value = self.number()
        while self.next_is("%"):
            self.take()
            value /= 100
        if self.next_is("^"):
            self.take()
            return _power(value, self.minus())
        return value

    def number(self):
        piece = self.take()
        if piece == "(":
            value = self.add()
            if self.take() != ")":
                raise ValueError("a bracket is missing")
            return value
        if piece == "sqrt":
            value = self.number()
            if value < 0:
                raise ValueError("no root of a number below zero")
            return Fraction(float(value) ** 0.5)
        return Fraction(piece.replace(",", ""))  # anything that is not a number raises ValueError


def _power(value, times):
    if times.denominator != 1:
        if value < 0:
            raise ValueError("no root of a number below zero")
        return Fraction(float(value) ** float(times))
    size = max(value.numerator.bit_length(), value.denominator.bit_length())
    if size * abs(times) > MAX_BITS:
        raise OverflowError
    return value ** int(times)


def _check(value):
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 2 * MAX_BITS:
        raise OverflowError
    return value


def _show(value):
    """Write a number the way people do: 1,234.5"""
    if value.denominator == 1 and abs(value) < 10**21:
        return f"{int(value):,}"
    number = float(value)
    if number == 0 or 1e-6 <= abs(number) < 1e15:
        text = f"{number:,.6f}" if abs(number) >= 1 else f"{number:.10f}"
        return text.rstrip("0").rstrip(".")
    return f"{number:.6g}"


# ---------- Units ----------

def _convert(text):
    match = _UNITS.fullmatch(text.rstrip("? "))
    if match is None:
        return None
    amount, start, end = float(match[1].replace(",", "")), _unit(match[2]), _unit(match[3])
    if {start, end} <= {"c", "f", "k"}:
        result = _temperature(amount, start, end)
    else:
        sizes = next((sizes for sizes in UNITS.values() if start in sizes and end in sizes), None)
        if sizes is None:
            return None
        result = amount * sizes[start] / sizes[end]
    signs = {"c": "°C", "f": "°F", "k": "K"}
    shown = [f"{_show(Fraction(number))} {signs.get(unit, unit)}" for number, unit in ((amount, start), (result, end))]
    return {"kind": "unit", "input": shown[0], "result": shown[1]}


def _unit(name):
    """Return the short name: "kilometres" is km."""
    name = name.strip().replace("metre", "meter").replace("litre", "liter")
    for word in (name, name.removesuffix("s"), name.removesuffix("es")):
        if word in NAMES:
            return NAMES[word]
        if word in ("c", "f", "k") or any(word in sizes for sizes in UNITS.values()):
            return word
    return name


def _temperature(amount, start, end):
    celsius = {"c": amount, "f": (amount - 32) * 5 / 9, "k": amount - 273.15}[start]
    return round({"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[end], 6)
