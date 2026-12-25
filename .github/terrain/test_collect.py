"""Run before every collection: the count reader on real wording from resort pages (Nov 2026)."""
import datetime as dt
import json
import os
import unittest
from unittest import mock

import collect

REAL_GET = collect.get     # some tests replace collect.get for good


class Counts(unittest.TestCase):
    CASES = [
        ("5 of 12 lifts Open 17 of 139 trails Open Legend", [5, 12], [17, 139]),            # Banff Sunshine
        ("Grooming 0 /145 Trails Open 0 /10 Lifts Open 0 Groomed", [0, 10], [0, 145]),       # Panorama
        ("Lifts Open 0 of 8 Lifts Trails Open 0 of 44 Trails", [0, 8], [0, 44]),            # Gunstock
        ("Open Lifts 0/7 Open Trails 0/62 Night Trails 0", [0, 7], [0, 62]),                # Cranmore
        ("Trails Open 11 / 109 2 Easiest 0 Most Difficult Lifts Open 2 / 12 No", [2, 12], [11, 109]),  # Sun Valley
        ("0 /14 Bike Trails Open Details 1 /5 Lifts Open Details", [1, 5], None),           # Bryce (bike trails aren't ski runs)
        ("Lifts Open 2 /7 Trails Primary 3 /62", [2, 7], None),                             # Granite Peak
        ("2 TRAILS OPEN | 2/5 LIFTS OPEN | 2 GROOMED", [2, 5], None),                       # Black Mountain NH
        ("Lifts Open 3 / 3 Trails Open 16 / 20 Hot News", [3, 3], [16, 20]),                # Martock
    ]

    def test_pages(self):
        for text, lifts, trails in self.CASES:
            self.assertEqual((lifts, trails), collect.read_counts(text), text)

    def test_nonsense_is_refused(self):
        self.assertEqual((None, None), collect.read_counts("Lifts Open 9 of 4 and 2026 of 2027 runs open"))

    def test_ski_day_starts_at_4am_local(self):
        late = dt.datetime(2026, 11, 30, 4, 30, tzinfo=dt.timezone.utc)      # 23:30 in Vermont on the 29th
        self.assertEqual("2026-11-29", collect.local_day(late, -72.7))


class Boyne(unittest.TestCase):
    def test_report(self):
        text = ("| Loon Mountain | Mountain Report | Updated At: 11/27/2026 3:09:54 PM | LoonMtn.com/Mountain-Report | 0 | / 73 "
                "| Trails | 0 | / 14 | Lifts | 0 | / 403 | Acres | 0 | Parks |")
        lifts, trails, at = collect.boyne_read(text)
        self.assertEqual(([0, 14], [0, 73]), (lifts, trails))
        self.assertEqual(dt.datetime(2026, 11, 27, 20, 9), at)

    def test_sunday_river(self):
        text = ("| Sunday River Printable Report | Snow Report for Sunday, November 1 2020 as of 02:59:32 | Variable "
                "Conditions | Open Trails | 3 | TRAILS OF 139 | OPEN LIFTS | 1 | LIFTS OF 19 | BASE DEPTH |")
        lifts, trails, at = collect.boyne_read(text)
        self.assertEqual(([1, 19], [3, 139]), (lifts, trails))
        self.assertEqual(dt.datetime(2020, 11, 1, 21), at)       # an old report keeps its own day


    def test_lift_list(self):
        # Sugarloaf's report, cut down: four lifts under Lift Schedule, one open.
        page = ('<h3>Lift Schedule</h3> <div class="runList"> <ul> '
                '<li> <img src="/images/faxreport/sugarloaf/icon-closed.png" alt="Closed" class="icon" /> Moose-calator</li> '
                '<li> <img src="/images/FaxReport/sugarloaf/Icon-open.png" alt="Open" class="icon" /> Sawduster</li> '
                '<li> <img src="/images/faxreport/sugarloaf/status-standby.svg" alt="Hold" class="icon" /> Snubber</li> '
                '<li> <img src="/images/FaxReport/fax-closed.gif" alt="" /> Skidway</li> </ul></div> '
                '<h3>Trails</h3><ul><li> <img src="/images/x/icon-open.png" /> A trail</li></ul>')
        self.assertEqual([1, 4], collect.boyne_lift_list(page))
        self.assertIsNone(collect.boyne_lift_list("<h3>Other</h3>"))


class OpenLifts(unittest.TestCase):
    def test_cannon(self):
        page = "<div>5” SNOWFALL TO DATE</div><div>0</div><div>OPEN TRAILS</div><div>2</div><div>OPEN LIFTS</div>"
        collect.get = lambda url: page
        out = collect.open_lifts({"url": "https://www.cannonmt.com/mountain-report", "lifts_total": 10})
        self.assertEqual([2, 10], out["lifts"])
        self.assertNotIn("trails", out)
        with self.assertRaises(ValueError):
            collect.open_lifts({"url": "x", "lifts_total": 1})


