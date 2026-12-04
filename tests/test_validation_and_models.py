"""Pure unit tests: input validation, rate decoding, ranking and dedupe helpers."""

import math

import pytest

import travel_mcp.server as server
from travel_mcp import validation
from travel_mcp.models import PlaceDetail, PlaceListItem, decode_rate
from travel_mcp.validation import InputError


@pytest.mark.parametrize(
    "lat,lon",
    [(91, 0), (-91, 0), (0, 181), (0, -181), (math.nan, 0), (0, math.inf)],
)
def test_lat_lon_rejects_out_of_range(lat, lon):
    with pytest.raises(InputError):
        validation.lat_lon(lat, lon)


def test_lat_lon_accepts_edges():
    validation.lat_lon(90, 180)
    validation.lat_lon(-90, -180)


@pytest.mark.parametrize("bad", ["../../../foo", "R1?x=1", "R1#f", "", "a" * 65, "R 1"])
def test_xid_rejects_path_tricks(bad):
    with pytest.raises(InputError):
        validation.xid(bad)


@pytest.mark.parametrize("good", ["R123456", "N8241060179", "W132513667", "Q11946661"])
def test_xid_accepts_real_ids(good):
    assert validation.xid(good) == good


@pytest.mark.parametrize("value,ok", [("en", True), ("ru", True), ("de", False), ("../x", False), ("EN", False)])
def test_lang_only_en_ru(value, ok):
    if ok:
        assert validation.lang(value) == value
    else:
        with pytest.raises(InputError):
            validation.lang(value)


def test_kinds_rejects_injection():
    validation.kinds("museums,historic_architecture")
    with pytest.raises(InputError):
        validation.kinds("museums&apikey=x")


def test_currency_amount_days():
    assert validation.currency(" usd ", "from") == "USD"
    for bad in ["US/D", "USDX", ""]:
        with pytest.raises(InputError):
            validation.currency(bad, "from")
    for bad in [0, -5, math.nan, 2e12]:
        with pytest.raises(InputError):
            validation.amount(bad)
    for bad in [0, 17, -1]:
        with pytest.raises(InputError):
            validation.forecast_days(bad)


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),
        (0, (0, False)),
        (3, (3, False)),
        (5, (1, True)),
        (6, (2, True)),
        (7, (3, True)),
        ("0", (0, False)),
        ("2", (2, False)),
        ("1h", (1, True)),
        ("3h", (3, True)),
        ("x", None),
    ],
)
def test_decode_rate(raw, expected):
    assert decode_rate(raw) == expected


def test_place_models_expose_decoded_rating_not_raw_code():
    dumped = PlaceListItem(xid="N1", name="A", rate=7).model_dump(exclude_none=True)
    assert dumped["popularity"] == 3 and dumped["cultural_heritage"] is True
    assert "rate" not in dumped
    detail = PlaceDetail(xid="N1", name="B", rate="2h")
    assert (detail.popularity, detail.cultural_heritage) == (2, True)
    assert "Popularity: 2/3 · cultural heritage" in detail.summary


def _item(xid, name, rate, dist, lat=41.0, lon=2.0):
    return PlaceListItem.model_validate(
        {"xid": xid, "name": name, "rate": rate, "dist": dist, "point": {"lat": lat, "lon": lon}}
    )


def test_ranking_popularity_first_then_heritage_then_distance():
    places = [
        _item("a", "Heritage pop1", 5, 10, lat=41.00),
        _item("b", "Plain pop3 far", 3, 900, lat=41.01),
        _item("c", "Heritage pop3 far", 7, 800, lat=41.02),
        _item("d", "Plain pop3 near", 3, 100, lat=41.03),
        _item("e", "", 7, 1, lat=41.04),  # unnamed: dropped
    ]
    names = [p.name for p in server._top_places(places, 10)]
    assert names == ["Heritage pop3 far", "Plain pop3 near", "Plain pop3 far", "Heritage pop1"]


def test_dedupe_same_name_nearby_only():
    places = [
        _item("Q1", "Sagrada Família", 7, 10, lat=41.4036, lon=2.1744),
        _item("N1", "Sagrada Família", 3, 20, lat=41.4038, lon=2.1746),  # ~25 m away: duplicate
        _item("N2", "Sagrada Família", 3, 30, lat=40.0, lon=2.0),  # far away: kept
    ]
    assert [p.xid for p in server._dedupe(places)] == ["Q1", "N2"]
