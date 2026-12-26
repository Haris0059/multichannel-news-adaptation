import csv
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import baseline
import build_test_set
import evaluate
import inject_errors
import label_posts
from compare import article_lang, compare_facts
from name_tables import TRANSLATIONS
from normalize import normalize, stem_word


def one(y, m, d):
    return {"start": (y, m, d), "end": (y, m, d)}


def span(a, b):
    return {"start": a, "end": b}


def clock(start, end=None, open=False):
    return {"start": start, "end": start if end is None else end, "open": open}


NORMALIZE_CASES = [
    # dates from the labelling rules
    ("October 21, 2026", "DATE", "en", one(2026, 10, 21)),
    ("21. oktobra 2026.", "DATE", "bs", one(2026, 10, 21)),
    ("21.10.", "DATE", "bs", one(None, 10, 21)),
    ("21. listopada", "DATE", "bs", one(None, 10, 21)),
    ("jul 2026.", "DATE", "bs", one(2026, 7, None)),
    ("2026/2027", "DATE", "en", span((2026, None, None), (2027, None, None))),
    ("21–23. oktobra 2026.", "DATE", "bs", span((2026, 10, 21), (2026, 10, 23))),
    # dates, edge cases
    ("21.10.2026.", "DATE", "bs", one(2026, 10, 21)),
    ("2026", "DATE", "en", one(2026, None, None)),
    ("October 2026", "DATE", "en", one(2026, 10, None)),
    ("October 21st", "DATE", "en", one(None, 10, 21)),
    ("21st of October 2026", "DATE", "en", one(2026, 10, 21)),
    ("2026-10-21", "DATE", "en", one(2026, 10, 21)),
    ("2026-10", "DATE", "en", one(2026, 10, None)),
    ("2026/27", "DATE", "en", span((2026, None, None), (2027, None, None))),
    ("2026-2027", "DATE", "en", span((2026, None, None), (2027, None, None))),
    ("October 21-23, 2026", "DATE", "en", span((2026, 10, 21), (2026, 10, 23))),
    ("October 5-7, 2026", "DATE", "en", span((2026, 10, 5), (2026, 10, 7))),
    ("21.10.-23.10.2026.", "DATE", "bs", span((2026, 10, 21), (2026, 10, 23))),
    ("21. do 23. oktobra 2026.", "DATE", "bs", span((2026, 10, 21), (2026, 10, 23))),
    ("OKTOBRA 2026", "DATE", "bs", one(2026, 10, None)),
    ("sijecnja 2026", "DATE", "bs", one(2026, 1, None)),
    ("siječnja 2026", "DATE", "bs", one(2026, 1, None)),
    ("proljeće 2026", "DATE", "bs", None),
    ("45.10.2026", "DATE", "bs", None),
    ("", "DATE", "en", None),
    # numbers from the labelling rules
    ("200", "NUMBER", "en", 200),
    ("five", "NUMBER", "en", 5),
    ("1.500", "NUMBER", "bs", 1500),
    ("1,500", "NUMBER", "en", 1500),
    ("1,5", "NUMBER", "bs", 1.5),
    ("1.5", "NUMBER", "en", 1.5),
    ("pet", "NUMBER", "bs", 5),
    ("dvadeset pet", "NUMBER", "bs", 25),
    ("dvadeset i pet", "NUMBER", "bs", 25),
    ("hiljadu", "NUMBER", "bs", 1000),
    ("tisuću", "NUMBER", "bs", 1000),
    ("1,5 miliona", "NUMBER", "bs", 1500000),
    ("20", "NUMBER", "bs", 20),
    # numbers, edge cases
    ("1,1 milion", "NUMBER", "bs", 1100000),
    ("1.1 million", "NUMBER", "en", 1100000),
    ("twenty-five", "NUMBER", "en", 25),
    ("one hundred and twenty", "NUMBER", "en", 120),
    ("a hundred", "NUMBER", "en", 100),
    ("two hundred thousand", "NUMBER", "en", 200000),
    ("hiljadu petsto", "NUMBER", "bs", 1500),
    ("pet stotina", "NUMBER", "bs", 500),
    ("dvije hiljade", "NUMBER", "bs", 2000),
    ("dvadeset pet hiljada", "NUMBER", "bs", 25000),
    ("milion petsto hiljada", "NUMBER", "bs", 1500000),
    ("2 hiljade", "NUMBER", "bs", 2000),
    ("1.500.000", "NUMBER", "bs", 1500000),
    ("1,500,000", "NUMBER", "en", 1500000),
    ("1.500,50", "NUMBER", "bs", 1500.5),
    ("1,500.50", "NUMBER", "en", 1500.5),
    ("1 500", "NUMBER", "bs", 1500),
    ("šest", "NUMBER", "bs", 6),
    ("sest", "NUMBER", "bs", 6),
    ("21.", "NUMBER", "bs", 21),
    ("20-30", "NUMBER", "en", None),
    ("mnogo", "NUMBER", "bs", None),
    ("5 studenata", "NUMBER", "bs", None),
    # times from the labelling rules
    ("10:00 AM", "TIME", "en", clock(600)),
    ("17 sati", "TIME", "bs", clock(1020)),
    ("9:00 do 12:00", "TIME", "bs", clock(540, 720, open=True)),
    ("10 AM", "TIME", "en", clock(600)),
    ("10:00", "TIME", "en", clock(600, open=True)),
    ("10h", "TIME", "bs", clock(600, open=True)),
    ("5 PM", "TIME", "en", clock(1020)),
    # times, edge cases
    ("10:30 p.m.", "TIME", "en", clock(1350)),
    ("12 AM", "TIME", "en", clock(0)),
    ("12 PM", "TIME", "en", clock(720)),
    ("17.00", "TIME", "bs", clock(1020)),
    ("17:00 h", "TIME", "bs", clock(1020)),
    ("5 sati", "TIME", "bs", clock(300, open=True)),
    ("10 časova", "TIME", "bs", clock(600, open=True)),
    ("10 o'clock", "TIME", "en", clock(600, open=True)),
    ("9:00–12:00", "TIME", "en", clock(540, 720, open=True)),
    ("od 9 do 17 sati", "TIME", "bs", clock(540, 1020)),
    ("9–11 AM", "TIME", "en", clock(540, 660)),
    ("11 AM - 1 PM", "TIME", "en", clock(660, 780)),
    ("00:30", "TIME", "bs", clock(30)),
    ("ujutro", "TIME", "bs", None),
    ("25:00", "TIME", "bs", None),
    ("10:75", "TIME", "bs", None),
    ("13 PM", "TIME", "en", None),
    ("9-10-11", "TIME", "en", None),
    ("", "TIME", "en", None),
]

