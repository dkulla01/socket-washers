import pytest

from socket_washers.sizes import Size, parse_metric, parse_sae


@pytest.mark.parametrize(
    "arg,text,mm",
    [("10", "10", 10.0), ("5.5", "5.5", 5.5), ("40", "40", 40.0)],
)
def test_parse_metric(arg, text, mm):
    assert parse_metric(arg) == Size(text, mm)


@pytest.mark.parametrize(
    "arg,text,mm",
    [
        ("3/8", "3/8", 9.525),
        ("1", "1", 25.4),  # whole inches, never millimetres
        ("2", "2", 50.8),
        ("1-1/16", "1 1/16", 26.9875),  # dash form, so no shell quoting needed
        ("1 1/16", "1 1/16", 26.9875),  # quoted space form
        ("7/8", "7/8", 22.225),
    ],
)
def test_parse_sae(arg, text, mm):
    size = parse_sae(arg)
    assert size.text == text
    assert size.mm == pytest.approx(mm, abs=1e-6)


# Sizes are bare numbers: units, and the inch mark, are rejected
@pytest.mark.parametrize(
    "bad", ["", "abc", "0", "-3", "1/0", "3/8mm", "10mm", "10 mm", "10MM"]
)
def test_parse_metric_rejects(bad):
    with pytest.raises(ValueError):
        parse_metric(bad)


@pytest.mark.parametrize(
    "bad",
    ["", "abc", "0", "1/0", "1--1/2", "3.5/8", '1"', '3/8"', '1-1/16"', "1in", "10mm"],
)
def test_parse_sae_rejects(bad):
    with pytest.raises(ValueError):
        parse_sae(bad)
