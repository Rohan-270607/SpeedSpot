"""OBVIOUSLY FAKE demo data (a made-up road in the Gulf of Guinea at 0,0). Not real. Never use for results."""
import score


def fake_osm():
    road = {"type": "way", "id": 1, "tags": {"highway": "trunk", "ref": "FAKE 1", "maxspeed": "80"},
            "geometry": [{"lat": 0.0, "lon": 0.0 + i * 0.002} for i in range(0, 51)]}
    road2 = {"type": "way", "id": 2, "tags": {"highway": "primary", "ref": "FAKE 1"},
             "geometry": [{"lat": 0.0, "lon": 0.1 + i * 0.002} for i in range(0, 51)]}

    def n(i, lon, lat, **tags):
        return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}
    els = [n(10, 0.020, 0.0005, amenity="school", name="FAKE school A"),
           n(11, 0.021, -0.0006, highway="bus_stop", name="FAKE bus stop A"),
           n(12, 0.060, 0.0004, amenity="marketplace", name="FAKE market B"),
           n(13, 0.0605, 0.0000, highway="crossing"),
           n(14, 0.140, 0.0005, amenity="hospital", name="FAKE hospital C"),
           n(15, 0.141, 0.0005, amenity="college", name="FAKE college C")]
    return {"meta": {"is_fake": True, "ref": "FAKE 1"}, "roads": {"elements": [road, road2]},
            "features": {"elements": els}}


def load_fake():
    return score.load_osm(fake_osm())
