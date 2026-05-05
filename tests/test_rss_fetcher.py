from upworkbot.scanner.rss_fetcher import (
    RawJob,
    _clean_description,
    _parse_budget,
    _parse_country,
    _parse_skills,
    parse_entry,
)


class TestParseBudget:
    def test_fixed_budget(self):
        text = "<b>Budget</b>: $500.00"
        amount, btype = _parse_budget(text)
        assert amount == 500.0
        assert btype == "fixed"

    def test_fixed_budget_with_comma(self):
        text = "<b>Budget</b>: $1,500"
        amount, btype = _parse_budget(text)
        assert amount == 1500.0
        assert btype == "fixed"

    def test_hourly_range(self):
        text = "<b>Hourly Range</b>: $25.00 - $50.00"
        amount, btype = _parse_budget(text)
        assert amount == 37.5
        assert btype == "hourly"

    def test_no_budget(self):
        text = "No budget info here"
        amount, btype = _parse_budget(text)
        assert amount is None
        assert btype is None


class TestParseSkills:
    def test_skills_parsed(self):
        text = "<b>Skills</b>: Content Writing, SEO, Blog Writing<br/>"
        skills = _parse_skills(text)
        assert skills == ["Content Writing", "SEO", "Blog Writing"]

    def test_no_skills(self):
        text = "No skills here"
        assert _parse_skills(text) == []


class TestParseCountry:
    def test_country_parsed(self):
        text = "<b>Country</b>: United States"
        assert _parse_country(text) == "United States"

    def test_no_country(self):
        assert _parse_country("nothing") is None


class TestCleanDescription:
    def test_strips_html_and_metadata(self):
        text = "<p>Write a blog post about AI.</p><b>Budget</b>: $100"
        result = _clean_description(text)
        assert result == "Write a blog post about AI."
        assert "Budget" not in result


class TestParseEntry:
    def test_full_entry(self):
        entry = {
            "title": "Need Blog Writer",
            "link": "https://upwork.com/jobs/123",
            "summary": (
                "<p>Write 5 blog posts about tech.</p>"
                "<b>Budget</b>: $250.00<br/>"
                "<b>Skills</b>: Blog Writing, SEO<br/>"
                "<b>Country</b>: Canada"
            ),
            "published": "Sun, 04 May 2026 10:00:00 +0000",
        }
        job = parse_entry(entry)
        assert job.title == "Need Blog Writer"
        assert job.url == "https://upwork.com/jobs/123"
        assert job.budget == 250.0
        assert job.budget_type == "fixed"
        assert "Blog Writing" in job.skills
        assert job.client_country == "Canada"
        assert "blog posts about tech" in job.description

    def test_minimal_entry(self):
        entry = {"title": "Quick job", "link": "https://upwork.com/jobs/456", "summary": ""}
        job = parse_entry(entry)
        assert job.title == "Quick job"
        assert job.budget is None
