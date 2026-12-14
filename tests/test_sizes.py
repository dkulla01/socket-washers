import pytest

from socket_washers.sizes import Size, parse_metric, parse_sae


@pytest.mark.parametrize(
    "text,label,mm",
    [("10", "10", 10.0), ("5.5", "5.5", 5.5), ("40", "40", 40.0)],
)
def test_parse_metric(text, label, mm):
    assert parse_metric(text) == Size(label, mm)


@pytest.mark.parametrize(
    "text,label,mm",
    [
        ("3/8", "3/8", 9.525),
        ("1", "1", 25.4),  # whole inches, never millimetres
        ("2", "2", 50.8),
        ("1-1/16", "1 1/16", 26.9875),  # dash form, so no shell quoting needed
        ("1 1/16", "1 1/16", 26.9875),  # quoted space form
        ("7/8", "7/8", 22.225),
    ],
)
def test_parse_sae(text, label, mm):
    size = parse_sae(text)
    assert size.label == label
    assert size.mm == pytest.approx(mm, abs=1e-6)


@pytest.mark.parametrize("bad", ["", "abc", "0", "-3", "1/0", "3/8mm"])
def test_parse_metric_rejects(bad):
    with pytest.raises(ValueError):
        parse_metric(bad)


@pytest.mark.parametrize("bad", ["", "abc", "0", "1/0", "1--1/2", "3.5/8"])
def test_parse_sae_rejects(bad):
    with pytest.raises(ValueError):
        parse_sae(bad)