class Rows(unittest.TestCase):
    def test_lift_list(self):
        page = ("<h2>Lift Operations</h2><div>Olympic Express Quad</div><div>Open</div><div>Peak Quad</div><div>Closed</div>"
                "<div>Magic Carpet</div><div>On Hold</div><h2>Run Status</h2><div>Paradise</div><div>Open</div>")
        collect.get = lambda url: page
        out = collect.rows({"url": "u", "start": "Lift Operations", "end": "Run Status",
                            "row": r"\|\s*([^|]+?)\s*\|\s*(Open|Closed|On Hold)(?=\s*\|)"})
        self.assertEqual([2, 3], out["lifts"])
        self.assertEqual(["Olympic Express Quad", "Magic Carpet"], out["openLifts"])

    def test_raw_html_and_names_over_two_cells(self):
        # Le Relais, cut down: the day status is only a class name.
        page = ('<table class="align-middle lifts-list"><tr><th>Remontées</th></tr>'
                '<tr><td class="lift-number"><span>A</span></td><td>Tapis bout&rsquo;chou</td>\n'
                '  <td align="center"><span class="element-status open"></span></td><td><span class="element-status close"></span></td></tr>'
                '<tr><td class="lift-number"><span>B</span></td><td>Téléski simple</td>'
                '<td align="center"><span class="element-status close"></span></td></tr></table><table><td>Piste</td></table>')
        collect.get = lambda url: page
        out = collect.rows({"url": "u", "raw": True, "start": 'class="align-middle lifts-list"', "end": "</table>",
                            "row": r'<td>([^<]+)</td>\s*<td[^>]*>\s*<span class="element-status (\w+)', "open": "open"})
        self.assertEqual([1, 2], out["lifts"])
        self.assertEqual(["Tapis bout’chou"], out["openLifts"])
        # Saint-Bruno: "A | Télésiège triple | Ouvert", in French, in two tables.
        collect.get = lambda url: ("<h3>Remontées</h3><td>A</td><td>Télésiège triple</td><td>Ouvert</td>"
                                   "<td>1 – Piste 10</td><td>Tapis de remontée</td><td>Fermé</td><h3>Pistes</h3>"
                                   "<td>12</td><td>La Passe</td><td>Facile</td><td>Fermé</td>"
                                   "<h3>Remontées</h3><td>D</td><td>Télésiège triple</td><td>Fermé</td><p>Adresse</p>")
        out = collect.rows({"url": "u", "start": r"\| Remontées \|", "open": "ouverte?|en attente",
                            "row": r"\|\s*([^|]+?\s*\|\s*(?:Télésiège|Téléski|Tapis)[^|]*?)\s*\|\s*(Ouvert|Fermé|En attente)(?=\s*\|)"})
        self.assertEqual([1, 3], out["lifts"])
        self.assertEqual(["A Télésiège triple"], out["openLifts"])

    def test_alta(self):
        page = ('x"liftStatus":{"lifts":[{"id":2,"name":"Sunnyside","open":true},{"id":5,"name":"Collins","open":false},'
                '{"id":7,"name":"Wildcat","open":false}],"x":1} y')
        collect.get = lambda url: page
        self.assertEqual([1, 3], collect.alta({"url": "u"})["lifts"])

    def test_trails_list_and_open_count(self):
        page = "<td>Coy Dog</td><td>Blue</td><td>Closed</td><td>MG</td><td>Glades</td><td>Black</td><td>Open</td><td>x</td>"
        collect.get = lambda url: page
        out = collect.rows({"url": "u", "start": r"\|", "what": "trails",
                            "row": r"\|\s*([^|]+?)\s*\|\s*(?:Green|Blue|Black)\s*\|\s*(Open|Closed)(?=\s*\|)"})
        self.assertEqual([1, 2], out["trails"])
        collect.get = lambda url: "<b>Runs Open</b> <b>0</b> <b>Lifts Open</b> <b>2</b>"
        self.assertEqual([2, 9], collect.open_lifts({"url": "u", "lifts_total": 9, "pattern": r"Lifts Open\s*(\d+)"})["lifts"])

    def test_no_pass_resorts(self):
        # The entries in sources.json, on cut-down pages (Dec 2026).
        import json
        import os
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        # The shared "Snow Report" template: "Lift Access | 0%" then "Name: | Status" pairs.
        collect.get = lambda url: ("<h3>Slope Access</h3><p>40%</p><p>Blue Chair:</p><p>Open</p><p>Red Chair:</p>"
                                   "<p>Closed</p><h3>Trail Access</h3><p>Hill:</p><p>Open</p>")
        out = collect.rows(src["perfect-north-slopes"])
        self.assertEqual([1, 2], out["lifts"])
        self.assertEqual(["Blue Chair"], out["openLifts"])
        # Timberline (Dec 23 2026 layout): name | status | type | hours; Heidi's carries a second cell "at Summit Pass";
        # "Scheduled to Operate" is a lift running today; the Snowcat isn't a lift; the report time dates the reading.
        collect.get = lambda url: ("<tr><td>Lifts</td><td>Status</td><td>Type</td><td>Operating Hours</td></tr>"
                                   "<tr><td>Bruno's</td><td>Scheduled to Operate</td><td>Double Chair</td><td>9:00am - 4:00pm</td></tr>"
                                   "<tr><td>Magic Mile</td><td>Storm Recovery</td><td>Quad Express</td><td>9:00am - 3:30pm</td></tr>"
                                   "<tr><td>Palmer Snowcat</td><td>Closed</td><td>Snowcat</td><td>Closed</td></tr>"
                                   "<tr><td>Heidi's</td><td>at Summit Pass</td><td>Closed</td><td>Conveyor</td>"
                                   "<td>9:00am - 4:00pm</td></tr><h3>Terrain Parks</h3><td>Status</td><td>Schoolyard</td><td>Open</td>"
                                   "<p>Last Updated:</p><p>Dec 21, 11:31am</p>")
        out = collect.rows(src["timberline"])
        self.assertEqual([1, 3], out["lifts"])
        self.assertEqual(["Bruno's"], out["openLifts"])
        # Mount Ashland: the uphill route after the chairs is open but isn't a lift.
        collect.get = lambda url: ("<h2>Lifts</h2><td>Chair Lift</td><td>Status</td><td>Lithia Triple Chair</td><td>Closed</td><td>Comer Triple Chair</td><td>Open</td>"
                                   "<td>Uphill Access</td><td>Open</td>")
        self.assertEqual([1, 2], collect.rows(src["mount-ashland"])["lifts"])

    def test_more_count_styles(self):
        self.assertEqual(([1, 6], [59, 95]), collect.read_counts("Lifts 1 /6 Trails 59 /95 Groomed 20 /95"))
        self.assertEqual(([0, 4], [0, 53]), collect.read_counts('0" BASE SNOW 0/53 TRAILS 0/4 LIFTS SNOW REPORT'))


class Rcr(unittest.TestCase):
    SET = "if (parent.document.getElementById('{0}')) {{parent.document.getElementById('{0}').innerHTML= {1};}}"

    def test_lift_elements_and_save_date(self):
        page = "".join(self.SET.format(k, v) for k, v in [
            ("liftOpenCountHeader", "'2'"),
            ("snowReportTH_SnowreportLiftsSaveDate", '"APRIL 23, 2026 | 10:05am "'),
            ("snowReportGoldStatus", '"GOLD CHAIR: OPEN | Closes at 4:00 pm "'),
            ("snowReportJellyBeanStatus", '"JELLY BEAN SURFACE LIFT: <span style=\'x\'>ON HOLD</span> "'),
            ("snowReportSilverStatus", '"SILVER CHAIR: CLOSED "'),
            ("snowReportTubeParkStatus", '"TUBE: OPEN"'),
            ("snowReportCrossCountryStatus", '"CLOSED"'),
            ("snowReportFaceTamarackStatus", '"TAMARACK RIDGECLOSED "'),
            ("snowReportRailParksStatusGroom", '" RAIL:  OPEN "')])
        collect.get = lambda url: page
        out = collect.rcr({"url": "u", "page": "p", "tz": -7})
        self.assertEqual([2, 3], out["lifts"])
        self.assertEqual(["Gold Chair", "Jelly Bean Surface Lift"], out["openLifts"])
        self.assertEqual("2026-04-23T17:05:00Z", out["reported"])
        self.assertEqual("p", out["url"])

    def test_day_count_and_date_only(self):
        page = (self.SET.format("resortLifts", "'<div class=\"element-label-lift\">Jour<div class=\"v\">3 / 9</div>"
                                "</div><div class=\"element-label-lift\">Soir<div class=\"v\">0 / 5</div>'")
                + self.SET.format("lastupdate", 'unescape("2026-11-11 9:38")'))
        collect.get = lambda url: page
        self.assertEqual([3, 9], collect.rcr({"url": "u", "tz": -5})["lifts"])
        self.assertEqual("2026-11-11T14:38:00Z", collect.rcr({"url": "u", "tz": -5})["reported"])
        now = dt.datetime(2026, 12, 3, 3, tzinfo=dt.timezone.utc)             # Dec 2, 8 pm Mountain
        dated = lambda d: self.SET.format("snowReportTH_SnowreportLiftsSaveDate", f'"{d}  "')  # noqa: E731
        self.assertEqual(now, collect.rcr_when(dated("Dec 2, 2026"), -7, now))
        self.assertEqual(dt.datetime(2026, 12, 1, 23, tzinfo=dt.timezone.utc),
                         collect.rcr_when(dated("Dec 1, 2026"), -7, now))


    def test_stoneham_day_table(self):
        table = ("<div class=\"snowreport-column-wrapper\"><div>Pistes ouvertes</div><div>12 / 43</div>"
                 "<div>Remont&eacute;es</div><div>3 / 6</div><div>A - L\\'Aliz&eacute;</div></div>")
        collect.get = lambda url: self.SET.format("conditionsDay", f"'{table}'")
        out = collect.rcr({"url": "u", "tz": -5})
        self.assertEqual([3, 6], out["lifts"])
        self.assertEqual([12, 43], out["trails"])


class JsonCounts(unittest.TestCase):
    def test_counts_feed(self):
        collect.get = lambda url: json.dumps({"liftsOpen": 4, "liftsTotal": 10, "trailsOpen": 12, "trailsTotal": 110,
                                               "snowData": {"base": 21}})
        out = collect.json_counts({"url": "u", "page": "p", "lifts_open": "liftsOpen", "lifts_total": "liftsTotal",
                                   "trails_open": "trailsOpen", "trails_total": "trailsTotal"})
        self.assertEqual(([4, 10], [12, 110], "p"), (out["lifts"], out["trails"], out["url"]))
        collect.get = lambda url: json.dumps({"liftsOpen": None, "liftsTotal": 10})
        self.assertRaises(ValueError, collect.json_counts, {"url": "u", "lifts_open": "liftsOpen",
                                                             "lifts_total": "liftsTotal"})

    def test_counts_lifts_only(self):
        collect.get = lambda url: "Lifts 2 of 6 lifts open Chairlift A Easiest 0 of 8 trails open Gentle Ben"
        self.assertEqual({"url": "u", "lifts": [2, 6]}, collect.counts({"url": "u", "what": "lifts"}))


