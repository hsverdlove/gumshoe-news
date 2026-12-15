"""Tests for the Dec 15, 2026 rules: voices (no banned/fallback voices), broadcast weather wording, local news place."""
import datetime as dt, importlib.util, io, os, re, subprocess, sys, unittest
from contextlib import redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mb", os.path.join(HERE, "make_bulletin.py"))
mb = importlib.util.module_from_spec(spec); spec.loader.exec_module(mb)

BANNED = "bri" + "an"  # the voice Harry never wants to hear again


class VoiceTests(unittest.TestCase):
    def test_banned_voice_nowhere_in_code(self):
        for fn in ("make_bulletin.py", "build_feed.py", "README.md"):
            p = os.path.join(HERE, fn)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f: self.assertNotIn(BANNED, f.read().lower(), fn)
        self.assertEqual(set(mb.VOICES), {"ava", "andrew"})
        for v in mb.VOICES.values(): self.assertTrue(v.endswith("MultilingualNeural"), v)

    def _run(self, voice, fail_voices):
        calls = []
        def fake_run(cmd, **kw):
            v = cmd[cmd.index("--voice") + 1]; calls.append((v, cmd[cmd.index("--rate=+0%") if "--rate=+0%" in cmd else 2]))
            if v in fail_voices: return subprocess.CompletedProcess(cmd, 1, b"", b"no audio")
            return subprocess.CompletedProcess(cmd, 0, b"", b"")
        buf = io.StringIO()
        with mock.patch.object(mb.subprocess, "run", fake_run), mock.patch.object(mb, "sh"), \
             mock.patch.object(mb, "dur", lambda f: 60.0), mock.patch("time.sleep"):
            with redirect_stdout(buf):
                used = mb.tts(voice, "This is a test line with more than fifteen words in it so the guard is exercised fully.", "/tmp/x")
        return used, calls, buf.getvalue()

    def test_andrew_ok(self):
        used, calls, log = self._run("andrew", set())
        self.assertEqual(used, mb.VOICES["andrew"]); self.assertIn("rendered as en-US-AndrewMultilingualNeural", log)

    def test_andrew_retries_then_falls_back_to_ava(self):
        used, calls, log = self._run("andrew", {mb.VOICES["andrew"]})
        self.assertEqual(used, mb.VOICES["ava"])
        self.assertEqual([c[0] for c in calls], [mb.VOICES["andrew"]] * mb.ANDREW_TRIES + [mb.VOICES["ava"]])
        self.assertGreaterEqual(mb.ANDREW_TRIES, 4)
        self.assertIn("WARNING: Andrew voice failed", log)
        self.assertIn("fallback from Andrew", log)
        for v, _ in calls:
            self.assertTrue(v.endswith("MultilingualNeural")); self.assertNotIn(BANNED, v.lower())

    def test_ava_only_retries_ava(self):
        used, calls, log = self._run("ava", set())
        self.assertEqual({c[0] for c in calls}, {mb.VOICES["ava"]})

    def test_banned_or_unknown_tag_uses_ava(self):
        used, calls, log = self._run(BANNED, set())
        self.assertEqual(used, mb.VOICES["ava"])
        self.assertEqual({c[0] for c in calls}, {mb.VOICES["ava"]})

    def test_total_failure_exits_without_other_voice(self):
        with self.assertRaises(SystemExit):
            self._run("andrew", {mb.VOICES["andrew"], mb.VOICES["ava"]})


def P(name, detailed, short=None, temp=60, day=True, pop=None):
    return {"name": name, "detailedForecast": detailed, "shortForecast": short or detailed.split(",")[0],
            "temperature": temp, "isDaytime": day, "probabilityOfPrecipitation": {"value": pop}}

def H(start, temp, short, pop=0):
    return {"startTime": start, "temperature": temp, "shortForecast": short, "probabilityOfPrecipitation": {"value": pop}}