SAME_STEM = [
    ("Amra Hodžić", "Amrom Hodžić"),
    ("Amra", "Amre"),
    ("Amra", "Amri"),
    ("Haris", "Harisom"),
    ("Fadil", "Fadila"),
    ("Hodžić", "Hodžićem"),
    ("Hodžić", "Hodžića"),
    ("Adem", "Adema"),
    ("Adem", "Ademom"),
    ("Adem", "Ademu"),
    ("Skeledžija", "Skeledžijom"),
    ("Mujo", "Mujom"),
    ("Mehmet Can", "Mehmetom Canom"),
]

DIFFERENT_STEM = [
    ("Skeledžija", "Skeledzija"),
    ("Hodžić", "Hodzic"),
    ("Hodžić", "Hadžić"),
    ("Amra", "Azra"),
    ("Mehmet", "Mehmed"),
]

SAME_ORG = [
    ("IBU", "International Burch University"),
    ("IBU", "IBU-a"),
    ("IBU", "IBU-om"),
    ("University of Sarajevo", "Univerzitetom u Sarajevu"),
    ("University of Sarajevo", "UNSA"),
    ("EU", "Evropskoj uniji"),
    ("EU", "EU-a"),
    ("International Burch University", "Internacionalnog univerziteta Burch"),
    ("IBU Faculty of Economics", "IBU faculty of economics"),
    ("IBU", "Međunarodnom univerzitetu Burch"),
    ("IBU", "IBU’s"),
    ("International Burch University Library", "IBU-ova biblioteka"),
    ("Department of Electrical Engineering", "Odsjeku za elektrotehniku"),
    ("Faculty of Medical Sciences", "Fakultetom medicinskih nauka"),
    ("University Library", "Univerzitetskoj biblioteci"),
    ("Embassy of Japan", "Ambasada Japana"),
]