class OwnWords(unittest.TestCase):
    def test_big_area(self):
        collect.get = lambda url: "<h2>Lifts (27 from 75 installations open)</h2>"
        src = {"url": "u", "lifts": r"Lifts \((\d+) from (\d+) installations"}
        with self.assertRaises(ValueError):
            collect.pattern(src)
        self.assertEqual([27, 75], collect.pattern(dict(src, max=90))["lifts"])

    def test_own_words(self):
        collect.get = lambda url: ("<div>Pistes</div><div>3/60</div><div>ouverts</div><div>T&eacute;l&eacute;si&egrave;ges"
                                   "</div><div>2/7</div><div>ouverts</div>")
        out = collect.pattern({"url": "u", "lifts": r"T\S+si\S+ges \| (\d+)/(\d+) \| ouverts",
                               "trails": r"Pistes \| (\d+)/(\d+) \| ouverts"})
        self.assertEqual(([2, 7], [3, 60]), (out["lifts"], out["trails"]))
        collect.get = lambda url: "<div>Pistes</div><div>3/60</div>"
        self.assertRaises(ValueError, collect.pattern, {"url": "u", "lifts": r"Remont\S+ \| (\d+)/(\d+)"})

    def test_discovery_report_time(self):
        # Dec 10 2026: Discovery's report still said 6 Dec; the counts reader gave it as today's 3 of 8 lifts. The
        # header's "3 | /8 | LIFTS OPEN" (number first) must not match; the report's own line and time must.
        collect.get = lambda url: (
            "<span>3</span><span>/8</span><span>LIFTS OPEN</span><span>12</span><span>TERRAIN OPEN</span>"
            "<p>Updated: December 6, 2026 at 7:22 am</p><div>Lifts Open</div><div>3</div><div>/8</div>"
            "<div>Trails Open</div><div>8</div>")
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        out = collect.pattern(src["discovery-ski-area"])
        self.assertEqual([3, 8], out["lifts"])
        self.assertEqual("2026-12-06T14:22:00Z", out["reported"])
        self.assertNotIn("trails", out)

    def test_loveland_and_elk_report_time(self):
        # Dec 10 2026 (step 11's rendered pages): Loveland's counts read number first ("4 | of 10 LIFTS"); Elk
        # Mountain's page still carried last March's report, whose time must be read so it isn't today's.
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        collect.get = lambda url: ("<h2>6:00 AM REPORT – December 10, 2026</h2><div>18\"</div><div>MID-MTN</div>"
                                   "<div>4</div><div>of 10 LIFTS</div><div>5</div><div>of 94 TRAILS</div>")
        out = collect.pattern(src["loveland"])
        self.assertEqual(([4, 10], [5, 94], "2026-12-10T13:00:00Z"), (out["lifts"], out["trails"], out["reported"]))
        collect.get = lambda url: ("<h3>Conditions Report</h3><p>Updated March 23, 2026 9:55 am</p>"
                                   "<dt>Total trails open</dt><dd>0 of 27</dd><dt>Total lifts open</dt><dd>0 of 7</dd>")
        out = collect.pattern(src["elk-mountain-ski-resort"])
        self.assertEqual(([0, 7], [0, 27], "2026-03-23T14:55:00Z"), (out["lifts"], out["trails"], out["reported"]))

    def test_sandia_lift_feed(self):
        # Dec 10 2026: Sandia's snow report loads its lift count from a JSON feed that carries escaped HTML.
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        collect.get = lambda url: ('{"html":"<dl class=\\"sf-metrics\\"><div data-metric=\\"lifts\\"><dt>Lifts open'
                                   '<\\/dt><dd>2 \\/ 4<\\/dd><\\/div><\\/dl>","expiresAt":1796913531}')
        self.assertEqual([2, 4], collect.pattern(src["sandia-peak-ski-area"])["lifts"])

    def test_sommets_day_column(self):
        # Dec 14 2026: Les Sommets pages give day then evening counts ("2 / 38 | 0 / 15 | Trail conditions"); read day.
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        collect.get = lambda url: ("<div>Closed</div><div>2 / 38</div><div>0 / 15</div><p>Trail conditions</p>"
                                   "<div>2 / 5</div><div>0 / 3</div><p>Lift status</p>")
        got = collect.pattern(src["ski-morin-heights"])
        self.assertEqual(([2, 5], [2, 38]), (got["lifts"], got["trails"]))

    def test_ober_slope_report(self):
        # Dec 14 2026: Ober's slope report is a small JSON object with the lift count as a "2/3" string.
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))
        collect.get = lambda url: '{"snow_made":"Yes","lifts_open":"2/3","slopes_open":true}'
        self.assertEqual([2, 3], collect.pattern(src["ober-mountain"])["lifts"])

    def test_lake_louise_runs(self):
        # Dec 10 2026: the counter gives open runs only ("9 | Lifts Open | 12 | Runs Open"); the prose above it also
        # says "9 lifts and 12 runs open". Total: the resort's own 170 named runs.
        collect.get = lambda url: ("<p>There are now <strong>9 lifts and 12 runs open across the resort</strong></p>"
                                   "<span>9</span><span><b>Lifts Open</b></span><span>12</span><span><b>Runs Open</b>"
                                   "</span><span>12</span><span>Groomed</span>")
        src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))["lake-louise"]
        entry = collect.add_runs(collect.open_lifts(src), src)
        self.assertEqual(([9, 13], [12, 170]), (entry["lifts"], entry["trails"]))


class BoyneList(unittest.TestCase):
    def test_icon_names(self):
        rows = "".join(f'<li> <img src="/images/FaxReport/{n}" alt="" /> Lift {i}</li>' for i, n in enumerate(
            ["fax-day.gif", "fax-night.gif", "fax-dayNight.gif", "fax-closed.gif", "green-check.png",
             "Icon-closed.png", "lift-open.png"]))
        page = f'<h3>Lift Schedule</h3> <div class="runList"> <ul> {rows} </ul>'
        self.assertEqual([5, 7], collect.boyne_lift_list(page))


class Mark(unittest.TestCase):
    def test_last_ran_is_carried(self):
        e = collect.mark({"lifts": [0, 8]}, {"day": "2026-12-01", "liftsPeak": 3, "lastRan": "2026-12-01"}, "2026-12-02")
        self.assertEqual((0, "2026-12-01"), (e["liftsPeak"], e["lastRan"]))
        e = collect.mark({"lifts": [2, 8]}, {"day": "2026-12-02", "liftsPeak": 0}, "2026-12-02")
        self.assertEqual((2, "2026-12-02"), (e["liftsPeak"], e["lastRan"]))
        e = collect.mark({"lifts": [0, 8]}, {}, "2026-12-02")
        self.assertNotIn("lastRan", e)
        e = collect.mark({"trails": [4, 60]}, {}, "2026-12-02")
        self.assertEqual("2026-12-02", e["lastRan"])


class Alert(unittest.TestCase):
    def test_only_long_unexpected_failures(self):
        import alert
        now = dt.datetime(2026, 12, 5, 12, tzinfo=dt.timezone.utc)
        status = {"failing": {
            "a": {"since": "2026-12-01T00:00:00Z", "error": "ValueError: no counts on the page"},
            "b": {"since": "2026-12-05T00:00:00Z", "error": "ValueError: no counts on the page"},
            "c": {"since": "2026-11-01T00:00:00Z", "error": "ValueError: feed lists no lifts yet"}}}
        self.assertEqual(["a", "c"], [r[0] for r in alert.broken(status, now, {})])
        status["failing"]["c"]["since"] = "2026-11-20T00:00:00Z"
        self.assertEqual(["a"], [r[0] for r in alert.broken(status, now, {})])
        prev = collect.failing_entry(None, "x", now)
        self.assertEqual("2026-12-05T12:00:00Z", collect.failing_entry(prev, "y", now + dt.timedelta(days=1))["since"])

    def test_empty_vail_feed_waits_for_a_confirmed_opening(self):
        import alert
        now = dt.datetime(2026, 12, 15, 12, tzinfo=dt.timezone.utc)
        status = {"failing": {"v": {"since": "2026-12-03T00:00:00Z", "error": "ValueError: feed lists no lifts yet"}}}
        # No date: 12 days of an empty feed is a late season, not a broken reader.
        self.assertEqual([], alert.broken(status, now, {}))
        # A confirmed opening 4 days ago and still no lifts: worth a look.
        self.assertEqual(["v"], [r[0] for r in alert.broken(status, now, {"v": {"opens": "2026-12-11"}})])
        # Opened yesterday: give the feed its two days.
        self.assertEqual([], alert.broken(status, now, {"v": {"opens": "2026-12-14"}}))
        # A target date that has passed says nothing.
        self.assertEqual([], alert.broken(status, now, {"v": {"opens": "2026-12-05", "target": True}}))