class WeatherTests(unittest.TestCase):
    d = staticmethod(lambda t: mb.describe_period(t, mb.scrub_light_wind))

    def test_same_family_not_repeated(self):
        self.assertEqual(self.d("Mostly sunny, then partly sunny, with a high near 60."), "mostly sunny, with a high near 60.")
        self.assertEqual(self.d("Partly cloudy, then mostly cloudy, with a low around 40."), "partly cloudy, with a low around 40.")

    def test_significant_change_kept(self):
        self.assertEqual(self.d("Mostly sunny then becoming cloudy, with a high near 55."), "mostly sunny, then becoming cloudy, with a high near 55.")
        self.assertEqual(self.d("Mostly cloudy, then gradually becoming sunny, with a high near 50."), "mostly cloudy, then gradually becoming sunny, with a high near 50.")
        self.assertEqual(self.d("Mostly sunny, with a chance of rain showers after 2pm. High near 55. Chance of precipitation is 40%."),
                         "mostly sunny, then a chance of rain showers after 2pm, with a high near 55.")
        self.assertEqual(self.d("A chance of rain showers before 8pm. Mostly cloudy, with a low around 37. Chance of precipitation is 50%."),
                         "a chance of rain showers before 8pm, then mostly cloudy, with a low around 37.")

    def test_slight_chance_dropped(self):
        self.assertEqual(self.d("A slight chance of snow before 7am. Mostly sunny, with a high near 44."), "mostly sunny, with a high near 44.")

    def test_sky_after_steady_rain_dropped(self):
        self.assertEqual(self.d("Showers and thunderstorms likely. Mostly cloudy, with a high near 80. Chance of precipitation is 70%."),
                         "showers and thunderstorms likely, with a high near 80.")

    def test_wind_rule(self):
        self.assertEqual(self.d("Sunny, with a high near 41. West wind 5 to 15 mph, with gusts as high as 18 mph."), "sunny, with a high near 41.")
        self.assertIn("gusts as high as 30 mph", self.d("Sunny, with a high near 41. West wind 5 to 15 mph, with gusts as high as 30 mph."))
        self.assertIn("Northwest wind 10 to 20 mph", self.d("Sunny, with a high near 41. Northwest wind 10 to 20 mph."))
        self.assertIn("wind chill", self.d("Cloudy. Low around 5. Wind chill values as low as -10.").lower())

    def test_now_sentence_says_condition_once(self):
        s = mb.now_sentence([H("2026-12-15T08:00:00-05:00", 30, "Mostly Sunny")], False, mb.scrub_light_wind)
        self.assertEqual(s, "Right now it's about 30 degrees and mostly sunny.")

    def _week(self):
        per = [P("Tonight", "Mostly clear, with a low around 30.", day=False, temp=30),
               P("Wednesday", "Sunny, with a high near 47.", temp=47),
               P("Wednesday Night", "Clear, with a low around 26.", day=False, temp=26),
               P("Thursday", "Sunny, with a high near 50.", temp=50),
               P("Thursday Night", "Clear.", day=False),
               P("Friday", "Mostly sunny, with a high near 52.", temp=52),
               P("Friday Night", "Clear.", day=False),
               P("Saturday", "Chance Rain Showers. Mostly cloudy, with a high near 55.", temp=55),
               P("Saturday Night", "Cloudy.", day=False),
               P("Sunday", "Sunny, with a high near 51.", temp=51)]
        return per

    def test_full_vs_24h(self):
        hourly = [H("2026-12-15T19:00:00-05:00", 40, "Mostly Clear")]
        full = mb.build_weather_text("Testville, NH", self._week(), hourly, True)
        short = mb.build_weather_text("Testville, NH", self._week(), hourly, False)
        self.assertIn("Looking further ahead.", full)
        self.assertIn("Thursday and Friday, sunny, with highs near 51.", full)
        self.assertIn("saturday, a chance of rain showers", full.lower())
        self.assertNotIn("Looking further ahead", short)
        self.assertNotIn("Thursday", short)
        self.assertIn("Wednesday Night, clear, with a low around 26.", short)
        self.assertEqual(full.count("Right now"), 1)

    def test_grouping_three_days(self):
        days = [{"name": n, "cond": "mostly sunny", "high": h, "fam": "clear", "precip": False, "wind": ""}
                for n, h in (("Thursday", 40), ("Friday", 41), ("Saturday", 42))]
        self.assertEqual(mb.group_days(days), "Thursday through Saturday, mostly sunny, with highs near 41.")


class LocalPlaceTests(unittest.TestCase):
    today = dt.date(2026, 12, 15)
    def loc(self, place, abroad=False):
        return {"place": place, "abroad": abroad, "updated_at": "2026-12-15T06:30:02-05:00"}
    def pick(self, place, hist, abroad=False):
        return mb.local_news_place(self.loc(place, abroad), today=self.today, history=hist, seed=False, persist=False)

    def test_home_bases(self):
        for p in ("Londonderry, NH", "York, ME", "Juno Beach, FL"):
            self.assertEqual(self.pick(p, {"2026-12-14": "Somewhere, XX"})["place"], p)

    def test_drive_through_defaults_to_londonderry(self):
        r = self.pick("Lumberton, NC", {"2026-12-14": "Fredericksburg, VA", "2026-12-13": "Londonderry, NH"})
        self.assertEqual(r["place"], "Londonderry, NH"); self.assertIn("not a 2nd consecutive day", r["reason"])

    def test_second_consecutive_day(self):
        r = self.pick("Branchburg, NJ", {"2026-12-14": "Branchburg, NJ"})
        self.assertEqual(r["place"], "Branchburg, NJ"); self.assertIn("2nd+", r["reason"])

    def test_same_city_but_not_previous_day(self):
        r = self.pick("Branchburg, NJ", {"2026-12-13": "Branchburg, NJ", "2026-12-14": "York, ME"})
        self.assertEqual(r["place"], "Londonderry, NH")

    def test_same_city_name_different_state(self):
        r = self.pick("Springfield, IL", {"2026-12-14": "Springfield, MO"})
        self.assertEqual(r["place"], "Londonderry, NH")

    def test_major_cities_and_boroughs(self):
        for p in ("New York, NY", "Brooklyn, NY", "San Francisco, CA", "Paris, France", "Washington, DC", "Tokyo, Japan"):
            self.assertEqual(self.pick(p, {"2026-12-14": "Londonderry, NH"})["place"], mb._place_label(p), p)
        self.assertEqual(self.pick("Brooklyn, NY", {})["place"], "New York, NY")

    def test_no_previous_record(self):
        self.assertEqual(self.pick("Lumberton, NC", {})["place"], "Londonderry, NH")

    def test_abroad(self):
        self.assertEqual(self.pick("", {}, abroad=True)["place"], "")

    def test_today_recorded(self):
        h = {"2026-12-14": "Fredericksburg, VA"}
        self.pick("Lumberton, NC", h)
        # persist=False: history passed in is copied, so check via record helper instead
        mb.record_location(h, "Lumberton, NC", dt.datetime(2026, 12, 15, 6, 30).astimezone())
        self.assertEqual(h["2026-12-15"], "Lumberton, NC")

if __name__ == "__main__":
    unittest.main()