DIFFERENT_ORG = [
    ("Department of Architecture", "Odsjek za genetiku"),
    ("University of Sarajevo", "Univerzitet u Mostaru"),
    ("International Burch University", "University of Sarajevo"),
    ("Embassy of France", "Ambasada Poljske"),
    ("Univorsity of Mostar", "University of Mostar"),
]

SAME_LOC = [
    ("Sarajevo", "Sarajevu"),
    ("Turkey", "Turske"),
    ("Turkey", "Türkiye"),
    ("Bosnia and Herzegovina", "Bosne i Hercegovine"),
    ("BiH", "Bosna i Hercegovina"),
    ("BiH", "BiH-u"),
    ("Europe", "Evropi"),
    ("Germany", "Njemačkoj"),
    ("Croatia", "Hrvatskoj"),
    ("Balkans", "Balkanu"),
    ("France", "Francuskoj"),
    ("Belgium", "Belgije"),
    ("Sarajevo Canton", "Kantona Sarajevo"),
    ("Western Balkans", "Zapadnom Balkanu"),
    ("UK", "Ujedinjenog Kraljevstva"),
    ("United States", "SAD-u"),
    ("Montenegro", "Crnoj Gori"),
    ("Czech Republic", "Češkoj"),
]

DIFFERENT_LOC = [
    ("Sarajevo", "Mostar"),
    ("Serbia", "Hrvatska"),
    ("Turkey", "Turkmenistan"),
    ("Bosna", "Bosna i Hercegovina"),
    ("Slovakia", "Slovenija"),
    ("Latvia", "Litvanija"),
    ("Austria", "Australija"),
]


def stem(text, fact_type="PERSON"):
    return normalize(text, fact_type, "bs")["stem"]


@pytest.mark.parametrize("text, fact_type, lang, expected", NORMALIZE_CASES)
def test_normalize(text, fact_type, lang, expected):
    assert normalize(text, fact_type, lang) == expected


@pytest.mark.parametrize("a, b", SAME_STEM)
def test_inflected_names_share_a_stem(a, b):
    assert stem(a) == stem(b)


@pytest.mark.parametrize("a, b", DIFFERENT_STEM)
def test_changed_names_keep_different_stems(a, b):
    assert stem(a) != stem(b)


@pytest.mark.xfail(strict=True, reason="known limit: Petra loses the a of Petar")
def test_name_with_fleeting_a():
    assert stem("Petar") == stem("Petra")


@pytest.mark.xfail(strict=True, reason="known limit: Sanela strips to Sanel")
def test_male_and_female_name():
    assert stem("Sanel") != stem("Sanela")


@pytest.mark.parametrize("a, b", SAME_ORG)
def test_org_aliases(a, b):
    assert normalize(a, "ORG", "bs")["stem"] == normalize(b, "ORG", "bs")["stem"]


@pytest.mark.parametrize("a, b", DIFFERENT_ORG)
def test_different_orgs(a, b):
    assert normalize(a, "ORG", "bs")["stem"] != normalize(b, "ORG", "bs")["stem"]


# Two different English words sharing a stem would hide a changed fact.
def test_translations_do_not_collide():
    stems = {}
    for english, forms in TRANSLATIONS.items():
        for form in forms.split():
            assert stems.setdefault(stem_word(form), english) == english, form


@pytest.mark.parametrize("a, b", SAME_LOC)
def test_loc_aliases(a, b):
    assert stem(a, "LOC") == stem(b, "LOC")


@pytest.mark.parametrize("a, b", DIFFERENT_LOC)
def test_different_places(a, b):
    assert stem(a, "LOC") != stem(b, "LOC")


def facts(*items):
    return [{"text": text, "type": fact_type} for text, fact_type in items]


