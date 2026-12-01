"""Host side: turn one Cast into the job.json the image reads. The schema is checked from both ends by tests/test_image_run.py."""
from ldeo_ix_octave.config import time_vector

SCHEMA = 1


def job_for(cruise, cast, from_step: int = 1) -> dict:
    fields = {
        "cast_name": cast.name,
        "ladcp_station": cast.station,
        "ladcp_cast": cast.station,
        "ladcpdo": cast.ladcp_down,
        "ladcpup": cast.ladcp_up,
        "nav": cast.nav,
        "lat": cast.lat,
        "lon": cast.lon,
        "time_start": time_vector(cast.start),
        "time_end": time_vector(cast.end),
        "extra_params": dict(cast.extra),
    }
    for key, value in cast.ctd_fields.items():
        fields[f"ctd_{key}"] = value
    for key, value in cast.nav_fields.items():
        fields[f"nav_{key}"] = value
    ctd = {"hex": cast.ctd_hex, "xmlcon": cast.ctd_xmlcon} if cast.ctd_hex else {"cnv": cast.ctd_cnv}
    if cast.sadcp_contour_dir:
        sadcp = {"contour_dir": cast.sadcp_contour_dir}
    elif cast.sadcp_mat:
        sadcp = {"mat": cast.sadcp_mat}
    else:
        sadcp = None
    return {"schema": SCHEMA, "cruise": cruise.cruise, "station": cast.station, "from_step": from_step,
            "fields": fields, "ctd": ctd, "sadcp": sadcp}
