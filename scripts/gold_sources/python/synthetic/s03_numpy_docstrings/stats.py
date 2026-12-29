"""Descriptive statistics documented in NumPy docstring style."""

from collections.abc import Sequence


def mean(values: Sequence[float]) -> float:
    """Arithmetic mean.

    Parameters
    ----------
    values : sequence of float
        The sample. Must not be empty.

    Returns
    -------
    float
        The sum of the values divided by their count.

    Raises
    ------
    ValueError
        If `values` is empty.

    Examples
    --------
    >>> mean([1, 2, 3, 4])
    2.5
    """
    if not values:
        raise ValueError("mean of empty sample")
    return sum(values) / len(values)


def variance(values: Sequence[float], ddof: int = 1) -> float:
    """Variance of a sample.

    Parameters
    ----------
    values : sequence of float
        The sample. Needs more than `ddof` values.
    ddof : int, optional
        Delta degrees of freedom. The divisor is ``len(values) - ddof``.
        The default of 1 gives the unbiased sample variance; use 0 for the
        population variance.

    Returns
    -------
    float
        The variance.
    """
    m = mean(values)
    return sum((v - m) ** 2 for v in values) / (len(values) - ddof)


def percentile(values: Sequence[float], q: float, *, method: str = "linear") -> float:
    """The q-th percentile of the data.

    Parameters
    ----------
    values : sequence of float
        The sample.
    q : float
        Percentile to compute, between 0 and 100 inclusive.
    method : {"linear", "lower", "higher", "nearest"}, optional
        How to pick a value when the percentile falls between two data
        points.

    Returns
    -------
    float
        The percentile.

    See Also
    --------
    median : The 50th percentile.
    """
    if not 0 <= q <= 100:
        raise ValueError("q must be between 0 and 100")
    data = sorted(values)
    position = (len(data) - 1) * q / 100
    low, high = int(position), min(int(position) + 1, len(data) - 1)
    if method == "lower":
        return data[low]
    if method == "higher":
        return data[high]
    if method == "nearest":
        return data[round(position)]
    return data[low] + (data[high] - data[low]) * (position - low)


def median(values: Sequence[float]) -> float:
    """Middle value of the data.

    Parameters
    ----------
    values : sequence of float
        The sample.

    Returns
    -------
    float
        The median, averaging the two middle values for an even count.
    """
    return percentile(values, 50)