ARTICLE = facts(
    ("International Burch University", "ORG"),
    ("IBU", "ORG"),
    ("University of Sarajevo", "ORG"),
    ("Mehmet Can", "PERSON"),
    ("Amra Hodžić", "PERSON"),
    ("October 21, 2026", "DATE"),
    ("200", "NUMBER"),
    ("five", "NUMBER"),
    ("1,500", "NUMBER"),
)

COMPARE_CASES = [
    (
        "bosnian post, all correct",
        ARTICLE,
        facts(
            ("Internacionalni univerzitet Burch", "ORG"),
            ("IBU-a", "ORG"),
            ("Univerzitetom u Sarajevu", "ORG"),
            ("Amrom Hodžić", "PERSON"),
            ("Hodžić", "PERSON"),
            ("21. oktobra 2026.", "DATE"),
            ("21.10.", "DATE"),
            ("oktobra 2026.", "DATE"),
            ("2026", "DATE"),
            ("200", "NUMBER"),
            ("pet", "NUMBER"),
            ("1.500", "NUMBER"),
        ),
        "bs",
        ["correct"] * 12,
    ),
    (
        "english post, all correct",
        ARTICLE,
        facts(
            ("IBU", "ORG"),
            ("Amra Hodžić", "PERSON"),
            ("Can", "PERSON"),
            ("October 21", "DATE"),
            ("5", "NUMBER"),
        ),
        "en",
        ["correct"] * 5,
    ),
    (
        "changed date, name and number",
        ARTICLE,
        facts(
            ("22. oktobra 2026.", "DATE"),
            ("Amrom Hadžić", "PERSON"),
            ("250", "NUMBER"),
        ),
        "bs",
        ["changed"] * 3,
    ),
    (
        "missing diacritic is changed",
        facts(("Haris Skeledžija", "PERSON")),
        facts(("Haris Skeledzija", "PERSON")),
        "bs",
        ["changed"],
    ),
    (
        "invented person is added even with an unused source person",
        facts(("Mehmet Can", "PERSON")),
        facts(("Jelena Petrović", "PERSON")),
        "bs",
        ["added"],
    ),
    (
        "more post numbers than unused source numbers",
        facts(("200", "NUMBER")),
        facts(("210", "NUMBER"), ("9", "NUMBER")),
        "en",
        ["changed", "added"],
    ),
    (
        "closest number takes the source pair",
        facts(("200", "NUMBER")),
        facts(("9", "NUMBER"), ("210", "NUMBER")),
        "en",
        ["added", "changed"],
    ),
    (
        "invented day is not correct",
        facts(("October 2026", "DATE")),
        facts(("October 21, 2026", "DATE")),
        "en",
        ["changed"],
    ),
    (
        "post adding the year is correct",
        facts(("October 21", "DATE")),
        facts(("October 21, 2026", "DATE")),
        "en",
        ["correct"],
    ),
    (
        "wrong year is changed",
        facts(("October 21, 2026", "DATE")),
        facts(("October 21, 2025", "DATE")),
        "en",
        ["changed"],
    ),
    (
        "repeated wrong value is changed each time",
        facts(("Amra Hodžić", "PERSON")),
        facts(("Amra Hadžić", "PERSON"), ("Amrom Hadžić", "PERSON")),
        "bs",
        ["changed", "changed"],
    ),
    (
        "two different wrong values use one source fact once",
        facts(("200", "NUMBER")),
        facts(("210", "NUMBER"), ("220", "NUMBER")),
        "en",
        ["changed", "added"],
    ),
    (
        "english post inflection is a change",
        facts(("Haris", "PERSON")),
        facts(("Harisa", "PERSON")),
        "en",
        ["changed"],
    ),
    (
        "source fact left out of post is not an error",
        ARTICLE,
        facts(("IBU", "ORG")),
        "en",
        ["correct"],
    ),
    (
        "unparsed values match on text",
        facts(("20-30", "NUMBER")),
        facts(("20-30", "NUMBER")),
        "bs",
        ["correct"],
    ),
    (
        "unparsed value against a different number is changed",
        facts(("200", "NUMBER")),
        facts(("desetak", "NUMBER")),
        "bs",
        ["changed"],
    ),
    (
        "type must agree",
        facts(("2026", "DATE")),
        facts(("2026", "NUMBER")),
        "en",
        ["added"],
    ),
    (
        "bosnian places, all correct",
        facts(
            ("Sarajevo", "LOC"),
            ("Turkey", "LOC"),
            ("Bosnia and Herzegovina", "LOC"),
        ),
        facts(("Sarajevu", "LOC"), ("Turske", "LOC"), ("BiH", "LOC")),
        "bs",
        ["correct"] * 3,
    ),
    (
        "misspelled place is changed",
        facts(("Sarajevo", "LOC")),
        facts(("Sarejevo", "LOC")),
        "en",
        ["changed"],
    ),
    (
        "different place is added",
        facts(("Sarajevo", "LOC")),
        facts(("Mostar", "LOC")),
        "en",
        ["added"],
    ),
    (
        "same time in 12 and 24 hour forms",
        facts(("5 PM", "TIME"), ("10:00", "TIME")),
        facts(("17 sati", "TIME"), ("10 sati", "TIME")),
        "bs",
        ["correct", "correct"],
    ),
    (
        "open time matches the other half of the day",
        facts(("5 PM", "TIME")),
        facts(("5 sati", "TIME")),
        "bs",
        ["correct"],
    ),
    (
        "changed time",
        facts(("10:00", "TIME")),
        facts(("11:00", "TIME")),
        "en",
        ["changed"],
    ),
    (
        "time range with the same ends is correct",
        facts(("9:00–12:00", "TIME")),
        facts(("od 9 do 12 sati", "TIME")),
        "bs",
        ["correct"],
    ),
    (
        "time range with a changed end is changed",
        facts(("9:00–12:00", "TIME")),
        facts(("9:00 do 13:00", "TIME")),
        "bs",
        ["changed"],
    ),
    (
        "time is not a date",
        facts(("10:00", "TIME")),
        facts(("10.10.", "DATE")),
        "bs",
        ["added"],
    ),
    ("empty post", ARTICLE, [], "bs", []),
    (
        "similar university names",
        facts(
            ("University of East Sarajevo", "ORG"),
            ("International University of Sarajevo", "ORG"),
        ),
        facts(("University of Sarajevo", "ORG")),
        "en",
        ["added"],
    ),
    (
        "translated names",
        facts(("Department of Architecture", "ORG"), ("Poland", "LOC")),
        facts(("Odsjeka za arhitekturu", "ORG"), ("Mađarskoj", "LOC")),
        "bs",
        ["correct", "added"],
    ),
    (
        "curly apostrophe",
        facts(("IBU’s Department of Architecture", "ORG")),
        facts(("IBU's Department of Architecture", "ORG")),
        "en",
        ["correct"],
    ),
    ("empty source", [], facts(("IBU", "ORG")), "bs", ["added"]),
]


