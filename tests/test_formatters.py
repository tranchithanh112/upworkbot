from upworkbot.telegram.formatters import (
    _escape_md,
    format_deliverable_preview,
    format_job_card,
    format_job_list,
    format_status,
)


class TestEscapeMd:
    def test_escapes_special_chars(self):
        assert _escape_md("hello_world") == "hello\\_world"
        assert _escape_md("*bold*") == "\\*bold\\*"
        assert _escape_md("") == ""

    def test_escapes_all_markdown_chars(self):
        for char in ("_", "*", "[", "]", "(", ")", "~", "`", ">", "#", "+", "-", "=", "|", "{", "}", ".", "!"):
            result = _escape_md(char)
            assert result == f"\\{char}"


class TestFormatJobCard:
    def test_includes_all_fields(self):
        job = {
            "title": "Write Blog",
            "description": "Need a blog post about AI",
            "budget": 200.0,
            "budget_type": "fixed",
            "skills": ["Content Writing", "SEO"],
            "client_country": "US",
            "client_rating": 4.5,
            "client_spend": "10K",
            "upwork_url": "https://upwork.com/jobs/1",
        }
        result = format_job_card(job, "Great proposal text", 150.0)
        assert "New Writing Job" in result
        assert "Write Blog" in result
        assert "$200" in result
        assert "Great proposal text" in result
        assert "$150" in result
        assert "upwork.com" in result

    def test_truncates_long_description(self):
        job = {
            "title": "Job",
            "description": "x" * 600,
            "budget": 100,
            "upwork_url": "",
        }
        result = format_job_card(job, "proposal", 50)
        assert "\\.\\.\\." in result

    def test_handles_skills_as_string(self):
        job = {"title": "Job", "description": "Desc", "skills": "Writing, SEO", "upwork_url": ""}
        result = format_job_card(job, "p", 50)
        assert "Writing" in result


class TestFormatDeliverablePreview:
    def test_includes_title_and_content(self):
        job = {"title": "Blog Post"}
        result = format_deliverable_preview(job, "Here is the article content")
        assert "Deliverable Ready" in result
        assert "Blog Post" in result
        assert "article content" in result

    def test_truncates_long_deliverable(self):
        job = {"title": "Job"}
        result = format_deliverable_preview(job, "x" * 3000)
        assert "\\.\\.\\." in result


class TestFormatStatus:
    def test_formats_stats(self):
        stats = {"new": 5, "sent_to_user": 3, "done": 10}
        result = format_status(stats)
        assert "Pipeline Status" in result
        assert "New: 5" in result
        assert "Done: 10" in result


class TestFormatJobList:
    def test_formats_jobs(self):
        jobs = [
            {"id": "abc12345-full-id", "state": "new", "title": "Write Blog"},
            {"id": "def67890-full-id", "state": "done", "title": "SEO Article"},
        ]
        result = format_job_list(jobs)
        assert "abc12345" in result
        assert "Write Blog" in result
        assert "[new]" in result

    def test_empty_list(self):
        assert format_job_list([]) == "No jobs found."