class Reported(unittest.TestCase):
    def test_a_date_without_year_or_time(self):
        # Arctic Valley: "Snow Report | Updated | Sunday December 13th", Alaska time.
        src = {"updated": r"Updated \| \w+ (\w+ \d{1,2})(?:st|nd|rd|th)?\b", "updated_format": "%B %d", "utc_offset": -9}
        text = "Snow Report | Updated | Sunday December 13th | New snow"
        same_day = dt.datetime(2026, 12, 13, 21, tzinfo=dt.timezone.utc)
        self.assertEqual("2026-12-13T21:00:00Z", collect.reported(src, text, {}, same_day)["reported"])
        later = dt.datetime(2026, 12, 15, 21, tzinfo=dt.timezone.utc)
        self.assertEqual("2026-12-14T01:00:00Z", collect.reported(src, text, {}, later)["reported"])
        # Read in early January, a December date is last year's.
        jan = dt.datetime(2027, 1, 2, 21, tzinfo=dt.timezone.utc)
        self.assertEqual("2026-12-14T01:00:00Z", collect.reported(src, text, {}, jan)["reported"])

    def test_rows_with_hours_and_a_stale_report(self):
        page = ("<p>Snow Report | Updated | Sunday December 13th</p><h3>Lift Status</h3><p>Handle Tow: | 10:30-3:30 |"
                " T-bar: | Closed | Chair 1: | 10:30-3:30 | Chair 2: | N/A | Grooming Report</p>")
        src = {"kind": "rows", "url": "u", "start": "Lift Status", "end": "Grooming Report",
               "row": r"\|\s*([^|]+?):\s*\|\s*(Open|Closed|On Hold|N/A|\d{1,2}(?::\d{2})?\s*[-–]\s*\d{1,2}(?::\d{2})?)\s*(?=\|)",
               "open": r"open|on hold|hold|\d.*", "updated": r"Updated \| \w+ (\w+ \d{1,2})(?:st|nd|rd|th)?\b",
               "updated_format": "%B %d", "utc_offset": -9}
        with mock.patch.object(collect, "get", return_value=page):
            got = collect.rows(src)
        self.assertEqual([2, 4], got["lifts"])
        self.assertIn("reported", got)


class EmptyStatuses(unittest.TestCase):
    def test_a_feed_with_no_statuses_is_no_reading(self):
        feed = json.dumps({"MountainReport": {"Lifts": [{"Name": "Grey Quad", "Status": ""},
                                                        {"Name": "Silverlode Quad", "Status": ""}]}})
        src = {"kind": "json", "url": "u", "list": "MountainReport.Lifts.*", "name": "Name", "status": "Status"}
        with mock.patch.object(collect, "get", return_value=feed):
            with self.assertRaises(ValueError):
                collect.json_list(src)
        feed = feed.replace('"Status": ""}]', '"Status": "Closed"}]', 1)
        with mock.patch.object(collect, "get", return_value=feed):
            self.assertEqual([0, 2], collect.json_list(src)["lifts"])

    def test_mostly_unknown_statuses_are_no_reading(self):
        lifts = [{"popup": {"title": f"Lift {i}"}, "status": "unknown"} for i in range(9)]
        lifts.append({"popup": {"title": "Schatzalp"}, "status": "open"})
        src = {"kind": "json", "url": "u", "list": "lifts.*", "name": "popup.title"}
        with mock.patch.object(collect, "get", return_value=json.dumps({"lifts": lifts})):
            with self.assertRaises(ValueError):
                collect.json_list(src)
        for it in lifts[:6]:
            it["status"] = "closed"
        with mock.patch.object(collect, "get", return_value=json.dumps({"lifts": lifts})):
            self.assertEqual([1, 10], collect.json_list(src)["lifts"])


class PostFeed(unittest.TestCase):
    def test_graphql_lifts_with_runs_counted_once(self):
        feed = json.dumps({"data": {"lifts": [
            {"name": "Grey Chair", "status": "OPEN", "runs": [{"run": {"id": "a", "status": "OPEN"}},
                                                             {"run": {"id": "b", "status": "OPEN"}}]},
            {"name": "Paradise Chair", "status": "ON_HOLD", "runs": [{"run": {"id": "b", "status": "OPEN"}}]},
            {"name": "T-Bar", "status": "CLOSED", "runs": [{"run": {"id": "c", "status": "CLOSED"}}]}]}})
        src = {"kind": "json", "url": "u", "post": {"query": "q"}, "list": "data.lifts.*", "name": "name",
               "status": "status", "trails": "data.lifts.*.runs.*.run", "trails_id": "id"}
        with mock.patch.object(collect, "get", return_value=feed) as got:
            out = collect.json_list(src)
        got.assert_called_with("u", {"query": "q"})
        self.assertEqual([2, 3], out["lifts"])
        self.assertEqual([2, 3], out["trails"])

    def test_get_posts_json(self):
        class Answer:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n): return b"{}"
        with mock.patch.object(collect.urllib.request, "urlopen", return_value=Answer()) as op:
            REAL_GET("https://x/graphql", {"query": "q"})
        req = op.call_args[0][0]
        self.assertEqual("POST", req.get_method())
        self.assertEqual(b'{"query": "q"}', req.data)


class Keep(unittest.TestCase):
    def test_only_real_recent_readings_are_kept(self):
        now = dt.datetime(2026, 11, 30, 12, tzinfo=dt.timezone.utc)
        self.assertTrue(collect.keep({"lifts": [2, 9], "at": "2026-11-30T02:00:00Z"}, now))
        self.assertFalse(collect.keep({"lifts": [0, 0], "trails": [0, 0], "at": "2026-11-30T02:00:00Z"}, now))
        self.assertFalse(collect.keep({"lifts": [2, 9], "at": "2026-11-28T02:00:00Z"}, now))
        self.assertFalse(collect.keep(None, now))


