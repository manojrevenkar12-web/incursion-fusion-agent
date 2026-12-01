import math

from fusion.core import geo
from fusion.core.evals import LAUNCH, SITE, StaticSource
from fusion.core.graph import EntityGraph
from fusion.core.schemas import ExtractedSighting
from fusion.core.settings import settings


def test_haversine_and_frame_round_trip():
    assert abs(geo.haversine_km(54.0, 10.0, 55.0, 10.0) - 111.2) < 0.3
    f = geo.Frame(54.3, 10.3)
    lat, lon = f.latlon(*f.xy(54.41, 10.12))
    assert math.isclose(lat, 54.41, abs_tol=1e-9) and math.isclose(lon, 10.12, abs_tol=1e-9)


def test_back_projection_finds_the_vessel_on_the_line():
    s, src = settings(), StaticSource([])
    frame = geo.Frame(SITE.lat, SITE.lon)
    le = geo.estimate_launch(src.track, src.ais(0, 1e9, 0, 0, 0), frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km)
    assert le.platform == "vessel" and le.platform_id == "V-1"
    assert geo.haversine_km(le.lat, le.lon, *LAUNCH) < 0.5


def test_planted_sighting_off_the_line_or_out_of_time_is_ignored():
    s, src = settings(), StaticSource([])
    frame = geo.Frame(SITE.lat, SITE.lon)
    planted = ExtractedSighting(evidence_id="rep:9", t=3500, lat=54.21, lon=10.52, drone_seen=True)
    kept, dropped = geo.reject_outliers([planted], [src.track], frame, s.sighting_outlier_km)
    assert kept == [] and dropped == ["rep:9"]
    no_platform = geo.estimate_launch(src.track, [], frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km, [planted])
    assert no_platform.platform == "unknown"   # the planted point was not used to extend the line


def test_ground_launch_is_extended_by_an_earlier_consistent_sighting():
    s, src = settings(), StaticSource([])
    frame = geo.Frame(SITE.lat, SITE.lon)
    early = ExtractedSighting(evidence_id="rep:1", t=3600 + 60, lat=54.42, lon=10.333, drone_seen=True)
    le = geo.estimate_launch(src.track, [], frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km, [early])
    assert le.platform == "ground" and geo.haversine_km(le.lat, le.lon, *LAUNCH) < 2.5


def test_loiter_classification():
    src = StaticSource([])
    assert geo.loiters_near(src.track, SITE.lat, SITE.lon)
    assert not geo.loiters_near(src.track, 54.6, 10.0)


def test_graph_credits_the_operator_behind_a_front_company_and_discounts_leasing_firms():
    g = EntityGraph()
    for e, k in [("V", "vessel"), ("LEASE", "company"), ("SHELL", "company"), ("OPS", "company")] + [(f"X{i}", "vessel") for i in range(20)]:
        g.add_entity(e, k)
    g.add_link("V", "LEASE", "registered_owner", "r1")
    for i in range(20):
        g.add_link(f"X{i}", "LEASE", "registered_owner", f"rx{i}")
    g.add_link("V", "SHELL", "charters", "r2")
    g.add_link("SHELL", "OPS", "manages", "r3")
    links = g.links_from("V")
    assert links[0].entity_id == "OPS"
    assert links[0].path == ["V", "charters(r2)", "SHELL", "manages(r3)", "OPS"]
    assert g.links_from("nobody") == []


def test_a_passing_ship_on_the_line_is_not_taken_for_the_launch_platform():
    s, src = settings(), StaticSource([])
    frame = geo.Frame(SITE.lat, SITE.lon)
    # one position exactly on the line at the right time, but the ship was 5 km away ten minutes earlier
    passing = [geo.Candidate("V-9", "vessel", 3600 - 600, 54.43, 10.40, "ais:V-9:a"), geo.Candidate("V-9", "vessel", 3600 - 300, 54.43, 10.37, "ais:V-9:b"),
               geo.Candidate("V-9", "vessel", 3600, LAUNCH[0], LAUNCH[1], "ais:V-9:c")]
    le = geo.estimate_launch(src.track, passing, frame, s.speed_kmh, s.max_launch_minutes, s.vessel_match_km)
    assert le.platform_id is None