@pytest.mark.parametrize(
    "source, post, lang, expected",
    [case[1:] for case in COMPARE_CASES],
    ids=[case[0] for case in COMPARE_CASES],
)
def test_compare_facts(source, post, lang, expected):
    assert [r["label"] for r in compare_facts(source, post, lang)] == expected


BOSNIAN_SOURCE_CASES = [
    (
        "english post of a bosnian article, all correct",
        facts(
            ("1.500", "NUMBER"),
            ("Sarajevu", "LOC"),
            ("Amrom Hodžić", "PERSON"),
            ("21. oktobra 2026.", "DATE"),
        ),
        facts(
            ("1,500", "NUMBER"),
            ("Sarajevo", "LOC"),
            ("Amra Hodžić", "PERSON"),
            ("October 21, 2026", "DATE"),
        ),
        "en",
        ["correct"] * 4,
    ),
    (
        "bosnian post of a bosnian article, changed number",
        facts(("1.500", "NUMBER")),
        facts(("1.600", "NUMBER")),
        "bs",
        ["changed"],
    ),
]


@pytest.mark.parametrize(
    "source, post, lang, expected",
    [case[1:] for case in BOSNIAN_SOURCE_CASES],
    ids=[case[0] for case in BOSNIAN_SOURCE_CASES],
)
def test_compare_bosnian_source(source, post, lang, expected):
    labels = [r["label"] for r in compare_facts(source, post, lang, source_lang="bs")]
    assert labels == expected