class Json(unittest.TestCase):
    def test_reportpal(self):
        # Big Sky, cut down: lifts in areas, one area without lifts, the feed's own time for its lifts.
        feed = {"liftsUpdated": "2026-12-03T00:00:02Z", "facilities": {"areas": {"area": [
            {"name": "Cascade", "lifts": {"lift": [{"name": "Cascade 3", "status": "Open"},
                                                   {"name": "Little Thunder 2", "status": "On Hold"}]}},
            {"name": "Empty", "lifts": None},
            {"name": "Explorer", "lifts": {"lift": [{"name": "Explorer Gondola", "status": "Scheduled"}]}}]}},
            "summer": {"areas": {"area": [{"lifts": {"lift": [{"name": "Summer only", "status": "Open"}]}}]}}}
        collect.get = lambda url: json.dumps(feed)
        out = collect.json_list({"url": "u", "list": "facilities.areas.area.*.lifts.lift.*", "updated": "liftsUpdated"})
        self.assertEqual([2, 3], out["lifts"])
        self.assertEqual(["Cascade 3", "Little Thunder 2"], out["openLifts"])
        self.assertEqual("2026-12-03T00:00:02Z", out["reported"])

    def test_nested_keys(self):
        collect.get = lambda url: json.dumps({"lifts": [
            {"popup": {"title": "Panoramabahn"}, "status": "open"}, {"popup": {"title": "Langwied"}, "status": "closed"},
            {"popup": {"title": "Gletscherjet"}, "status": "open"}], "lastUpdate": "2026-12-04T17:05:35"})
        out = collect.json_list({"url": "u", "list": "lifts.*", "name": "popup.title"})
        self.assertEqual(([2, 3], ["Panoramabahn", "Gletscherjet"]), (out["lifts"], out["openLifts"]))
        collect.get = lambda url: json.dumps({"Lifts": [{"Name": "Polar", "Status": {"Open": False}},
                                                        {"Name": "Minuteman", "Status": {"Open": True}}]})
        out = collect.json_list({"url": "u", "list": "Lifts.*", "name": "Name", "status": "Status.Open", "open": "true"})
        self.assertEqual([1, 2], out["lifts"])

    def test_big_area_and_runs(self):
        lifts = [{"popup": {"title": f"L{i}"}, "status": "open" if i < 50 else "closed"} for i in range(85)]
        collect.get = lambda url: json.dumps({"lifts": lifts, "slopes": [{"status": "open"}, {"status": "closed"}]})
        with self.assertRaises(ValueError):
            collect.json_list({"url": "u", "list": "lifts.*", "name": "popup.title"})
        out = collect.json_list({"url": "u", "list": "lifts.*", "name": "popup.title", "max": 120, "trails": "slopes.*"})
        self.assertEqual(([50, 85], [1, 2]), (out["lifts"], out["trails"]))

    def test_access_lifts_need_a_run_open(self):
        lifts = [{"popup": {"title": "Bayerische Zugspitzbahn"}, "status": "open"},
                 {"popup": {"title": "Hausberg"}, "status": "closed"}, {"popup": {"title": "Kreuzwankl"}, "status": "closed"}]
        src = {"url": "u", "list": "lifts.*", "name": "popup.title", "trails": "slopes.*", "access": "Zugspitzbahn"}
        collect.get = lambda url: json.dumps({"lifts": lifts, "slopes": [{"status": "closed"}, {"status": "closed"}]})
        out = collect.json_list(src)
        self.assertEqual(([0, 3], [0, 2], []), (out["lifts"], out["trails"], out["openLifts"]))
        collect.get = lambda url: json.dumps({"lifts": lifts, "slopes": [{"status": "open"}, {"status": "closed"}]})
        out = collect.json_list(src)
        self.assertEqual(([1, 3], [1, 2]), (out["lifts"], out["trails"]))
        lifts[1]["status"] = "open"
        collect.get = lambda url: json.dumps({"lifts": lifts, "slopes": [{"status": "closed"}, {"status": "closed"}]})
        self.assertEqual([1, 3], collect.json_list(src)["lifts"])      # an ordinary lift still counts
        collect.get = lambda url: json.dumps({"lifts": lifts})          # no runs in the feed: another lift decides
        self.assertEqual([2, 3], collect.json_list(src)["lifts"])
        lifts[1]["status"] = "closed"
        self.assertEqual([0, 3], collect.json_list(src)["lifts"])

    def test_access_on_a_row_list(self):
        # Telluride, 8 Dec 2026 (opening day 11 Dec): its free town gondola and the Chondola run for foot passengers
        # with every run closed. Read from the page's own lift table (status first), they count only once a run opens.
        def tr(st, name):
            return f'<tr><td><span class="tsr-report-app-icon-{st}"></span></td>\n<td>{name}</td><td>Village</td></tr>'
        page = ("Trail Status <span>0</span> /149 trails open" + tr("open", "Free Gondola &#8211; Town to MV")
                + tr("open", "Chondola") + tr("closed", "Village Express") + tr("hold", "Lift 7"))
        collect.get = lambda url: page
        src = {"kind": "rows", "url": "u", "raw": True, "start": "trails open", "order": "status,name",
               "row": '<span class="tsr-report-app-icon-(\\w+)"></span></td>\\s*<td>([^<]+)</td>',
               "access": "Gondola|Chondola"}
        entry = collect.rows(src)
        self.assertEqual([3, 4], entry["lifts"])                      # open and on hold, before access
        entry["trails"] = [0, 149]
        out = collect.skiing_lifts(entry, src)
        self.assertEqual(([1, 4], ["Lift 7"]), (out["lifts"], out["openLifts"]))
        entry = dict(collect.rows(src), trails=[3, 149])
        self.assertEqual([3, 4], collect.skiing_lifts(entry, src)["lifts"])

    def test_where_keeps_one_kind(self):
        # SilverStar's trails feed mixes downhill runs with bike, Nordic and snowshoe trails.
        collect.get = lambda url: json.dumps([
            {"name": "Alder", "type": "alpine_trail", "include": True, "status": "open"},
            {"name": "Bluebird", "type": "alpine_trail", "include": True, "status": "closed"},
            {"name": "Hidden", "type": "alpine_trail", "include": False, "status": "open"},
            {"name": "Fat bike", "type": "fat_bike_trail", "include": True, "status": "open"}])
        out = collect.json_list({"url": "u", "list": "*", "what": "trails",
                                 "where": {"type": "alpine_trail", "include": True}})
        self.assertEqual(([1, 2], ["Alder"]), (out["trails"], out["openTrails"]))

    def test_boyne_run_lists(self):
        def li(icon):
            return f'<li><img src="/images/faxreport/sl/icon-{icon}.png" /> x</li>'
        page = ("<h3>Lift Schedule</h3><ul>" + li("open") + li("closed") + "</ul>"
                "<h3>Base Area</h3><ul>" + li("open") + li("closed") * 3 + "</ul>"
                "<h3>Summit</h3><ul>" + li("open") + li("closed") * 4 + "</ul>"
                "<h3>Terrain Parks</h3><ul>" + li("open") * 3 + "</ul>")
        self.assertEqual([2, 9], collect.boyne_trail_list(page))     # the parks left out
        collect.get = lambda url: page
        out = collect.boyne({"url": "u"})
        self.assertEqual(([1, 2], [2, 9]), (out["lifts"], out["trails"]))

    def test_alta_runs(self):
        collect.get = lambda url: ('<script>{"liftStatus":{"lifts":[{"name":"Collins","open":true},'
                                   '{"name":"Wildcat","open":false},{"name":"Supreme","open":true}]},'
                                   '"operations":{"lifts":{"open":2,"total":3},"runs":{"open":98,"total":118}}}</script>')
        out = collect.alta({"url": "u"})
        self.assertEqual(([2, 3], [98, 118]), (out["lifts"], out["trails"]))

    def test_keyed_and_other_status_names(self):
        collect.get = lambda url: json.dumps({"lifts": {"silver_king_lift": {"key": "open"},
                                                        "summit_chair": {"key": "closed"}}})
        out = collect.json_list({"url": "u", "list": "lifts.*", "name": "@key", "status": "key"})
        self.assertEqual(([1, 2], ["Silver King Lift"]), (out["lifts"], out["openLifts"]))
        # Jackson Hole: FORECAST means expected today, not open yet.
        collect.get = lambda url: json.dumps({"lifts": {"a": {"name": "Teton Quad", "openingStatus": "FORECAST"},
                                                        "b": {"name": "Tram", "openingStatus": "OPEN"},
                                                        "c": {"name": "Sublette", "openingStatus": "ON_HOLD"}}})
        out = collect.json_list({"url": "u", "list": "lifts.*", "status": "openingStatus"})
        self.assertEqual([2, 3], out["lifts"])

    def test_offset_times_and_empty_feed(self):
        self.assertEqual(dt.datetime(2026, 12, 2, 13, 0), collect.iso_utc("2026-12-02T06:00:00.000-07:00"))
        collect.get = lambda url: json.dumps({"docs": []})
        with self.assertRaises(ValueError):
            collect.json_list({"url": "u", "list": "docs.*"})


