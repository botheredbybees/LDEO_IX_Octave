from pathlib import Path

from ldeo_ix_octave.config import parse_cruise
from ldeo_ix_octave.jobspec import job_for

DOC = {
    "cruise": "X", "root": "data",
    "defaults": {"ctd": {"header_lines": 0, "fields_per_line": 4, "time_field": 1, "pressure_field": 2, "temperature_field": 3, "salinity_field": 4, "badvals": -9.99e-29},
                 "nav": {"time_field": 1, "lat_field": 2, "lon_field": 3, "header_lines": 0, "fields_per_line": 3}},
    "casts": [{"station": 4, "name": "c4", "ladcp": {"down": "ladcp/d.000", "up": "ladcp/u.000"},
               "ctd": {"hex": "ctd/4.hex", "xmlcon": "ctd/4.XMLCON"}, "nav": "nav/4.tab",
               "sadcp": {"contour_dir": "codas/contour"},
               "time": {"start": "2026-06-17T01:10:00Z", "end": "2026-06-17T01:55:30.5Z"},
               "position": {"lat": -63.5, "lon": 141.2}, "extra": {"zbottom": 646, "ctdmaxlag": 300}}],
}


def test_the_job_carries_every_setting():
    cruise = parse_cruise(DOC, Path("/tmp"))
    job = job_for(cruise, cruise.casts[0], from_step=3)
    assert job["schema"] == 1 and job["from_step"] == 3 and job["station"] == 4 and job["cruise"] == "X"
    f = job["fields"]
    assert f["cast_name"] == "c4" and f["ladcp_station"] == 4 and f["ladcp_cast"] == 4
    assert (f["ladcpdo"], f["ladcpup"], f["nav"]) == ("ladcp/d.000", "ladcp/u.000", "nav/4.tab")
    assert f["time_start"] == [2026, 6, 17, 1, 10, 0] and f["time_end"][-1] == 30.5
    assert f["ctd_pressure_field"] == 2 and f["nav_lat_field"] == 2 and f["extra_params"] == {"zbottom": 646.0, "ctdmaxlag": 300}
    assert job["ctd"] == {"hex": "ctd/4.hex", "xmlcon": "ctd/4.XMLCON"}
    assert job["sadcp"] == {"contour_dir": "codas/contour"}
    assert "drot" not in f