def gold(start, end, fact_type, label):
    return {
        "text": f"s{start}",
        "type": fact_type,
        "start": start,
        "end": end,
        "label": label,
    }


POSTS = [
    {
        "id": "p1",
        "channel": "instagram",
        "lang": "en",
        "model": "gemini",
        "prompt": "fact_rule",
        "injected": False,
        "spans": [
            gold(0, 5, "PERSON", "changed"),
            gold(10, 15, "DATE", "correct"),
            gold(20, 25, "NUMBER", "added"),
        ],
    },
    {
        "id": "p2",
        "channel": "linkedin",
        "lang": "bs",
        "model": "weak",
        "prompt": "no_rule",
        "injected": True,
        "spans": [gold(0, 5, "DATE", "changed")],
    },
]
PREDICTIONS = [
    {
        "id": "p1",
        "spans": [gold(0, 4, "PERSON", "changed"), gold(10, 15, "DATE", "changed")],
    },
    {
        "id": "p2",
        "spans": [gold(0, 5, "DATE", "added"), gold(30, 35, "ORG", "added")],
    },
]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def read_csv(path):
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def outputs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_jsonl(tmp_path / "data/processed/test_set.jsonl", POSTS)
    write_jsonl(tmp_path / "results/predictions/baseline.jsonl", PREDICTIONS)
    perfect = [{"id": p["id"], "spans": p["spans"]} for p in POSTS]
    write_jsonl(tmp_path / "results/predictions/perfect.jsonl", perfect)
    evaluate.main()
    out = tmp_path / "results/evaluation"
    return {
        "metrics": read_csv(out / "metrics.csv"),
        "rates": read_csv(out / "rates.csv"),
        "errors": read_csv(out / "errors.csv"),
    }


def metric(outputs, method, group, value):
    return next(
        m
        for m in outputs["metrics"]
        if (m["method"], m["group"], m["value"]) == (method, group, value)
    )


def counts(m):
    return m["tp"], m["fp"], m["fn"]


def test_overall_scores(outputs):
    m = metric(outputs, "baseline", "all", "all")
    assert counts(m) == ("2", "2", "1")
    assert float(m["precision"]) == pytest.approx(0.5)
    assert float(m["recall"]) == pytest.approx(2 / 3)
    assert float(m["f1"]) == pytest.approx(4 / 7)


def test_label_scores_need_the_exact_label(outputs):
    assert counts(metric(outputs, "baseline", "label", "changed")) == ("1", "1", "1")
    assert counts(metric(outputs, "baseline", "label", "added")) == ("0", "2", "1")


def test_group_scores(outputs):
    assert counts(metric(outputs, "baseline", "lang", "bs")) == ("1", "1", "0")
    assert counts(metric(outputs, "baseline", "type", "NUMBER")) == ("0", "0", "1")


def test_perfect_method(outputs):
    m = metric(outputs, "perfect", "all", "all")
    assert float(m["f1"]) == pytest.approx(1.0)
    assert (m["fp"], m["fn"]) == ("0", "0")


def test_error_list(outputs):
    assert {e["method"] for e in outputs["errors"]} == {"baseline"}
    assert len(outputs["errors"]) == 3


def test_rates_leave_out_injected_posts(outputs):
    assert {r["model"] for r in outputs["rates"]} == {"gemini"}
    r = next(r for r in outputs["rates"] if r["group"] == "all")
    assert r["facts"] == "3"
    assert float(r["changed_rate"]) == pytest.approx(1 / 3)
    assert float(r["added_rate"]) == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    "gold_spans, predicted, expected",
    [
        (
            [gold(0, 5, "DATE", "changed")],
            [gold(0, 5, "NUMBER", "changed")],
            ["fn", "fp"],
        ),
        (
            [gold(0, 5, "DATE", "changed")],
            [gold(5, 9, "DATE", "changed")],
            ["fn", "fp"],
        ),
        (
            [gold(0, 10, "DATE", "changed")],
            [gold(0, 4, "DATE", "changed"), gold(5, 9, "DATE", "changed")],
            ["fp", "tp"],
        ),
    ],
    ids=["wrong type", "touching spans", "one gold fact matches once"],
)
def test_align(gold_spans, predicted, expected):
    rows = evaluate.align({**POSTS[1], "spans": gold_spans}, predicted)
    assert sorted(r["outcome"] for r in rows) == expected