class Browser(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 3, 20, 0, tzinfo=dt.timezone.utc)

    def test_last_reading_with_its_own_time(self):
        collect._browser.clear()
        collect._browser.update({"readings": {
            "fresh": {"kind": "rows", "lifts": [3, 7], "at": "2026-12-03T19:23:00Z"},
            "old": {"kind": "rows", "lifts": [3, 7], "at": "2026-12-01T19:23:00Z"}},
            "failing": {"old": {"since": "2026-12-02T15:00:00Z", "error": "ValueError: no lift list on the page"}}})
        rid, entry, err = collect.browser_reading("fresh", self.NOW)
        self.assertEqual(("2026-12-03T19:23:00Z", None), (entry["at"], err))
        self.assertEqual((None, "ValueError: no lift list on the page"), collect.browser_reading("old", self.NOW)[1:])
        self.assertIsNone(collect.browser_reading("never", self.NOW)[1])
        # collect.run never downloads a browser entry itself
        collect.get = lambda url: self.fail("fetched")
        # run() reads the clock: a reading made just now (a fixed date here goes stale 36 hours later)
        collect._browser["readings"]["fresh"]["at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertEqual([3, 7], collect.run(("fresh", {"kind": "rows", "url": "u", "browser": True}))[1]["lifts"])
        collect._browser.clear()

    def test_lift_hours_local_time(self):
        import browse
        sources = {"a": {"browser": True}, "b": {"browser": True, "hours": [9, 22]}, "c": {"kind": "vail"}}
        roster = {"a": {"lon": -120}, "b": {"lon": -111.7}}
        # 20:00 UTC: 12:00 at -120 (a, in 7-18), 13:00 at -111.7 (b)
        self.assertEqual(["a", "b"], browse.due(sources, roster, self.NOW))
        late = dt.datetime(2026, 12, 4, 3, 0, tzinfo=dt.timezone.utc)      # 19:00 / 20:00 local
        self.assertEqual(["b"], browse.due(sources, roster, late))

    def test_rendered_pages(self):
        import browse
        here = os.path.dirname(os.path.abspath(__file__))
        sources = json.load(open(os.path.join(here, "sources.json")))
        # Alyeska, cut down from the rendered page: a name over two cells, parks with no status.
        page = ("<h3>Lift Status Report and Hours</h3><div>Aerial Tram</div><i>●</i><span>OPEN</span><p>10:30am - 2:30pm</p>"
                "<div>Chair 7</div><i>●</i><span>CLOSED</span><p>10:00am - 5:00pm</p><div>Glacier Bowl</div><div>Express</div>"
                "<i>●</i><span>OPEN</span><p>10:30am - 3:00pm</p><h4>Terrain Parks</h4><span>● Refinery Park</span>"
                "<span>● Progression Park</span><div>Finnland</div><i>●</i><span>CLOSED</span><p>10:00am - 5:00pm</p>"
                "<p>For updates on all trails, lifts, conditions, and mountain status</p>")
        e = browse.read(sources["alyeska"], page)
        self.assertEqual(([2, 4], ["Aerial Tram", "Glacier Bowl Express"]), (e["lifts"], e["openLifts"]))
        self.assertTrue(e["browser"])
        page = ("<h2>CURRENT LIFT OPERATIONAL STATUS</h2><h4>Chair 1 - Triple Nugget</h4><b>OPEN</b><p>Type: Triple Chair</p>"
                "<h4>Chair 3 - Motherlode</h4><b>CLOSED</b><p>Type: Triple Chair</p><h2>CURRENT TRAIL OPERATIONAL STATUS</h2>"
                "<h4>Alley Way</h4><b>OPEN</b><p>Area: Lower Mountain</p>")
        self.assertEqual([1, 2], browse.read(sources["dodge-ridge"], page)["lifts"])
        page = "<div>MOUNTAIN REPORT</div><div>LIFTS OPEN</div><div>3</div><div>of</div><div>4</div>"
        self.assertEqual([3, 4], browse.read(sources["cherry-peak"], page)["lifts"])
        # Showdown's report reads "Trails open 0 of 38 Lifts open 0 of 4": the first style took "0 of 38 Lifts open"
        page = "<p>On the mountain Trails open 0 of 38 Lifts open 0 of 4 Primary surface</p><p>0 of 39 trails open</p>"
        e = browse.read(sources["showdown"], page)
        self.assertEqual(([0, 4], [0, 38]), (e["lifts"], e["trails"]))


class Link(unittest.TestCase):
    def test_page_is_the_link_not_the_feed(self):
        feed = json.dumps({"lifts": [{"name": "A", "status": "open"}, {"name": "B", "status": "closed"}]})
        got, allowed = collect.get, collect.allowed
        collect.get, collect.allowed = (lambda u: feed), (lambda u: True)
        try:
            src = {"kind": "json", "url": "https://api.example.com/lifts", "list": "lifts.*"}
            _, entry, _ = collect.run(("x", src))
            self.assertEqual("https://api.example.com/lifts", entry["url"])
            _, entry, _ = collect.run(("x", dict(src, page="https://example.com/lift-status")))
            self.assertEqual("https://example.com/lift-status", entry["url"])
            self.assertEqual([1, 2], entry["lifts"])
        finally:
            collect.get, collect.allowed = got, allowed


class Robots(unittest.TestCase):
    def setUp(self):
        self.urlopen = collect.urllib.request.urlopen
        collect._robots.clear()

    def tearDown(self):
        collect.urllib.request.urlopen = self.urlopen
        collect._robots.clear()

    def answer(self, body=None, code=None):
        import io
        seen = []

        def urlopen(req, timeout=None):
            seen.append(req.get_header("User-agent"))
            if code:
                raise collect.urllib.error.HTTPError(req.full_url, code, "no", {}, io.BytesIO(b""))
            return io.BytesIO(body.encode())
        collect.urllib.request.urlopen = urlopen
        return seen

    def test_robots_read_as_lapin(self):
        # Dec 2026: Killington's robots.txt allows us but answers Python's default User-Agent with 403.
        seen = self.answer("User-agent: *\nDisallow: /dor/\n")
        self.assertTrue(collect.allowed("https://killington.com/lifts-and-trails-status"))
        self.assertFalse(collect.allowed("https://killington.com/dor/x"))
        self.assertEqual([collect.UA], seen)                  # read once per host, as LapinTerrainStatus

    def test_refusals(self):
        self.answer(code=403)
        self.assertFalse(collect.allowed("https://a.example/report"))
        self.answer(code=404)
        self.assertTrue(collect.allowed("https://b.example/report"))
        self.answer("User-agent: *\nDisallow: /\n")
        self.assertFalse(collect.allowed("https://c.example/report"))


class Runs(unittest.TestCase):
    """Dec 2026 (Blake: King Pine showed 4 lifts open and 0 runs): run counts read beside a lifts-only reader."""
    def setUp(self):
        self.get, self.allowed = collect.get, collect.allowed
        collect.allowed = lambda u: True

    def tearDown(self):
        collect.get, collect.allowed = self.get, self.allowed

    def test_runs_from_the_same_feed(self):
        feed = {"lifts": [{"name": "A", "status": "open"}, {"name": "B", "status": "closed"}],
                "trails": [{"name": "Upper", "status": "open"}, {"name": "Lower", "status": "closed"},
                           {"name": "Glade", "status": "closed"}]}
        collect.get = lambda u: json.dumps(feed)
        src = {"kind": "json", "url": "u", "list": "lifts.*", "runs": {"list": "trails.*"}}
        _, entry, _ = collect.run(("x", src))
        self.assertEqual(([1, 2], [1, 3], ["Upper"]), (entry["lifts"], entry["trails"], entry["openTrails"]))

    def test_runs_from_another_feed(self):
        pages = {"lifts": json.dumps({"lifts": [{"name": "A", "status": "open"}, {"name": "B", "status": "open"}]}),
                 "runs": json.dumps({"trails": {"openCount": 7, "totalCount": 98}})}
        collect.get = lambda u: pages[u]
        src = {"kind": "json", "url": "lifts", "list": "lifts.*",
               "runs": {"kind": "jsoncounts", "url": "runs", "trails_open": "trails.openCount",
                        "trails_total": "trails.totalCount"}}
        self.assertEqual([7, 98], collect.run(("x", src))[1]["trails"])

    def test_a_page_is_fetched_once(self):
        seen = []

        def get(u):
            seen.append(u)
            return "<p>Lifts 2 of 6 open</p><p>Terrain | 14 / 76 | Trails Open</p>"
        collect.get = get
        collect._pages.cache = {}
        try:
            src = {"kind": "pattern", "url": "u", "lifts": r"Lifts (\d+) of (\d+)",
                   "runs": {"trails": r"Terrain \| (\d+) / (\d+) \| Trails Open"}}
            entry = collect.add_runs(collect.pattern(src), src)
        finally:
            collect._pages.cache = None
        self.assertEqual(([2, 6], [14, 76]), (entry["lifts"], entry["trails"]))

    def test_open_count_of_a_published_total(self):
        # Nakiska: the refresh script sets runs open; the total is the snow report's own (79).
        collect.get = lambda u: "document.getElementById('snowReportRunsOpen').innerHTML = \" 10\";"
        src = {"kind": "pattern", "url": "u", "raw": True, "what": "trails",
               "trails": r"snowReportRunsOpen'\)\.innerHTML\s*=\s*\"\s*(\d+)", "trails_total": 79}
        self.assertEqual([10, 79], collect.pattern(src)["trails"])
        collect.get = lambda u: "document.getElementById('snowReportRunsOpen').innerHTML = \" 90\";"
        self.assertRaises(ValueError, collect.pattern, src)

    def test_status_only_rows(self):
        # Black Mountain NH prints each group's run names, then their statuses on their own.
        collect.get = lambda u: ("<td>Beginner</td><td>Open</td><td>Closed</td><td>Open</td>"
                                 "<td>Expert</td><td>Closed</td><td>PHYSICAL ADDRESS</td>")
        out = collect.rows({"url": "u", "what": "trails", "start": r"\| Beginner \|", "end": r"\| PHYSICAL ADDRESS",
                            "row": r"\|()\s*(Open|Closed)\s*(?=\||$)"})
        self.assertEqual([2, 4], out["trails"])
        self.assertFalse(out.get("openTrails"))

    def test_bad_or_missing_runs_keep_the_lifts(self):
        collect.get = lambda u: json.dumps({"lifts": [{"name": "A", "status": "open"}, {"name": "B", "status": "closed"}],
                                             "trails": []})
        src = {"kind": "json", "url": "u", "list": "lifts.*", "runs": {"list": "trails.*"}}
        _, entry, err = collect.run(("x", src))
        self.assertEqual(([1, 2], None, None), (entry["lifts"], entry.get("trails"), err))
        collect.get = lambda u: "Lifts 2 of 6 open. 500 of 400 runs open"
        src = {"kind": "pattern", "url": "u", "lifts": r"Lifts (\d+) of (\d+)",
               "runs": {"trails": r"(\d+) of (\d+) runs"}}
        self.assertNotIn("trails", collect.add_runs(collect.pattern(src), src))

    SOURCES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))

    def test_race_lift_needs_a_run_open(self):
        # Snowriver, Dec 8 2026: Brigantine (race days only) marked open, every public lift and run closed.
        def lift(name, icon, hours=""):
            return (f'<div class="node node--type-lift node--view-mode-row"><div class="lift"><div class="cell title"> '
                    f'{name} {hours}</div> <div class="cell icon-cell status"> <div class="f-icon icon-{icon}" '
                    f'title="x"></div> </div></div></div>')
        page = ('<h2 class="h4 ">Lifts</h2>' + lift("Ascender", "closed", '<span class="t-micetype">(1:00pm-4:00pm)</span>')
                + lift("Birgantine", "{b}") + lift("Voyageur Express", "{v}")
                + "<p>Lifts Open 1 /10 Trails Primary {t} /53 Sidecountry 0 /19</p><p>Lifts 1 /10 Primary Trails {t} /53 "
                "Sidecountry Trails 0 /19</p>")
        src = self.SOURCES["snowriver"]
        for b, v, t, want in (("open", "closed", 0, [0, 3]), ("open", "closed", 4, [1, 3]),
                              ("closed", "on-hold", 0, [1, 3])):
            collect.get = lambda u, b=b, v=v, t=t: page.replace("{b}", b).replace("{v}", v).replace("{t}", str(t))
            _, entry, err = collect.run(("snowriver", src))
            self.assertEqual((want, [t, 53]), (entry["lifts"], entry["trails"]), err)

    def test_slope_tables(self):
        # Flumserberg's open-facilities page (status classes) and Silvretta Montafon's live status (text).
        row = ('<tr> <td> <div class="facility-table__number"> {n} </div> </td> <td> <span class="status"></span> </td>'
               ' <td> {name} </td> <td> <div class="status status--{st} d-inline-flex"> </div> </td> </tr>')
        collect.get = lambda u: ('<div id="facilities-slopes"><table>' + row.format(n="01", name="Spigapiste", st="success")
                                 + row.format(n="01b", name="Prodalp-Schnabel", st="error")
                                 + row.format(n="51", name="HäxäWäldli", st="info") + "</table>")
        out = collect.rows(dict(self.SOURCES["flumserberg"]["runs"], kind="rows"))
        self.assertEqual(([1, 3], ["Spigapiste"]), (out["trails"], out["openTrails"]))
        collect.get = lambda u: ("<h2>Ski runs</h2><p>Hochjoch</p><p>Nova</p><p>Panorama map</p>"
                                 "<div>1a</div><div>Difficulty</div><div>medium</div><div>Status</div><div>open</div>"
                                 "<div>3 Black Scorpion</div><div>Difficulty</div><div>difficult</div><div>Status</div>"
                                 "<div>closed</div><h2>Tobogganing &amp; hiking</h2><div>Nachtrodelbahn</div>"
                                 "<div>Difficulty</div><div>easy</div><div>Status</div><div>open</div>")
        out = collect.rows(dict(self.SOURCES["silvretta-montafon"]["runs"], kind="rows"))
        self.assertEqual(([1, 2], ["1a"]), (out["trails"], out["openTrails"]))

    def test_vail_hold_needs_a_run_open(self):
        # Wildcat, Dec 8 2026: Tomcat on wind hold (Status 2) before any run opened, then closed for the day.
        def page(trail_open):
            feed = {"Lifts": [{"Name": "Tomcat", "Status": 2}, {"Name": "Bobcat", "Status": 0}],
                    "GroomingAreas": [{"Trails": [{"Name": "Lynx", "IsOpen": trail_open},
                                                  {"Name": "Polecat", "IsOpen": False}]}]}
            return "FR.TerrainStatusFeed = " + json.dumps(feed) + ";"
        collect.get = lambda u: page(False)
        self.assertEqual(([0, 2], [0, 2]), (collect.vail({"url": "u"})["lifts"], collect.vail({"url": "u"})["trails"]))
        collect.get = lambda u: page(True)
        self.assertEqual(["Tomcat"], collect.vail({"url": "u"})["openLifts"])     # a hold mid-day still counts

    def test_reader_runs_are_left_alone(self):
        entry = {"lifts": [2, 6], "trails": [5, 40]}
        self.assertEqual([5, 40], collect.add_runs(entry, {"kind": "json", "url": "u",
                                                           "runs": {"list": "x.*"}})["trails"])


class Doubt(unittest.TestCase):
    NOON_EAST = dt.datetime(2026, 12, 8, 17, tzinfo=dt.timezone.utc)       # 12:00 at longitude -75

    def test_lifts_with_no_runs(self):
        self.assertEqual("4 of 5 lifts open but 0 of 40 runs",
                         collect.doubt({"lifts": [4, 5], "trails": [0, 40]}, -70.8, self.NOON_EAST))

    def test_runs_with_no_lifts_in_the_ski_day(self):
        e = {"lifts": [0, 5], "trails": [12, 40]}
        self.assertEqual("12 of 40 runs open but no lift has run today", collect.doubt(e, -75, self.NOON_EAST))
        early = dt.datetime(2026, 12, 8, 13, tzinfo=dt.timezone.utc)        # 8 am: runs posted before the lifts
        self.assertIsNone(collect.doubt(e, -75, early))
        self.assertIsNone(collect.doubt(dict(e, liftsPeak=3), -75, self.NOON_EAST))   # they ran, now stopped

    def test_not_updated_today(self):
        e = {"lifts": [3, 8], "trails": [20, 60], "at": "2026-12-07T21:00:00Z"}       # 4 pm yesterday in the East
        self.assertEqual("last updated 2026-12-07, not yet today", collect.doubt(e, -75, self.NOON_EAST))
        early = dt.datetime(2026, 12, 8, 13, tzinfo=dt.timezone.utc)        # 8 am: today's report may not be out
        self.assertIsNone(collect.doubt(e, -75, early))
        self.assertIsNone(collect.doubt(dict(e, at="2026-12-08T13:30:00Z"), -75, self.NOON_EAST))

    def test_readings_that_add_up(self):
        for e in ({"lifts": [4, 5], "trails": [10, 40]}, {"lifts": [0, 5], "trails": [0, 40]},
                  {"lifts": [3, 5]}, {"trails": [8, 40]}):
            self.assertIsNone(collect.doubt(e, -75, self.NOON_EAST), e)