def test_scores_with_no_flags():
    assert evaluate.scores([])["f1"] is None


def test_missing_prediction_stops_the_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_jsonl(tmp_path / "data/processed/test_set.jsonl", POSTS)
    write_jsonl(tmp_path / "results/predictions/partial.jsonl", PREDICTIONS[:1])
    with pytest.raises(SystemExit, match="no prediction"):
        evaluate.main()


@pytest.mark.parametrize(
    "text, lang",
    [
        ("Online pripremna nastava za prijemni ispit i dani otvorenih vrata", "bs"),
        ("The workshop was held at the university in Sarajevo", "en"),
    ],
)
def test_article_lang(text, lang):
    assert article_lang(text) == lang


def test_name_with_only_symbols():
    source = facts(("IBU", "ORG"), ("&", "ORG"))
    results = compare_facts(source, facts(("“", "ORG"), ("IBU", "ORG")), "en")
    assert [r["label"] for r in results] == ["added", "correct"]


def test_baseline_numeric_dates():
    found = baseline.extract(
        "Od 21.03.2024. do 18.04. u 17.30, 1,500,000 KM i 3.5 boda"
    )
    assert [(f["text"], f["type"]) for f in found] == [
        ("21.03.2024", "DATE"),
        ("18.04.", "DATE"),
        ("17.30", "NUMBER"),
        ("1,500,000", "NUMBER"),
        ("3.5", "NUMBER"),
    ]


@pytest.mark.parametrize(
    "reply, text",
    [
        ('{"old": "20", "new": "30"}', "In 2026, 30 came"),
        ('{"old": "202", "new": "30"}', None),
        ('{"old": "", "new": "30"}', None),
        ('{"from": "20"}', None),
        ("[]", None),
        ("sorry", None),
    ],
)
def test_inject(monkeypatch, reply, text):
    monkeypatch.setattr(inject_errors, "ask", lambda *args: reply)
    result = inject_errors.inject({"id": "p", "text": "In 2026, 20 came"}, "number")
    assert (result and result["text"]) == text


def test_label_posts_continues_after_a_stop(tmp_path, monkeypatch):
    fact = '[{"text": "IBU", "type": "ORG", "label": "correct"}]'
    replies = iter([fact, "sorry", fact])
    posts = [{"slug": "a", "text": "IBU"}] * 2
    out = tmp_path / "sheet.csv"
    monkeypatch.setattr(label_posts, "OUT_PATH", out)
    monkeypatch.setattr(label_posts, "read_api_key", lambda: "key")
    monkeypatch.setattr(label_posts, "read_jsonl", lambda path: posts)
    monkeypatch.setattr(label_posts, "read_articles", lambda: {"a": "IBU"})
    monkeypatch.setattr(label_posts, "ask", lambda *args: next(replies))

    with pytest.raises(SystemExit, match="post 2"):
        label_posts.main()
    label_posts.main()
    finished = out.read_bytes()
    with pytest.raises(SystemExit, match="already finished"):
        label_posts.main()

    assert out.read_bytes() == finished
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig", newline="")))
    assert [(r["n"], r["fact"] or "") for r in rows] == [
        ("1", ""),
        ("1", "IBU"),
        ("2", ""),
        ("2", "IBU"),
    ]


@pytest.mark.parametrize("n", ["", "1.0", "9"])
def test_build_test_set_reports_a_wrong_n(tmp_path, monkeypatch, n):
    sheet = tmp_path / "sheet.csv"
    sheet.write_text(f"n,fact,type,label\n{n},IBU,ORG,correct\n", encoding="utf-8")
    monkeypatch.setattr(build_test_set, "SHEET_PATH", sheet)
    monkeypatch.setattr(build_test_set, "read_jsonl", lambda path: POSTS)
    with pytest.raises(SystemExit, match="row 2: IBU has n"):
        build_test_set.main()