class State(unittest.TestCase):
    """Dec 2026: open or closed only from the resort's own reading of its current ski day; otherwise unknown."""
    NOON_EAST = dt.datetime(2026, 12, 8, 17, tzinfo=dt.timezone.utc)       # 12:00 at longitude -75
    EARLY_EAST = dt.datetime(2026, 12, 9, 11, tzinfo=dt.timezone.utc)      # 6:00 the next morning

    def test_open_and_closed_today(self):
        self.assertEqual(("open", None), collect.state(
            {"lifts": [3, 9], "trails": [10, 40], "at": "2026-12-08T16:30:00Z"}, -75, self.NOON_EAST))
        self.assertEqual(("closed", None), collect.state(
            {"lifts": [0, 9], "trails": [0, 40], "at": "2026-12-08T16:30:00Z"}, -75, self.NOON_EAST))
        self.assertEqual(("open", None), collect.state(            # a page with runs only
            {"trails": [5, 40], "at": "2026-12-08T16:30:00Z"}, -75, self.NOON_EAST))

    def test_an_earlier_day_says_nothing_about_today(self):
        # Last evening's "0 open" must not read as closed the next morning, nor yesterday's "open" as open.
        for lifts in ([0, 9], [4, 9]):
            st, why = collect.state({"lifts": lifts, "at": "2026-12-08T22:00:00Z"}, -75, self.EARLY_EAST)
            self.assertEqual(("unknown", "last updated 2026-12-08, not yet today"), (st, why))

    def test_entries_carry_their_state(self):
        e = collect.with_state({"lifts": [0, 9], "at": "2026-12-08T22:00:00Z", "state": "closed"}, -75,
                               self.EARLY_EAST)
        self.assertEqual(("unknown", "last updated 2026-12-08, not yet today"), (e["state"], e["why"]))
        e = collect.with_state(dict(e, at="2026-12-09T10:30:00Z"), -75, self.EARLY_EAST)
        self.assertEqual(("closed", None), (e["state"], e.get("why")))


class ReportTime(unittest.TestCase):
    def test_report_time(self):
        got = collect.get
        collect.get = lambda u: ("<p>Updated:</p><p>08:15am, April 22, 2026</p><p>Trails Open</p><p>0</p><p>of</p>"
                                 "<p>17</p><p>Trails</p><p>Lifts Open</p><p>0</p><p>of</p><p>6</p><p>Lifts</p>")
        try:
            # King Pine's report as it was in Dec 2026 (the resort itself was dropped from sources.json: its report
            # page answers automated reads with a captcha at times), kept here to test "updated".
            src = {"kind": "pattern", "url": "https://conditions.kingpine.com/conditions/snow-report/",
                   "lifts": r"Lifts Open \| (\d+) \| of \| (\d+) \| Lifts",
                   "trails": r"Trails Open \| (\d+) \| of \| (\d+) \| Trails",
                   "updated": r"Updated: \| (\d{1,2}:\d{2}[ap]m), (\w+ \d{1,2}, \d{4})",
                   "updated_format": "%I:%M%p %B %d, %Y"}
            out = collect.pattern(src)
        finally:
            collect.get = got
        self.assertEqual(([0, 6], [0, 17], "2026-04-22T13:15:00Z"), (out["lifts"], out["trails"], out["reported"]))


class Check(unittest.TestCase):
    def test_daily_list(self):
        import check
        now = dt.datetime(2026, 12, 8, 15, 15, tzinfo=dt.timezone.utc)      # 10:15 in the East, 8:15 in the West
        roster = {"east": {"name": "East", "lon": -71}, "west": {"name": "West", "lon": -120},
                  "pine": {"name": "Pine", "lon": -71}, "gone": {"name": "Gone", "lon": -71}}
        status = {"doubted": {"east": {"why": "4 of 5 lifts open but 0 of 40 runs", "reading": {}},
                              "west": {"why": "last updated 2026-12-07, not yet today", "reading": {}}},
                  "resorts": {"pine": {"lifts": [2, 6]}, "ok": {"lifts": [2, 6], "trails": [5, 20]}},
                  "failing": {"gone": {"since": "2026-12-07T00:00:00Z", "error": "ValueError: no counts"}}}
        found = check.items(status, roster, now)
        self.assertEqual(["east", "gone", "pine"], sorted(found))               # West: not 10 am there yet
        body = check.report(found, "2026-12-08", now)
        later = now + dt.timedelta(hours=3)
        status["doubted"] = {"west": status["doubted"]["west"]}                 # East adds up now; West is due
        merged = check.merge(check.items(status, roster, later), body, "2026-12-08")
        self.assertEqual(["east", "gone", "pine", "west"], sorted(merged))       # the day's list keeps East
        self.assertEqual(["gone", "pine", "west"], sorted(check.merge(check.items(status, roster, later), body,
                                                                       "2026-12-09")))
        self.assertEqual("", check.report({}, "2026-12-08", now))


class History(unittest.TestCase):
    """history.py: one row per resort per ski day, open counts at the day's peak (Dec 2026)."""

    def test_day_peak_totals_and_stale(self):
        import tempfile
        import history
        run = history.parse("2026-12-25T20:00:00Z")
        with tempfile.TemporaryDirectory() as d:
            st = history.Store(d)
            # Vermont (lon -72.8): 10:00 local 6/19 lifts, 13:00 local 7 (peak 8 kept by collect.py), 22:00 closed
            st.add("k", "2026-12-25T15:00:00Z", -72.8, [6, 19], 6, [20, 155], run)
            st.add("k", "2026-12-25T18:00:00Z", -72.8, [7, 19], 8, [22, 155], run)
            st.add("k", "2026-12-26T03:00:00Z", -72.8, [0, 19], 0, [0, 155], history.parse("2026-12-26T03:00:00Z"))
            st.add("k", "2026-12-26T09:30:00Z", -72.8, [0, 20], None, [0, 155], history.parse("2026-12-26T09:30:00Z"))
            st.add("lifts-only", "2026-12-25T18:00:00Z", -120, [3, 8], None, None, run)
            self.assertFalse(st.add("empty", "2026-12-25T18:00:00Z", -75, [0, 0], None, [0, 0], run))
            self.assertFalse(st.add("old", "2026-04-12T18:00:00Z", -75, [2, 5], None, None, run))  # last season, kept
            st.save()
            days = json.load(open(os.path.join(d, "2026-12.json")))["days"]
        self.assertEqual([8, 19, 22, 155], days["2026-12-25"]["k"])       # 03:00Z is 22:00 the 25th in Vermont
        self.assertEqual([0, 20, 0, 155], days["2026-12-26"]["k"])        # 04:30 local starts the 26th; new total
        self.assertEqual([3, 8, None, None], days["2026-12-25"]["lifts-only"])
        self.assertNotIn("empty", days["2026-12-25"])
        self.assertEqual(["2026-12-25", "2026-12-26"], sorted(days))

    def test_backfill_log_line(self):
        import history
        m = history.LINE.match("2026-12-25T15:38:51.1Z   killington-pico: lifts [6, 19] (peak 7) trails [22, 155] "
                               "at 2026-12-25T15:37:58Z")
        self.assertEqual(("killington-pico", "[6, 19]", "7", "[22, 155]"), m.groups()[1:5])
        m = history.LINE.match("2026-11-29T23:28:51.0Z   afton-alps: lifts [4, 20] trails None at 2026-11-29T23:28:41Z")
        self.assertEqual(("afton-alps", None, "None"), (m.group(2), m.group(4), m.group(5)))


if __name__ == "__main__":
    unittest.main()
